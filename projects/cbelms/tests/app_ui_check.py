# -*- coding: utf-8 -*-
"""登录后工作台 UI 冒烟测试：导航、搜索、筛选、弹窗和移动端侧栏。

运行前需要先启动 server.py，并安装 websocket-client：
python -m pip install websocket-client
"""
from __future__ import annotations

import base64
import json
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL_TOOLS = ROOT / "tests" / ".browser-tools"
if OPTIONAL_TOOLS.exists():
    sys.path.insert(0, str(OPTIONAL_TOOLS))

import websocket  # noqa: E402

EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
RESULTS = ROOT / "tests" / "results"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def main() -> int:
    port = free_port()
    devtools = f"http://127.0.0.1:{port}"
    profile = ROOT / "tests" / f"browser-profile-ui-{int(time.time())}"
    args = [
        str(EDGE), "--headless=new", "--no-sandbox", "--enable-unsafe-swiftshader",
        "--use-angle=swiftshader", "--ignore-gpu-blocklist", "--no-first-run",
        "--disable-extensions", f"--remote-debugging-port={port}",
        "--remote-allow-origins=*", f"--user-data-dir={profile}",
        "--window-size=1440,900", "about:blank",
    ]
    browser = subprocess.Popen(
        args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"{devtools}/json/version", timeout=2).read()
                break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Edge DevTools did not start")
        page = json.loads(
            urllib.request.urlopen(
                urllib.request.Request(f"{devtools}/json/new?about:blank", method="PUT"),
                timeout=10,
            ).read()
        )
        socket_connection = websocket.create_connection(
            page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True
        )
        message_id = 0
        events = []

        def call(method: str, params: dict | None = None):
            nonlocal message_id
            message_id += 1
            wanted = message_id
            socket_connection.send(
                json.dumps({"id": wanted, "method": method, "params": params or {}})
            )
            while True:
                message = json.loads(socket_connection.recv())
                if message.get("id") == wanted:
                    return message
                if message.get("method") in ("Runtime.exceptionThrown", "Log.entryAdded"):
                    events.append(message)

        def evaluate(expression: str):
            response = call(
                "Runtime.evaluate",
                {
                    "expression": expression,
                    "returnByValue": True,
                    "awaitPromise": True,
                    "userGesture": True,
                },
            )
            return response["result"]["result"].get("value")

        def wait_for(expression: str, timeout: float = 15) -> bool:
            deadline = time.time() + timeout
            while time.time() < deadline:
                if evaluate(expression):
                    return True
                time.sleep(0.2)
            return False

        def screenshot(name: str):
            image = call("Page.captureScreenshot", {"format": "png"})
            (RESULTS / name).write_bytes(base64.b64decode(image["result"]["data"]))

        def escape():
            call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape"})
            call("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape"})
            time.sleep(0.3)

        call("Runtime.enable")
        call("Page.enable")
        call("Log.enable")
        call("Page.navigate", {"url": "http://127.0.0.1:8000/"})
        wait_for(
            "document.querySelector('#login-form') !== null && "
            "typeof navigate === 'function' && typeof loginRequest === 'function'"
        )
        evaluate(
            "(()=>{const f=document.querySelector('#login-form');"
            "f.querySelector('[name=username]').value='admin';"
            "f.querySelector('[name=password]').value='admin123';f.requestSubmit();return true})()"
        )
        dashboard_ready = wait_for(
            "!document.querySelector('#app-view').hidden && "
            "document.querySelector('#page-title').textContent==='运营看板' && "
            "document.querySelectorAll('.metric-button').length===5"
        )
        time.sleep(0.8)
        screenshot("ui-dashboard.png")
        checks = {"dashboard_ready": dashboard_ready}
        checks["global_search_visible"] = bool(evaluate("!document.querySelector('#global-search').hidden"))
        checks["loading_finished"] = not bool(evaluate("!!document.querySelector('.skeleton-page')"))

        evaluate("document.querySelector('.metric-button[data-status=\"待审核\"]').click()")
        checks["metric_filter_navigation"] = wait_for(
            "document.querySelector('#page-title').textContent==='订单管理' && "
            "document.querySelector('#order-status').value==='待审核'"
        )
        time.sleep(0.6)
        screenshot("ui-orders.png")

        order_no = evaluate(
            "document.querySelector('#orders-tbody [data-order-detail]')?.textContent || ''"
        )
        evaluate(
            "(()=>{const f=document.querySelector('#global-search');"
            f"f.querySelector('input').value={json.dumps(order_no, ensure_ascii=False)};"
            "f.requestSubmit();return true})()"
        )
        checks["global_search"] = wait_for(
            f"document.querySelector('#order-keyword').value==={json.dumps(order_no, ensure_ascii=False)} "
            "&& document.querySelector('#order-status').value==='' && "
            "document.querySelector('#orders-tbody .clickable-row td:nth-child(2)') !== null"
        )
        evaluate("document.querySelector('#orders-tbody .clickable-row td:nth-child(2)').click()")
        checks["row_opens_detail"] = wait_for(
            "!document.querySelector('#modal-root').hidden && "
            "document.querySelector('.modal-head h3').textContent.length>0"
        )
        escape()
        checks["escape_closes_detail"] = not bool(evaluate("!document.querySelector('#modal-root').hidden"))

        evaluate("document.querySelector('#shortcut-help').click()")
        checks["shortcut_modal"] = wait_for(
            "!document.querySelector('#modal-root').hidden && "
            "document.querySelector('.modal-head h3').textContent==='键盘快捷键'"
        )
        escape()
        checks["escape_closes_shortcuts"] = not bool(evaluate("!document.querySelector('#modal-root').hidden"))

        call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True},
        )
        call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        time.sleep(0.6)
        evaluate("document.querySelector('[data-page=dashboard]').click()")
        wait_for("document.querySelector('#page-title').textContent==='运营看板'")
        time.sleep(0.8)
        evaluate("document.querySelector('#menu-toggle').click()")
        checks["mobile_sidebar_opens"] = bool(
            evaluate("document.querySelector('.sidebar').classList.contains('open') && !document.querySelector('#sidebar-backdrop').hidden")
        )
        screenshot("ui-mobile-sidebar.png")
        evaluate("document.querySelector('#sidebar-backdrop').click()")
        checks["mobile_backdrop_closes"] = not bool(
            evaluate("document.querySelector('.sidebar').classList.contains('open')")
        )
        time.sleep(0.4)
        screenshot("ui-mobile-dashboard.png")
        checks["all_passed"] = all(checks.values())

        result = {"checks": checks, "browser_events": events}
        (RESULTS / "app-ui-check.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(checks, ensure_ascii=False, indent=2))
        socket_connection.close()
        return 0 if checks["all_passed"] else 1
    finally:
        browser.terminate()
        try:
            browser.wait(timeout=5)
        except Exception:
            browser.kill()


if __name__ == "__main__":
    raise SystemExit(main())
