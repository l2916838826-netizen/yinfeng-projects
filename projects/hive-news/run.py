"""运行本机工作台，也可通过 hive.web:create_app 提供 WSGI 服务。"""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
from threading import Event, Thread, Timer
from time import monotonic
import webbrowser

from werkzeug.serving import make_server

from hive.web import create_app


def main():
    parser = argparse.ArgumentParser(description="蜂窝头条 · 新闻分类工作台")
    parser.add_argument("--port", type=int, default=int(os.getenv("HIVE_PORT", "8765")))
    parser.add_argument("--open", action=argparse.BooleanOptionalAction, default=False, help="启动后打开浏览器")
    parser.add_argument("--idle-minutes", type=float, default=0, help="空闲多少分钟后自动退出，默认不限制")
    parser.add_argument("--models", type=Path, help="模型目录")
    parser.add_argument("--db", type=Path, help="SQLite 历史库路径")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("端口范围是 0 至 65535")
    if not math.isfinite(args.idle_minutes) or not 0 <= args.idle_minutes <= 10080:
        parser.error("空闲时间范围是 0 至 10080 分钟")
    app = create_app(args.models, args.db)
    classifier = app.extensions["classifier"]
    if not classifier.default:
        parser.error("找不到已部署模型，请检查 models 目录，或阅读 README 的训练步骤")
    address = "127.0.0.1"
    server = make_server(address, args.port, app, threaded=True)
    url = f"http://{address}:{server.server_port}/"
    print(f"蜂窝头条已启动  {url}\n按 Ctrl+C 退出。", flush=True)
    stopped = Event()
    if args.idle_minutes:
        last = monotonic()

        @app.before_request
        def mark_activity():
            nonlocal last
            last = monotonic()

        def end_when_idle():
            while True:
                remaining = last + args.idle_minutes * 60 - monotonic()
                if remaining <= 0:
                    print("空闲时间已到，预览服务已停止。", flush=True)
                    server.shutdown()
                    return
                if stopped.wait(remaining):
                    return

        Thread(target=end_when_idle, daemon=True).start()
    if args.open:
        Timer(.5, lambda: webbrowser.open_new_tab(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stopped.set()
        server.server_close()


if __name__ == "__main__":
    main()
