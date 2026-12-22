# -*- coding: utf-8 -*-
"""CBELMS Web 服务入口。

Python 标准库 HTTP 服务 + SQLite，无需安装第三方依赖。
业务逻辑位于 core/operations/finance/system_admin 模块。
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import traceback
from dataclasses import dataclass, field
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import database as db
import finance
import operations
import system_admin
from core import (
    ServiceError,
    get_options,
    list_master,
    login,
    logout,
    save_master,
    session_user,
    toggle_master,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
HOST = os.environ.get("CBELMS_HOST", "127.0.0.1")
PORT = int(os.environ.get("CBELMS_PORT", "8000"))

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
}

ROUTES = []
PUBLIC_PATHS = {"/api/login", "/api/me", "/api/public/network"}


def route(method: str, pattern: str):
    regex = re.compile("^" + re.sub(r"<(\w+)>", r"(?P<\1>[^/]+)", pattern) + "$")
    is_dynamic = "<" in pattern

    def wrapper(fn):
        ROUTES.append((method, regex, fn, is_dynamic))
        return fn

    return wrapper


def match_route(method: str, path: str):
    """返回匹配路由；静态路径优先于同层动态参数路径。"""
    matches = []
    for index, (route_method, regex, handler, is_dynamic) in enumerate(ROUTES):
        if route_method != method:
            continue
        match = regex.match(path)
        if match:
            matches.append((is_dynamic, index, match, handler))
    if not matches:
        return None
    _, _, match, handler = min(matches, key=lambda item: (item[0], item[1]))
    return match, handler


@dataclass
class Response:
    body: bytes
    content_type: str = "application/json; charset=utf-8"
    status: int = 200
    headers: list[tuple[str, str]] = field(default_factory=list)


class Handler(BaseHTTPRequestHandler):
    server_version = "CBELMS/1.0"

    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method: str):
        parsed = urlparse(self.path)
        self.path_only = unquote(parsed.path)
        self.query = parse_qs(parsed.query)
        self.extra_headers: list[tuple[str, str]] = []
        if parsed.path.startswith("/api/"):
            self._handle_api(method, self.path_only)
        elif method == "GET":
            self._serve_static(self.path_only)
        else:
            self._send_json({"error": "Not Found"}, 404)

    def _token(self) -> str | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        morsel = cookie.get("cbelms_sid")
        return morsel.value if morsel else None

    def _ip(self) -> str:
        return self.client_address[0] if self.client_address else ""

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        if length > 2_000_000:
            raise ServiceError("请求体过大", 413)
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ServiceError("请求体不是合法的 UTF-8 JSON") from exc
        if not isinstance(data, dict):
            raise ServiceError("请求体必须是 JSON 对象")
        return data

    def _handle_api(self, method: str, path: str):
        try:
            self.query_params = {k: values[-1] for k, values in self.query.items()}
            if path == "/api/health":
                self._send_json({"ok": True, "service": "CBELMS", "time": db.now_text()})
                return
            token = self._token()
            user = session_user(token)
            if path not in PUBLIC_PATHS and not user:
                raise ServiceError("未登录或会话已过期", 401)
            if method in ("POST", "PUT", "DELETE"):
                origin = self.headers.get("Origin")
                if origin:
                    origin_host = urlparse(origin).netloc
                    if origin_host and origin_host != self.headers.get("Host"):
                        raise ServiceError("请求来源校验失败", 403)
            matched = match_route(method, path)
            if matched:
                match, handler = matched
                context = {
                    "handler": self,
                    "user": user,
                    "token": token,
                    "params": match.groupdict(),
                    "data": self._json_body() if method in ("POST", "PUT") else {},
                }
                result = handler(context)
                if isinstance(result, Response):
                    self._send_response(result)
                else:
                    self._send_json(result if result is not None else {"ok": True})
                return
            raise ServiceError("接口不存在", 404)
        except ServiceError as exc:
            payload = {"error": exc.message}
            if exc.details is not None:
                payload["details"] = exc.details
            self._send_json(payload, exc.status)
        except sqlite3.IntegrityError as exc:
            message = str(exc)
            if "UNIQUE" in message:
                message = "存在重复数据，请检查编码、登录名或订单唯一键"
            elif "FOREIGN KEY" in message:
                message = "该数据已被业务记录引用，请改为停用"
            elif "CHECK constraint" in message:
                message = "数据不满足业务约束，请检查状态、金额或数量"
            self._send_json({"error": message}, 400)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            traceback.print_exc()
            self._send_json({"error": "服务器内部错误，请稍后重试"}, 500)

    def _send_json(self, data, status: int = 200):
        payload = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self._send_response(Response(payload, status=status))

    def _send_response(self, response: Response):
        self.send_response(response.status)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Content-Length", str(len(response.body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        for key, value in self.extra_headers + response.headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(response.body)

    def _serve_static(self, path: str):
        if path in ("/", "/index.html"):
            file_path = STATIC_DIR / "index.html"
        else:
            safe = Path(path.lstrip("/"))
            file_path = (BASE_DIR / safe).resolve()
            if BASE_DIR.resolve() not in file_path.parents:
                self._send_json({"error": "Not Found"}, 404)
                return
        if not file_path.is_file():
            self._send_json({"error": "Not Found"}, 404)
            return
        body = file_path.read_bytes()
        content_type = MIME.get(file_path.suffix.lower(), "application/octet-stream")
        self._send_response(Response(body, content_type=content_type))


def _csv_response(text: str, filename: str) -> Response:
    return Response(
        text.encode("utf-8"),
        content_type="text/csv; charset=utf-8",
        headers=[("Content-Disposition", f'attachment; filename="{filename}"')],
    )


def _print_html(title: str, body: str) -> Response:
    html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{title}</title>
<style>
body{{font-family:"Microsoft YaHei",Arial,sans-serif;color:#17212b;margin:24px}}
.sheet{{max-width:760px;margin:auto;border:1px solid #ccd6e0;padding:30px}}
h1{{font-size:22px}} table{{width:100%;border-collapse:collapse;margin-top:18px}}
th,td{{border:1px solid #ccd6e0;padding:8px;text-align:left}} th{{background:#f3f6f8}}
.muted{{color:#667788;font-size:12px}} .actions{{text-align:center;margin-top:20px}}
@media print{{.actions{{display:none}} .sheet{{border:0;max-width:none}}}}
</style></head><body><div class="sheet">{body}
<div class="actions"><button onclick="window.print()">打印 / 另存为 PDF</button></div>
</div></body></html>"""
    return Response(html.encode("utf-8"), content_type="text/html; charset=utf-8")


