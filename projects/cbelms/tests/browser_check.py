# -*- coding: utf-8 -*-
"""真实浏览器冒烟测试：拖动、滚轮、枢纽点击、线路点击和截图。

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


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


DEVTOOLS_PORT = free_port()
DEVTOOLS = f"http://127.0.0.1:{DEVTOOLS_PORT}"
APP_URL = "http://127.0.0.1:8000/?globe_test=1"
RESULTS = ROOT / "tests" / "results"


def main() -> int:
    profile = ROOT / "tests" / f"browser-profile-cdp-{int(time.time())}"
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        str(EDGE),
        "--headless=new",
        "--no-sandbox",
        "--enable-unsafe-swiftshader",
        "--use-angle=swiftshader",
        "--ignore-gpu-blocklist",
        "--no-first-run",
        "--disable-extensions",
        f"--remote-debugging-port={DEVTOOLS_PORT}",
        "--remote-allow-origins=*",
        f"--user-data-dir={profile}",
        "--window-size=1440,900",
        "about:blank",
    ]
    browser = subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"{DEVTOOLS}/json/version", timeout=2).read()
                break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Edge DevTools did not start")

        target = DEVTOOLS + "/json/new?" + urllib.parse.quote(APP_URL, safe=":/?=")
        page = json.loads(
            urllib.request.urlopen(
                urllib.request.Request(target, method="PUT"), timeout=10
            ).read()
        )
        socket = websocket.create_connection(
            page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True
        )
        message_id = 0
        events = []

        def call(method: str, params: dict | None = None):
            nonlocal message_id
            message_id += 1
            wanted = message_id
            socket.send(json.dumps({"id": wanted, "method": method, "params": params or {}}))
            while True:
                message = json.loads(socket.recv())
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

        def mouse(method: str, x: float, y: float, **extra):
            call("Input.dispatchMouseEvent", {"type": method, "x": x, "y": y, **extra})

        def click_object(object_id: str):
            point = json.loads(
                evaluate(f"JSON.stringify(window.__cbelmsGlobe.getScreenPoint('{object_id}'))")
            )
            mouse("mouseMoved", point["x"], point["y"])
            mouse("mousePressed", point["x"], point["y"], button="left", buttons=1, clickCount=1)
            mouse("mouseReleased", point["x"], point["y"], button="left", buttons=0, clickCount=1)
            time.sleep(0.5)
            info = json.loads(
                evaluate(
                    "JSON.stringify({hidden:document.querySelector('#network-info').hidden,"
                    "name:document.querySelector('#network-name').textContent,"
                    "type:document.querySelector('#network-type').textContent,"
                    "description:document.querySelector('#network-description').textContent})"
                )
            )
            return point, info

        call("Runtime.enable")
        call("Page.enable")
        call("Log.enable")
        state = ""
        for _ in range(120):
            state = evaluate(
                "window.__cbelmsGlobe ? JSON.stringify(window.__cbelmsGlobe.getState()) : ''"
            )
            if state and json.loads(state).get("state") == "complete":
                break
            time.sleep(0.25)
        if not state:
            raise RuntimeError("Globe did not initialize")
        state = json.loads(state)

        route_point, route_info = click_object("route-1-JP")
        hub_point, hub_info = click_object("origin-1")
        screenshot = call("Page.captureScreenshot", {"format": "png"})
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "login-3d.png").write_bytes(base64.b64decode(screenshot["result"]["data"]))

        rect = json.loads(
            evaluate(
                "JSON.stringify((()=>{const r=document.querySelector('#globe-canvas')"
                ".getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})())"
            )
        )
        view_initial = json.loads(evaluate("JSON.stringify(window.__cbelmsGlobe.getView())"))
        x = rect["x"] + rect["w"] * 0.30
        y = rect["y"] + rect["h"] * 0.50
        mouse("mouseMoved", x, y)
        mouse("mousePressed", x, y, button="left", buttons=1, clickCount=1)
        for step in range(1, 9):
            mouse("mouseMoved", x + step * 22, y + step * 3, button="left", buttons=1)
        mouse("mouseReleased", x + 176, y + 24, button="left", buttons=0, clickCount=1)
        time.sleep(1)
        view_drag = json.loads(evaluate("JSON.stringify(window.__cbelmsGlobe.getView())"))
        mouse("mouseWheel", x, y, deltaX=0, deltaY=320)
        time.sleep(1)
        view_zoom_out = json.loads(evaluate("JSON.stringify(window.__cbelmsGlobe.getView())"))
        mouse("mouseWheel", x, y, deltaX=0, deltaY=-640)
        time.sleep(1)
        view_zoom_in = json.loads(evaluate("JSON.stringify(window.__cbelmsGlobe.getView())"))

        checks = {
            "initialized": state["state"] == "complete",
            "network_loaded": state["hubs"] > 0 and state["routes"] > 0,
            "rendered": state["renderedFrames"] >= 30,
            "route_click": not route_info["hidden"] and "日本东京枢纽" in route_info["name"],
            "hub_click": not hub_info["hidden"] and "深圳操作中心" in hub_info["name"],
            "drag_rotates": abs(view_drag["azimuth"] - view_initial["azimuth"]) > 0.01,
            "wheel_zoom_out": view_zoom_out["distance"] > view_drag["distance"],
            "wheel_zoom_in": view_zoom_in["distance"] < view_zoom_out["distance"],
        }
        checks["all_passed"] = all(checks.values())
        result = {
            "state": state,
            "checks": checks,
            "route": {"point": route_point, "info": route_info},
            "hub": {"point": hub_point, "info": hub_info},
            "view_initial": view_initial,
            "view_after_drag": view_drag,
            "view_after_zoom_out": view_zoom_out,
            "view_after_zoom_in": view_zoom_in,
            "browser_events": events,
        }
        (RESULTS / "browser-check.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps({"checks": checks, "state": state}, ensure_ascii=False, indent=2))
        socket.close()
        return 0 if checks["all_passed"] else 1
    finally:
        browser.terminate()
        try:
            browser.wait(timeout=5)
        except Exception:
            browser.kill()


if __name__ == "__main__":
    raise SystemExit(main())
