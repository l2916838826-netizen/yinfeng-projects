# -*- coding: utf-8 -*-
"""用户权限、参数、日志、备份与接口监控。"""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import database as db
from core import (
    ServiceError,
    as_int,
    audit,
    ensure_permission,
    parse_json_list,
    require,
)

BACKUP_DIR = db.BASE_DIR / "backups"
PASSWORD_PATTERN = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,64}$")


def list_roles(user: dict[str, Any]) -> dict[str, Any]:
    ensure_permission(user, "system")
    rows = db.query(
        "SELECT id, code, name, description, permissions, data_scope, status "
        "FROM sys_role ORDER BY id"
    )
    for row in rows:
        row["permissions"] = parse_json_list(row["permissions"])
    return {"items": rows}


def list_users(user: dict[str, Any], keyword: str = "") -> dict[str, Any]:
    ensure_permission(user, "system")
    where, params = " WHERE 1=1", []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where += " AND (u.username LIKE ? OR u.display_name LIKE ? OR u.department LIKE ?)"
        params = [like] * 3
    return {
        "items": db.query(
            """
            SELECT u.id, u.username, u.display_name, u.department, u.position,
                   u.role_id, r.code AS role_code, r.name AS role_name,
                   u.customer_id, c.name AS customer_name, u.status,
                   u.last_login, u.failed_attempts, u.locked_until, u.created_at
              FROM sys_user u
              JOIN sys_role r ON r.id=u.role_id
              LEFT JOIN base_customer c ON c.id=u.customer_id
            """
            + where
            + " ORDER BY u.id",
            params,
        )
    }