# ------------------------------------------------------------------
# 认证与公共接口
# ------------------------------------------------------------------
@route("POST", "/api/login")
def api_login(ctx):
    data = ctx["data"]
    token, user = login(
        str(data.get("username") or ""), str(data.get("password") or ""), ctx["handler"]._ip()
    )
    ctx["handler"].extra_headers.append(
        ("Set-Cookie", f"cbelms_sid={token}; Path=/; HttpOnly; SameSite=Lax")
    )
    return {"user": user}


@route("POST", "/api/logout")
def api_logout(ctx):
    logout(ctx["token"], ctx["user"], ctx["handler"]._ip())
    ctx["handler"].extra_headers.append(
        ("Set-Cookie", "cbelms_sid=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")
    )
    return {"ok": True}


@route("GET", "/api/me")
def api_me(ctx):
    return {"user": ctx["user"]}


@route("GET", "/api/options")
def api_options(ctx):
    return get_options(ctx["user"])


@route("GET", "/api/public/network")
def api_public_network(ctx):
    """登录页使用的脱敏订单网络；无需登录即可读取聚合结果。"""
    return operations.public_network()


@route("GET", "/api/dashboard")
def api_dashboard(ctx):
    q = ctx["handler"].query_params
    return finance.dashboard(ctx["user"], q.get("start_date", ""), q.get("end_date", ""))


