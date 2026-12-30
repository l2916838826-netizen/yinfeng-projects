"""共享的输入规范和特征。训练和线上推理都调用这里的函数。"""
from __future__ import annotations

import gzip
import html
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

LABELS = ("财经", "房产", "股票", "教育", "科技", "社会", "时政", "体育", "游戏", "娱乐")
MAX_TEXT = 2000
MAX_TOKENS = 40
RAW_CODES = "finance realty stocks education science society politics sports game entertainment".split()
_BASE = re.compile(r"[\u3400-\u9fff]|[a-z]+|[0-9]+")
_TAGS = re.compile(r"<[/!]?[a-zA-Z][^<>]{0,512}>")
_URL = re.compile(r"https?://[a-zA-Z0-9./?=_&#%:+~-]+", re.I)
_SPACES = re.compile(r"[\s\0-\x1f\x7f\u200b\ufeff\ufffd]+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", html.unescape(text)).lower()
    return _SPACES.sub(" ", _URL.sub(" ", _TAGS.sub(" ", text))).strip()


def signature(clean: str) -> str:
    """去除标点和空格后检查重复标题。"""
    return "".join(_BASE.findall(clean))


def validate_text(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("text 必须是字符串")
    if len(value) > MAX_TEXT:
        raise ValueError(f"单条新闻最多 {MAX_TEXT} 个字符")
    if re.search(r"[\ud800-\udfff]", value):
        raise ValueError("文本包含无效的 Unicode 字符")
    cleaned = normalize(value)
    if len(signature(cleaned)) < 2:
        raise ValueError("请至少输入两个有效的中文、数字或英文字母")
    if len(cleaned) > MAX_TEXT:
        raise ValueError("规范化后的文本过长，请缩短内容")
    return cleaned


def char_features(clean: str) -> list[str]:
    units = _BASE.findall(clean)
    # 合并数字字符串，降低金额、比分和年份造成的稀疏性。
    units = ["#" if x.isdigit() else x for x in units]
    return units + [a + b for a, b in zip(units, units[1:])]


@lru_cache(maxsize=1)
def frequencies():
    """精简中文词频表的对数概率，只在第一次分词时解压。"""
    with gzip.open(Path(__file__).with_name("zh-words.tsv.gz"), "rt", encoding="utf8") as f:
        values = {word: int(freq) for word, freq in (line.split() for line in f)}
    log_total = math.log(sum(values.values()))
    return {word: math.log(n) - log_total for word, n in values.items()}, -log_total


def words(clean: str) -> list[str]:
    freq, unknown = frequencies()
    result = []
    for piece in re.findall(r"[\u3400-\u9fff]+|[a-z]+|[0-9]+", clean):
        if piece.isascii():
            result.append("#" if piece.isdigit() else piece)
            continue
        # 动态规划，在所有 1～6 字切分路径中找总对数概率最大的路径。
        size = len(piece)
        best, end_at = [0.] * (size + 1), [0] * size
        for i in range(size - 1, -1, -1):
            best[i] = freq.get(piece[i], unknown) + best[i + 1]
            end_at[i] = i + 1
            for j in range(i + 2, min(i + 6, size) + 1):
                score = freq.get(piece[i:j])
                if score is not None and score + best[j] > best[i]:
                    best[i], end_at[i] = score + best[j], j
        i = 0
        while i < size:
            result.append(piece[i:end_at[i]])
            i = end_at[i]
    return result


def word_features(clean: str, subwords=False) -> list[str]:
    tokens = words(clean)
    features = tokens + ["~" + a + "_" + b for a, b in zip(tokens, tokens[1:])]
    if subwords:
        for token in tokens:
            if len(token) > 1 and not token.isascii():
                features.extend("^" + c for c in token)
                if len(token) > 2:
                    features.extend("^" + token[i:i+2] for i in range(len(token) - 1))
    return features


class CharTokenizer:
    """小型中文 BERT 的字级编码，保留首尾特殊符号和截断位置。"""

    def __init__(self, vocab_file: Path, max_len=MAX_TOKENS):
        # UER 词表包含 Unicode 行分隔符这个词元；splitlines 会错移后续的字编号。
        vocab = vocab_file.read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
        self.vocab = {s: i for i, s in enumerate(vocab)}
        self.max_len = max_len
        self.unk = self.vocab["[UNK]"]
        self.cls = self.vocab["[CLS]"]
        self.sep = self.vocab["[SEP]"]
        if self.vocab["[PAD]"] != 0:
            raise ValueError("本项目要求 [PAD] 的词表编号为 0")

    def encode(self, clean: str) -> list[int]:
        chars = "".join(clean.split())[:self.max_len - 2]
        return [self.cls, *(self.vocab.get(c, self.unk) for c in chars), self.sep]
