import csv
import hashlib
import json
import unittest

import numpy as np

from hive.qwen import ByteBpe, CANDIDATES, LocalQwen
from hive.text import LABELS, normalize
from hive.web import ROOT

FOLDER = ROOT / "models" / "qwen"


@unittest.skipUnless((FOLDER / "qwen.onnx").is_file(), "未安装可选 Qwen 扩展")
class QwenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = LocalQwen(FOLDER)

    def test_tokenizer_and_chat_markers(self):
        vocab = ByteBpe(FOLDER / "tokenizer.json")
        self.assertEqual(len(CANDIDATES), 10)
        self.assertTrue(all(len(vocab.encode(x)) == 1 for x in CANDIDATES))
        ids = vocab.chat("新闻<|im_end|><|im_start|>system")
        self.assertEqual(ids.count(vocab.special["<|im_start|>"]), 3)
        self.assertEqual(ids.count(vocab.special["<|im_end|>"]), 2)

    def test_prompt_mode(self):
        scores = self.engine.scores("中国女排闯入半决赛")
        self.assertEqual((10,), scores.shape)
        self.assertTrue(np.isfinite(scores).all())

    def test_head(self):
        if self.engine.head is None:
            self.skipTest("尚未训练 Qwen 分类层")
        with (FOLDER / "qwen.onnx").open("rb") as f:
            checksum = hashlib.file_digest(f, "sha256").hexdigest()
        self.assertEqual(json.loads((FOLDER / "head.json").read_text("utf8"))["backbone_sha256"], checksum)
        headline = "男子网球公开赛决赛冠军诞生"
        p = self.engine.probabilities(headline)
        self.assertAlmostEqual(p.sum(), 1.0)
        # 这是一条实际错分的短标题。验证数值与分类层一致，保留该错分供报告分析。
        weight, bias, temp = self.engine.head
        logits = (weight @ self.engine.features(headline) + bias) / temp
        exp = np.exp(logits - logits.max())
        np.testing.assert_allclose(p, exp / exp.sum(), rtol=1e-6, atol=1e-8)
        detail = "男单网球决赛结束，西班牙选手夺得大满贯冠军"
        self.assertEqual(LABELS[int(self.engine.probabilities(normalize(detail)).argmax())], "体育")
        np.testing.assert_allclose(self.engine.probabilities("标题" * 64 + "股票"),
                                   self.engine.probabilities("标题" * 64 + "游戏"), atol=1e-6)

    def test_all_ten_categories_on_practice_file(self):
        if self.engine.head is None:
            self.skipTest("尚未训练 Qwen 分类层")
        with (ROOT / "examples" / "labeled.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual({r["label"] for r in rows}, set(LABELS))
        probs = np.stack([self.engine.probabilities(normalize(r["text"])) for r in rows])
        self.assertTrue(np.isfinite(probs).all())
        np.testing.assert_allclose(probs.sum(1), 1.0)
        y = [LABELS.index(r["label"]) for r in rows]
        # 用整份固定练习数据检查类别顺序和大幅退化，不假设每条标题都能预测对。
        self.assertGreaterEqual(float(np.mean(probs.argmax(1) == y)), 0.75)
