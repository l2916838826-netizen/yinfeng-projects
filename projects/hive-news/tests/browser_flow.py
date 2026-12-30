"""可选真实浏览器回归。使用临时数据库和独立浏览器上下文。"""
from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import os
import tempfile
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from hive.llm import LLM
from hive.web import ROOT, create_app


def exercise(page, url, width, folder):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(20000)
    page.goto(url)
    el = page.locator

    def screen(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), name
        if folder:
            page.screenshot(path=folder / f"{name}-{width}.png", full_page=True, animations="disabled")

    def ready():
        expect(el("#editor")).to_have_attribute("aria-busy", "false", timeout=30000)

    def click(selector):
        el(selector).click()

    def download(selector, filename):
        with page.expect_download() as info:
            click(selector)
        target = Path(info.value.path())
        assert info.value.suggested_filename == filename
        return list(csv.DictReader(io.StringIO(target.read_text(encoding="utf-8-sig"))))

    ready()
    expect(el(".feature-label")).to_have_text("科技")
    assert el(".compare tbody tr").count() >= 3
    screen("home")
    click("#all-scores")
    expect(el("dialog .score-row")).to_have_count(10)
    page.keyboard.press("Escape")
    expect(el("#all-scores")).to_be_focused()
    if el("#word-help").count():
        click("#word-help")
        expect(el("dialog")).to_contain_text("删除")
        click("#close-dialog")
    click("#guide")
    expect(el("dialog")).to_contain_text("单条分类")
    page.keyboard.press("Escape")
    el(".use-model").first.click()
    ready()
    expect(el(".current")).to_have_count(1)
    click("#sample")
    ready()
    expect(el(".feature-label")).to_have_text("体育")
    click("#clear")
    expect(el("#submit")).to_be_disabled()
    el("#news").fill("？")
    click("#submit")
    ready()
    expect(el("#input-error")).to_be_visible()
    click("#clear")
    el("#model").select_option("fasttext")
    el("#news").fill("高校公布新一轮本科招生计划")
    el("#news").press("Control+Enter")
    ready()
    expect(el(".feature-label")).to_have_text("教育")
    click("#batch-mode")
    el("#news").fill("网球公开赛决赛\n！")
    click("#submit")
    ready()
    expect(el("#input-error")).to_contain_text("第 2 条")
    el("#file").set_input_files(ROOT / "examples" / "batch.txt")
    expect(el("#counter")).to_have_text("10 / 200 条")
    click("#submit")
    ready()
    expect(el(".batch-table tbody tr")).to_have_count(10)
    screen("batch")
    rows = download("#export-batch", "hive-batch.csv")
    assert len(rows) == 10 and rows[0]["label"] == "体育"
    el("#save").uncheck()
    el("#file").set_input_files(ROOT / "examples" / "labeled.csv")
    expect(el("#counter")).to_have_text("100 / 200 条")
    expect(el("#evidence")).to_contain_text("100 个参考标签")
    click("#submit")
    ready()
    expect(el(".batch-total")).to_contain_text("准确率")
    el("#only-wrong").check()
    expect(el("#mismatch-note")).to_contain_text("错分")
    screen("review")
    exported = download("#export-batch", "hive-batch.csv")
    assert len(exported) == 100 and exported[0]["reference"] == "财经"
    mismatch = sum(row["label"] != row["reference"] for row in exported)
    expect(el(".batch-table tbody tr:visible")).to_have_count(mismatch)
    el("#news").fill("电视直播节目")
    expect(el("#evidence")).not_to_contain_text("100 个参考标签")
    el("#save").check()
    click("#single-mode")
    expect(el("#news")).to_have_value("高校公布新一轮本科招生计划")
    click("nav a[href='#history']")
    expect(el(".records tbody tr")).to_have_count(10)
    expect(el("#pagination")).to_contain_text("共 11 条")
    screen("history")
    click("#next")
    expect(el(".records tbody tr")).to_have_count(1)
    click(".record-name")
    el("#correction").select_option("教育")
    click("#correct")
    expect(el("dialog")).not_to_be_visible()
    el("#reviewed").select_option("1")
    expect(el("#pagination")).to_contain_text("共 1 条")
    reviewed = download("#history-export", "hive-news.csv")
    assert len(reviewed) == 1 and reviewed[0]["reviewed"] == "1"
    click(".record-name")
    click("#remove")
    click("#confirm-remove")
    expect(el("#history-body")).to_contain_text("没有符合条件")
    click("#filters button[type=reset]")
    expect(el(".records tbody tr")).to_have_count(10)
    el("#query").fill("女排")
    click("#filters button[type=submit]")
    expect(el(".records tbody tr")).to_have_count(1)
    click(".record-name")
    click("#again")
    expect(el("#news")).to_have_value("中国女排直落三局战胜对手，晋级世界联赛半决赛")
    click("nav a[href='#report']")
    expect(el(".matrix tbody tr")).to_have_count(10)
    expect(el("#flag-stats")).to_contain_text("复核")
    screen("report")
    el("#inspect-model").select_option("forest")
    expect(el(".per-class tbody tr")).to_have_count(10)
    click("nav a[href='#classify']")
    expect(el("#news")).to_have_value("中国女排直落三局战胜对手，晋级世界联赛半决赛")
    expect(el("#model option[value=llm]")).to_be_disabled()
    el("#save").uncheck()
    el("#news").fill("男子网球公开赛决赛冠军诞生")
    click("#submit")
    ready()
    expect(el("#disagreement")).to_contain_text("意见有分歧")
    if width == 1440 and el("#model option[value=qwen]").is_enabled():
        el("#model").select_option("qwen")
        el("#news").fill("中国女排直落三局战胜对手，晋级世界联赛半决赛")
        expect(el("#model-hint")).to_contain_text("128")
        el("#save").uncheck()
        click("#submit")
        ready()
        expect(el("#result .feature-label")).to_have_text("体育")
        expect(el(".model-foot")).to_contain_text("Qwen")
        screen("qwen")
    el("#model").select_option("fasttext")
    el("#news").fill("1234")
    el("#save").check()
    click("#submit")
    ready()
    expect(el("#result .review-text")).to_contain_text("中文上下文")
    click("nav a[href='#history']")
    el("#query").fill("1234")
    el("#reviewed").select_option("pending")
    expect(el(".record-name")).to_have_text("1234")
    click(".record-name")
    el("#correction").select_option("科技")
    click("#correct")
    expect(el("#history-body")).to_contain_text("没有符合条件")
    assert not errors, errors
    print(f"Browser {width}px: OK", flush=True)


