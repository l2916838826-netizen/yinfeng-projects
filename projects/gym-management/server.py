# -*- coding: utf-8 -*-
"""
健身房会员管理系统 · Web 服务端
--------------------------------
纯 Python 标准库实现（http.server + sqlite3），无第三方依赖。
提供登录认证、会员/教练/课程/预约/订单 CRUD 与统计报表 JSON API。
"""
import json
import os
import re
import secrets
import sqlite3
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
HOST, PORT = "127.0.0.1", 8000

SESSIONS = {}  # sid -> username

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


# ------------------------------------------------------------------
# 迷你路由器
# ------------------------------------------------------------------
ROUTES = []


def route(method, pattern):
    regex = re.compile("^" + re.sub(r"<(\w+)>", r"(?P<\1>[^/]+)", pattern) + "$")

    def wrapper(fn):
        ROUTES.append((method, regex, fn))
        return fn

    return wrapper


def body(h):
    length = int(h.headers.get("Content-Length") or 0)
    if not length:
        return {}
    try:
        return json.loads(h.rfile.read(length).decode("utf-8"))
    except json.JSONDecodeError:
        raise ApiError("请求体不是合法的 JSON")


def require(data, *fields):
    for f in fields:
        v = data.get(f)
        if v is None or (isinstance(v, str) and not v.strip()):
            raise ApiError("缺少必填字段：%s" % f)


def current_user(h):
    cookie = h.headers.get("Cookie", "")
    m = re.search(r"sid=([0-9a-f]+)", cookie)
    if m and m.group(1) in SESSIONS:
        return SESSIONS[m.group(1)]
    return None


# ------------------------------------------------------------------
# 登录认证
# ------------------------------------------------------------------
@route("POST", "/api/login")
def login(h):
    data = body(h)
    rows = db.query("SELECT * FROM admin WHERE username = ?", [data.get("username", "")])
    if not rows or rows[0]["password_hash"] != db.hash_password(data.get("password", "")):
        raise ApiError("用户名或密码错误", 401)
    sid = secrets.token_hex(16)
    SESSIONS[sid] = rows[0]["username"]
    h.extra_headers.append(("Set-Cookie", "sid=%s; Path=/; HttpOnly; SameSite=Lax" % sid))
    return {"username": rows[0]["username"]}


@route("POST", "/api/logout")
def logout(h):
    cookie = h.headers.get("Cookie", "")
    m = re.search(r"sid=([0-9a-f]+)", cookie)
    if m:
        SESSIONS.pop(m.group(1), None)
    h.extra_headers.append(("Set-Cookie", "sid=; Path=/; Max-Age=0"))
    return {"ok": True}


@route("GET", "/api/me")
def me(h):
    return {"username": current_user(h)}


# ------------------------------------------------------------------
# 仪表盘
# ------------------------------------------------------------------
@route("GET", "/api/dashboard")
def dashboard(h):
    today = date.today().isoformat()
    stats = {
        "member_total": db.query("SELECT COUNT(*) c FROM members")[0]["c"],
        "member_active": db.query("SELECT COUNT(*) c FROM v_members WHERE status = '正常'")[0]["c"],
        "coach_total": db.query("SELECT COUNT(*) c FROM coaches")[0]["c"],
        "course_total": db.query("SELECT COUNT(*) c FROM courses")[0]["c"],
        "today_appointments": db.query(
            "SELECT COUNT(*) c FROM appointments WHERE appointment_date = ? AND status = '已预约'",
            [today])[0]["c"],
        "month_revenue": db.query(
            "SELECT COALESCE(SUM(amount), 0) s FROM orders "
            "WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')")[0]["s"],
    }
    today_list = db.query(
        "SELECT a.id, a.appointment_date, a.status, m.name AS member_name, "
        "c.name AS course_name, co.name AS coach_name "
        "FROM appointments a "
        "JOIN members m ON m.id = a.member_id "
        "JOIN courses c ON c.id = a.course_id "
        "JOIN coaches co ON co.id = c.coach_id "
        "WHERE a.appointment_date = ? AND a.status <> '已取消' "
        "ORDER BY a.id DESC", [today])
    expiring = db.query(
        "SELECT name, phone, expire_date FROM v_members "
        "WHERE status = '正常' "
        "AND expire_date BETWEEN date('now', 'localtime') AND date('now', 'localtime', '+30 day') "
        "ORDER BY expire_date")
    finance = db.query("SELECT * FROM (SELECT * FROM v_finance ORDER BY month DESC LIMIT 6) ORDER BY month")
    return {"stats": stats, "today_list": today_list, "expiring": expiring, "finance": finance}


