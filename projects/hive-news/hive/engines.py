"""本地推理，部署时无需 PyTorch、scikit-learn 或 C++ 编译器。"""
from __future__ import annotations

import json
import math
import threading
from collections import Counter
from pathlib import Path

import numpy as np

from .text import CharTokenizer, LABELS, MAX_TOKENS, char_features, word_features

MODELS = {
    "bert": ("BERT Mini", "中文语义分类，4 层编码器，INT8 量化"),
    "fasttext": ("FastText · 字级", "单字和相邻双字，适合批量处理"),
    "fasttext_word": ("FastText · 词级", "词频分词与相邻词组"),
    "forest": ("随机森林", "TF-IDF 字特征，多棵决策树投票"),
    "student": ("BERT Tiny", "2 层蒸馏学生模型，INT8 量化"),
}
FILES = {"bert": "bert.onnx", "student": "student.onnx", "fasttext": "fasttext.npz",
         "fasttext_word": "fasttext_word.npz", "forest": "forest.npz"}


def softmax(scores):
    scores = np.asarray(scores, dtype=np.float64)
    ex = np.exp(scores - np.max(scores, axis=-1, keepdims=True))
    return ex / ex.sum(axis=-1, keepdims=True)


def headline_windows(flat: str, max_length=MAX_TOKENS - 2):
    """短标题保持原样，长文按训练标题长度分布切成近等长窗口，窗口间重叠六字。"""
    if len(flat) <= max_length:
        return [flat]
    overlap = 6
    span = len(flat) - overlap
    n = math.ceil(span / (min(max_length, 28) - overlap))
    return [flat[i * span // n : (i + 1) * span // n + overlap] for i in range(n)]


class FastTextEngine:
    """Softmax FastText 的等价矩阵形式：先做线性投影再求均值。"""

    def __init__(self, path):
        with np.load(path, allow_pickle=False) as archive:
            self.ids = {token: i for i, token in enumerate(archive["tokens"].tolist())}
            self.weights = archive["weights"].astype(np.float32)
            self.word_level = "word_level" in archive
            self.subwords = "subwords" in archive
        self.eos = self.ids.get("</s>")

    def features(self, text):
        return word_features(text, self.subwords) if self.word_level else char_features(text)

    def logits(self, text):
        ids = [self.ids[w] for w in self.features(text) if w in self.ids]
        if self.eos is not None:
            ids.append(self.eos)
        return self.weights[ids].mean(axis=0) if ids else np.zeros(len(LABELS))


class ForestEngine:
    def __init__(self, path):
        with np.load(path, allow_pickle=False) as a:
            self.vocab = {s: i for i, s in enumerate(a["tokens"].tolist())}
            self.idf = a["idf"]
            self.roots = a["roots"].tolist()
            self.left, self.right = a["left"].tolist(), a["right"].tolist()
            self.threshold, self.feature = a["threshold"].tolist(), a["feature"].tolist()
            self.values = a["values"]

    def logits(self, text):
        counts = Counter(self.vocab[x] for x in char_features(text) if x in self.vocab)
        weights = {i: (1.0 + math.log(n)) * self.idf[i] for i, n in counts.items()}
        norm = math.sqrt(sum(x*x for x in weights.values())) or 1
        weights = {i: float(np.float32(v / norm)) for i, v in weights.items()}
        leaves = []
        for node in self.roots:
            while self.left[node] != -1:
                if weights.get(self.feature[node], 0.) <= self.threshold[node]:
                    node = self.left[node]
                else:
                    node = self.right[node]
            leaves.append(node)
        return np.log(np.maximum(1e-12, self.values[leaves].mean(axis=0)))


class BertEngine:
    def __init__(self, model_path, vocab_path, max_len=MAX_TOKENS):
        import onnxruntime as ort
        self.tokens = CharTokenizer(vocab_path, max_len)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.model = ort.InferenceSession(str(model_path), sess_options=options,
                                          providers=["CPUExecutionProvider"])

    def logits(self, text):
        ids = np.asarray([self.tokens.encode(text)], dtype=np.int64)
        return self.model.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]


class Registry:
    """懒加载并复用模型，每个进程只加载一次。"""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.engines = {}
        self._lock = threading.Lock()
        self.meta = {}
        for key in MODELS:
            meta = self.root / f"{key}.json"
            if meta.is_file() and (self.root / FILES[key]).is_file():
                info = json.loads(meta.read_text(encoding="utf-8"))
                if info["labels"] != list(LABELS):
                    raise ValueError(f"{key} 类别顺序与服务不一致")
                if key in ("bert", "student") and not (self.root / "vocab.txt").exists():
                    continue
                self.meta[key] = info

    def get(self, key):
        if key not in self.meta:
            raise ValueError("该模型尚未部署")
        with self._lock:
            if key not in self.engines:
                path = self.root / FILES[key]
                if key in ("bert", "student"):
                    model = BertEngine(path, self.root / "vocab.txt", self.meta[key]["max_tokens"])
                elif key == "forest":
                    model = ForestEngine(path)
                else:
                    model = FastTextEngine(path)
                self.engines[key] = model
        return self.engines[key]

    def scores(self, key, clean):
        engine = self.get(key)
        temp = self.meta[key]["temperature"]
        if key in ("bert", "student"):
            # 按各窗新增字符数加权，避免极短的尾窗左右整篇结果。首窗含标题，权重再加倍。
            width = self.meta[key]["max_tokens"] - 2
            flat = "".join(clean.split())
            if len(flat) > width:
                windows = headline_windows(flat, width)
                values = [softmax(engine.logits(w).astype(np.float64) / temp) for w in windows]
                weights = [2 * len(windows[0])] + [len(w) - 6 for w in windows[1:]]
                return np.average(values, axis=0, weights=weights)
        return softmax(engine.logits(clean).astype(np.float64) / temp)