# ------------------------------------------------------------------
# 订单
# ------------------------------------------------------------------
@route("GET", "/api/orders")
def api_orders(ctx):
    q = ctx["handler"].query_params
    return operations.list_orders(
        ctx["user"], q.get("keyword", ""), q.get("status", ""), q.get("customer_id"),
        q.get("start_date", ""), q.get("end_date", ""), q.get("page", 1), q.get("page_size", 20),
    )


@route("POST", "/api/orders")
def api_order_create(ctx):
    return operations.create_order(ctx["user"], ctx["data"], ctx["handler"]._ip())


@route("GET", "/api/orders/<order_id>")
def api_order_get(ctx):
    return operations.get_order(ctx["user"], int(ctx["params"]["order_id"]))


@route("PUT", "/api/orders/<order_id>")
def api_order_update(ctx):
    return operations.update_order(
        ctx["user"], int(ctx["params"]["order_id"]), ctx["data"], ctx["handler"]._ip()
    )


@route("POST", "/api/orders/<order_id>/review")
def api_order_review(ctx):
    data = ctx["data"]
    return operations.review_order(
        ctx["user"], int(ctx["params"]["order_id"]),
        str(data.get("action") or ""), str(data.get("reason") or ""), ctx["handler"]._ip(),
    )


@route("POST", "/api/orders/batch")
def api_order_batch(ctx):
    data = ctx["data"]
    return operations.batch_orders(
        ctx["user"], data.get("order_ids") or [], str(data.get("cutoff_time") or ""),
        ctx["handler"]._ip(),
    )


@route("POST", "/api/orders/import")
def api_order_import(ctx):
    csv_text = str(ctx["data"].get("csv") or "")
    if not csv_text.strip():
        raise ServiceError("请粘贴 CSV 内容", 422)
    return operations.import_orders_csv(ctx["user"], csv_text, ctx["handler"]._ip())


@route("GET", "/api/orders/export")
def api_order_export(ctx):
    return _csv_response(
        operations.export_orders_csv(ctx["user"], ctx["handler"]._ip()),
        "cbelms_orders.csv",
    )


# ------------------------------------------------------------------
# 仓储
# ------------------------------------------------------------------
@route("GET", "/api/packages")
def api_packages(ctx):
    q = ctx["handler"].query_params
    return operations.list_packages(ctx["user"], q.get("keyword", ""), q.get("status", ""))


@route("POST", "/api/packages/<package_no>/actions")
def api_package_action(ctx):
    data = ctx["data"]
    return operations.package_action(
        ctx["user"], ctx["params"]["package_no"], str(data.get("action") or ""),
        data, ctx["handler"]._ip(),
    )


@route("POST", "/api/handovers")
def api_handover(ctx):
    data = ctx["data"]
    return operations.create_handover(
        ctx["user"], int(data.get("batch_id") or 0),
        str(data.get("handover_person") or ""), ctx["handler"]._ip(),
    )


@route("GET", "/api/inventory")
def api_inventory(ctx):
    return operations.list_inventory(
        ctx["user"], ctx["handler"].query_params.get("keyword", "")
    )


# ------------------------------------------------------------------
# 运输、清关、轨迹
# ------------------------------------------------------------------
@route("POST", "/api/transport/quote")
def api_quote(ctx):
    return operations.quote_channels(ctx["user"], ctx["data"])


@route("POST", "/api/waybills")
def api_waybill_create(ctx):
    data = ctx["data"]
    return operations.create_waybill(
        ctx["user"], str(data.get("package_no") or ""), int(data.get("channel_id") or 0),
        data, ctx["handler"]._ip(),
    )


