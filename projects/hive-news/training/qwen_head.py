"""在冻结的量化 Qwen 上训练小型线性分类头，保留原始提示词模式作对照。"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from hive.qwen import LocalQwen
from hive.text import LABELS
from .common import ARTIFACTS, DATA, HERE, metrics, read_split, temperature, verified_stats, write_json


def matrix(engine, args, split, per_class, data_id):
    texts, targets = read_split(args.data, split)
    indices = np.concatenate([np.flatnonzero(targets == i)[:per_class] for i in range(len(LABELS))])
    cache_path = args.cache / f"{split}-{data_id[:12]}-{per_class}.npz"
    if cache_path.is_file():
        with np.load(cache_path, allow_pickle=False) as archive:
            if np.array_equal(archive["y"],targets[indices]):
                return archive["x"], archive["y"]
    started = perf_counter()
    values = np.empty((len(indices), 3584), dtype=np.float32)
    for n, idx in enumerate(indices, 1):
        values[n-1] = engine.features(texts[idx])
        if n % 250 == 0:
            print(split, n, "/", len(indices), f"{perf_counter()-started:.1f}s", flush=True)
    args.cache.mkdir(exist_ok=True, parents=True)
    np.savez(cache_path, x=values, y=targets[indices])
    return values, targets[indices]


def run(args):
    stats = verified_stats(args.data)
    engine = LocalQwen(args.root)
    if not engine.available:
        raise ValueError("请先运行 python -m training.qwen_setup")
    with (args.root / "qwen.onnx").open("rb") as stream:
        model_id = hashlib.file_digest(stream, "sha256").hexdigest()
    args.cache = args.cache / model_id[:12]
    train_id = stats["splits"]["train"]["sha256"]
    x, y = matrix(engine, args, "train", args.per_class, train_id)
    dev, gold = matrix(engine, args, "dev", args.valid_per_class, stats["splits"]["dev"]["sha256"])
    best_score, head, trials = -1., None, []
    with threadpool_limits(limits=3):
        for c in (3., 10., 30.):
            probe = LogisticRegression(C=c, solver="lbfgs", max_iter=1600, tol=1e-4)
            probe.fit(x, y)
            logits = probe.decision_function(dev)
            result = metrics(gold, logits.argmax(1))
            trials.append({"C": c, "iterations": int(max(probe.n_iter_)),
                           "accuracy": result["accuracy"], "macro_f1": result["macro_f1"]})
            print("dev", trials[-1], flush=True)
            if result["macro_f1"] > best_score:
                best_score = result["macro_f1"]
                head = {"weight": probe.coef_, "bias": probe.intercept_, "labels": np.asarray(LABELS),
                        "temperature": temperature(logits, gold)}
                choice = c
    np.savez(args.root / "head.npz", **head)
    write_json(args.root / "head.json", {
        "train_sha256": train_id, "backbone_sha256": model_id, "labels": LABELS,
        "fit_count": len(y), "valid_count": len(gold), "trials": trials,
        "temperature": head["temperature"], "selected_C": choice,
        "features": "第 16 层与末层各取平均池化和末位向量，拼接成 3584 维输入",
    })


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ARTIFACTS / "qwen")
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--cache", type=Path, default=HERE / "local" / "features")
    p.add_argument("--per-class", type=int, default=1000)
    p.add_argument("--valid-per-class", type=int, default=100)
    options = p.parse_args()
    if min(options.per_class, options.valid_per_class) < 1:
        p.error("每类样本数量必须为正整数")
    run(options)
