# -*- coding: utf-8 -*-
"""认证、权限、审计、主数据与公共业务工具。"""
from __future__ import annotations

import json
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from typing import Any

import database as db


class ServiceError(Exception):
    def __init__(self, message: str, status: int = 400, details: Any = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.details = details


def require(data: dict[str, Any], *fields: str) -> None:
    missing = []
    for field in fields:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)
    if missing:
        raise ServiceError("缺少必填字段：" + "、".join(missing), 422, {"fields": missing})


def as_float(value: Any, default: float = 0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ServiceError(f"数值格式不正确：{value}") from exc


def as_int(value: Any, default: int = 0) -> int:
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ServiceError(f"整数格式不正确：{value}") from exc


def parse_json_list(value: str | None) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def audit(
    operator: str,
    module: str,
    action: str,
    biz_no: str = "",
    before_after: Any = "",
    ip: str = "",
    conn: sqlite3.Connection | None = None,
) -> None:
    summary = (
        json.dumps(before_after, ensure_ascii=False, default=str)
        if isinstance(before_after, (dict, list))
        else str(before_after or "")
    )
    sql = """
        INSERT INTO sys_operation_log
        (operator, module, action, biz_no, before_after, ip, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    params = (operator, module, action, biz_no, summary[:4000], ip, db.now_text())
    if conn is not None:
        conn.execute(sql, params)
    else:
        db.execute(sql, params)


def interface_log(
    code: str,
    direction: str,
    biz_no: str,
    request: Any,
    response: Any,
    result: str = "成功",
    duration_ms: int = 0,
    conn: sqlite3.Connection | None = None,
) -> None:
    request_text = json.dumps(request, ensure_ascii=False, default=str) if not isinstance(request, str) else request
    response_text = json.dumps(response, ensure_ascii=False, default=str) if not isinstance(response, str) else response
    sql = """
        INSERT INTO sys_interface_log
        (interface_code, direction, biz_no, request_summary,
         response_summary, duration_ms, result, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        code, direction, biz_no, request_text[:2000],
        response_text[:2000], duration_ms, result, db.now_text(),
    )
    if conn is not None:
        conn.execute(sql, params)
    else:
        db.execute(sql, params)


def next_serial(
    conn: sqlite3.Connection,
    table: str,
    column: str,
    prefix: str,
    width: int = 4,
) -> str:
    """按统一前缀生成日内流水号，事务中调用以避免重复。"""
    row = conn.execute(
        f"SELECT MAX(CAST(SUBSTR({column}, ?) AS INTEGER)) AS n "
        f"FROM {table} WHERE {column} LIKE ?",
        (len(prefix) + 1, prefix + "%"),
    ).fetchone()
    current = int(row["n"] or 0)
    return f"{prefix}{current + 1:0{width}d}"


def user_public(row: dict[str, Any]) -> dict[str, Any]:
    permissions = parse_json_list(row.get("permissions"))
    if row.get("role_code") == "ADMIN":
        permissions = ["*"]
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "department": row.get("department", ""),
        "position": row.get("position", ""),
        "role_code": row.get("role_code", ""),
        "role_name": row.get("role_name", ""),
        "permissions": permissions,
        "data_scope": row.get("data_scope", "all"),
        "customer_id": row.get("customer_id"),
    }


def get_user(user_id: int) -> dict[str, Any]:
    row = db.query_one(
        """
        SELECT u.*, r.code AS role_code, r.name AS role_name,
               r.permissions, r.data_scope
          FROM sys_user u JOIN sys_role r ON r.id=u.role_id
         WHERE u.id=? AND u.status='启用'
        """,
        (user_id,),
    )
    if not row:
        raise ServiceError("用户不存在或已停用", 401)
    return user_public(row)