def exercise_confirmation(page, app):
    """只在替身拦截生效时开放外部模型选项，确认和取消都不会访问真实服务。"""
    config = {"DEEPSEEK_API_KEY":"mock-only", "HIVE_LLM_KEY":"", "HIVE_LLM_MODEL":"deepseek-flash",
              "HIVE_LLM_URL":"https://api.deepseek.com/chat/completions"}
    with patch.dict(os.environ, config), patch("hive.llm.build_opener") as opener, \
            patch.object(app.extensions["classifier"], "llm", LLM()):
        content = json.dumps({"label":"教育", "reason":"新闻涉及本科招生政策"})
        response = {"choices":[{"message":{"content": content}}]}
        opener.return_value.open.return_value = io.BytesIO(json.dumps(response).encode())
        page.reload()
        el = page.locator
        expect(el("#editor")).to_have_attribute("aria-busy", "false", timeout=30000)
        el("nav a[href='#classify']").click()
        el("#model").select_option("llm")
        el("#news").fill("高校发布本科招生政策")
        el("#save").uncheck()
        el("#submit").click()
        expect(el("dialog")).to_contain_text("可能产生费用")
        el("#cancel-send").click()
        opener.assert_not_called()
        el("#submit").click()
        el("#allow-send").click()
        expect(el("#result .feature-label")).to_have_text("教育")
        expect(el("#result .reason")).to_contain_text("本科招生政策")
        expect(el("#comparison")).not_to_be_visible()
        opener.return_value.open.assert_called_once()
        print("Mock external consent: OK", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser", default="msedge", choices=["msedge", "chrome", "chromium"])
    p.add_argument("--screens", type=Path, help="可选截图目录")
    args = p.parse_args()
    logging.getLogger("werkzeug").setLevel(logging.CRITICAL)
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as work:
        browser = pw.chromium.launch(channel=args.browser, headless=True, args=["--disable-gpu"])
        try:
            for width, height in [(1440, 950), (390, 844), (320, 720)]:
                with patch.dict(os.environ, {"DEEPSEEK_API_KEY":"", "HIVE_LLM_KEY":"",
                                             "HIVE_LLM_URL":"https://api.deepseek.com/chat/completions"}):
                    app = create_app(ROOT / "models", Path(work) / f"test-{width}.sqlite")
                server = make_server("127.0.0.1", 0, app, threaded=True)
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                context = browser.new_context(viewport={"width":width, "height":height}, locale="zh-CN",
                                              reduced_motion="reduce", has_touch=width < 600)
                page = context.new_page()
                try:
                    exercise(page, f"http://127.0.0.1:{server.server_port}/", width, args.screens)
                    if width == 1440:
                        exercise_confirmation(page, app)
                except Exception:
                    if args.screens:
                        page.screenshot(path=args.screens / f"error-{width}.png", full_page=True)
                    raise
                finally:
                    context.close()
                    server.shutdown()
                    worker.join()
                    server.server_close()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
