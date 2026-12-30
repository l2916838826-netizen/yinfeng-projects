"""训练并导出 TF-IDF 随机森林及字、词两种 fastText，验证等价性。"""
from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

import numpy as np

from hive.engines import FILES, FastTextEngine, ForestEngine, softmax
from hive.text import LABELS, char_features, word_features
from .common import ARTIFACTS, DATA, read_split, temperature, verified_stats, write_json


def train_forest(train, dev, output, jobs, seed, leaves, features):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.feature_extraction.text import TfidfVectorizer
    from threadpoolctl import threadpool_limits

    x, y = train
    vectorizer = TfidfVectorizer(analyzer=char_features, max_features=features,
                                 sublinear_tf=True, norm="l2", use_idf=True)
    X = vectorizer.fit_transform(x)
    print("TF-IDF", X.shape, flush=True)
    model = RandomForestClassifier(n_estimators=64, min_samples_leaf=2, max_leaf_nodes=leaves,
                                   max_features="sqrt", max_samples=0.60, random_state=seed,
                                   n_jobs=jobs)
    with threadpool_limits(limits=1):
        model.fit(X, y)
    trees = [est.tree_ for est in model.estimators_]
    roots = np.cumsum([0] + [t.node_count for t in trees[:-1]])
    left, right, values = [], [], []
    for tree, offset in zip(trees, roots):
        left.append(np.where(tree.children_left == -1, -1, tree.children_left + offset))
        right.append(np.where(tree.children_right == -1, -1, tree.children_right + offset))
        v = tree.value[:, 0, :]
        distribution = v / v.sum(axis=1, keepdims=True)
        distribution[tree.children_left >= 0] = 0  # 预测只读取叶节点
        values.append(distribution)
    np.savez_compressed(output, tokens=vectorizer.get_feature_names_out().astype(str),
                        idf=vectorizer.idf_, roots=roots, left=np.concatenate(left).astype("i4"),
                        right=np.concatenate(right).astype("i4"),
                        threshold=np.concatenate([t.threshold for t in trees]),
                        feature=np.concatenate([t.feature for t in trees]).astype("i4"),
                        values=np.concatenate(values).astype("f4"))
    engine = ForestEngine(output)
    subset = dev[0][:200]
    reference = model.predict_proba(vectorizer.transform(subset))
    delta = float(np.max(np.abs(reference - softmax([engine.logits(s) for s in subset]))))
    if delta > 1e-5:
        raise AssertionError(f"导出误差过大 {delta}")
    return engine, {"trees": len(trees), "max_leaf_nodes": model.max_leaf_nodes,
                    "features": X.shape[1], "export_max_delta": delta}


def export_ft(model, path, level, subwords):
    # fastText 的词向量均值乘输出矩阵，无子词桶、无隐藏激活，因此可预乘以减小包体。
    tokens = model.get_words()
    output_ids = [model.get_labels().index(f"__label__{i}") for i in range(len(LABELS))]
    input_matrix = model.get_input_matrix()
    assert len(tokens) == len(input_matrix), "仅允许无桶特征的模型"
    matrix = input_matrix @ model.get_output_matrix()[output_ids].T
    extra = {"word_level": np.asarray(1)} if level == "word" else {}
    if subwords:
        extra["subwords"] = np.asarray(1)
    np.savez_compressed(path, tokens=np.asarray(tokens), weights=matrix.astype("f2"), **extra)