@route("POST", "/api/waybills/<waybill_no>/print")
def api_waybill_print(ctx):
    return operations.print_waybill(
        ctx["user"], ctx["params"]["waybill_no"],
        str(ctx["data"].get("reason") or ""), ctx["handler"]._ip(),
    )


@route("GET", "/api/waybills/<waybill_no>/label")
def api_waybill_label(ctx):
    label = operations.get_label(ctx["user"], ctx["params"]["waybill_no"])
    body = f"""
<div class="muted">CBELMS · 100 mm × 150 mm 面单预览</div>
<h1>{label['carrier_no']}</h1>
<p style="font-size:22px;letter-spacing:1px"><strong>{label['waybill_no']}</strong></p>
<table>
<tr><th>收件人</th><td>{label['consignee_name']}</td></tr>
<tr><th>电话</th><td>{label['phone']}</td></tr>
<tr><th>地址</th><td>{label['address']}, {label['city']} {label['state']} {label['postcode']}, {label['country']}</td></tr>
<tr><th>渠道</th><td>{label['channel_name']}</td></tr>
<tr><th>包裹号</th><td>{label['package_no']}</td></tr>
<tr><th>计费重</th><td>{label['chargeable_weight']:.3f} kg</td></tr>
<tr><th>订单号</th><td>{label['order_no']}</td></tr>
</table>
"""
    return _print_html("CBELMS 面单", body)


@route("GET", "/api/tracking")
def api_tracking_list(ctx):
    return operations.list_tracking(
        ctx["user"], ctx["handler"].query_params.get("keyword", "")
    )


@route("GET", "/api/tracking/<waybill_no>")
def api_tracking_get(ctx):
    return operations.get_tracking(ctx["user"], ctx["params"]["waybill_no"])


@route("POST", "/api/tracking/<waybill_no>/sync")
def api_tracking_sync(ctx):
    return operations.sync_track(
        ctx["user"], ctx["params"]["waybill_no"], ctx["handler"]._ip()
    )


@route("POST", "/api/tracking/<waybill_no>/nodes")
def api_tracking_add(ctx):
    data = ctx["data"]
    return operations.add_track(
        ctx["user"], ctx["params"]["waybill_no"],
        str(data.get("node_code") or ""), str(data.get("node_time") or ""),
        str(data.get("raw_desc") or ""), str(data.get("source") or "承运商接口"),
        ctx["handler"]._ip(),
    )


@route("POST", "/api/tracking/detect-exceptions")
def api_detect_exceptions(ctx):
    return operations.detect_exceptions(ctx["user"], ctx["handler"]._ip())


@route("GET", "/api/tickets")
def api_tickets(ctx):
    return operations.list_tickets(
        ctx["user"], ctx["handler"].query_params.get("status", "")
    )


@route("PUT", "/api/tickets/<ticket_id>")
def api_ticket_update(ctx):
    return operations.update_ticket(
        ctx["user"], int(ctx["params"]["ticket_id"]), ctx["data"], ctx["handler"]._ip()
    )


@route("GET", "/api/claims")
def api_claims(ctx):
    return operations.list_claims(ctx["user"])


@route("POST", "/api/claims")
def api_claim_create(ctx):
    return operations.create_claim(ctx["user"], ctx["data"], ctx["handler"]._ip())


@route("GET", "/api/declarations")
def api_declarations(ctx):
    return operations.list_declarations(
        ctx["user"], ctx["handler"].query_params.get("keyword", "")
    )


@route("POST", "/api/waybills/<waybill_no>/declaration")
def api_declaration_create(ctx):
    return operations.generate_declaration(
        ctx["user"], ctx["params"]["waybill_no"], ctx["handler"]._ip()
    )


@route("PUT", "/api/declarations/<declaration_no>")
def api_declaration_update(ctx):
    return operations.update_declaration(
        ctx["user"], ctx["params"]["declaration_no"], ctx["data"], ctx["handler"]._ip()
    )


