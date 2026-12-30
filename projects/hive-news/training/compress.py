"""导出并对照四类 BERT 压缩实验。只将选定的 INT8 模型部署到工作台。"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import warnings
from contextlib import chdir
from pathlib import Path
from time import perf_counter_ns

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np
import onnx
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from torch import nn
from transformers import BertForSequenceClassification

from hive.engines import BertEngine
from hive.text import LABELS, MAX_TOKENS, CharTokenizer
from .common import ARTIFACTS, DATA, HERE, metrics, read_split, temperature, verified_stats, write_json


class Exportable(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids, attention_mask):
        return self.model(input_ids=input_ids, attention_mask=attention_mask, return_dict=False)[0]


def export_onnx(model, path, vocab):
    model = Exportable(model).eval()
    input_ids = torch.tensor([CharTokenizer(vocab).encode("国内芯片产业发展报告发布")], dtype=torch.long)
    sample = input_ids, torch.ones_like(input_ids)
    with torch.inference_mode(), warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=torch.jit.TracerWarning)
        torch.onnx.export(model, sample, str(path), input_names=["input_ids", "attention_mask"],
                          output_names=["logits"], opset_version=17, dynamo=False,
                          dynamic_axes={"input_ids": {0: "batch", 1: "length"},
                                        "attention_mask": {0: "batch", 1: "length"}, "logits": {0: "batch"}})
    onnx.checker.check_model(str(path))
    runtime = BertEngine(path, vocab)
    for text in ("足球", "春节档电影总票房创下新高", "手机厂商发布新款处理器" * 5):
        ids = torch.tensor([runtime.tokens.encode(text)], dtype=torch.long)
        with torch.inference_mode():
            original = model(ids, torch.ones_like(ids)).numpy()[0]
        np.testing.assert_allclose(original, runtime.logits(text), atol=2e-4, rtol=2e-4)


def prune(model):
    """结构化剪枝：每一层移除 Q/K/V 和输出投影绝对值之和最小的头。"""
    selected = {}
    for i, layer in enumerate(model.bert.encoder.layer):
        attention = layer.attention
        n = attention.self.num_attention_heads
        score = sum(getattr(attention.self, part).weight.detach().abs().reshape(n, -1).sum(1)
                    for part in ("query", "key", "value"))
        score += attention.output.dense.weight.detach().T.abs().reshape(n, -1).sum(1)
        selected[i] = [int(score.argmin())]
    model.prune_heads(selected)
    return selected


def low_rank(layer, rank):
    """截断 SVD，在两层线性映射之间不插入非线性函数。"""
    with torch.no_grad():
        u, s, vh = torch.linalg.svd(layer.weight, full_matrices=False)
        r = min(rank, len(s))
        a = nn.Linear(layer.in_features, r, bias=False)
        b = nn.Linear(r, layer.out_features, bias=layer.bias is not None)
        a.weight.copy_(vh[:r])
        b.weight.copy_(u[:, :r] * s[:r])
        if layer.bias is not None:
            b.bias.copy_(layer.bias)
    return nn.Sequential(a, b)


def factorize(model, rank=160):
    for layer in model.bert.encoder.layer:
        layer.intermediate.dense = low_rank(layer.intermediate.dense, rank)
        layer.output.dense = low_rank(layer.output.dense, rank)


def evaluate_variant(path, vocab, rows):
    engine = BertEngine(path, vocab)
    scores = []
    elapsed = []
    for sentence in rows[0][:20]:
        engine.logits(sentence)
    for sentence in rows[0]:
        start = perf_counter_ns()
        scores.append(engine.logits(sentence))
        elapsed.append((perf_counter_ns() - start) / 1e6)
    scores = np.stack(scores)
    result = metrics(rows[1], scores.argmax(1))
    return {
        "bytes": path.stat().st_size, "p50_ms": round(float(np.median(elapsed)), 4),
        "p95_ms": round(float(np.percentile(elapsed, 95)), 4),
        "n": len(scores), "accuracy": result["accuracy"], "macro_f1": result["macro_f1"],
        "temperature": temperature(scores, rows[1])
    }


def compress(args):
    torch.set_num_threads(4)
    args.out.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    dev = read_split(args.data, "dev")
    data_id = verified_stats(args.data)["splits"]["train"]["sha256"]
    for kind in args.models:
        checkpoint = args.checkpoints / kind
        vocab = checkpoint / "vocab.txt"
        shared_vocab = args.out / "vocab.txt"
        if shared_vocab.is_file() and CharTokenizer(shared_vocab).vocab != CharTokenizer(vocab).vocab:
            raise ValueError("教师与学生使用的字表不同，不能共享")
        if not shared_vocab.exists():
            shutil.copyfile(vocab, shared_vocab)
        meta = json.loads((checkpoint / "training.json").read_text(encoding="utf-8"))
        if meta["train_sha256"] != data_id or meta["labels"] != list(LABELS) or meta["max_tokens"] != MAX_TOKENS:
            raise ValueError("数据集、词表长度或类别配置与训练不符")
        model = BertForSequenceClassification.from_pretrained(
            checkpoint, local_files_only=True, attn_implementation="eager").eval()
        key = "bert" if kind == "teacher" else "student"
        fp = args.work / f"{key}_fp32.onnx"
        quant = args.work / f"{key}_int8.onnx"
        export_onnx(model, fp, vocab)
        # Windows 下部分 ONNX 版本的 infer_shapes_path 无法写出带中文路径的中间文件。
        # 两个文件位于同一目录。量化只接收英文文件名，结束后恢复调用者的工作目录。
        with chdir(fp.parent):
            quantize_dynamic(fp.name, quant.name, per_channel=True, weight_type=QuantType.QInt8,
                             op_types_to_quantize=["Gather", "MatMul", "Gemm"])
        onnx.checker.check_model(str(quant))
        variants = {"fp32": fp, "int8": quant}
        if kind == "teacher" and not args.quick:
            pruned = copy.deepcopy(model)
            meta["removed_heads"] = prune(pruned)
            variants["prune"] = args.work / "prune.onnx"
            export_onnx(pruned, variants["prune"], vocab)
            factor = copy.deepcopy(model)
            factorize(factor)
            variants["svd"] = args.work / "svd.onnx"
            export_onnx(factor, variants["svd"], vocab)
        meta["compression"] = {}
        for name, path in variants.items():
            report = evaluate_variant(path, vocab, dev)
            meta["compression"][name] = report
            print(key, name, report, flush=True)
        q = meta["compression"]["int8"]
        meta.update(temperature=q["temperature"], dev_accuracy=q["accuracy"])
        shutil.copyfile(quant, args.out / f"{key}.onnx")
        write_json(args.out / f"{key}.json", meta)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints", type=Path, default=HERE / "local" / "checkpoints")
    parser.add_argument("--work", type=Path, default=HERE / "local" / "compressed")
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=ARTIFACTS)
    parser.add_argument("--models", nargs="+", choices=["teacher", "student"], default=["teacher", "student"])
    parser.add_argument("--quick", action="store_true", help="跳过剪枝与低秩对照，仅导出量化版本")
    compress(parser.parse_args())
