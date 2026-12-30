from __future__ import annotations

import csv
import hashlib
import json
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np

from hive.text import LABELS

HERE = Path(__file__).resolve().parents[1]
ARTIFACTS = HERE / "local" / "models"
DATA = HERE / "local" / "clean"


def runtime():
    return {"python": platform.python_version(), "platform": platform.system(),
            "numpy": np.__version__, "onnxruntime": version("onnxruntime"), "provider": "CPUExecutionProvider"}


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")


def read_split(data, split):
    with (Path(data) / (split + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], np.asarray([LABELS.index(r["label"]) for r in rows], dtype=np.int64)


def verified_stats(data):
    stats = json.loads((data / "data.json").read_text(encoding="utf-8"))
    for name in ("train", "dev", "test"):
        with (data / f"{name}.csv").open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != stats["splits"][name]["sha256"]:
            raise ValueError(f"{name}.csv 已修改，请重新执行清洗并训练")
    return stats


def score_metrics(texts, targets, scores):
    """保留每一条预测，复核分组不改变测试集总分。"""
    from hive.classify import review_reason

    if scores.shape != (len(texts), len(LABELS)) or len(targets) != len(texts):
        raise ValueError("标签、文本或分数形状不一致")
    if not np.isfinite(scores).all() or np.any(scores < 0) or not np.allclose(scores.sum(1), 1):
        raise ValueError("预测概率不合法")
    order = np.argsort(-scores, axis=1, kind="stable")
    pred = order[:, 0]
    result = metrics(targets, pred)
    result["top3"] = float((order[:, :3] == targets[:, None]).any(1).mean())
    result["nll"] = round(float(-np.log(np.maximum(1e-12, scores[np.arange(len(texts)), targets])).mean()), 5)
    flagged = np.array([bool(review_reason(t, p[a], p[b])) for t, p, (a, b)
                        in zip(texts, scores, order[:, :2])], dtype=bool)
    incorrect = pred != targets
    result["review"] = {
        "flagged": int(flagged.sum()), "flagged_wrong": int((flagged & incorrect).sum()),
        "unflagged": int((~flagged).sum()), "unflagged_wrong": int((~flagged & incorrect).sum())
    }
    return result


def metrics(y, predicted):
    """行是真实类别，列是模型输出，未命中的类别计零。"""
    matrix = np.zeros((len(LABELS), len(LABELS)), dtype=np.int64)
    np.add.at(matrix, (y, predicted), 1)
    tp = matrix.diagonal()
    p = tp / np.maximum(1, matrix.sum(0))
    r = tp / np.maximum(1, matrix.sum(1))
    f1 = 2 * tp / np.maximum(1, matrix.sum(0) + matrix.sum(1))
    return {
        "n": len(y), "accuracy": float(tp.sum() / max(len(y), 1)),
        "precision": float(p.mean()), "recall": float(r.mean()), "macro_f1": float(f1.mean()),
        "classes": [{"label": name, "precision": float(p[i]), "recall": float(r[i]),
                     "f1": float(f1[i]), "support": int(matrix[i].sum())} for i, name in enumerate(LABELS)],
        "confusion": matrix.tolist(),
    }


def temperature(logits, y):
    """仅用开发集最小化负对数似然，测试集不参与校准。"""
    from scipy.optimize import minimize_scalar
    from scipy.special import logsumexp
    values = np.asarray(logits, dtype=np.float64)

    def nll(t):
        z = values / t
        return float(np.mean(logsumexp(z, axis=1) - z[np.arange(len(y)), y]))

    return round(float(minimize_scalar(nll, bounds=(0.08, 8.0), method="bounded").x), 6)
