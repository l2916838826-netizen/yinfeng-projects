"""验证兼容接口的数据格式、错误处理及显式发送开关，无需密钥和网络。"""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hive.llm import LLM, LLMError
from hive.web import create_app, ROOT


def completion(content):
    return io.BytesIO(json.dumps({"choices":[{"message":{"content":content}}]}).encode())


class LlmTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"DEEPSEEK_API_KEY":"test-placeholder", "HIVE_LLM_KEY":"",
                                     "HIVE_LLM_MODEL":"deepseek-flash",
                                     "HIVE_LLM_URL":"https://api.deepseek.com/chat/completions"})
        env.start()
        self.addCleanup(env.stop)

    @patch("hive.llm.build_opener")
    def test_remote_requires_opt_in(self, opener):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(ROOT/"models", Path(tmp)/"history.sqlite")
            c = app.test_client()
            message = {"text":"赛季冠军揭晓", "model":"llm"}
            self.assertEqual(c.post("/api/classify", json=message).status_code, 400)
            self.assertEqual(c.post("/api/batch", json={"texts":["赛季冠军揭晓"],"model":"llm"}).status_code, 400)
            opener.assert_not_called()
            opener.return_value.open.return_value = completion('{"label":"体育","reason":"报道比赛成绩"}')
            response = c.post("/api/classify", json={**message, "allow_external":True})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["label"], "体育")
            self.assertIsNone(response.json["confidence"])
            self.assertNotIn(b"test-placeholder", c.get("/api/meta").data)
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"), "Bearer test-placeholder")
            self.assertEqual(json.loads(req.data)["thinking"], {"type":"disabled"})

    @patch("hive.llm.build_opener")
    def test_reject_unstructured_unknown_and_timeouts(self, opener):
        for invalid in ("I am not JSON", '{"label":"外星新闻"}', '{"label":"游戏","reason":{}}'):
            opener.return_value.open.return_value = completion(invalid)
            with self.assertRaises(LLMError):
                LLM().infer("新闻标题")
        opener.return_value.open.side_effect = TimeoutError("test-placeholder")
        with self.assertRaises(LLMError) as err:
            LLM().infer("新闻标题")
        self.assertNotIn("test-placeholder", str(err.exception))

    def test_credentials_are_not_reused_for_other_hosts(self):
        with patch.dict(os.environ, {"HIVE_LLM_URL":"https://example.org/v1/chat/completions"}):
            self.assertFalse(LLM().available)
            self.assertEqual(LLM().key, "")
        with patch.dict(os.environ, {"HIVE_LLM_URL":"http://127.0.0.1:8000/v1/chat/completions"}):
            self.assertTrue(LLM().local)
            self.assertTrue(LLM().available)
            self.assertFalse(LLM().key)
