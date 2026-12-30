"""本机 Flask API。在线模型、评测报告和记录库均可注入，方便测试。"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from .classify import Classifier
from .history import History
from .imports import parse_csv
from .llm import LLMError
from .text import LABELS, MAX_TEXT, validate_text

ROOT = Path(__file__).resolve().parents[1]
MAX_BATCH = 200


def payload():
    body = request.get_json()
    if not isinstance(body, dict):
        raise ValueError("JSON 顶层必须是对象")
    return body


def boolean(body, key, default):
    v = body.get(key, default)
    if not isinstance(v, bool):
        raise ValueError(f"{key} 必须为布尔值")
    return v


def create_app(models=None, database=None):
    static = ROOT / "static"
    app = Flask(__name__, static_folder=str(static), static_url_path="/static")
    app.config.update(MAX_CONTENT_LENGTH=3 * 1024 * 1024, TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"])
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    model_root = Path(models or os.environ.get("HIVE_MODELS", ROOT / "models"))
    classifier = Classifier(model_root)
    history = History(database or os.environ.get("HIVE_DB", ROOT / "instance" / "history.sqlite3"))
    app.extensions["classifier"] = classifier

    @app.before_request
    def same_origin():
        origin = request.headers.get("Origin")
        if origin and urlsplit(origin).netloc != request.host:
            return jsonify(error="仅接受同源请求"), 403

    @app.after_request
    def protect(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; font-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ValueError)
    def bad_input(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(LLMError)
    def llm_error(error):
        return jsonify(error=str(error)), 502

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error={400: "JSON 格式有误", 404: "未找到记录或接口", 405: "不支持该请求方式",
                             413: "请求过大，请分批提交", 415: "请发送 application/json 请求"}.get(
                                 error.code, "请求失败")), error.code

    @app.errorhandler(500)
    def server_error(error):
        return jsonify(error="服务执行失败，请检查模型与本地存储"), 500

    def pick(body, local_only=False):
        key = body.get("model", classifier.default)
        if not isinstance(key, str):
            raise ValueError("请指定已部署的模型")
        if key in ("llm", "qwen"):
            if local_only:
                raise ValueError("批量分类仅支持本地分类器")
            provider = classifier.llm if key == "llm" else classifier.qwen
            if not provider.available:
                raise ValueError("尚未配置大模型服务")
        elif key not in classifier.models.meta:
            raise ValueError("该模型尚未部署")
        return key

    @app.get("/")
    def index():
        return send_from_directory(static, "index.html")

    @app.get("/api/health")
    def health():
        ready = bool(classifier.default)
        return jsonify(ok=ready, service="hive-news", models=list(classifier.models.meta)), 200 if ready else 503

    @app.get("/api/meta")
    def meta():
        return jsonify(labels=LABELS, models=classifier.catalog(), default=classifier.default,
                       max_text=MAX_TEXT, max_batch=MAX_BATCH)

    @app.post("/api/classify")
    def single():
        body = payload()
        key = pick(body)
        clean = validate_text(body.get("text"))
        persist = boolean(body, "save", False)
        compare = boolean(body, "compare", False)
        result = classifier.predict(key, clean, boolean(body, "explain", True),
                                    allow_external=boolean(body, "allow_external", False))
        rows = []
        if compare:
            for other in classifier.models.meta:
                row = result if key == other else classifier.predict(other, clean, False)
                rows.append({f: row[f] for f in ("model", "label", "confidence", "elapsed_ms")})
        if persist:
            history.add([(body["text"].strip(), result)])
        return jsonify({**result, "comparison": rows} if compare else result)

    @app.post("/api/compare")
    def compare():
        clean = validate_text(payload().get("text"))
        return jsonify(results=[classifier.predict(key, clean, False) for key in classifier.models.meta])

    @app.post("/api/parse-csv")
    def import_csv():
        return jsonify(parse_csv(payload().get("csv"), MAX_BATCH))

    @app.post("/api/batch")
    def batch():
        body = payload()
        key = pick(body, local_only=True)
        texts = body.get("texts")
        if not isinstance(texts, list) or not 1 <= len(texts) <= MAX_BATCH:
            raise ValueError(f"请提交 1 至 {MAX_BATCH} 条新闻")
        persist = boolean(body, "save", False)
        cleaned = []
        for i, text in enumerate(texts, 1):
            try:
                cleaned.append(validate_text(text))
            except ValueError as e:
                raise ValueError(f"第 {i} 条：{e}") from None
        results = [classifier.predict(key, t, False) for t in cleaned]
        if persist:
            history.add([(t.strip(), result) for t, result in zip(texts, results)])
        return jsonify(results=results, count=len(results))

    @app.get("/api/report")
    def report():
        path = model_root / "report.json"
        if not path.exists():
            return jsonify(error="尚未生成模型报告，请运行 python -m training.evaluate"), 404
        doc = json.loads(path.read_text(encoding="utf8"))
        extension = model_root / "qwen" / "evaluation.json"
        if classifier.qwen.head is not None and extension.is_file():
            run = json.loads(extension.read_text(encoding="utf8"))
            if run["test_sha256"] == doc["dataset"]["splits"]["test"]["sha256"]:
                doc["extension"] = run
        return jsonify(doc)

    def filters():
        state = request.args.get("reviewed", "0")
        if state not in {"0", "1", "pending", "unreviewed"}:
            raise ValueError("复核筛选值无效")
        return dict(q=request.args.get("q", "").strip(), label=request.args.get("label", ""),
                    model=request.args.get("model", ""), review_state=state)

    @app.get("/api/history")
    def records():
        try:
            limit = int(request.args.get("limit", "10"))
            offset = int(request.args.get("offset", "0"))
            if not (1 <= limit <= 100 and 0 <= offset <= 2**31):
                raise ValueError
        except ValueError:
            raise ValueError("请检查分页参数") from None
        return jsonify(history.page(limit, offset, **filters()))

    @app.get("/api/history.csv")
    def export():
        return Response(history.export(**filters()), content_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="hive-news.csv"'})

    @app.route("/api/history/<int:entry_id>", methods=["GET", "PATCH", "DELETE"])
    def entry(entry_id):
        if entry_id > 2**63 - 1:
            return jsonify(error="找不到这条记录"), 404
        if request.method == "DELETE":
            if history.delete(entry_id):
                return jsonify(ok=True)
            return jsonify(error="找不到这条记录"), 404
        if request.method == "PATCH":
            body = payload()
            if "label" not in body:
                raise ValueError("请提供 label 或 null")
            history.correct(entry_id, body["label"])
        result = history.get(entry_id)
        if result is None:
            return jsonify(error="找不到这条记录"), 404
        return jsonify(result)

    return app