@route("GET", "/api/declarations/<waybill_no>/document")
def api_declaration_document(ctx):
    data = operations.get_declaration_document(ctx["user"], ctx["params"]["waybill_no"])
    rows = "".join(
        f"<tr><td>{item['sku']}</td><td>{item['declared_name']}</td>"
        f"<td>{item['hs_code']}</td><td>{item['qty']}</td>"
        f"<td>{item['declared_price']:.2f}</td></tr>"
        for item in data["items"]
    )
    body = f"""
<h1>跨境物流申报清单</h1>
<p class="muted">清关单号：{data['declaration_no']} · 状态：{data['status']}</p>
<table>
<tr><th>运单号</th><td>{data['waybill_no']}</td><th>订单号</th><td>{data['order_no']}</td></tr>
<tr><th>客户</th><td>{data['customer_name']}</td><th>收件人</th><td>{data['consignee_name']}</td></tr>
<tr><th>目的国</th><td>{data['dest_country']}</td><th>渠道</th><td>{data['channel_name']}</td></tr>
<tr><th>申报价值</th><td colspan="3">CNY {data['declared_value']:.2f}</td></tr>
</table>
<table><thead><tr><th>SKU</th><th>申报品名</th><th>HS 编码</th><th>数量</th><th>单价</th></tr></thead>
<tbody>{rows}</tbody></table>
<p class="muted">演示单证由系统按订单申报数据生成，正式报关前须人工复核。</p>
"""
    return _print_html("CBELMS 报关资料", body)


# ------------------------------------------------------------------
# 计费与报表
# ------------------------------------------------------------------
@route("GET", "/api/fees")
def api_fees(ctx):
    q = ctx["handler"].query_params
    return finance.list_fees(ctx["user"], q.get("keyword", ""), q.get("bill_state", ""))


@route("POST", "/api/fees/<package_no>/calculate")
def api_fee_calculate(ctx):
    return finance.calculate_package_fees(
        ctx["user"], ctx["params"]["package_no"], ctx["handler"]._ip()
    )


@route("GET", "/api/bills")
def api_bills(ctx):
    q = ctx["handler"].query_params
    return finance.list_bills(ctx["user"], q.get("status", ""), q.get("keyword", ""))


@route("POST", "/api/bills")
def api_bill_create(ctx):
    return finance.generate_bill(ctx["user"], ctx["data"], ctx["handler"]._ip())


@route("GET", "/api/bills/<bill_no>")
def api_bill_get(ctx):
    return finance.get_bill(ctx["user"], ctx["params"]["bill_no"])


@route("POST", "/api/bills/<bill_no>/confirm")
def api_bill_confirm(ctx):
    return finance.confirm_bill(ctx["user"], ctx["params"]["bill_no"], ctx["handler"]._ip())


@route("POST", "/api/bills/<bill_no>/differences")
def api_bill_diff(ctx):
    return finance.add_bill_difference(
        ctx["user"], ctx["params"]["bill_no"], ctx["data"], ctx["handler"]._ip()
    )


@route("PUT", "/api/bill-differences/<diff_id>/resolve")
def api_bill_diff_resolve(ctx):
    return finance.resolve_bill_difference(
        ctx["user"], int(ctx["params"]["diff_id"]),
        bool(ctx["data"].get("approved")), str(ctx["data"].get("result") or ""),
        ctx["handler"]._ip(),
    )


@route("GET", "/api/bills/<bill_no>/export")
def api_bill_export(ctx):
    return _csv_response(
        finance.export_bill_csv(ctx["user"], ctx["params"]["bill_no"], ctx["handler"]._ip()),
        f"{ctx['params']['bill_no']}.csv",
    )


@route("GET", "/api/reports/overview")
def api_reports(ctx):
    q = ctx["handler"].query_params
    return finance.report_summary(
        ctx["user"], q.get("start_date", ""), q.get("end_date", "")
    )


