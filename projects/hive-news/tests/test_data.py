import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from hive.text import CharTokenizer, LABELS, normalize, signature, validate_text, words
from hive.engines import headline_windows
from training.common import HERE, metrics, read_split, score_metrics, verified_stats
from training.prepare import clean_rows, prepare, read_csv


class DataTests(unittest.TestCase):
    def test_overlapping_windows_reconstruct_long_input(self):
        source = "".join(chr(0x4e00+i) for i in range(2000))
        for size in range(2, 2001):
            text = source[:size]
            windows = headline_windows(text)
            self.assertEqual(windows[0] + "".join(t[6:] for t in windows[1:]), text)
            if size > 38:
                self.assertLessEqual(max(map(len, windows)), 28)
                self.assertLessEqual(max(map(len, windows)) - min(map(len, windows)), 1)
            else:
                self.assertEqual(windows, [text])

    def test_cleaning(self):
        text = "  <b>中 国</b>  ＡＩ&nbsp;新闻 https://example.com/test?z=4 \u200b"
        self.assertEqual(normalize(text), "中 国 ai 新闻")
        self.assertEqual(signature(normalize(text)), "中国ai新闻")
        self.assertEqual(normalize("台风\n来了"), "台风 来了")
        self.assertIn("货币政策", words("银行发布货币政策报告"))
        self.assertIn("招生计划", words("本科招生计划公布"))

    def test_bad_input(self):
        for raw in ("", " \n😀", "<p></p>", "https://example.com", "一",
                    "文"*2001, [1], {}, None, 3):
            with self.subTest(raw=str(raw)[:8]), self.assertRaises(ValueError):
                validate_text(raw)

    def test_conflicting_and_shared_titles(self):
        seen = set()
        rows, log = clean_rows([
            ("Ａ股上涨", "股票"), ("a 股上涨！", "2"), ("电影首映", "娱乐"),
            ("电影首映！", "科技"), ("电影首映。", "科技"), (" ", "教育"), ("标题", "11")], seen)
        self.assertEqual(rows, [("a股上涨", 2)])
        self.assertEqual(log, {"raw": 7, "duplicate": 1, "invalid": 2, "overlap": 0, "conflict": 3})
        others, counts = clean_rows([("Ａ股上涨？", "财经"), ("电影首映", "娱乐")], seen)
        self.assertFalse(others)
        self.assertEqual(counts["overlap"], 2)

    def test_example_is_reproducible_and_disjoint(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            dest = Path(temp)
            source = HERE / "examples" / "labeled.csv"
            first = prepare(source, dest)
            self.assertEqual(first, prepare(source, dest))
            self.assertEqual(first, json.loads((dest / "data.json").read_text(encoding="utf-8")))
            groups = []
            for split, n in zip(("train", "dev", "test"), (80, 10, 10)):
                x, y = read_split(dest, split)
                self.assertEqual(len(x), n)
                self.assertEqual(len(set(y)), 10)
                groups.append({signature(t) for t in x})
            self.assertEqual(len(set.union(*groups)), 100)

    def test_confusion_orientation_and_zero_support(self):
        row = metrics(np.array([0, 0, 1]), np.array([0, 1, 1]))
        self.assertEqual(row["confusion"][0][1], 1)
        self.assertEqual(row["confusion"][1][0], 0)
        self.assertAlmostEqual(row["accuracy"], 2/3)
        self.assertAlmostEqual(row["macro_f1"], 2 * (2/3) / len(LABELS))

    def test_review_is_a_partition_of_all_predictions(self):
        scores = np.zeros((4, len(LABELS)))
        scores[:, :2] = [[.7,.3], [.55,.45], [.8,.2], [.5,.5]]
        texts = ["完整新闻标题", "候选频道接近", "短句", "刚好分数相同"]
        row = score_metrics(texts, np.array([1, 1, 0, 0]), scores)
        self.assertEqual(row["review"], {"flagged":3, "flagged_wrong":1, "unflagged":1, "unflagged_wrong":1})
        self.assertEqual(row["accuracy"], .5)
        self.assertEqual(row["top3"], 1.)
        with self.assertRaises(ValueError):
            score_metrics(texts, np.array([1, 1, 0, 0]), scores * .95)

    def test_modified_data_is_not_silently_scored(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            dest = Path(temp)
            stats = prepare(HERE / "examples" / "labeled.csv", dest)
            self.assertEqual(verified_stats(dest), stats)
            with (dest / "test.csv").open("ab") as f:
                f.write(b"\n")
            with self.assertRaisesRegex(ValueError, "test.csv"):
                verified_stats(dest)

    def test_training_csv_requires_truth_for_own_exports(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "samples.csv"
            path.write_text("text,label,prediction,reviewed\n新闻报道,体育,股票,1\n下条新闻,科技,科技,0\n", encoding="utf8")
            self.assertEqual(list(read_csv(path)), [("新闻报道", "体育")])
            path.write_text("text,label,confidence,reference\n新闻报道,体育,0.8,时政\n下条新闻,科技,0.9,\n", encoding="utf8")
            self.assertEqual(list(read_csv(path)), [("新闻报道", "时政")])
            path.write_text("text,label,confidence\n新闻报道,体育,0.8\n", encoding="utf8")
            with self.assertRaises(ValueError):
                list(read_csv(path))

    def test_wordpiece_indices(self):
        vocab = HERE / "models" / "vocab.txt"
        if not vocab.is_file():
            self.skipTest("没有部署 BERT")
        tok = CharTokenizer(vocab)
        self.assertEqual(tok.encode("中国"), [101, 704, 1744, 102])
        self.assertEqual(len(tok.encode("文" * 500)), 40)
        self.assertEqual(tok.encode("新 闻"), tok.encode("新闻"))
