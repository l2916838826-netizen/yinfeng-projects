"""在同一独立测试集上评测线上模型，输出工作台报告。"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from hive.engines import FILES, MODELS, Registry
from hive.text import LABELS
from .common import DATA, ARTIFACTS, score_metrics, verified_stats, read_split, runtime, write_json


def evaluate(data=DATA, root=ARTIFACTS):
    registry = Registry(root)
    if not registry.meta:
        raise ValueError("模型目录为空，请先训练至少一种模型")
    stats = verified_stats(data)
    x, y = read_split(data, "test")
    report = {"dataset": stats, "labels": LABELS, "models": {}, "compression": {}, "runtime": runtime()}
    for key, info in registry.meta.items():
        if info["train_sha256"] != stats["splits"]["train"]["sha256"]:
            raise ValueError(f"{key} 来自不同训练集，请改用独立模型目录或重新训练")
        for s in x[:20]:
            registry.scores(key, s)
        scores, times = [], []
        for text in x:
            started = perf_counter_ns()
            scores.append(registry.scores(key, text))
            times.append((perf_counter_ns() - started) / 1e6)
        scores = np.stack(scores)
        row = score_metrics(x, y, scores)
        row.update(
            name=MODELS[key][0], bytes=(root / FILES[key]).stat().st_size,
            p50_ms=round(float(np.median(times)), 4), p95_ms=round(float(np.percentile(times, 95)), 4),
            sha256=hashlib.sha256((root / FILES[key]).read_bytes()).hexdigest(),
        )
        if info.get("compression"):
            report["compression"][key] = info["compression"]
        report["models"][key] = row
        print(f"{key} N={row['n']} accuracy={row['accuracy']:.4f} macro-F1={row['macro_f1']:.4f} "
              f"p50={row['p50_ms']:.4f} ms", flush=True)
    write_json(root / "report.json", report)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--models", type=Path, default=ARTIFACTS)
    args = p.parse_args()
    evaluate(args.data, args.models)