# ------------------------------------------------------------------
# 基础数据
# ------------------------------------------------------------------
@route("GET", "/api/master/<kind>")
def api_master_list(ctx):
    return list_master(
        ctx["params"]["kind"], ctx["user"],
        ctx["handler"].query_params.get("keyword", ""),
    )


@route("POST", "/api/master/<kind>")
def api_master_create(ctx):
    return save_master(ctx["params"]["kind"], ctx["user"], ctx["data"])


@route("PUT", "/api/master/<kind>/<record_id>")
def api_master_update(ctx):
    return save_master(
        ctx["params"]["kind"], ctx["user"], ctx["data"],
        int(ctx["params"]["record_id"]),
    )


@route("POST", "/api/master/<kind>/<record_id>/toggle")
def api_master_toggle(ctx):
    return toggle_master(
        ctx["params"]["kind"], ctx["user"], int(ctx["params"]["record_id"])
    )


# ------------------------------------------------------------------
# 系统管理
# ------------------------------------------------------------------
@route("GET", "/api/system/roles")
def api_roles(ctx):
    return system_admin.list_roles(ctx["user"])


@route("GET", "/api/system/users")
def api_users(ctx):
    return system_admin.list_users(
        ctx["user"], ctx["handler"].query_params.get("keyword", "")
    )


@route("POST", "/api/system/users")
def api_user_create(ctx):
    return system_admin.create_user(ctx["user"], ctx["data"], ctx["handler"]._ip())


@route("PUT", "/api/system/users/<user_id>")
def api_user_update(ctx):
    return system_admin.update_user(
        ctx["user"], int(ctx["params"]["user_id"]), ctx["data"], ctx["handler"]._ip()
    )


@route("POST", "/api/system/users/<user_id>/reset-password")
def api_user_reset(ctx):
    return system_admin.reset_user_password(
        ctx["user"], int(ctx["params"]["user_id"]),
        str(ctx["data"].get("password") or ""), ctx["handler"]._ip(),
    )


@route("GET", "/api/system/params")
def api_params(ctx):
    return system_admin.list_params(ctx["user"])


@route("PUT", "/api/system/params/<key>")
def api_param_update(ctx):
    return system_admin.update_param(
        ctx["user"], ctx["params"]["key"], str(ctx["data"].get("value") or ""),
        ctx["handler"]._ip(),
    )


@route("GET", "/api/system/logs")
def api_logs(ctx):
    q = ctx["handler"].query_params
    return system_admin.list_operation_logs(
        ctx["user"], q.get("keyword", ""), q.get("module", ""),
        q.get("start_date", ""), q.get("end_date", ""), q.get("limit", 200),
    )


@route("GET", "/api/system/logs/export")
def api_logs_export(ctx):
    return _csv_response(
        system_admin.export_operation_logs(ctx["user"], ctx["handler"]._ip()),
        "cbelms_audit.csv",
    )


@route("GET", "/api/system/interface-logs")
def api_interface_logs(ctx):
    return system_admin.list_interface_logs(
        ctx["user"], ctx["handler"].query_params.get("code", "")
    )


@route("GET", "/api/system/interface-monitor")
def api_interface_monitor(ctx):
    return system_admin.interface_monitor(ctx["user"])


@route("POST", "/api/system/backup")
def api_backup(ctx):
    return system_admin.backup_database(ctx["user"], ctx["handler"]._ip())


@route("GET", "/api/system/backups")
def api_backups(ctx):
    return system_admin.list_backups(ctx["user"])


@route("GET", "/api/system/integrity")
def api_integrity(ctx):
    return system_admin.data_integrity(ctx["user"])


def main():
    db.init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("=" * 62)
    print("  CBELMS 跨境电商物流管理系统")
    print(f"  访问地址：http://{HOST}:{PORT}")
    print("  管理员：admin / admin123")
    print("  操作员：operator / op123456")
    print("  财务员：finance / fin123456")
    print("  客户：seller01 / seller123")
    print("  按 Ctrl+C 停止服务")
    print("=" * 62)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