# ------------------------------------------------------------------
# 会员管理
# ------------------------------------------------------------------
@route("GET", "/api/members")
def members_list(h):
    kw = h.query.get("keyword", [""])[0].strip()
    sql = "SELECT * FROM v_members"
    params = []
    if kw:
        sql += " WHERE name LIKE ? OR phone LIKE ?"
        params = ["%" + kw + "%", "%" + kw + "%"]
    return db.query(sql + " ORDER BY id DESC", params)


@route("POST", "/api/members")
def members_create(h):
    data = body(h)
    require(data, "name", "phone", "expire_date")
    new_id = db.execute(
        "INSERT INTO members (name, gender, phone, expire_date, remaining_sessions, status)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [data["name"].strip(), data.get("gender", "男"), data["phone"].strip(),
         data["expire_date"], int(data.get("remaining_sessions") or 0),
         data.get("status", "正常")],
    )
    return {"id": new_id}


@route("PUT", "/api/members/<mid>")
def members_update(h, mid):
    data = body(h)
    require(data, "name", "phone", "expire_date")
    db.execute(
        "UPDATE members SET name = ?, gender = ?, phone = ?, expire_date = ?,"
        " remaining_sessions = ?, status = ? WHERE id = ?",
        [data["name"].strip(), data.get("gender", "男"), data["phone"].strip(),
         data["expire_date"], int(data.get("remaining_sessions") or 0),
         data.get("status", "正常"), mid],
    )
    return {"ok": True}


@route("DELETE", "/api/members/<mid>")
def members_delete(h, mid):
    db.execute("DELETE FROM members WHERE id = ?", [mid])
    return {"ok": True}


# ------------------------------------------------------------------
# 教练管理
# ------------------------------------------------------------------
@route("GET", "/api/coaches")
def coaches_list(h):
    kw = h.query.get("keyword", [""])[0].strip()
    sql = "SELECT * FROM coaches"
    params = []
    if kw:
        sql += " WHERE name LIKE ? OR specialty LIKE ?"
        params = ["%" + kw + "%", "%" + kw + "%"]
    return db.query(sql + " ORDER BY id", params)


@route("POST", "/api/coaches")
def coaches_create(h):
    data = body(h)
    require(data, "name", "phone")
    new_id = db.execute(
        "INSERT INTO coaches (name, phone, specialty, hire_date) VALUES (?, ?, ?, ?)",
        [data["name"].strip(), data["phone"].strip(),
         data.get("specialty", ""), data.get("hire_date") or date.today().isoformat()],
    )
    return {"id": new_id}


@route("PUT", "/api/coaches/<cid>")
def coaches_update(h, cid):
    data = body(h)
    require(data, "name", "phone")
    db.execute(
        "UPDATE coaches SET name = ?, phone = ?, specialty = ?, hire_date = ? WHERE id = ?",
        [data["name"].strip(), data["phone"].strip(),
         data.get("specialty", ""), data.get("hire_date") or date.today().isoformat(), cid],
    )
    return {"ok": True}


@route("DELETE", "/api/coaches/<cid>")
def coaches_delete(h, cid):
    db.execute("DELETE FROM coaches WHERE id = ?", [cid])
    return {"ok": True}


# ------------------------------------------------------------------
# 课程管理
# ------------------------------------------------------------------
@route("GET", "/api/courses")
def courses_list(h):
    kw = h.query.get("keyword", [""])[0].strip()
    sql = ("SELECT c.*, co.name AS coach_name FROM courses c "
           "JOIN coaches co ON co.id = c.coach_id")
    params = []
    if kw:
        sql += " WHERE c.name LIKE ? OR co.name LIKE ?"
        params = ["%" + kw + "%", "%" + kw + "%"]
    return db.query(sql + " ORDER BY c.id", params)


@route("POST", "/api/courses")
def courses_create(h):
    data = body(h)
    require(data, "name", "coach_id", "price")
    new_id = db.execute(
        "INSERT INTO courses (name, coach_id, price, duration_minutes, description)"
        " VALUES (?, ?, ?, ?, ?)",
        [data["name"].strip(), int(data["coach_id"]), float(data["price"]),
         int(data.get("duration_minutes") or 60), data.get("description", "")],
    )
    return {"id": new_id}