def train_ft(train, dev, output, level, jobs, seed, search, save_bin, subwords):
    import fasttext

    x, y = train

    def line(text):
        features = word_features(text, subwords) if level == "word" else char_features(text)
        return " ".join(features)

    params = [(0.45, 16, 32)]
    if search:
        params += [(0.7, 26, 32), (0.28, 32, 48)]
    results, best, best_acc = [], None, -1.
    minimum = 3 if len(x) >= 10000 else 1
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "train.txt"
        with path.open("w", encoding="utf-8", newline="\n") as f:
            for text, idx in zip(x, y):
                f.write(f"__label__{idx} {line(text)}\n")
        dev_lines = [line(t) for t in dev[0]]
        for lr, epoch, dim in params:
            clf = fasttext.train_supervised(input=str(path), lr=lr, epoch=epoch, dim=dim,
                                             thread=jobs, seed=seed, minCount=minimum, verbose=0,
                                             loss="softmax", wordNgrams=1, minn=0, maxn=0, bucket=0)
            labels, _ = clf.predict(dev_lines, k=1)
            val_acc = float(np.mean([int(item[0][9:]) == y0 for item, y0 in zip(labels, dev[1])]))
            results.append(dict(lr=lr, epoch=epoch, dim=dim, dev_accuracy=val_acc))
            print(level, results[-1], flush=True)
            if val_acc > best_acc:
                best_acc = val_acc
                best = clf
                chosen = results[-1]
    if save_bin:
        best.save_model(str(output.with_suffix(".bin")))
    export_ft(best, output, level, subwords)
    engine = FastTextEngine(output)
    reference = np.zeros((min(200, len(dev_lines)), len(LABELS)))
    for idx, sample in enumerate(dev_lines[:200]):
        labels, scores = best.predict(sample, k=len(LABELS))
        for label, score in zip(labels, scores):
            reference[idx, int(label[9:])] = float(score)
    actual = softmax([engine.logits(t) for t in dev[0][:200]])
    delta = float(np.abs(actual - reference).max())
    if delta > .012:
        raise AssertionError(f"fastText 导出误差过大 {delta}")
    return engine, {"level": level, "subwords": subwords, "trials": results, "selected": chosen, "min_count": minimum,
                    "features": len(engine.ids), "export_max_delta": delta}


def run(args):
    args.out.mkdir(exist_ok=True, parents=True)
    train = read_split(args.data, "train")
    dev = read_split(args.data, "dev")
    data_id = verified_stats(args.data)["splits"]["train"]["sha256"]
    for key in args.models:
        start = time.perf_counter()
        output = args.out / FILES[key]
        print("开始训练", key, flush=True)
        if key == "forest":
            engine, info = train_forest(train, dev, output, args.jobs, args.seed,
                                        args.leaves, args.features)
        else:
            engine, info = train_ft(train, dev, output, "word" if key.endswith("word") else "char",
                                    args.jobs, args.seed, args.search, args.save_bin,
                                    key.endswith("word") and args.subwords)
        scores = np.stack([engine.logits(t) for t in dev[0]])
        info.update(labels=LABELS, temperature=temperature(scores, dev[1]), train_sha256=data_id,
                    seed=args.seed, threads=args.jobs, dev_accuracy=float((scores.argmax(1) == dev[1]).mean()),
                    seconds=round(time.perf_counter() - start, 2))
        write_json(args.out / f"{key}.json", info)
        print(key, "验证集准确率", info["dev_accuracy"], "耗时", info["seconds"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--out", type=Path, default=ARTIFACTS)
    p.add_argument("--models", nargs="+", choices=["fasttext", "fasttext_word", "forest"],
                   default=["fasttext", "fasttext_word", "forest"])
    p.add_argument("--jobs", type=int, default=4, help="设为 1 使 fastText 完全单线程")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--search", action="store_true", help="验证集自动选参")
    p.add_argument("--leaves", type=int, default=2400, help="随机森林中单棵树的最大叶子数")
    p.add_argument("--features", type=int, default=15000, help="TF-IDF 特征数上限")
    p.add_argument("--subwords", action="store_true", help="词级模型加入词内单字与双字子词")
    p.add_argument("--save-bin", action="store_true", help="额外保留原生 fastText 文件")
    args = p.parse_args()
    if args.jobs < 1:
        p.error("--jobs 最小为 1")
    run(args)