def create_user(user: dict[str, Any], data: dict[str, Any], ip: str = "") -> dict[str, Any]:
    ensure_permission(user, "system")
    require(data, "username", "display_name", "password", "role_id")
    username = data["username"].strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{2,31}", username):
        raise ServiceError("登录名须以字母开头，长度 3～32，可含数字、点、横线")
    password = str(data["password"])
    if not PASSWORD_PATTERN.match(password):
        raise ServiceError("密码至少 8 位且必须同时包含字母和数字", 422)
    role_id = as_int(data["role_id"])
    role = db.query_one("SELECT * FROM sys_role WHERE id=? AND status='启用'", (role_id,))
    if not role:
        raise ServiceError("角色不存在或已停用")
    customer_id = data.get("customer_id") or None
    if role["data_scope"] == "customer" and not customer_id:
        raise ServiceError("客户角色必须绑定客户档案", 422)
    pwd_hash, salt = db.hash_password(password)
    with db.transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO sys_user
            (username, display_name, password_hash, password_salt, department,
             position, role_id, customer_id, status, password_changed_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, '启用', ?, ?)
            """,
            (
                username, data["display_name"].strip(), pwd_hash, salt,
                data.get("department", ""), data.get("position", ""),
                role_id, customer_id, db.now_text(), db.now_text(),
            ),
        )
        new_id = int(cur.lastrowid)
        audit(
            user["username"], "系统管理", "新增用户", username,
            {"role": role["code"], "customer_id": customer_id}, ip, conn,
        )
    return {"id": new_id, "username": username}


def update_user(
    user: dict[str, Any],
    user_id: int,
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "system")
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT u.*, r.code AS role_code, r.data_scope FROM sys_user u "
            "JOIN sys_role r ON r.id=u.role_id WHERE u.id=?",
            (user_id,),
        ).fetchone()
        if not row:
            raise ServiceError("用户不存在", 404)
        role_id = as_int(data.get("role_id"), row["role_id"])
        role = conn.execute(
            "SELECT * FROM sys_role WHERE id=? AND status='启用'", (role_id,)
        ).fetchone()
        if not role:
            raise ServiceError("角色不存在或已停用")
        customer_id = data.get("customer_id", row["customer_id"])
        if role["data_scope"] == "customer" and not customer_id:
            raise ServiceError("客户角色必须绑定客户档案", 422)
        status = data.get("status", row["status"])
        if status not in ("启用", "停用"):
            raise ServiceError("用户状态不合法")
        if user_id == user["id"] and status == "停用":
            raise ServiceError("不能停用当前登录账号")
        conn.execute(
            """
            UPDATE sys_user SET display_name=?, department=?, position=?,
                   role_id=?, customer_id=?, status=?, failed_attempts=0,
                   locked_until=NULL WHERE id=?
            """,
            (
                data.get("display_name", row["display_name"]),
                data.get("department", row["department"]),
                data.get("position", row["position"]),
                role_id, customer_id or None, status, user_id,
            ),
        )
        if status == "停用":
            conn.execute("DELETE FROM sys_session WHERE user_id=?", (user_id,))
        audit(
            user["username"], "系统管理", "修改用户", row["username"],
            {
                "before": {"role": row["role_code"], "status": row["status"]},
                "after": {"role": role["code"], "status": status},
            },
            ip, conn,
        )
    return {"id": user_id, "status": status}


def reset_user_password(
    user: dict[str, Any],
    user_id: int,
    password: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "system")
    if not PASSWORD_PATTERN.match(password):
        raise ServiceError("密码至少 8 位且必须同时包含字母和数字", 422)
    pwd_hash, salt = db.hash_password(password)
    with db.transaction() as conn:
        row = conn.execute("SELECT username FROM sys_user WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ServiceError("用户不存在", 404)
        conn.execute(
            """
            UPDATE sys_user SET password_hash=?, password_salt=?,
                   password_changed_at=?, failed_attempts=0, locked_until=NULL
             WHERE id=?
            """,
            (pwd_hash, salt, db.now_text(), user_id),
        )
        conn.execute("DELETE FROM sys_session WHERE user_id=?", (user_id,))
        audit(
            user["username"], "系统管理", "重置密码", row["username"], "", ip, conn
        )
    return {"id": user_id, "message": "密码已重置，原有会话已失效"}


def list_params(user: dict[str, Any]) -> dict[str, Any]:
    ensure_permission(user, "system")
    return {"items": db.query("SELECT * FROM sys_param ORDER BY param_key")}


def update_param(
    user: dict[str, Any],
    key: str,
    value: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "system")
    value = str(value).strip()
    if not value:
        raise ServiceError("参数值不能为空")
    numeric_keys = {
        "unposted_hours", "stale_track_days", "weight_deviation_percent",
        "page_size", "backup_retention_days", "session_timeout_minutes",
    }
    if key in numeric_keys:
        try:
            number = int(value)
        except ValueError as exc:
            raise ServiceError("该参数必须为整数", 422) from exc
        if number <= 0:
            raise ServiceError("该参数必须大于 0", 422)
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM sys_param WHERE param_key=?", (key,)).fetchone()
        if not row:
            raise ServiceError("参数不存在", 404)
        conn.execute(
            "UPDATE sys_param SET param_value=?, updated_by=?, updated_at=? WHERE param_key=?",
            (value, user["username"], db.now_text(), key),
        )
        audit(
            user["username"], "系统管理", "修改参数", key,
            {"before": row["param_value"], "after": value}, ip, conn,
        )
    return {"param_key": key, "param_value": value}


def list_operation_logs(
    user: dict[str, Any],
    keyword: str = "",
    module: str = "",
    start_date: str = "",
    end_date: str = "",
    limit: Any = 200,
) -> dict[str, Any]:
    ensure_permission(user, "system")
    where, params = ["1=1"], []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(operator LIKE ? OR action LIKE ? OR biz_no LIKE ? OR before_after LIKE ?)")
        params.extend([like] * 4)
    if module:
        where.append("module=?")
        params.append(module)
    if start_date:
        where.append("created_at>=?")
        params.append(start_date + " 00:00:00")
    if end_date:
        where.append("created_at<=?")
        params.append(end_date + " 23:59:59")
    limit = min(1000, max(1, as_int(limit, 200)))
    return {
        "items": db.query(
            "SELECT * FROM sys_operation_log WHERE " + " AND ".join(where)
            + " ORDER BY id DESC LIMIT ?",
            params + [limit],
        )
    }


def export_operation_logs(user: dict[str, Any], ip: str = "") -> str:
    rows = list_operation_logs(user, limit=1000)["items"]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["时间", "操作人", "模块", "动作", "业务编号", "变更摘要", "IP"])
    for row in rows:
        writer.writerow([
            row["created_at"], row["operator"], row["module"], row["action"],
            row["biz_no"], row["before_after"], row["ip"],
        ])
    audit(user["username"], "系统管理", "导出审计日志", str(len(rows)), "CSV", ip)
    return "\ufeff" + output.getvalue()


def list_interface_logs(user: dict[str, Any], code: str = "") -> dict[str, Any]:
    ensure_permission(user, "system")
    where, params = " WHERE 1=1", []
    if code:
        where += " AND interface_code=?"
        params.append(code)
    return {
        "items": db.query(
            "SELECT * FROM sys_interface_log" + where + " ORDER BY id DESC LIMIT 400",
            params,
        )
    }


def interface_monitor(user: dict[str, Any]) -> dict[str, Any]:
    ensure_permission(user, "system")
    stats = db.query(
        """
        SELECT interface_code,
               COUNT(*) AS total,
               SUM(CASE WHEN result='成功' THEN 1 ELSE 0 END) AS success_count,
               ROUND(AVG(duration_ms), 1) AS avg_duration_ms,
               MAX(created_at) AS latest_at
          FROM sys_interface_log GROUP BY interface_code ORDER BY interface_code
        """
    )
    for row in stats:
        row["success_rate"] = round(
            (row["success_count"] or 0) / row["total"] * 100, 2
        ) if row["total"] else 0
    return {"items": stats}


def backup_database(user: dict[str, Any], ip: str = "") -> dict[str, Any]:
    ensure_permission(user, "system")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(db.BJ_TZ).strftime("%Y%m%d_%H%M%S")
    target = BACKUP_DIR / f"cbelms_{stamp}.db"
    if target.exists():
        raise ServiceError("相同时间点的备份已存在，请勿重复提交", 409)
    with db.connect() as source, sqlite3.connect(target) as dest:
        source.backup(dest)
    size = target.stat().st_size
    audit(
        user["username"], "系统管理", "创建数据库备份", target.name,
        {"size_bytes": size}, ip,
    )
    return {
        "file": target.name,
        "path": str(target),
        "size_bytes": size,
        "created_at": db.now_text(),
    }


def list_backups(user: dict[str, Any]) -> dict[str, Any]:
    ensure_permission(user, "system")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(BACKUP_DIR.glob("cbelms_*.db"), key=lambda p: p.name, reverse=True):
        stat = path.stat()
        items.append(
            {
                "file": path.name,
                "size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime, db.BJ_TZ).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
            }
        )
    return {"items": items, "directory": str(BACKUP_DIR)}


def data_integrity(user: dict[str, Any]) -> dict[str, Any]:
    ensure_permission(user, "system")
    tables = [
        "ord_order", "ord_order_item", "wms_package", "tms_waybill",
        "tms_track", "cus_declaration", "fin_fee_detail", "fin_bill",
    ]
    counts = {
        table: db.query_one(f"SELECT COUNT(*) AS n FROM {table}")["n"]
        for table in tables
    }
    checks = {
        "orders_without_items": db.query_one(
            "SELECT COUNT(*) AS n FROM ord_order o WHERE NOT EXISTS "
            "(SELECT 1 FROM ord_order_item i WHERE i.order_id=o.id)"
        )["n"],
        "packages_without_batch": db.query_one(
            "SELECT COUNT(*) AS n FROM wms_package p WHERE NOT EXISTS "
            "(SELECT 1 FROM ord_batch b WHERE b.id=p.batch_id)"
        )["n"],
        "waybills_without_package": db.query_one(
            "SELECT COUNT(*) AS n FROM tms_waybill w WHERE NOT EXISTS "
            "(SELECT 1 FROM wms_package p WHERE p.package_no=w.package_no)"
        )["n"],
        "non_positive_chargeable_weights": db.query_one(
            "SELECT COUNT(*) AS n FROM wms_package "
            "WHERE status NOT IN ('待收货','已收货') AND chargeable_weight<=0"
        )["n"],
    }
    return {"counts": counts, "checks": checks, "ok": all(value == 0 for value in checks.values())}
