"""统一分类结果、低置信度提示和删除词语的对照实验。"""
from __future__ import annotations

import re
from time import perf_counter_ns

import numpy as np

from .engines import MODELS, Registry
from .llm import LLM
from .qwen import LocalQwen
from .text import LABELS, signature, words


def review_reason(clean, best, second):
    """线上提示和离线报告共享同一套复核规则。"""
    if len(signature(clean)) < 4 or not re.search(r"[\u3400-\u9fff]", clean):
        return "中文上下文较少，建议补充完整标题"
    if best < .6 or best - second < .15:
        return "分类把握较低，建议人工复核"
    return ""


class Classifier:
    def __init__(self, root):
        self.models = Registry(root)
        self.llm = LLM()
        self.qwen = LocalQwen(self.models.root / "qwen")
        self.default = next(iter(self.models.meta), None)

    def catalog(self):
        catalog = [dict(id=k, name=n, description=d, available=k in self.models.meta,
                        local=True, batch=True) for k, (n, d) in MODELS.items()]
        qwen_description = ("冻结 0.5B 主干与新闻分类层，仅读取开头 128 字" if self.qwen.head is not None
                            else "0.5B 提示词十选一，仅读取开头 128 字")
        catalog.append({"id": "qwen", "name": "Qwen2.5 · 本地",
                        "description": qwen_description if self.qwen.available else "可选离线扩展，详见 README",
                        "available": self.qwen.available,
                        "local": True, "batch": False})
        catalog.append({"id": "llm", "name": "DeepSeek" if self.llm.deepseek else "兼容大模型",
                        "description": self.llm.model if self.llm.available else "需配置模型服务",
                        "available": self.llm.available, "local": self.llm.local, "batch": False})
        return catalog

    def evidence(self, key, clean, top, score):
        # 每个候选词只删除一次，不把相关性表述为因果。
        if len(clean) > 160:
            return []
        units = words(clean)
        terms = [t for t in dict.fromkeys(units) if len(t) > 1 and t in clean][:14]
        masked = []
        for term in terms:
            alt = clean.replace(term, "", 1)
            if len(signature(alt)) < 2:
                continue
            drop = float(score - self.models.scores(key, alt)[top])
            if drop > 0.000001:
                masked.append({"word": term, "drop": drop})
        return sorted(masked, key=lambda x: -x["drop"])[:5]

    def predict(self, key, clean, explain=True, *, allow_external=False):
        start = perf_counter_ns()
        if key == "qwen_prompt" or (key == "qwen" and self.qwen.head is None):
            label = self.qwen.infer(clean)
            return {"model": key, "label": label, "confidence": None, "ranked": [],
                    "elapsed_ms": round((perf_counter_ns() - start) / 1e6, 3),
                    "evidence": [], "reason": "根据新闻开头 128 字，从十个候选频道中选择下一词元分数最高的频道。",
                    "review": "本地大模型为零样本分类，建议与专用分类器对照"}
        if key == "llm":
            if not self.llm.local and not allow_external:
                raise ValueError("调用外部大模型需要明确允许发送这条文本")
            label, reason = self.llm.infer(clean)
            return {"model": key, "label": label, "confidence": None, "ranked": [],
                    "elapsed_ms": round((perf_counter_ns() - start) / 1e6, 3),
                    "evidence": [], "reason": reason, "review": "大模型未提供可比的类别概率"}
        if key == "qwen":
            scores = self.qwen.probabilities(clean)
            explain = False
        else:
            self.models.get(key)
            start = perf_counter_ns()
            scores = self.models.scores(key, clean)
        elapsed = round((perf_counter_ns() - start) / 1e6, 3)
        order = np.argsort(-scores, kind="stable")
        top = int(order[0])
        confidence = float(scores[top])
        review = review_reason(clean, confidence, scores[order[1]])
        return {
            "model": key, "label": LABELS[top], "confidence": confidence, "elapsed_ms": elapsed,
            "ranked": [{"label": LABELS[i], "score": float(scores[i])} for i in order],
            "evidence": self.evidence(key, clean, top, confidence) if explain else [],
            "review": review, "reason": "",
        }
