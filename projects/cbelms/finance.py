# -*- coding: utf-8 -*-
"""计费、对账、运营看板与统计报表。"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta
from typing import Any

import database as db
import operations
from core import (
    ServiceError,
    as_int,
    audit,
    customer_scope_id,
    ensure_permission,
    next_serial,
    require,
    scope_clause,
)


def calculate_package_fees(
    user: dict[str, Any],
    package_no: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    package = db.query_one(
        "SELECT * FROM v_package_summary WHERE package_no=?", (package_no,)
    )
    if not package:
        raise ServiceError("包裹不存在", 404)
    if user.get("data_scope") == "customer" and package["customer_id"] != user.get("customer_id"):
        raise ServiceError("无权计算其他客户费用", 403)
    if package["status"] != "已出库":
        raise ServiceError("包裹完成出库后才能计费", 409)
    existing = db.query(
        """
        SELECT * FROM fin_fee_detail
         WHERE biz_no=? ORDER BY direction, id
        """,
        (package_no,),
    )
    if existing:
        return {"package_no": package_no, "items": existing, "duplicate": True}
    quote_user = dict(user)
    quote_user["permissions"] = [*user.get("permissions", []), "transport"]
    quote = operations.quote_channels(
        quote_user,
        {"package_no": package_no, "remote": False},
    )
    selected = next(
        (x for x in quote["candidates"] if x["channel_id"] == package["channel_id"]),
        quote["candidates"][0],
    )
    with db.transaction() as conn:
        if conn.execute(
            "SELECT 1 FROM fin_fee_detail WHERE biz_no=? AND direction=1",
            (package_no,),
        ).fetchone():
            raise ServiceError("该包裹已完成计费，请勿重复提交", 409)
        receivable_items = [
            ("运费", selected["freight"]),
            ("燃油附加费", selected["fuel_surcharge"]),
            ("偏远附加费", selected["remote_surcharge"]),
            ("超重附加费", selected["overweight_surcharge"]),
        ]
        receivable_items = [(name, amount) for name, amount in receivable_items if amount > 0]
        for name, amount in receivable_items:
            conn.execute(
                """
                INSERT INTO fin_fee_detail
                (biz_no, customer_id, channel_id, fee_item, amount,
                 currency, exchange_rate, direction, created_at)
                VALUES (?, ?, ?, ?, ?, 'CNY', 1, 1, ?)
                """,
                (
                    package_no, package["customer_id"], package["channel_id"],
                    name, amount, db.now_text(),
                ),
            )
        conn.execute(
            """
            INSERT INTO fin_fee_detail
            (biz_no, customer_id, channel_id, fee_item, amount,
             currency, exchange_rate, direction, created_at)
            VALUES (?, ?, ?, '承运商成本', ?, 'CNY', 1, 2, ?)
            """,
            (
                package_no, package["customer_id"], package["channel_id"],
                selected["estimated_cost"], db.now_text(),
            ),
        )
        items = [
            dict(row) for row in conn.execute(
                "SELECT * FROM fin_fee_detail WHERE biz_no=? ORDER BY direction, id",
                (package_no,),
            )
        ]
        audit(
            user["username"], "计费结算", "计算包裹费用", package_no,
            {
                "chargeable_weight": selected["chargeable_weight"],
                "receivable_total": sum(x["amount"] for x in items if x["direction"] == 1),
                "payable_total": sum(x["amount"] for x in items if x["direction"] == 2),
            },
            ip, conn,
        )
    return {
        "package_no": package_no,
        "items": items,
        "calculation": selected,
        "duplicate": False,
    }


def list_fees(
    user: dict[str, Any],
    keyword: str = "",
    bill_state: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    where, params = ["1=1"], []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(f.biz_no LIKE ? OR f.fee_item LIKE ?)")
        params.extend([like] * 2)
    if bill_state == "未出账":
        where.append("f.bill_id IS NULL")
    elif bill_state == "已出账":
        where.append("f.bill_id IS NOT NULL")
    if user.get("data_scope") == "customer":
        where.append("f.customer_id=?")
        params.append(user.get("customer_id"))
    return {
        "items": db.query(
            """
            SELECT f.*, c.name AS customer_name,
                   ch.name AS channel_name, b.bill_no
              FROM fin_fee_detail f
              LEFT JOIN base_customer c ON c.id=f.customer_id
              LEFT JOIN base_channel ch ON ch.id=f.channel_id
              LEFT JOIN fin_bill b ON b.id=f.bill_id
             WHERE """
            + " AND ".join(where)
            + " ORDER BY f.id DESC LIMIT 400",
            params,
        )
    }


def generate_bill(
    user: dict[str, Any],
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    owner_type = as_int(data.get("owner_type"), 1)
    if owner_type not in (1, 2):
        raise ServiceError("账单对象类型不合法")
    owner_id = customer_scope_id(user, data.get("owner_id")) if owner_type == 1 else as_int(data.get("owner_id"))
    if not owner_id:
        raise ServiceError("账单对象不能为空")
    period = str(data.get("period") or datetime.now(db.BJ_TZ).strftime("%Y-%m")).strip()
    try:
        datetime.strptime(period, "%Y-%m")
    except ValueError as exc:
        raise ServiceError("结算周期格式应为 YYYY-MM", 422) from exc
    owner_column = "customer_id" if owner_type == 1 else "channel_id"
    with db.transaction() as conn:
        owner = conn.execute(
            "SELECT * FROM base_customer WHERE id=?" if owner_type == 1
            else "SELECT * FROM base_channel WHERE id=?",
            (owner_id,),
        ).fetchone()
        if not owner:
            raise ServiceError("账单对象不存在", 404)
        fees = conn.execute(
            f"""
            SELECT * FROM fin_fee_detail
             WHERE bill_id IS NULL AND direction=? AND {owner_column}=?
               AND strftime('%Y-%m', created_at)=?
             ORDER BY created_at, id
            """,
            (owner_type, owner_id, period),
        ).fetchall()
        if not fees:
            period_label = "应收" if owner_type == 1 else "应付"
            raise ServiceError(f"该对象在 {period} 没有待生成的{period_label}费用", 409)
        total = round(sum(float(fee["amount"]) for fee in fees), 2)
        prefix = ("YS" if owner_type == 1 else "YF") + period.replace("-", "")
        bill_no = next_serial(conn, "fin_bill", "bill_no", prefix, 4)
        cur = conn.execute(
            """
            INSERT INTO fin_bill
            (bill_no, owner_type, owner_id, period, currency,
             total_amount, status, created_at)
            VALUES (?, ?, ?, ?, 'CNY', ?, '待确认', ?)
            """,
            (bill_no, owner_type, owner_id, period, total, db.now_text()),
        )
        bill_id = int(cur.lastrowid)
        conn.executemany(
            "UPDATE fin_fee_detail SET bill_id=? WHERE id=?",
            [(bill_id, fee["id"]) for fee in fees],
        )
        audit(
            user["username"], "计费结算", "生成账单", bill_no,
            {
                "owner_type": owner_type, "owner_id": owner_id,
                "period": period, "fee_count": len(fees), "total": total,
            },
            ip, conn,
        )
    return {
        "bill_id": bill_id,
        "bill_no": bill_no,
        "total_amount": total,
        "fee_count": len(fees),
        "status": "待确认",
    }


def list_bills(
    user: dict[str, Any],
    status: str = "",
    keyword: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    where, params = ["1=1"], []
    if status:
        where.append("b.status=?")
        params.append(status)
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(b.bill_no LIKE ? OR b.period LIKE ?)")
        params.extend([like] * 2)
    if user.get("data_scope") == "customer":
        where.append("b.owner_type=1 AND b.owner_id=?")
        params.append(user.get("customer_id"))
    return {
        "items": db.query(
            """
            SELECT b.*,
                   CASE b.owner_type
                     WHEN 1 THEN (SELECT name FROM base_customer WHERE id=b.owner_id)
                     ELSE (SELECT carrier_name || ' / ' || name FROM base_channel WHERE id=b.owner_id)
                   END AS owner_name,
                   (SELECT COUNT(*) FROM fin_fee_detail f WHERE f.bill_id=b.id) AS fee_count,
                   (SELECT COUNT(*) FROM fin_bill_diff d WHERE d.bill_no=b.bill_no) AS diff_count
              FROM fin_bill b
             WHERE """
            + " AND ".join(where)
            + " ORDER BY b.id DESC LIMIT 200",
            params,
        )
    }


def get_bill(user: dict[str, Any], bill_no: str) -> dict[str, Any]:
    ensure_permission(user, "billing")
    rows = list_bills(user)["items"]
    bill = next((x for x in rows if x["bill_no"] == bill_no), None)
    if not bill:
        raise ServiceError("账单不存在或无权访问", 404)
    bill["fees"] = db.query(
        "SELECT * FROM fin_fee_detail WHERE bill_id=? ORDER BY direction, id",
        (bill["id"],),
    )
    bill["differences"] = db.query(
        "SELECT * FROM fin_bill_diff WHERE bill_no=? ORDER BY id DESC",
        (bill_no,),
    )
    return bill


def confirm_bill(
    user: dict[str, Any],
    bill_no: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    with db.transaction() as conn:
        bill = conn.execute("SELECT * FROM fin_bill WHERE bill_no=?", (bill_no,)).fetchone()
        if not bill:
            raise ServiceError("账单不存在", 404)
        if bill["locked"]:
            raise ServiceError("账单已锁定，请勿重复提交", 409)
        if bill["status"] != "待确认":
            raise ServiceError("只有待确认账单可以锁定", 409)
        conn.execute(
            """
            UPDATE fin_bill SET status='已确认', locked=1, confirmed_at=?
             WHERE bill_no=?
            """,
            (db.now_text(), bill_no),
        )
        audit(
            user["username"], "计费结算", "确认并锁定账单", bill_no,
            {"amount": bill["total_amount"], "from": bill["status"], "to": "已确认"},
            ip, conn,
        )
    return {"status": "已确认", "locked": True}


def add_bill_difference(
    user: dict[str, Any],
    bill_no: str,
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    require(data, "reason")
    try:
        amount = float(data.get("diff_amount") or 0)
    except (TypeError, ValueError) as exc:
        raise ServiceError("差异金额格式不正确") from exc
    with db.transaction() as conn:
        bill = conn.execute("SELECT * FROM fin_bill WHERE bill_no=?", (bill_no,)).fetchone()
        if not bill:
            raise ServiceError("账单不存在", 404)
        if not bill["locked"]:
            raise ServiceError("账单确认锁定后才能登记差异", 409)
        cur = conn.execute(
            """
            INSERT INTO fin_bill_diff
            (bill_no, diff_amount, reason, status, created_by, created_at)
            VALUES (?, ?, ?, '待审批', ?, ?)
            """,
            (bill_no, amount, data["reason"].strip(), user["username"], db.now_text()),
        )
        conn.execute("UPDATE fin_bill SET status='有差异' WHERE bill_no=?", (bill_no,))
        audit(
            user["username"], "计费结算", "登记对账差异", bill_no,
            {"diff_amount": amount, "reason": data["reason"]}, ip, conn,
        )
    return {"id": int(cur.lastrowid), "status": "待审批", "diff_amount": amount}


def resolve_bill_difference(
    user: dict[str, Any],
    diff_id: int,
    approved: bool,
    result: str = "",
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "billing")
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM fin_bill_diff WHERE id=?", (diff_id,)).fetchone()
        if not row:
            raise ServiceError("对账差异不存在", 404)
        if row["status"] != "待审批":
            raise ServiceError("该差异已处理", 409)
        status = "已通过" if approved else "已驳回"
        conn.execute(
            """
            UPDATE fin_bill_diff SET status=?, result=?, approver=?, resolved_at=?
             WHERE id=?
            """,
            (status, result, user["username"], db.now_text(), diff_id),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) AS n FROM fin_bill_diff WHERE bill_no=? AND status='待审批'",
            (row["bill_no"],),
        ).fetchone()["n"]
        new_bill_status = "已对账" if remaining == 0 else "有差异"
        conn.execute("UPDATE fin_bill SET status=? WHERE bill_no=?", (new_bill_status, row["bill_no"]))
        audit(
            user["username"], "计费结算", "审批对账差异", row["bill_no"],
            {"difference_id": diff_id, "status": status, "result": result}, ip, conn,
        )
    return {"status": status, "bill_status": new_bill_status}


def export_bill_csv(user: dict[str, Any], bill_no: str, ip: str = "") -> str:
    bill = get_bill(user, bill_no)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["账单号", bill_no])
    writer.writerow(["对象", bill["owner_name"]])
    writer.writerow(["周期", bill["period"]])
    writer.writerow(["状态", bill["status"]])
    writer.writerow([])
    writer.writerow(["业务单号", "费用项", "方向", "金额", "币种", "汇率"])
    for fee in bill["fees"]:
        writer.writerow([
            fee["biz_no"], fee["fee_item"], "应收" if fee["direction"] == 1 else "应付",
            f"{fee['amount']:.2f}", fee["currency"], fee["exchange_rate"],
        ])
    audit(user["username"], "计费结算", "导出账单", bill_no, "CSV", ip)
    return "\ufeff" + output.getvalue()


def dashboard(
    user: dict[str, Any],
    start_date: str = "",
    end_date: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "dashboard")
    scope, scope_params = scope_clause(user, "o")
    date_where, date_params = "", []
    if start_date:
        date_where += " AND o.created_at>=?"
        date_params.append(start_date + " 00:00:00")
    if end_date:
        date_where += " AND o.created_at<=?"
        date_params.append(end_date + " 23:59:59")
    base = " FROM ord_order o WHERE 1=1" + scope + date_where
    all_params = scope_params + date_params
    counts = db.query_one(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN o.status='待审核' THEN 1 ELSE 0 END) AS pending_review,
               SUM(CASE WHEN o.status='异常处理中' THEN 1 ELSE 0 END) AS abnormal,
               SUM(CASE WHEN o.status='运输中' THEN 1 ELSE 0 END) AS in_transit,
               SUM(CASE WHEN o.status='已签收' THEN 1 ELSE 0 END) AS signed,
               COALESCE(SUM(o.declared_total), 0) AS declared_value
        """
        + base,
        all_params,
    )
    package_scope = ""
    package_params = []
    if user.get("data_scope") == "customer":
        package_scope = " WHERE o2.customer_id=?"
        package_params = [user.get("customer_id")]
    packages = db.query_one(
        """
        SELECT SUM(CASE WHEN p.status NOT IN ('已出库') THEN 1 ELSE 0 END) AS in_warehouse,
               SUM(CASE WHEN p.status='已出库' THEN 1 ELSE 0 END) AS outbound
          FROM wms_package p JOIN ord_order o2 ON o2.id=p.order_id
        """
        + package_scope,
        package_params,
    )
    waybills = db.query_one(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN w.status='已签收' THEN 1 ELSE 0 END) AS signed
          FROM tms_waybill w
          JOIN wms_package p ON p.package_no=w.package_no
          JOIN ord_order o2 ON o2.id=p.order_id
        """
        + package_scope,
        package_params,
    )
    fee_scope, fee_params = " WHERE 1=1", []
    if user.get("data_scope") == "customer":
        fee_scope += " AND f.customer_id=?"
        fee_params.append(user.get("customer_id"))
    financials = db.query_one(
        """
        SELECT COALESCE(SUM(CASE WHEN direction=1 THEN amount ELSE 0 END), 0) AS revenue,
               COALESCE(SUM(CASE WHEN direction=2 THEN amount ELSE 0 END), 0) AS cost
          FROM fin_fee_detail f
        """
        + fee_scope,
        fee_params,
    )
    ticket_scope, ticket_params = " WHERE status<>'已关闭'", []
    if user.get("data_scope") == "customer":
        ticket_scope += " AND waybill_no IN (SELECT w.waybill_no FROM tms_waybill w JOIN wms_package p ON p.package_no=w.package_no JOIN ord_order o2 ON o2.id=p.order_id WHERE o2.customer_id=?)"
        ticket_params.append(user.get("customer_id"))
    open_tickets = db.query_one(
        "SELECT COUNT(*) AS n FROM cus_ticket" + ticket_scope, ticket_params
    )["n"]
    today = datetime.now(db.BJ_TZ).date()
    trend_rows = db.query(
        """
        SELECT substr(o.created_at,1,10) AS day, COUNT(*) AS orders
          FROM ord_order o WHERE o.created_at>=?""" + scope + """
         GROUP BY day ORDER BY day
        """,
        [f"{today - timedelta(days=6)} 00:00:00"] + scope_params,
    )
    trend_map = {row["day"]: row["orders"] for row in trend_rows}
    order_trend = [
        {
            "day": (today - timedelta(days=offset)).isoformat(),
            "orders": trend_map.get((today - timedelta(days=offset)).isoformat(), 0),
        }
        for offset in range(6, -1, -1)
    ]
    recent_scope = scope.replace("o.", "o.")
    recent = db.query(
        """
        SELECT o.order_no, o.status, o.dest_country, o.created_at,
               c.name AS customer_name
          FROM ord_order o JOIN base_customer c ON c.id=o.customer_id
         WHERE 1=1
        """
        + recent_scope
        + " ORDER BY o.id DESC LIMIT 6",
        scope_params,
    )
    revenue = float(financials["revenue"] or 0)
    cost = float(financials["cost"] or 0)
    return {
        "stats": {
            "member_total": counts["total"] or 0,
            "order_total": counts["total"] or 0,
            "pending_review": counts["pending_review"] or 0,
            "abnormal": counts["abnormal"] or 0,
            "in_transit": counts["in_transit"] or 0,
            "signed": counts["signed"] or 0,
            "in_warehouse": packages["in_warehouse"] or 0,
            "outbound": packages["outbound"] or 0,
            "waybill_total": waybills["total"] or 0,
            "waybill_signed": waybills["signed"] or 0,
            "declared_value": round(float(counts["declared_value"] or 0), 2),
            "revenue": round(revenue, 2),
            "cost": None if user.get("data_scope") == "customer" else round(cost, 2),
            "profit": None if user.get("data_scope") == "customer" else round(revenue - cost, 2),
            "open_tickets": open_tickets,
        },
        "order_trend": order_trend,
        "recent_orders": recent,
        "system_note": "演示环境使用模拟承运商接口；接入生产账号后由统一适配层替换。",
    }


def report_summary(
    user: dict[str, Any],
    start_date: str = "",
    end_date: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "reports")
    where, params = ["1=1"], []
    if start_date:
        where.append("o.created_at>=?")
        params.append(start_date + " 00:00:00")
    if end_date:
        where.append("o.created_at<=?")
        params.append(end_date + " 23:59:59")
    scope, scope_params = scope_clause(user, "o")
    if scope:
        where.append(scope.removeprefix(" AND "))
        params.extend(scope_params)
    where_sql = " AND ".join(where)
    by_channel = db.query(
        """
        SELECT ch.code AS channel_code, ch.name AS channel_name,
               COUNT(DISTINCT o.id) AS order_count,
               COALESCE(SUM(CASE WHEN f.direction=1 THEN f.amount ELSE 0 END), 0) AS revenue,
               COALESCE(SUM(CASE WHEN f.direction=2 THEN f.amount ELSE 0 END), 0) AS cost
          FROM ord_order o
          JOIN base_channel ch ON ch.id=o.channel_id
          LEFT JOIN wms_package p ON p.order_id=o.id
          LEFT JOIN fin_fee_detail f ON f.biz_no=p.package_no
         WHERE """
        + where_sql
        + " GROUP BY ch.id ORDER BY revenue DESC",
        params,
    )
    by_customer = db.query(
        """
        SELECT c.id, c.code, c.name, COUNT(DISTINCT o.id) AS order_count,
               COALESCE(SUM(o.declared_total),0) AS declared_value,
               COALESCE(SUM(CASE WHEN f.direction=1 THEN f.amount ELSE 0 END),0) AS revenue
          FROM ord_order o JOIN base_customer c ON c.id=o.customer_id
          LEFT JOIN wms_package p ON p.order_id=o.id
          LEFT JOIN fin_fee_detail f ON f.biz_no=p.package_no
         WHERE """
        + where_sql
        + " GROUP BY c.id ORDER BY revenue DESC",
        params,
    )
    by_country = db.query(
        """
        SELECT o.dest_country, COUNT(*) AS order_count,
               COALESCE(SUM(o.declared_total),0) AS declared_value
          FROM ord_order o WHERE """
        + where_sql
        + " GROUP BY o.dest_country ORDER BY order_count DESC",
        params,
    )
    for row in by_channel:
        row["profit"] = round(float(row["revenue"]) - float(row["cost"]), 2)
    # 运单时效：同一运单最早揽收、首次上网、签收
    track_rows = db.query(
        """
        SELECT w.waybill_no, ch.name AS channel_name, o.dest_country,
               MIN(CASE WHEN t.node_code='已揽收' THEN t.node_time END) AS collected_at,
               MIN(CASE WHEN t.node_code='已上网' THEN t.node_time END) AS online_at,
               MIN(CASE WHEN t.node_code='已签收' THEN t.node_time END) AS signed_at
          FROM tms_waybill w
          JOIN base_channel ch ON ch.id=w.channel_id
          JOIN wms_package p ON p.package_no=w.package_no
          JOIN ord_order o ON o.id=p.order_id
          LEFT JOIN tms_track t ON t.waybill_no=w.waybill_no
         WHERE """
        + where_sql
        + " GROUP BY w.waybill_no",
        params,
    )
    time_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in track_rows:
        collected = _dt(row["collected_at"])
        online = _dt(row["online_at"])
        signed = _dt(row["signed_at"])
        row["online_hours"] = round((online - collected).total_seconds() / 3600, 2) if collected and online else None
        row["total_hours"] = round((signed - collected).total_seconds() / 3600, 2) if collected and signed else None
        time_groups.setdefault((row["channel_name"], row["dest_country"]), []).append(row)
    timeliness = []
    for (channel_name, country), rows in time_groups.items():
        online_values = [r["online_hours"] for r in rows if r["online_hours"] is not None]
        total_values = [r["total_hours"] for r in rows if r["total_hours"] is not None]
        overdue = sum(1 for value in total_values if value > 7 * 24)
        timeliness.append(
            {
                "channel_name": channel_name,
                "dest_country": country,
                "waybill_count": len(rows),
                "avg_online_hours": round(sum(online_values) / len(online_values), 2) if online_values else None,
                "avg_total_hours": round(sum(total_values) / len(total_values), 2) if total_values else None,
                "overdue_rate": round(overdue / len(total_values) * 100, 2) if total_values else 0,
            }
        )
    return {
        "by_channel": by_channel,
        "by_customer": by_customer,
        "by_country": by_country,
        "timeliness": timeliness,
    }


def _dt(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