@route("PUT", "/api/courses/<cid>")
def courses_update(h, cid):
    data = body(h)
    require(data, "name", "coach_id", "price")
    db.execute(
        "UPDATE courses SET name = ?, coach_id = ?, price = ?, duration_minutes = ?,"
        " description = ? WHERE id = ?",
        [data["name"].strip(), int(data["coach_id"]), float(data["price"]),
         int(data.get("duration_minutes") or 60), data.get("description", ""), cid],
    )
    return {"ok": True}


@route("DELETE", "/api/courses/<cid>")
def courses_delete(h, cid):
    db.execute("DELETE FROM courses WHERE id = ?", [cid])
    return {"ok": True}


# ------------------------------------------------------------------
# 预约管理（预约即扣课时，取消即退课时，由触发器保证一致性）
# ------------------------------------------------------------------
@route("GET", "/api/appointments")
def appointments_list(h):
    kw = h.query.get("keyword", [""])[0].strip()
    sql = ("SELECT a.*, m.name AS member_name, c.name AS course_name, co.name AS coach_name "
           "FROM appointments a "
           "JOIN members m ON m.id = a.member_id "
           "JOIN courses c ON c.id = a.course_id "
           "JOIN coaches co ON co.id = c.coach_id")
    params = []
    if kw:
        sql += " WHERE m.name LIKE ? OR c.name LIKE ?"
        params = ["%" + kw + "%", "%" + kw + "%"]
    return db.query(sql + " ORDER BY a.appointment_date DESC, a.id DESC", params)


@route("POST", "/api/appointments")
def appointments_create(h):
    data = body(h)
    require(data, "member_id", "course_id", "appointment_date")
    rows = db.query("SELECT status FROM v_members WHERE id = ?", [data["member_id"]])
    if not rows:
        raise ApiError("会员不存在")
    if rows[0]["status"] != "正常":
        raise ApiError("该会员状态为「%s」，无法预约" % rows[0]["status"])
    try:
        new_id = db.execute(
            "INSERT INTO appointments (member_id, course_id, appointment_date) VALUES (?, ?, ?)",
            [int(data["member_id"]), int(data["course_id"]), data["appointment_date"]],
        )
    except sqlite3.IntegrityError as e:
        raise ApiError(str(e))  # 触发器抛出：会员剩余课时不足
    return {"id": new_id}


@route("PUT", "/api/appointments/<aid>/status")
def appointments_status(h, aid):
    data = body(h)
    status = data.get("status")
    if status not in ("已预约", "已完成", "已取消"):
        raise ApiError("非法的预约状态")
    if not db.query("SELECT id FROM appointments WHERE id = ?", [aid]):
        raise ApiError("预约记录不存在", 404)
    try:
        db.execute("UPDATE appointments SET status = ? WHERE id = ?", [status, aid])
    except sqlite3.IntegrityError as e:
        raise ApiError(str(e))
    return {"ok": True}


@route("DELETE", "/api/appointments/<aid>")
def appointments_delete(h, aid):
    db.execute("DELETE FROM appointments WHERE id = ? AND status = '已取消'", [aid])
    return {"ok": True}


# ------------------------------------------------------------------
# 购课订单（营收来源，触发器自动为会员累加课时）
# ------------------------------------------------------------------
@route("GET", "/api/orders")
def orders_list(h):
    kw = h.query.get("keyword", [""])[0].strip()
    sql = ("SELECT o.*, m.name AS member_name, c.name AS course_name "
           "FROM orders o "
           "JOIN members m ON m.id = o.member_id "
           "JOIN courses c ON c.id = o.course_id")
    params = []
    if kw:
        sql += " WHERE m.name LIKE ? OR c.name LIKE ?"
        params = ["%" + kw + "%", "%" + kw + "%"]
    return db.query(sql + " ORDER BY o.id DESC", params)


