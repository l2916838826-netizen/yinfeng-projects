"""可选扩展。为 Qwen2.5-0.5B-Instruct INT8 构建十个频道的受限输出头。"""
from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

import numpy as np
import onnx
from onnx import helper, numpy_helper

from hive.qwen import ByteBpe, CANDIDATES
from .common import ARTIFACTS, HERE, write_json
from .fetch import download

URL = ("https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct/resolve/"
       "22942cb7d7ba4cc81bb4673549ca4d4614469b5e/")
SHA = "41834041ab1b29eff9fc592f1a29a1844133aea35832ea9fa91682be13016100"
TOKEN_SHA = "a8506e7111b80c6d8635951a02eab0f4e1a8e4e5772da83846579e97b16f61bf"


def check(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError(f"{path.name} 校验失败，未加载")


def build(source: Path, out: Path):
    vocab = source.with_name("tokenizer.json")
    check(source, SHA)
    check(vocab, TOKEN_SHA)
    tokenizer = ByteBpe(vocab)
    labels = [tokenizer.encode(term) for term in CANDIDATES]
    assert all(len(x) == 1 for x in labels)
    ids = [row[0] for row in labels]
    del tokenizer
    model = onnx.load(source)
    g = model.graph
    nodes = {n.name: n for n in g.node}
    weights = {t.name: t for t in g.initializer}
    # 输入嵌入与输出矩阵共享权重。只反量化这十列，避免构造整张 151936 词输出矩阵。
    emb = "model.embed_tokens.weight"
    selected = numpy_helper.to_array(weights[emb + "_quantized"])[ids].astype(np.float32)
    scale = numpy_helper.to_array(weights[emb + "_scale"])
    zero = numpy_helper.to_array(weights[emb + "_zero_point"])
    projection = ((selected - zero) * scale).T.copy()
    last = nodes["/lm_head/MatMul"]
    source_name = last.input[0]
    assert last.input[1] == emb + "_transposed"
    for remove in ["Transpose_6764", emb + "_transposed_DequantizeLinear", last.name]:
        g.node.remove(nodes[remove])
    for value in list(g.value_info):
        if value.name in (emb + "_transposed", emb + "_transposed_quantized", "logits"):
            g.value_info.remove(value)
    g.initializer.extend([numpy_helper.from_array(np.asarray([-1], dtype="int64"), "last_index"),
                          numpy_helper.from_array(projection, "channel_projection")])
    g.node.extend([helper.make_node("Gather", [source_name, "last_index"], ["last_hidden"],
                                    name="last_step", axis=1),
                   helper.make_node("MatMul", ["last_hidden", "channel_projection"], ["logits"],
                                    name="restricted_output")])
    dims = g.output[0].type.tensor_type.shape.dim
    dims[1].dim_value = 1
    dims[2].dim_value = len(ids)
    # 本任务一次只做一步受限解码，无须导出键值缓存。额外暴露两层表示用于线性探针。
    del g.output[1:]
    for name, origin in (("middle", "/model/layers.15/Add_1_output_0"), ("last", source_name)):
        g.node.append(helper.make_node("Identity", [origin], [name], name=f"expose_{name}"))
        g.output.append(helper.make_tensor_value_info(name, onnx.TensorProto.FLOAT,
                                                    ["batch_size", "sequence_length", 896]))
    out.mkdir(parents=True, exist_ok=True)
    path = out / "qwen.onnx"
    onnx.save(model, path)
    del model
    onnx.checker.check_model(str(path))
    shutil.copyfile(vocab, out / "tokenizer.json")
    write_json(out / "source.json", {
        "model": "Qwen/Qwen2.5-0.5B-Instruct", "quantized": URL + "onnx/model_int8.onnx",
        "original_sha256": SHA, "tokenizer_sha256": TOKEN_SHA, "license": "Apache-2.0",
        "change": "保留量化主干，仅投影最后位置的十个候选频道，并输出第 16 层和末层表示。",
        "choices": CANDIDATES, "ids": ids,
    })
    print("本地 Qwen 扩展已构建", path, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, help="原始 INT8 ONNX 文件路径，同目录需有 tokenizer.json")
    p.add_argument("--out", type=Path, default=ARTIFACTS / "qwen")
    args = p.parse_args()
    if args.source is None:
        args.source = HERE / "local" / "qwen" / "model_int8.onnx"
        download(args.source.with_name("tokenizer.json"), URL + "tokenizer.json", TOKEN_SHA)
        download(args.source, URL + "onnx/model_int8.onnx", SHA)
    build(args.source, args.out)
