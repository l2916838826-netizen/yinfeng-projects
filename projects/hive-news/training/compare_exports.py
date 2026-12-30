"""离线比较同一批短标题在 FP32 检查点与已部署 INT8 模型上的预测。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np
import torch
from transformers import BertForSequenceClassification

from hive.engines import FILES, Registry
from hive.text import CharTokenizer, LABELS, MAX_TOKENS
from .common import HERE, metrics, runtime, write_json
from .prepare import clean_rows, read_csv


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@torch.inference_mode()
def compare(args):
    torch.set_num_threads(3)
    rows, cleaning = clean_rows(read_csv(args.csv), set())
    # FP32 训练使用单个窗口。仅取能放入该窗口的标题，避免长文聚合影响量化对照。
    short = [(t, y) for t, y in rows if len("".join(t.split())) <= MAX_TOKENS - 2]
    if not short:
        raise ValueError("没有符合长度与标签要求的短标题")
    expected = np.array([y for _, y in short])
    deployed = Registry(args.models)
    result = {"runtime": {**runtime(), "torch": str(torch.__version__)}, "csv_sha256": digest(args.csv),
              "cleaning": cleaning, "excluded_long": len(rows)-len(short), "n": len(short), "models": {}}
    for kind, key in (("teacher", "bert"), ("student", "student")):
        folder = args.checkpoints / kind
        checkpoint = folder / "model.safetensors"
        if not checkpoint.is_file() or key not in deployed.meta:
            raise ValueError(f"缺少 {kind} 检查点或 {key} 部署模型，请按训练指南解压检查点包")
        metadata = json.loads((folder / "training.json").read_text(encoding="utf8"))
        info = deployed.meta[key]
        for name in ("kind", "train_sha256", "max_tokens", "labels", "history", "best_epoch"):
            if metadata[name] != info[name]:
                raise ValueError(f"{key} 检查点与部署模型不属于同一次训练，差异项为 {name}")
        tokens = CharTokenizer(folder / "vocab.txt")
        if tokens.vocab != deployed.get(key).tokens.vocab:
            raise ValueError("部署模型和检查点字表不一致")
        model = BertForSequenceClassification.from_pretrained(
            folder, local_files_only=True, use_safetensors=True, attn_implementation="eager").eval()
        if tuple(model.config.id2label[i] for i in range(len(LABELS))) != LABELS:
            raise ValueError("检查点频道映射不匹配")
        fp, quant = [], []
        for text, _ in short:
            ids = torch.tensor([tokens.encode(text)], dtype=torch.long)
            logits = model(input_ids=ids, attention_mask=torch.ones_like(ids)).logits
            fp.append(int(logits.argmax(1).item()))
            quant.append(int(deployed.scores(key, text).argmax()))
        same = int((np.array(fp) == np.array(quant)).sum())
        report = {"checkpoint_sha256": digest(checkpoint), "deployed_sha256": digest(args.models / FILES[key]),
                  "agreement_count": same, "agreement": same/len(short)}
        for name, values in (("fp32",fp), ("int8",quant)):
            row = metrics(expected, np.array(values))
            report[name] = {"accuracy": row["accuracy"], "correct": int(np.trace(row["confusion"]))}
        result["models"][key] = report
        print(f"{key}  样本 {len(short)}  FP32 正确 {report['fp32']['correct']}  "
              f"INT8 正确 {report['int8']['correct']}  两版预测相同 {same} 条", flush=True)
    if args.output:
        write_json(args.output, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints", type=Path, default=HERE / "checkpoints")
    parser.add_argument("--models", type=Path, default=HERE / "models")
    parser.add_argument("--csv", type=Path, default=HERE / "examples" / "labeled.csv")
    parser.add_argument("--output", type=Path, help="可选 JSON 文件，不保存原文")
    args = parser.parse_args()
    try:
        compare(args)
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))