@route("POST", "/api/orders")
def orders_create(h):
    data = body(h)
    require(data, "member_id", "course_id", "sessions")
    sessions = int(data["sessions"])
    if sessions <= 0:
        raise ApiError("课时数必须大于 0")
    rows = db.query("SELECT price FROM courses WHERE id = ?", [data["course_id"]])
    if not rows:
        raise ApiError("课程不存在")
    amount = data.get("amount")
    if amount in (None, ""):
        amount = round(rows[0]["price"] * sessions, 2)
    new_id = db.execute(
        "INSERT INTO orders (member_id, course_id, sessions, amount) VALUES (?, ?, ?, ?)",
        [int(data["member_id"]), int(data["course_id"]), sessions, float(amount)],
    )
    return {"id": new_id}


@route("DELETE", "/api/orders/<oid>")
def orders_delete(h, oid):
    db.execute("DELETE FROM orders WHERE id = ?", [oid])
    return {"ok": True}


# ------------------------------------------------------------------
# 统计报表（视图查询：多表连接 + 聚合函数）
# ------------------------------------------------------------------
@route("GET", "/api/reports/course-sales")
def report_course_sales(h):
    return db.query("SELECT * FROM v_course_sales")


@route("GET", "/api/reports/coach-workload")
def report_coach_workload(h):
    return db.query("SELECT * FROM v_coach_workload")


@route("GET", "/api/reports/finance")
def report_finance(h):
    rows = db.query("SELECT * FROM v_finance")
    total = db.query("SELECT COALESCE(SUM(amount), 0) s, COUNT(*) c FROM orders")[0]
    return {"months": rows, "total_revenue": total["s"], "total_orders": total["c"]}


# ------------------------------------------------------------------
# 下拉选项（预约/购课表单用）
# ------------------------------------------------------------------
@route("GET", "/api/options")
def options(h):
    return {
        "members": db.query(
            "SELECT id, name, status, remaining_sessions FROM v_members ORDER BY id"),
        "coaches": db.query("SELECT id, name, specialty FROM coaches ORDER BY id"),
        "courses": db.query(
            "SELECT c.id, c.name, c.price, co.name AS coach_name "
            "FROM courses c JOIN coaches co ON co.id = c.coach_id ORDER BY c.id"),
    }


# ------------------------------------------------------------------
# HTTP 处理器
# ------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "GymMS/1.0"

    def log_message(self, fmt, *args):
        pass  # 静默访问日志

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method):
        parsed = urlparse(self.path)
        self.query = parse_qs(parsed.query)
        if parsed.path.startswith("/api/"):
            self._handle_api(method, parsed.path)
        elif method == "GET":
            self._serve_static(parsed.path)
        else:
            self._send_json({"error": "Not Found"}, 404)

    def _handle_api(self, method, path):
        self.extra_headers = []
        try:
            if path != "/api/login" and current_user(self) is None:
                raise ApiError("未登录或会话已过期", 401)
            for m, regex, fn in ROUTES:
                if m != method:
                    continue
                match = regex.match(path)
                if match:
                    result = fn(self, **match.groupdict())
                    self._send_json(result if result is not None else {"ok": True})
                    return
            raise ApiError("接口不存在", 404)
        except ApiError as e:
            self._send_json({"error": e.message}, e.status)
        except sqlite3.IntegrityError as e:
            msg = str(e)
            if "FOREIGN KEY" in msg:
                msg = "该记录已被订单或预约引用，无法删除"
            elif "UNIQUE" in msg:
                msg = "存在重复数据（如手机号已注册）"
            self._send_json({"error": msg}, 400)
        except Exception as e:  # noqa: BLE001
            self._send_json({"error": "服务器内部错误：%s" % e}, 500)

    def _send_json(self, data, status=200):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        for k, v in getattr(self, "extra_headers", []):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _serve_static(self, path):
        if path == "/":
            full = os.path.join(STATIC_DIR, "index.html")
        else:
            safe = os.path.normpath(path.lstrip("/")).lstrip("\\/")
            full = os.path.join(BASE_DIR, safe)
        if (not os.path.abspath(full).startswith(os.path.abspath(STATIC_DIR))
                or not os.path.isfile(full)):
            self._send_json({"error": "Not Found"}, 404)
            return
        ext = os.path.splitext(full)[1].lower()
        with open(full, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main():
    db.init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("=" * 46)
    print("  健身房会员管理系统已启动")
    print("  访问地址：http://%s:%d" % (HOST, PORT))
    print("  默认账号：admin / admin123")
    print("  按 Ctrl+C 停止服务")
    print("=" * 46)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")


if __name__ == "__main__":
    main()
