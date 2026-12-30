"""直接加载交付的真实权重。测试历史库在临时目录，禁止使用外部凭证。"""
import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from hive.engines import Registry
from hive.text import LABELS, normalize
from hive.web import ROOT, create_app

TITLE = "中国女排直落三局战胜对手，晋级世界联赛半决赛"
SCIENCE = "智能手机厂商推出搭载自研芯片的新一代旗舰机"


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "HIVE_LLM_KEY": "",
                                    "HIVE_LLM_URL": "https://api.deepseek.com/chat/completions"}):
            cls.app = create_app(ROOT / "models", Path(cls.tmp.name) / "api.sqlite3")
        cls.app.testing = True
        cls.client = cls.app.test_client()
        cls.classifier = cls.app.extensions["classifier"]
        cls.registry = cls.classifier.models

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        with self.app.app_context():
            from sqlite3 import connect
            from contextlib import closing
            with closing(connect(Path(self.tmp.name) / "api.sqlite3")) as db, db:
                db.execute("DELETE FROM entries")

    def send(self, text=TITLE, **opts):
        return self.client.post("/api/classify", json={"text": text, **opts})

    def test_home_and_local_health(self):
        with self.client.get("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn("蜂窝头条", response.get_data(as_text=True))
            self.assertIn("frame-ancestors", response.headers["Content-Security-Policy"])
        health = self.client.get("/api/health").json
        self.assertTrue(health["ok"])
        self.assertIn("fasttext", health["models"])
        meta = self.client.get("/api/meta").json
        self.assertEqual(meta["labels"], list(LABELS))
        self.assertNotIn("API_KEY", json.dumps(meta))
        self.assertEqual(self.client.get("/api/meta", headers={"Host":"outside.example"}).status_code, 400)

    def test_does_not_save_by_default(self):
        item = self.send(model="fasttext").json
        self.assertEqual(item["label"], "体育")
        self.assertNotIn("id", item)
        self.assertEqual(self.client.get("/api/history").json["total"], 0)
        self.assertTrue(all(x["drop"] > 0 and x["word"] in normalize(TITLE) for x in item["evidence"]))

    def test_all_deployed_models(self):
        for key in self.registry.meta:
            with self.subTest(model=key):
                result = self.send(model=key, explain=False)
                self.assertEqual(result.status_code, 200)
                r = result.json
                self.assertEqual(r["model"], key)
                self.assertEqual(r["label"], "体育")
                self.assertEqual(len(r["ranked"]), len(LABELS))
                self.assertEqual(r["label"], r["ranked"][0]["label"])
                probs = [item["score"] for item in r["ranked"]]
                self.assertAlmostEqual(sum(probs), 1)
                self.assertEqual(sorted(probs, reverse=True), probs)
                self.assertFalse(r["evidence"])
                self.assertGreaterEqual(r["elapsed_ms"], 0)

    def test_long_news_and_uncertainty(self):
        for key in self.registry.meta:
            with self.subTest(model=key):
                result = self.send(TITLE * 16, model=key).json
                self.assertEqual(result["label"], "体育")
                self.assertFalse(result["evidence"])
                self.assertTrue(self.send("1234", model=key).json["review"])

    def test_bert_windows_cover_tail(self):
        if "bert" not in self.registry.meta:
            self.skipTest("没有部署 BERT")
        model = self.registry.get("bert")
        with patch.object(model, "logits", wraps=model.logits) as fn:
            self.registry.scores("bert", "甲"*70 + "乙")
            chunks = [x.args[0] for x in fn.call_args_list]
        self.assertEqual(list(map(len, chunks)), [27,28,28])
        self.assertTrue(chunks[-1].endswith("乙"))

    def test_comparison_excludes_remote_and_preserves_current_timing(self):
        r = self.send(model="fasttext", compare=True).json
        ids = [x["model"] for x in r["comparison"]]
        self.assertEqual(ids, list(self.registry.meta))
        self.assertNotIn("llm", ids)
        self.assertEqual(r["elapsed_ms"], r["comparison"][ids.index("fasttext")]["elapsed_ms"])
        v = self.client.post("/api/compare", json={"text":TITLE})
        self.assertEqual([x["model"] for x in v.json["results"]], ids)

    def test_validation(self):
        for x in (None, "", 57, ["新闻"], "。" * 2, "太长" * 1001):
            self.assertEqual(self.send(x).status_code, 400)
        for extra in ({"model":[]}, {"model":"unlisted"}, {"model":"llm"}, {"save":"false"},
                      {"compare":1}, {"explain":[]}, {"allow_external":1}):
            self.assertEqual(self.send(**extra).status_code, 400)
        self.assertEqual(self.client.post("/api/classify", json=[]).status_code, 400)
        self.assertEqual(self.client.post("/api/classify", data="{}").status_code, 415)
        self.assertEqual(self.client.post("/api/batch", data="x" * (3*1024*1024 + 1),
                                         content_type="application/json").status_code, 413)
        self.assertEqual(self.client.post("/api/classify", json={"text":TITLE},
                                         headers={"Origin":"https://outside.example"}).status_code, 403)
        self.assertEqual(self.client.get("/api/history?limit=0").status_code, 400)

    def test_batch_atomicity_order_and_pagination(self):
        def batch(texts):
            return self.client.post("/api/batch", json={"texts":texts, "save":True, "model":"fasttext"})
        for rows in ([TITLE, " "], [], [TITLE]*201, TITLE):
            self.assertEqual(batch(rows).status_code, 400)
        self.assertIn("第 2 条", batch([TITLE, None]).json["error"])
        self.assertEqual(self.client.get("/api/history").json["total"], 0)
        data = batch([TITLE, SCIENCE]*100).json
        self.assertEqual(data["count"], 200)
        self.assertEqual([r["label"] for r in data["results"]], ["体育","科技"]*100)
        page = self.client.get("/api/history?limit=7&offset=2&label=科技&model=fasttext").json
        self.assertEqual(page["total"], 100)
        self.assertEqual(len(page["rows"]), 7)
        self.assertEqual(self.client.get("/api/history?q=女排").json["total"], 100)
        self.assertEqual(self.client.get("/api/history?q=%25").json["total"], 0)

    def test_csv_preview_does_not_count_predictions_as_labels(self):
        def parse(value):
            return self.client.post("/api/parse-csv", json={"csv": value})
        pairs = parse('\ufefftext,label\r\n"女排,晋级",体育\n"本科\n招生",3\n').json
        self.assertEqual(pairs["texts"], ["女排,晋级", "本科 招生"])
        self.assertEqual(pairs["labels"], ["体育", "教育"])
        history = parse('text,label,reviewed\n网球赛,体育,1\n其他新闻,社会,0\n')
        self.assertEqual(history.json["labels"], ["体育", ""])
        self.assertIsNone(parse("text,label,confidence\n网球赛,体育,0.7").json["labels"])
        self.assertEqual(parse("text,label,confidence,reference\n网球赛,体育,0.7,娱乐").json["labels"], ["娱乐"])
        for value in ("invalid\n新闻标题", 'text\n"标题', "text,label\n标题,未知",
                      "text,label\n缺少列", "text\n" + "新闻标题\n"*201):
            self.assertEqual(parse(value).status_code, 400)
        self.assertEqual(self.client.get("/api/history").json["total"], 0)

    def test_review_csv_and_delete(self):
        r = self.send("=" + TITLE, model="fasttext", save=True).json
        url = "/api/history/" + str(r["id"])
        self.assertEqual(self.client.get(url).json["text"], "=" + TITLE)
        self.assertEqual(self.client.patch(url, json={"label":"未知"}).status_code, 400)
        review = self.client.patch(url, json={"label":"社会"}).json
        self.assertEqual(review["label"], "体育")
        self.assertEqual(review["correction"], "社会")
        with self.client.get("/api/history.csv?reviewed=1") as resp:
            data = list(csv.DictReader(io.StringIO(resp.data.decode("utf-8-sig"))))
        self.assertEqual(data[0]["label"], "社会")
        self.assertEqual(data[0]["prediction"], "体育")
        self.assertTrue(data[0]["text"].startswith("'="))
        self.client.patch(url, json={"label":None})
        self.assertEqual(self.client.get("/api/history?reviewed=1").json["total"], 0)
        self.assertTrue(self.client.delete(url).json["ok"])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_pending_review_and_export_match(self):
        self.send(TITLE, model="fasttext", save=True)
        item = self.send("1234", model="fasttext", save=True).json
        self.assertTrue(item["review"])
        page = self.client.get("/api/history?reviewed=pending").json
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["rows"][0]["id"], item["id"])
        with self.client.get("/api/history.csv?reviewed=pending") as result:
            self.assertEqual(len(list(csv.DictReader(io.StringIO(result.data.decode("utf-8-sig"))))), 1)
        self.assertEqual(self.client.get("/api/history?reviewed=unreviewed").json["total"], 2)
        self.client.patch("/api/history/"+str(item["id"]), json={"label":"体育"})
        self.assertEqual(self.client.get("/api/history?reviewed=pending").json["total"], 0)
        self.assertEqual(self.client.get("/api/history?reviewed=unreviewed").json["total"], 1)
        self.assertEqual(self.client.get("/api/history.csv?reviewed=invalid").status_code, 400)

    def test_report_sums_and_weights(self):
        import hashlib
        report = self.client.get("/api/report").json
        n = report["dataset"]["splits"]["test"]["n"]
        self.assertEqual(set(report["models"]), set(self.registry.meta))
        for key, row in report["models"].items():
            from hive.engines import FILES
            with self.subTest(model=key):
                matrix = np.array(row["confusion"])
                self.assertEqual(n, int(matrix.sum()))
                self.assertAlmostEqual(row["accuracy"], float(matrix.trace()/n))
                self.assertAlmostEqual(row["macro_f1"], sum(c["f1"] for c in row["classes"])/10)
                self.assertEqual(row["sha256"], hashlib.sha256((ROOT/"models"/FILES[key]).read_bytes()).hexdigest())
                self.assertEqual(matrix.sum(axis=1).tolist(), [c["support"] for c in row["classes"]])
                self.assert_review_consistent(n, matrix, row)
        if self.classifier.qwen.head is not None:
            row = report["extension"]["metrics"]
            matrix = np.array(row["confusion"])
            self.assertEqual(n, int(matrix.sum()))
            self.assertAlmostEqual(row["accuracy"], float(matrix.trace()/n))
            self.assertEqual(row["head_sha256"], hashlib.sha256((ROOT/"models/qwen/head.npz").read_bytes()).hexdigest())
            self.assert_review_consistent(n, matrix, row)

    def assert_review_consistent(self, n, matrix, row):
        review = row["review"]
        self.assertEqual(n, review["flagged"] + review["unflagged"])
        self.assertEqual(n - matrix.trace(), review["flagged_wrong"] + review["unflagged_wrong"])
        self.assertGreaterEqual(row["top3"], row["accuracy"])

    def test_invalid_artifact_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "fasttext.npz").touch()
            (root / "fasttext.json").write_text('{"labels":[]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                Registry(root)
