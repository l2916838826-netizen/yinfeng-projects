"""本机可选的 Qwen2.5 指令模型。推理只读取下一个词元，不生成额外内容。"""
from __future__ import annotations

import json
import re
import threading
import unicodedata
from pathlib import Path

import numpy as np

from .text import LABELS

# 每个候选只能占一个词元。“时政”在此字表有两个词元，提示词中使用等价选项“政治”。
CANDIDATES = tuple("政治" if s == "时政" else s for s in LABELS)
SYSTEM = "你是一个中文新闻分类助手。仅输出一个给定的新闻类别。"
PROMPT = "请从以下类别中选出最适合这条新闻的一个类别：" + "、".join(CANDIDATES) + "。\n新闻标题："
PARTS = re.compile(r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|(?:[^\r\n\w]|_)?[^\W\d_]+|\d| ?(?:[^\s\w]|_)+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+")


def byte_chars():
    """把每个 UTF-8 字节映射到 ByteLevel 的可打印码点。"""
    keep = [*range(33, 127), *range(161, 173), *range(174, 256)]
    chars = {b: chr(b) for b in keep}
    for pos, b in enumerate(i for i in range(256) if i not in keep):
        chars[b] = chr(pos + 256)
    return chars


class ByteBpe:
    """使用随权重分发的词表与合并次序，支持中文标题的纯 Python 编码。"""
    def __init__(self, path):
        raw = json.loads(Path(path).read_text(encoding="utf8"))
        self.vocab = raw["model"]["vocab"]
        self.ranks = {tuple(s.split(" ") if isinstance(s, str) else s): rank
                      for rank, s in enumerate(raw["model"]["merges"])}
        self.byte_to_char = byte_chars()
        self.special = {item["content"]: item["id"] for item in raw["added_tokens"]}

    def encode(self, text):
        output = []
        for piece in PARTS.findall(unicodedata.normalize("NFC", text)):
            units = [self.byte_to_char[b] for b in piece.encode()]
            while len(units) > 1:
                rank, i = min((self.ranks.get(pair, 10**9), i) for i, pair
                              in enumerate(zip(units, units[1:])))
                if rank == 10**9:
                    break
                units[i:i+2] = [units[i] + units[i+1]]
            output.extend(self.vocab[t] for t in units)
        return output

    def chat(self, text):
        # 角色标记由代码写入，用户字符串始终作为普通字节编码。
        start, end = self.special["<|im_start|>"], self.special["<|im_end|>"]
        newline = self.encode("\n")
        return [start, *self.encode("system\n" + SYSTEM), end, *newline,
                start, *self.encode("user\n" + PROMPT + text + "\n类别："), end, *newline,
                start, *self.encode("assistant\n")]


class LocalQwen:
    def __init__(self, folder: Path):
        self.root = folder
        self.available = all((folder / f).is_file() for f in ("qwen.onnx", "tokenizer.json"))
        self.lock = threading.Lock()
        self.session = None
        self.head = None
        if self.available and (folder / "head.npz").is_file():
            with np.load(folder / "head.npz", allow_pickle=False) as archive:
                if archive["labels"].tolist() != list(LABELS):
                    raise ValueError("Qwen 分类层的频道顺序不一致")
                self.head = (archive["weight"], archive["bias"], float(archive["temperature"]))

    def load(self):
        import onnxruntime as ort
        tokens = ByteBpe(self.root / "tokenizer.json")
        choices = [tokens.encode(s) for s in CANDIDATES]
        if not all(len(x) == 1 for x in choices):
            raise ValueError("本地大模型词表与频道映射不匹配")
        self.choice_ids = [x[0] for x in choices]
        self.tokens = tokens
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(self.root / "qwen.onnx"), sess_options=options,
                                            providers=["CPUExecutionProvider"])

    def forward(self, ids, outputs):
        feeds = {}
        for item in self.session.get_inputs():
            if item.name == "input_ids":
                feeds[item.name] = ids
            elif item.name == "attention_mask":
                feeds[item.name] = np.ones_like(ids)
            elif item.name == "position_ids":
                feeds[item.name] = np.arange(ids.shape[1], dtype=np.int64)[None, :]
            elif item.name.startswith("past_key_values."):
                feeds[item.name] = np.empty((1, 2, 0, 64), dtype=np.float32)
            else:
                raise ValueError("本地大模型输入签名不匹配")
        return self.session.run(outputs, feeds)

    def scores(self, clean):
        if not self.available:
            raise ValueError("请先安装 Qwen 本地扩展")
        with self.lock:
            if self.session is None:
                self.load()
            ids = np.asarray([self.tokens.chat(clean[:128])], dtype=np.int64)
            result = self.forward(ids, ["logits"])[0][0, -1]
            scores = result if len(result) == len(LABELS) else result[self.choice_ids]
            if not np.isfinite(scores).all():
                raise ValueError("本地大模型返回了无效分数")
            return scores.copy()

    def features(self, clean):
        """拼接两层的均值向量和末位向量，保留词级和上下文信息。"""
        if not self.available:
            raise ValueError("请先安装 Qwen 本地扩展")
        with self.lock:
            if self.session is None:
                self.load()
            ids = np.asarray([self.tokens.encode(clean[:128] + "\n")], dtype=np.int64)
            middle, last = self.forward(ids, ["middle", "last"])
        pooled = []
        for layer in (middle[0], last[0]):
            h = layer / np.maximum(1e-6, np.linalg.norm(layer, axis=1, keepdims=True))
            mean = h[:-1].mean(0) if len(h) > 1 else h[0]
            pooled.extend((mean / max(1e-6, np.linalg.norm(mean)), h[-1]))
        return np.concatenate(pooled)

    def infer(self, clean):
        return LABELS[int(np.argmax(self.scores(clean)))]

    def probabilities(self, clean):
        if self.head is None:
            raise ValueError("未加载 Qwen 分类层")
        weight, bias, temperature = self.head
        embedding = self.features(clean)
        logits = (np.einsum("ij,j->i", weight, embedding) + bias) / temperature
        p = np.exp(logits - logits.max())
        return p / p.sum()
