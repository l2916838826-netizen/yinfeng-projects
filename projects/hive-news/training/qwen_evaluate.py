"""单独评估可选 Qwen 分类器，不向远端 API 发送新闻。"""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from hive.qwen import LocalQwen
from .common import ARTIFACTS, DATA, score_metrics, verified_stats, read_split, runtime, write_json


def run(args):
    head = json.loads((args.root / "head.json").read_text(encoding="utf-8"))
    info = verified_stats(args.data)["splits"]
    if head["train_sha256"] != info["train"]["sha256"]:
        raise ValueError("训练数据版本与分类层不匹配")
    with (args.root / "qwen.onnx").open("rb") as f:
        if head["backbone_sha256"] != hashlib.file_digest(f, "sha256").hexdigest():
            raise ValueError("Qwen 主干已改变，请重新训练分类层")
    engine = LocalQwen(args.root)
    x, y = read_split(args.data, "test")
    for title in x[:20]:
        engine.probabilities(title)
    values, elapsed = [], []
    for i, title in enumerate(x, 1):
        start = perf_counter_ns()
        values.append(engine.probabilities(title))
        elapsed.append((perf_counter_ns() - start) / 1e6)
        if i % 500 == 0:
            print(f"评测进度 {i}/{len(y)}", flush=True)
    scores = np.stack(values)
    row = score_metrics(x, y, scores)
    row.update(name="Qwen2.5 · 本地", p50_ms=round(float(np.median(elapsed)),4),
               p95_ms=round(float(np.percentile(elapsed,95)),4),
               bytes=sum((args.root / f).stat().st_size for f in ("qwen.onnx","head.npz")),
               head_sha256=hashlib.sha256((args.root / "head.npz").read_bytes()).hexdigest(),
               backbone_sha256=head["backbone_sha256"])
    write_json(args.output or args.root / "evaluation.json", {
        "metrics": row, "runtime": runtime(), "test_sha256": info["test"]["sha256"], "fit_count": head["fit_count"]})
    print("Qwen", row["accuracy"], row["macro_f1"], row["p50_ms"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--root", type=Path, default=ARTIFACTS / "qwen")
    p.add_argument("--output", type=Path)
    run(p.parse_args())
