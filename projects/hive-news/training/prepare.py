"""对 THUCNews 标题或用户 CSV 去重、清洗、切分并输出 EDA。"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
from collections import Counter
from pathlib import Path

import numpy as np

from hive.text import LABELS, RAW_CODES, signature, validate_text
from .common import DATA, HERE, write_json

SPLITS = ("train", "dev", "test")


def read_raw(directory, split):
    with (directory / (split + ".txt")).open(encoding="utf-8-sig") as stream:
        for line in stream:
            text, _, label = line.strip().rpartition("\t")
            yield text, label


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"text", "label"} <= set(reader.fieldnames or []):
            raise ValueError("CSV 表头必须含 text 和 label 两列")
        # 批量导出只采用参考列。历史导出只采用人工复核行，避免模型自己给自己标注。
        if "confidence" in reader.fieldnames and not ({"reference", "reviewed"} & set(reader.fieldnames)):
            raise ValueError("预测 CSV 缺少可信参考列 reference 或复核标记 reviewed")
        for row in reader:
            if "reviewed" in row and str(row["reviewed"]).strip() != "1":
                continue
            label = row.get("reference", row["label"])
            if "reference" in row and not str(label or "").strip():
                continue
            yield row["text"], label


def clean_rows(rows, seen):
    counts = Counter(raw=0, invalid=0, overlap=0, duplicate=0, conflict=0)
    keep, conflicts = {}, set()
    for text, label in rows:
        counts["raw"] += 1
        try:
            title = validate_text(text)
            label = str(label).strip()
            idx = int(label) if label in "0123456789" and len(label) == 1 else LABELS.index(label)
        except (ValueError, TypeError):
            counts["invalid"] += 1
            continue
        key = signature(title)
        if key in seen:
            counts["overlap"] += 1
        elif key in conflicts:
            counts["conflict"] += 1
        elif key in keep:
            if keep[key][1] == idx:
                counts["duplicate"] += 1
            else:
                del keep[key]
                conflicts.add(key)
                counts["conflict"] += 2
        else:
            keep[key] = (title, idx)
    seen.update(keep)
    seen.update(conflicts)
    return list(keep.values()), dict(counts)


def group(rows):
    bins = [[] for _ in LABELS]
    for row in rows:
        bins[row[1]].append(row)
    return bins


def partition(rows, rng):
    splits = {s: [] for s in SPLITS}
    for idx, bucket in enumerate(group(rows)):
        if len(bucket) < 5:
            raise ValueError(f"{LABELS[idx]} 清洗后不足 5 条，无法分层切分")
        rng.shuffle(bucket)
        k = max(1, round(len(bucket) * 0.1))
        splits["train"].extend(bucket[2*k:])
        splits["dev"].extend(bucket[:k])
        splits["test"].extend(bucket[k:2*k])
    return splits


def describe(rows):
    lengths = np.array([len(t) for t, _ in rows])
    return {
        "n": len(rows), "by_label": dict(zip(LABELS, map(len, group(rows)))),
        "mean_chars": round(float(lengths.mean()), 2),
        "p50": int(np.percentile(lengths, 50)), "p95": int(np.percentile(lengths, 95)),
        "max_chars": int(lengths.max()),
        "length_bins": [int(v) for v in np.histogram(lengths, bins=[0, 11, 21, 31, 41, 51, 2001])[0]],
    }


def prepare(source: Path, out: Path, limit=0, seed=42):
    out.mkdir(parents=True, exist_ok=True)
    seen, rng = set(), random.Random(seed)
    splits, cleaning = {}, {}
    if source.is_file():
        rows, cleaning["all"] = clean_rows(read_csv(source), seen)
        splits = partition(rows, rng)
        name = "自定义 CSV"
    else:
        codes = (source / "class.txt").read_text(encoding="utf-8-sig").split()
        if codes != RAW_CODES:
            raise ValueError("class.txt 类别顺序不符，请核对数据版本")
        for split in SPLITS:
            splits[split], cleaning[split] = clean_rows(read_raw(source, split), seen)
        name = "THUCNews · 新闻标题"
    stats = {"name": name, "seed": seed, "cleaning": cleaning, "limit_per_label": limit, "splits": {}}
    for split, rows in splits.items():
        buckets = group(rows)
        if any(not b for b in buckets):
            raise ValueError(f"{split} 缺少类别，请检查标签和去重结果")
        if limit:
            cap = limit if split == "train" else max(1, limit // 10)
            rows = [r for b in buckets for r in rng.sample(b, min(cap, len(b)))]
        rng.shuffle(rows)
        path = out / f"{split}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["text", "label"])
            writer.writerows((t, LABELS[i]) for t, i in rows)
        summary = describe(rows)
        summary["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        stats["splits"][split] = summary
        print(split, summary["n"], summary["by_label"], flush=True)
    write_json(out / "data.json", stats)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "local" / "raw",
                        help="THUCNews 原始目录，或含 text,label 两列的 UTF-8 CSV")
    parser.add_argument("--out", type=Path, default=DATA)
    parser.add_argument("--limit", type=int, default=0, help="每类训练样本上限，0 使用全部")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit 必须为非负整数")
    prepare(args.source, args.out, args.limit, args.seed)