def login(username: str, password: str, ip: str = "") -> tuple[str, dict[str, Any]]:
    require({"username": username, "password": password}, "username", "password")
    row = db.query_one(
        """
        SELECT u.*, r.code AS role_code, r.name AS role_name,
               r.permissions, r.data_scope
          FROM sys_user u JOIN sys_role r ON r.id=u.role_id
         WHERE u.username=?
        """,
        (username.strip(),),
    )
    if not row:
        audit(username, "认证", "登录失败", username, "用户名不存在", ip)
        raise ServiceError("用户名或密码错误", 401)
    if row["status"] != "启用":
        raise ServiceError("账号已停用，请联系管理员", 403)
    now = datetime.now(db.BJ_TZ)
    if row["locked_until"]:
        try:
            locked_until = datetime.fromisoformat(row["locked_until"]).replace(tzinfo=db.BJ_TZ)
        except ValueError:
            locked_until = now - timedelta(seconds=1)
        if locked_until > now:
            minutes = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            raise ServiceError(f"连续登录失败，账号已锁定，请 {minutes} 分钟后再试", 423)

    if not db.verify_password(password, row["password_hash"], row["password_salt"]):
        attempts = int(row["failed_attempts"]) + 1
        locked_until = None
        if attempts >= 5:
            locked_until = (now + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
            attempts = 0
        db.execute(
            "UPDATE sys_user SET failed_attempts=?, locked_until=? WHERE id=?",
            (attempts, locked_until, row["id"]),
        )
        audit(username, "认证", "登录失败", username, f"第 {attempts or 5} 次失败", ip)
        if locked_until:
            raise ServiceError("连续 5 次登录失败，账号已锁定 15 分钟", 423)
        raise ServiceError("用户名或密码错误", 401)

    timeout = int((db.query_one(
        "SELECT param_value FROM sys_param WHERE param_key='session_timeout_minutes'"
    ) or {"param_value": "120"})["param_value"])
    token = secrets.token_urlsafe(32)
    expires = (now + timedelta(minutes=timeout)).strftime("%Y-%m-%d %H:%M:%S")
    with db.transaction() as conn:
        conn.execute(
            "UPDATE sys_user SET failed_attempts=0, locked_until=NULL, last_login=? WHERE id=?",
            (db.now_text(), row["id"]),
        )
        conn.execute(
            "DELETE FROM sys_session WHERE expires_at < ?", (db.now_text(),)
        )
        conn.execute(
            "INSERT INTO sys_session(token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token, row["id"], expires, db.now_text()),
        )
        audit(row["username"], "认证", "登录成功", row["username"], {"ip": ip}, ip, conn)
    row["failed_attempts"] = 0
    return token, user_public(row)


def session_user(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    row = db.query_one(
        """
        SELECT u.*, r.code AS role_code, r.name AS role_name,
               r.permissions, r.data_scope, s.expires_at
          FROM sys_session s
          JOIN sys_user u ON u.id=s.user_id
          JOIN sys_role r ON r.id=u.role_id
         WHERE s.token=? AND s.expires_at>=? AND u.status='启用'
        """,
        (token, db.now_text()),
    )
    return user_public(row) if row else None


def logout(token: str | None, user: dict[str, Any] | None, ip: str = "") -> None:
    if token:
        db.execute("DELETE FROM sys_session WHERE token=?", (token,))
    if user:
        audit(user["username"], "认证", "退出登录", user["username"], "", ip)


def can(user: dict[str, Any], permission: str) -> bool:
    return "*" in user.get("permissions", []) or permission in user.get("permissions", [])


def ensure_permission(user: dict[str, Any], permission: str) -> None:
    if not can(user, permission):
        raise ServiceError("无该操作权限", 403)


def scope_clause(user: dict[str, Any], alias: str = "o") -> tuple[str, list[Any]]:
    if user.get("data_scope") == "customer":
        return f" AND {alias}.customer_id=? ", [user.get("customer_id")]
    return "", []


def customer_scope_id(user: dict[str, Any], requested: Any = None) -> int:
    if user.get("data_scope") == "customer":
        customer_id = user.get("customer_id")
        if not customer_id:
            raise ServiceError("客户账号未关联客户档案", 403)
        if requested not in (None, "", str(customer_id), customer_id):
            raise ServiceError("无权访问其他客户数据", 403)
        return int(customer_id)
    return as_int(requested)


def _page_args(page: Any, page_size: Any) -> tuple[int, int, int]:
    p = max(1, as_int(page, 1))
    size = as_int(page_size, 20)
    size = min(200, max(5, size))
    return p, size, (p - 1) * size


def get_options(user: dict[str, Any]) -> dict[str, Any]:
    customers = db.query(
        "SELECT id, code, name, currency, discount_rate FROM base_customer WHERE status='启用' ORDER BY id"
    )
    if user.get("data_scope") == "customer":
        customers = [c for c in customers if c["id"] == user.get("customer_id")]
    customer_ids = [c["id"] for c in customers]
    placeholders = ",".join("?" for _ in customer_ids) or "NULL"
    consignees = db.query(
        f"SELECT id, customer_id, name, phone, country, city, postcode, address "
        f"FROM base_consignee WHERE status='启用' AND customer_id IN ({placeholders}) "
        f"ORDER BY customer_id, is_default DESC, id",
        customer_ids,
    )
    return {
        "customers": customers,
        "consignees": consignees,
        "goods": db.query(
            "SELECT id, sku, name_cn, name_en, unit_weight, declared_price, hs_code, status "
            "FROM base_goods WHERE status='启用' ORDER BY sku"
        ),
        "warehouses": db.query(
            "SELECT id, code, name, city, port FROM base_warehouse WHERE status='启用' ORDER BY id"
        ),
        "channels": db.query(
            "SELECT id, code, carrier_name, name, countries, volume_factor, "
            "rounding_rule, min_chargeable, transit_days, on_time_rate "
            "FROM base_channel WHERE status='启用' ORDER BY id"
        ),
    }


MASTER_CONFIG: dict[str, dict[str, Any]] = {
    "customers": {
        "table": "base_customer",
        "columns": [
            "code", "name", "country", "settlement_method", "currency",
            "credit_days", "discount_rate", "status",
        ],
        "required": ("code", "name"),
        "search": ("code", "name"),
        "label": "客户",
    },
    "consignees": {
        "table": "base_consignee",
        "columns": [
            "customer_id", "name", "phone", "email", "country", "state",
            "city", "postcode", "address", "is_default", "status",
        ],
        "required": ("customer_id", "name", "phone", "country", "city", "postcode", "address"),
        "search": ("name", "phone", "city", "postcode"),
        "label": "收件人",
    },
    "goods": {
        "table": "base_goods",
        "columns": [
            "sku", "name_cn", "name_en", "material", "usage_desc", "brand",
            "unit_weight", "declared_price", "hs_code", "unit",
            "restricted_countries", "status",
        ],
        "required": ("sku", "name_cn", "declared_price"),
        "search": ("sku", "name_cn", "name_en", "hs_code"),
        "label": "货品",
    },
    "warehouses": {
        "table": "base_warehouse",
        "columns": ["code", "name", "city", "address", "port", "status"],
        "required": ("code", "name", "city"),
        "search": ("code", "name", "city", "port"),
        "label": "仓库",
    },
    "channels": {
        "table": "base_channel",
        "columns": [
            "code", "carrier_code", "carrier_name", "name", "countries",
            "min_weight", "max_weight", "max_length", "volume_factor",
            "rounding_rule", "min_chargeable", "transit_days",
            "on_time_rate", "status",
        ],
        "required": ("code", "carrier_code", "carrier_name", "name", "countries"),
        "search": ("code", "carrier_name", "name", "countries"),
        "label": "渠道",
    },
    "rates": {
        "table": "base_rate",
        "columns": [
            "channel_id", "country", "first_weight", "first_price", "add_step",
            "add_price", "min_chargeable", "rounding_rule", "fuel_rate",
            "remote_fee", "overweight_fee", "currency", "discount_rate",
            "effective_date", "status",
        ],
        "required": (
            "channel_id", "country", "first_weight", "first_price",
            "add_step", "add_price", "effective_date",
        ),
        "search": ("country", "currency"),
        "label": "运价",
    },
}


def list_master(kind: str, user: dict[str, Any], keyword: str = "") -> dict[str, Any]:
    ensure_permission(user, "base")
    cfg = MASTER_CONFIG.get(kind)
    if not cfg:
        raise ServiceError("不支持的资料类型", 404)
    where, params = "", []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where = " WHERE " + " OR ".join(f"{col} LIKE ?" for col in cfg["search"])
        params = [like] * len(cfg["search"])
    if kind == "customers" and user.get("data_scope") == "customer":
        where += (" AND " if where else " WHERE ") + "id=?"
        params.append(user.get("customer_id"))
    if kind == "consignees" and user.get("data_scope") == "customer":
        where += (" AND " if where else " WHERE ") + "customer_id=?"
        params.append(user.get("customer_id"))
    if kind == "rates":
        sql = (
            "SELECT r.*, c.code AS channel_code, c.name AS channel_name "
            "FROM base_rate r JOIN base_channel c ON c.id=r.channel_id"
            + where.replace(" WHERE ", " WHERE r.")
            + " ORDER BY r.country, c.id, r.effective_date DESC"
        )
        # 简单关键字条件在前面的替换中对非 r 前缀字段也兼容
        return {"items": db.query(sql, params)}
    return {
        "items": db.query(
            f"SELECT * FROM {cfg['table']}{where} ORDER BY id DESC", params
        )
    }


def save_master(
    kind: str,
    user: dict[str, Any],
    data: dict[str, Any],
    record_id: int | None = None,
) -> dict[str, Any]:
    ensure_permission(user, "base")
    cfg = MASTER_CONFIG.get(kind)
    if not cfg:
        raise ServiceError("不支持的资料类型", 404)
    if kind == "customers" and user.get("data_scope") == "customer":
        raise ServiceError("客户账号无权维护主数据", 403)
    if record_id is None:
        require(data, *cfg["required"])
    columns = [c for c in cfg["columns"] if c in data]
    if not columns:
        raise ServiceError("没有可保存的字段", 422)
    values = [data[c] for c in columns]
    if kind == "consignees" and user.get("data_scope") == "customer":
        data["customer_id"] = user.get("customer_id")
        if "customer_id" not in columns:
            columns.insert(0, "customer_id")
            values.insert(0, data["customer_id"])
        else:
            values[columns.index("customer_id")] = user.get("customer_id")
    with db.transaction() as conn:
        if record_id is None:
            placeholders = ",".join("?" for _ in columns)
            cur = conn.execute(
                f"INSERT INTO {cfg['table']} ({','.join(columns)}) VALUES ({placeholders})",
                values,
            )
            record_id = int(cur.lastrowid)
            action = "新增"
            before = None
        else:
            previous = conn.execute(
                f"SELECT * FROM {cfg['table']} WHERE id=?", (record_id,)
            ).fetchone()
            if not previous:
                raise ServiceError(f"{cfg['label']}不存在", 404)
            before = dict(previous)
            assignments = ",".join(f"{col}=?" for col in columns)
            conn.execute(
                f"UPDATE {cfg['table']} SET {assignments} WHERE id=?",
                values + [record_id],
            )
            action = "修改"
        after = dict(conn.execute(
            f"SELECT * FROM {cfg['table']} WHERE id=?", (record_id,)
        ).fetchone())
        audit(
            user["username"], "基础数据", f"{action}{cfg['label']}", after.get("code", str(record_id)),
            {"before": before, "after": after}, conn=conn,
        )
    return {"id": record_id, "item": after}


def toggle_master(kind: str, user: dict[str, Any], record_id: int) -> dict[str, Any]:
    ensure_permission(user, "base")
    cfg = MASTER_CONFIG.get(kind)
    if not cfg:
        raise ServiceError("不支持的资料类型", 404)
    row = db.query_one(f"SELECT * FROM {cfg['table']} WHERE id=?", (record_id,))
    if not row:
        raise ServiceError(f"{cfg['label']}不存在", 404)
    status = "停用" if row.get("status") == "启用" else "启用"
    save_master(kind, user, {"status": status}, record_id)
    return {"id": record_id, "status": status}


def paginate(items: list[Any], page: Any, page_size: Any) -> dict[str, Any]:
    p, size, offset = _page_args(page, page_size)
    return {
        "items": items[offset: offset + size],
        "total": len(items),
        "page": p,
        "page_size": size,
    }
