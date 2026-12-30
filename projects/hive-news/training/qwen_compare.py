"""在相同的验证子集对照 Qwen 提示词分类与冻结主干分类层。"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from hive.qwen import LocalQwen
from hive.text import LABELS
from .common import ARTIFACTS, DATA, metrics, read_split, runtime, verified_stats, write_json


def compare(root, data, n):
    verified_stats(data)
    engine = LocalQwen(root)
    texts, targets = read_split(data, "dev")
    indices = np.concatenate([np.flatnonzero(targets == i)[:n] for i in range(len(LABELS))])
    if engine.head is None:
        raise ValueError("需要先训练 Qwen 分类层")
    report = {"subset": "验证集各频道按文件顺序取前若干条", "per_channel": n, "runtime": runtime()}
    for name, predict in [("prompt", engine.scores), ("probe", engine.probabilities)]:
        predictions = np.array([int(predict(texts[i]).argmax()) for i in indices])
        row = metrics(targets[indices], predictions)
        report[name] = {k: row[k] for k in ("n", "accuracy", "macro_f1")}
        print(name, report[name], flush=True)
    write_json(root / "comparison.json", report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--root", type=Path, default=ARTIFACTS / "qwen")
    p.add_argument("--per-class", type=int, default=20)
    args = p.parse_args()
    if args.per_class < 1:
        p.error("每类样本数量必须为正整数")
    compare(args.root, args.data, args.per_class)
