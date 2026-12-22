# -*- coding: utf-8 -*-
"""订单、仓储、运输、清关和轨迹业务服务。"""
from __future__ import annotations

import csv
import io
import math
import re
import sqlite3
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from typing import Any

import database as db
from core import (
    ServiceError,
    as_float,
    as_int,
    audit,
    customer_scope_id,
    ensure_permission,
    interface_log,
    next_serial,
    require,
    scope_clause,
)


PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9 ()-]{6,22}$")
HS_PATTERN = re.compile(r"^\d{6,10}$")
TRACK_NODES = [
    "已揽收", "已上网", "干线运输", "到达目的国", "清关中",
    "派送中", "派送失败", "已签收", "退回", "丢失",
]

ORIGIN_HUB_COORDS = {
    "深圳": {"name": "深圳操作中心", "region": "中国 · 深圳", "lat": 22.5431, "lon": 114.0579},
    "义乌": {"name": "义乌操作中心", "region": "中国 · 义乌", "lat": 29.3069, "lon": 120.0750},
    "上海": {"name": "上海操作中心", "region": "中国 · 上海", "lat": 31.2304, "lon": 121.4737},
    "广州": {"name": "广州操作中心", "region": "中国 · 广州", "lat": 23.1291, "lon": 113.2644},
    "香港": {"name": "香港操作中心", "region": "中国 · 香港", "lat": 22.3193, "lon": 114.1694},
    "北京": {"name": "北京操作中心", "region": "中国 · 北京", "lat": 39.9042, "lon": 116.4074},
}

DESTINATION_HUB_COORDS = {
    "US": {"name": "美国洛杉矶枢纽", "region": "美国 · 洛杉矶", "lat": 34.0522, "lon": -118.2437},
    "GB": {"name": "英国伦敦枢纽", "region": "英国 · 伦敦", "lat": 51.5074, "lon": -0.1278},
    "FR": {"name": "法国巴黎枢纽", "region": "法国 · 巴黎", "lat": 48.8566, "lon": 2.3522},
    "DE": {"name": "德国法兰克福枢纽", "region": "德国 · 法兰克福", "lat": 50.1109, "lon": 8.6821},
    "JP": {"name": "日本东京枢纽", "region": "日本 · 东京", "lat": 35.6762, "lon": 139.6503},
    "IT": {"name": "意大利米兰枢纽", "region": "意大利 · 米兰", "lat": 45.4642, "lon": 9.1900},
    "ES": {"name": "西班牙马德里枢纽", "region": "西班牙 · 马德里", "lat": 40.4168, "lon": -3.7038},
    "CA": {"name": "加拿大多伦多枢纽", "region": "加拿大 · 多伦多", "lat": 43.6532, "lon": -79.3832},
    "AU": {"name": "澳大利亚悉尼枢纽", "region": "澳大利亚 · 悉尼", "lat": -33.8688, "lon": 151.2093},
    "SG": {"name": "新加坡枢纽", "region": "新加坡", "lat": 1.3521, "lon": 103.8198},
    "HK": {"name": "香港枢纽", "region": "中国 · 香港", "lat": 22.3193, "lon": 114.1694},
    "NL": {"name": "荷兰阿姆斯特丹枢纽", "region": "荷兰 · 阿姆斯特丹", "lat": 52.3676, "lon": 4.9041},
    "BE": {"name": "比利时布鲁塞尔枢纽", "region": "比利时 · 布鲁塞尔", "lat": 50.8503, "lon": 4.3517},
    "KR": {"name": "韩国首尔枢纽", "region": "韩国 · 首尔", "lat": 37.5665, "lon": 126.9780},
    "TH": {"name": "泰国曼谷枢纽", "region": "泰国 · 曼谷", "lat": 13.7563, "lon": 100.5018},
    "MY": {"name": "马来西亚吉隆坡枢纽", "region": "马来西亚 · 吉隆坡", "lat": 3.1390, "lon": 101.6869},
    "AE": {"name": "阿联酋迪拜枢纽", "region": "阿联酋 · 迪拜", "lat": 25.2048, "lon": 55.2708},
    "BR": {"name": "巴西圣保罗枢纽", "region": "巴西 · 圣保罗", "lat": -23.5505, "lon": -46.6333},
    "MX": {"name": "墨西哥城枢纽", "region": "墨西哥 · 墨西哥城", "lat": 19.4326, "lon": -99.1332},
    "NZ": {"name": "新西兰奥克兰枢纽", "region": "新西兰 · 奥克兰", "lat": -36.8509, "lon": 174.7645},
}


def public_network() -> dict[str, Any]:
    """返回登录页使用的脱敏物流网络聚合数据，不包含客户或收件人信息。"""
    route_rows = db.query(
        """
        SELECT o.warehouse_id,
               COALESCE(w.name, '未分配仓库') AS warehouse_name,
               COALESCE(w.city, '') AS origin_city,
               o.dest_country,
               COUNT(*) AS order_count,
               SUM(CASE WHEN o.status IN (
                   '已审核', '已集运', '作业中', '已出库', '已交运', '运输中'
               ) THEN 1 ELSE 0 END) AS active_count,
               SUM(CASE WHEN o.status IN ('已交运', '运输中') THEN 1 ELSE 0 END) AS in_transit_count,
               SUM(CASE WHEN o.status = '已签收' THEN 1 ELSE 0 END) AS delivered_count,
               SUM(CASE WHEN o.status = '异常处理中' THEN 1 ELSE 0 END) AS exception_count,
               SUM(CASE WHEN o.status = '已取消' THEN 1 ELSE 0 END) AS cancelled_count,
               COUNT(DISTINCT p.id) AS package_count,
               COUNT(DISTINCT t.id) AS waybill_count,
               MAX(o.updated_at) AS latest_update
          FROM ord_order o
          LEFT JOIN base_warehouse w ON w.id = o.warehouse_id
          LEFT JOIN wms_package p ON p.order_id = o.id
          LEFT JOIN tms_waybill t ON t.package_no = p.package_no
         WHERE o.warehouse_id IS NOT NULL
           AND o.dest_country IS NOT NULL
         GROUP BY o.warehouse_id, w.name, w.city, o.dest_country
         ORDER BY order_count DESC, o.warehouse_id, o.dest_country
        """
    )
    routes: list[dict[str, Any]] = []
    hubs: dict[str, dict[str, Any]] = {}
    unmapped: list[dict[str, Any]] = []
    totals = {
        "route_orders": 0,
        "active_orders": 0,
        "in_transit_orders": 0,
        "delivered_orders": 0,
        "exception_orders": 0,
        "cancelled_orders": 0,
    }

    def update_hub(hub_id: str, hub_type: str, meta: dict[str, Any], row: dict[str, Any]) -> None:
        hub = hubs.setdefault(
            hub_id,
            {
                "id": hub_id,
                "type": hub_type,
                "name": meta["name"],
                "region": meta["region"],
                "lat": meta["lat"],
                "lon": meta["lon"],
                "order_count": 0,
                "active_count": 0,
                "in_transit_count": 0,
                "delivered_count": 0,
                "exception_count": 0,
                "cancelled_count": 0,
                "route_count": 0,
                "package_count": 0,
                "waybill_count": 0,
            },
        )
        for key in (
            "order_count", "active_count", "in_transit_count", "delivered_count",
            "exception_count", "cancelled_count", "package_count", "waybill_count",
        ):
            hub[key] += int(row.get(key) or 0)
        hub["route_count"] += 1

    for row in route_rows:
        origin_meta = ORIGIN_HUB_COORDS.get(row["origin_city"])
        destination_meta = DESTINATION_HUB_COORDS.get(row["dest_country"])
        if not origin_meta or not destination_meta:
            unmapped.append(
                {
                    "warehouse_id": row["warehouse_id"],
                    "warehouse_name": row["warehouse_name"],
                    "origin_city": row["origin_city"],
                    "dest_country": row["dest_country"],
                    "order_count": row["order_count"],
                }
            )
            continue
        origin_id = f"origin-{row['warehouse_id']}"
        destination_id = f"destination-{row['dest_country']}"
        channel_rows = db.query(
            """
            SELECT DISTINCT c.name
              FROM ord_order o
              JOIN base_channel c ON c.id = o.channel_id
             WHERE o.warehouse_id = ? AND o.dest_country = ?
             ORDER BY c.name
            """,
            (row["warehouse_id"], row["dest_country"]),
        )
        routes.append(
            {
                "id": f"route-{row['warehouse_id']}-{row['dest_country']}",
                "origin_id": origin_id,
                "destination_id": destination_id,
                "origin_name": origin_meta["name"],
                "destination_name": destination_meta["name"],
                "dest_country": row["dest_country"],
                "order_count": int(row["order_count"]),
                "active_count": int(row["active_count"] or 0),
                "in_transit_count": int(row["in_transit_count"] or 0),
                "delivered_count": int(row["delivered_count"] or 0),
                "exception_count": int(row["exception_count"] or 0),
                "cancelled_count": int(row["cancelled_count"] or 0),
                "package_count": int(row["package_count"] or 0),
                "waybill_count": int(row["waybill_count"] or 0),
                "latest_update": row["latest_update"],
                "channels": [channel["name"] for channel in channel_rows],
                "description": (
                    f"{origin_meta['name']} 发往 {destination_meta['name']}，"
                    f"系统当前关联 {int(row['order_count'])} 票订单。"
                ),
            }
        )
        update_hub(origin_id, "origin", origin_meta, row)
        update_hub(destination_id, "destination", destination_meta, row)
        for total_key, row_key in (
            ("route_orders", "order_count"),
            ("active_orders", "active_count"),
            ("in_transit_orders", "in_transit_count"),
            ("delivered_orders", "delivered_count"),
            ("exception_orders", "exception_count"),
            ("cancelled_orders", "cancelled_count"),
        ):
            totals[total_key] += int(row.get(row_key) or 0)

    for hub in hubs.values():
        if hub["type"] == "origin":
            hub["description"] = (
                f"国内操作中心，当前连接 {hub['route_count']} 个目的国枢纽，"
                f"关联 {hub['order_count']} 票订单。"
            )
        else:
            hub["description"] = (
                f"目的国物流枢纽，当前承接 {hub['order_count']} 票订单，"
                f"其中在途 {hub['in_transit_count']} 票、已签收 {hub['delivered_count']} 票。"
            )

    total_orders = int(db.query_one("SELECT COUNT(*) AS n FROM ord_order")["n"])
    latest = db.query_one("SELECT MAX(updated_at) AS latest FROM ord_order")
    return {
        "summary": {
            "total_orders": total_orders,
            "route_orders": totals["route_orders"],
            "active_orders": totals["active_orders"],
            "in_transit_orders": totals["in_transit_orders"],
            "delivered_orders": totals["delivered_orders"],
            "exception_orders": totals["exception_orders"],
            "cancelled_orders": totals["cancelled_orders"],
            "route_count": len(routes),
            "hub_count": len(hubs),
            "unmapped_route_count": len(unmapped),
            "updated_at": latest["latest"] or db.now_text(),
        },
        "hubs": list(hubs.values()),
        "routes": routes,
        "unmapped": unmapped,
        "generated_at": db.now_text(),
    }


def _history(
    conn,
    order_no: str,
    from_status: str,
    to_status: str,
    operator: str,
    source: str = "管理端",
    note: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO ord_order_status_history
        (order_no, from_status, to_status, operator, source, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (order_no, from_status, to_status, operator, source, note, db.now_text()),
    )


def _set_order_status(
    conn,
    order: dict[str, Any],
    status: str,
    operator: str,
    note: str = "",
    source: str = "管理端",
) -> None:
    if order["status"] == status:
        return
    conn.execute(
        "UPDATE ord_order SET status=?, updated_at=? WHERE id=?",
        (status, db.now_text(), order["id"]),
    )
    _history(conn, order["order_no"], order["status"], status, operator, source, note)


def validate_order_payload(
    data: dict[str, Any],
    user: dict[str, Any],
    conn=None,
) -> tuple[dict[str, Any], list[str]]:
    """校验订单主从数据，返回标准化上下文和具体问题清单。"""
    close = conn is None
    conn = conn or db.connect()
    try:
        issues: list[str] = []
        customer_id = customer_scope_id(user, data.get("customer_id"))
        consignee_id = as_int(data.get("consignee_id"))
        if not customer_id:
            issues.append("客户不能为空")
            customer = None
        else:
            customer = conn.execute(
                "SELECT * FROM base_customer WHERE id=?", (customer_id,)
            ).fetchone()
            customer = dict(customer) if customer else None
            if not customer:
                issues.append("客户档案不存在")
            elif customer["status"] != "启用":
                issues.append("客户档案已停用")
        consignee = conn.execute(
            "SELECT * FROM base_consignee WHERE id=?", (consignee_id,)
        ).fetchone()
        consignee = dict(consignee) if consignee else None
        if not consignee:
            issues.append("收件人不能为空或不存在")
        else:
            if consignee["customer_id"] != customer_id:
                issues.append("收件人与客户档案不匹配")
            if consignee["status"] != "启用":
                issues.append("收件人已停用")
            if not PHONE_PATTERN.match(consignee["phone"].strip()):
                issues.append("收件人电话格式不正确")
            if not consignee["address"].strip():
                issues.append("收件地址不能为空")
            if not consignee["country"].strip() or not consignee["postcode"].strip():
                issues.append("目的国或邮编不能为空")

        dest_country = str(data.get("dest_country") or (consignee or {}).get("country") or "").upper()
        if not re.fullmatch(r"[A-Z]{2}", dest_country):
            issues.append("目的国必须为两位国家代码")

        raw_items = data.get("items") or []
        items: list[dict[str, Any]] = []
        if not raw_items:
            issues.append("订单至少需要一条货品明细")
        for index, item in enumerate(raw_items, 1):
            sku = str(item.get("sku") or "").strip()
            qty = as_int(item.get("qty"), 0)
            price = as_float(item.get("declared_price"), 0)
            hs_code = str(item.get("hs_code") or "").strip()
            declared_name = str(item.get("declared_name") or "").strip()
            goods = conn.execute(
                "SELECT * FROM base_goods WHERE sku=?", (sku,)
            ).fetchone()
            goods = dict(goods) if goods else None
            if not goods:
                issues.append(f"第 {index} 条明细 SKU 不存在")
            elif goods["status"] != "启用":
                issues.append(f"第 {index} 条明细 SKU 已停用")
            else:
                if not declared_name:
                    declared_name = goods["name_cn"]
                if not hs_code:
                    hs_code = goods["hs_code"]
                if not price:
                    price = float(goods["declared_price"])
                restricted = {
                    x.strip() for x in goods["restricted_countries"].split(",") if x.strip()
                }
                if dest_country in restricted:
                    issues.append(f"第 {index} 条货品不可发往 {dest_country}")
            if qty <= 0:
                issues.append(f"第 {index} 条明细数量必须大于 0")
            if price < 0:
                issues.append(f"第 {index} 条明细申报单价不能为负数")
            if hs_code and not HS_PATTERN.match(hs_code):
                issues.append(f"第 {index} 条明细 HS 编码必须为 6～10 位数字")
            if not hs_code:
                issues.append(f"第 {index} 条明细申报要素缺失：HS 编码")
            if not declared_name:
                issues.append(f"第 {index} 条明细申报品名不能为空")
            items.append(
                {
                    "sku": sku,
                    "qty": qty,
                    "declared_price": price,
                    "declared_name": declared_name,
                    "hs_code": hs_code,
                }
            )

        channel_id = as_int(data.get("channel_id"))
        if not channel_id:
            channel = conn.execute(
                """
                SELECT c.* FROM base_channel c
                 WHERE c.status='启用'
                   AND (',' || c.countries || ',') LIKE ?
                 ORDER BY c.on_time_rate DESC, c.id LIMIT 1
                """,
                (f"%,{dest_country},%",),
            ).fetchone()
            channel_id = int(channel["id"]) if channel else 0
            if not channel_id:
                issues.append(f"没有可发往 {dest_country} 的启用渠道")
        channel = conn.execute(
            "SELECT * FROM base_channel WHERE id=?", (channel_id,)
        ).fetchone()
        channel = dict(channel) if channel else None
        if not channel:
            issues.append("渠道不存在")
        else:
            countries = {x.strip().upper() for x in channel["countries"].split(",") if x.strip()}
            if dest_country not in countries:
                issues.append(f"渠道 {channel['code']} 不支持目的国 {dest_country}")

        warehouse_id = as_int(data.get("warehouse_id"))
        if not warehouse_id:
            first_wh = conn.execute(
                "SELECT id FROM base_warehouse WHERE status='启用' ORDER BY id LIMIT 1"
            ).fetchone()
            warehouse_id = int(first_wh["id"]) if first_wh else 0
        warehouse = conn.execute(
            "SELECT * FROM base_warehouse WHERE id=?", (warehouse_id,)
        ).fetchone()
        warehouse = dict(warehouse) if warehouse else None
        if not warehouse:
            issues.append("仓库不存在")
        elif warehouse["status"] != "启用":
            issues.append("仓库已停用")

        total = round(sum(item["qty"] * item["declared_price"] for item in items), 2)
        context = {
            "customer_id": customer_id,
            "consignee_id": consignee_id,
            "dest_country": dest_country,
            "warehouse_id": warehouse_id,
            "channel_id": channel_id,
            "declared_total": total,
            "items": items,
            "customer": customer,
            "consignee": consignee,
            "channel": channel,
        }
        return context, issues
    finally:
        if close:
            conn.close()


def create_order(
    user: dict[str, Any],
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "orders")
    require(data, "consignee_id", "items")
    source = data.get("source") or ("客户自助" if user.get("data_scope") == "customer" else "客服录入")
    if user.get("data_scope") == "customer":
        source = "客户自助"
    if source not in ("平台接口", "文件导入", "客服录入", "客户自助"):
        raise ServiceError("订单来源不合法")
    with db.transaction() as conn:
        context, issues = validate_order_payload(data, user, conn)
        platform_code = (data.get("platform_code") or "MANUAL").strip().upper()
        platform_order_no = (data.get("platform_order_no") or "").strip()
        if not platform_order_no:
            platform_order_no = "AUTO-" + datetime.now(db.BJ_TZ).strftime("%Y%m%d%H%M%S%f")
        duplicate = conn.execute(
            "SELECT order_no FROM ord_order WHERE platform_code=? AND platform_order_no=?",
            (platform_code, platform_order_no),
        ).fetchone()
        if duplicate:
            raise ServiceError(
                f"重复订单：平台订单 {platform_order_no} 已接入为 {duplicate['order_no']}", 409
            )
        prefix = "CBEO" + datetime.now(db.BJ_TZ).strftime("%Y%m%d")
        order_no = next_serial(conn, "ord_order", "order_no", prefix, 4)
        status = "异常处理中" if issues else "待审核"
        validation_message = "；".join(dict.fromkeys(issues))
        cur = conn.execute(
            """
            INSERT INTO ord_order
            (order_no, platform_code, platform_order_no, customer_id, consignee_id,
             status, dest_country, warehouse_id, channel_id, declared_total,
             validation_message, source, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_no, platform_code, platform_order_no, context["customer_id"],
                context["consignee_id"], status, context["dest_country"],
                context["warehouse_id"], context["channel_id"], context["declared_total"],
                validation_message, source, user["username"], db.now_text(), db.now_text(),
            ),
        )
        order_id = int(cur.lastrowid)
        for item in context["items"]:
            conn.execute(
                """
                INSERT INTO ord_order_item
                (order_id, sku, qty, declared_price, declared_name, hs_code)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id, item["sku"], item["qty"], item["declared_price"],
                    item["declared_name"], item["hs_code"],
                ),
            )
        _history(conn, order_no, "", status, user["username"], source, validation_message)
        audit(
            user["username"], "订单管理", "订单接入", order_no,
            {"status": status, "issues": issues}, ip, conn,
        )
    return {
        "id": order_id,
        "order_no": order_no,
        "status": status,
        "issues": issues,
        "message": "订单校验通过，进入待审核" if not issues else "订单存在异常，已进入异常池",
    }


def update_order(
    user: dict[str, Any],
    order_id: int,
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "orders")
    with db.transaction() as conn:
        order = conn.execute("SELECT * FROM ord_order WHERE id=?", (order_id,)).fetchone()
        if not order:
            raise ServiceError("订单不存在", 404)
        order = dict(order)
        if user.get("data_scope") == "customer" and order["customer_id"] != user.get("customer_id"):
            raise ServiceError("无权修改其他客户订单", 403)
        if order["status"] not in ("待校验", "待审核", "异常处理中"):
            raise ServiceError("订单已进入后续环节，不能直接修改", 409)
        context, issues = validate_order_payload(data | {"customer_id": order["customer_id"]}, user, conn)
        new_status = "异常处理中" if issues else "待审核"
        old_status = order["status"]
        conn.execute(
            """
            UPDATE ord_order
               SET consignee_id=?, dest_country=?, warehouse_id=?, channel_id=?,
                   declared_total=?, validation_message=?, status=?, updated_at=?
             WHERE id=?
            """,
            (
                context["consignee_id"], context["dest_country"], context["warehouse_id"],
                context["channel_id"], context["declared_total"],
                "；".join(dict.fromkeys(issues)), new_status, db.now_text(), order_id,
            ),
        )
        conn.execute("DELETE FROM ord_order_item WHERE order_id=?", (order_id,))
        for item in context["items"]:
            conn.execute(
                """
                INSERT INTO ord_order_item
                (order_id, sku, qty, declared_price, declared_name, hs_code)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id, item["sku"], item["qty"], item["declared_price"],
                    item["declared_name"], item["hs_code"],
                ),
            )
        if old_status != new_status:
            _history(
                conn, order["order_no"], old_status, new_status, user["username"],
                "管理端", "重新校验：" + ("；".join(issues) or "通过"),
            )
        audit(
            user["username"], "订单管理", "修改订单", order["order_no"],
            {"before": order, "after": context, "issues": issues}, ip, conn,
        )
    return {"status": new_status, "issues": issues}


def list_orders(
    user: dict[str, Any],
    keyword: str = "",
    status: str = "",
    customer_id: Any = None,
    start_date: str = "",
    end_date: str = "",
    page: Any = 1,
    page_size: Any = 20,
) -> dict[str, Any]:
    ensure_permission(user, "orders")
    where = ["1=1"]
    params: list[Any] = []
    scope, scope_params = scope_clause(user, "o")
    if scope:
        where.append(scope.removeprefix(" AND "))
        params.extend(scope_params)
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(o.order_no LIKE ? OR o.platform_order_no LIKE ? OR o.customer_name LIKE ? OR o.package_no LIKE ? OR o.waybill_no LIKE ?)")
        params.extend([like] * 5)
    if status:
        where.append("o.status=?")
        params.append(status)
    if customer_id not in (None, ""):
        where.append("o.customer_id=?")
        params.append(customer_scope_id(user, customer_id))
    if start_date:
        where.append("o.created_at>=?")
        params.append(start_date + " 00:00:00")
    if end_date:
        where.append("o.created_at<=?")
        params.append(end_date + " 23:59:59")
    p = max(1, as_int(page, 1))
    size = min(200, max(5, as_int(page_size, 20)))
    base = " FROM v_order_summary o WHERE " + " AND ".join(where)
    total = int(db.query_one("SELECT COUNT(*) AS n" + base, params)["n"])
    items = db.query(
        "SELECT o.*" + base + " ORDER BY o.id DESC LIMIT ? OFFSET ?",
        params + [size, (p - 1) * size],
    )
    return {"items": items, "total": total, "page": p, "page_size": size}


def get_order(user: dict[str, Any], order_id: int) -> dict[str, Any]:
    ensure_permission(user, "orders")
    scope, params = scope_clause(user, "o")
    row = db.query_one(
        "SELECT o.* FROM v_order_summary o WHERE o.id=?" + scope,
        [order_id] + params,
    )
    if not row:
        raise ServiceError("订单不存在或无权访问", 404)
    row["items"] = db.query(
        "SELECT * FROM ord_order_item WHERE order_id=? ORDER BY id", (order_id,)
    )
    row["history"] = db.query(
        "SELECT * FROM ord_order_status_history WHERE order_no=? ORDER BY id",
        (row["order_no"],),
    )
    row["package"] = db.query_one(
        "SELECT * FROM v_package_summary WHERE order_id=?", (order_id,)
    )
    row["declaration"] = None
    if row.get("waybill_no"):
        row["declaration"] = db.query_one(
            "SELECT * FROM cus_declaration WHERE waybill_no=?", (row["waybill_no"],)
        )
    return row


def review_order(
    user: dict[str, Any],
    order_id: int,
    action: str,
    reason: str = "",
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "orders")
    aliases = {
        "通过": "通过", "审核通过": "通过", "approve": "通过",
        "驳回": "驳回", "reject": "驳回",
        "取消": "取消", "cancel": "取消",
    }
    action = aliases.get(action)
    if not action:
        raise ServiceError("审核动作不合法")
    if action in ("驳回", "取消") and not reason.strip():
        raise ServiceError("驳回或取消订单必须填写原因", 422)
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM ord_order WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise ServiceError("订单不存在", 404)
        order = dict(row)
        if action == "通过" and order["status"] != "待审核":
            raise ServiceError("只有待审核订单可以通过审核", 409)
        if action in ("驳回", "取消") and order["status"] not in ("待审核", "异常处理中"):
            raise ServiceError("当前状态不允许驳回或取消", 409)
        status = {"通过": "已审核", "驳回": "异常处理中", "取消": "已取消"}[action]
        conn.execute(
            "UPDATE ord_order SET status=?, review_note=?, updated_at=? WHERE id=?",
            (status, reason.strip(), db.now_text(), order_id),
        )
        _history(conn, order["order_no"], order["status"], status, user["username"], "管理端", reason)
        audit(
            user["username"], "订单管理", f"订单{action}", order["order_no"],
            {"from": order["status"], "to": status, "reason": reason}, ip, conn,
        )
    return {"status": status}


def batch_orders(
    user: dict[str, Any],
    order_ids: list[int],
    cutoff_time: str = "",
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "orders")
    if not order_ids:
        raise ServiceError("请选择至少一个已审核订单", 422)
    ids = [as_int(x) for x in order_ids]
    placeholders = ",".join("?" for _ in ids)
    with db.transaction() as conn:
        rows = conn.execute(
            f"SELECT * FROM ord_order WHERE id IN ({placeholders})", ids
        ).fetchall()
        orders = [dict(row) for row in rows]
        if len(orders) != len(set(ids)):
            raise ServiceError("部分订单不存在", 404)
        if user.get("data_scope") == "customer" and any(
            o["customer_id"] != user.get("customer_id") for o in orders
        ):
            raise ServiceError("无权操作其他客户订单", 403)
        if any(o["status"] != "已审核" for o in orders):
            raise ServiceError("仅已审核订单可加入集运批次", 409)
        groups = {(o["customer_id"], o["dest_country"], o["channel_id"], o["warehouse_id"]) for o in orders}
        if len(groups) != 1:
            raise ServiceError("选中的订单必须属于同一客户、目的国、渠道与仓库", 422)
        customer_id, country, channel_id, warehouse_id = next(iter(groups))
        if not channel_id:
            context, issues = validate_order_payload(
                {
                    "customer_id": customer_id,
                    "consignee_id": orders[0]["consignee_id"],
                    "dest_country": country,
                    "items": [{"sku": "CHECK", "qty": 1, "declared_price": 0, "hs_code": "123456", "declared_name": "CHECK"}],
                },
                user,
                conn,
            )
            raise ServiceError("订单未配置有效渠道", 422, issues)
        date_prefix = datetime.now(db.BJ_TZ).strftime("%Y%m%d")
        batch_no = next_serial(conn, "ord_batch", "batch_no", "JTB" + date_prefix, 4)
        cutoff = cutoff_time or (db.today_text() + " 18:00:00")
        cur = conn.execute(
            """
            INSERT INTO ord_batch
            (batch_no, customer_id, dest_country, channel_id, cutoff_time,
             package_count, status, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, '待作业', ?, ?)
            """,
            (batch_no, customer_id, country, channel_id, cutoff, len(orders), user["username"], db.now_text()),
        )
        batch_id = int(cur.lastrowid)
        package_numbers = []
        for order in orders:
            package_no = next_serial(
                conn, "wms_package", "package_no", "CB" + date_prefix, 4
            )
            conn.execute(
                """
                INSERT INTO wms_package
                (package_no, order_id, batch_id, warehouse_id, status, created_at)
                VALUES (?, ?, ?, ?, '待收货', ?)
                """,
                (package_no, order["id"], batch_id, warehouse_id, db.now_text()),
            )
            conn.execute(
                """
                INSERT INTO wms_package_event
                (package_no, from_status, to_status, operator, device, detail, created_at)
                VALUES (?, '', '待收货', ?, '系统', ?, ?)
                """,
                (package_no, user["username"], f"由订单 {order['order_no']} 生成", db.now_text()),
            )
            _set_order_status(conn, order, "已集运", user["username"], batch_no, "集运组批")
            package_numbers.append(package_no)
        audit(
            user["username"], "订单管理", "集运组批", batch_no,
            {"orders": [o["order_no"] for o in orders], "packages": package_numbers}, ip, conn,
        )
    return {
        "batch_no": batch_no,
        "batch_id": batch_id,
        "package_count": len(package_numbers),
        "package_numbers": package_numbers,
    }


ORDER_CSV_FIELDS = [
    "platform_code", "platform_order_no", "customer_code", "consignee_id",
    "dest_country", "channel_code", "sku", "qty", "declared_price",
    "declared_name", "hs_code",
]


def import_orders_csv(
    user: dict[str, Any],
    csv_text: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "orders")
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    if not reader.fieldnames or any(name not in reader.fieldnames for name in ORDER_CSV_FIELDS):
        raise ServiceError("CSV 表头不完整，请使用系统提供的模板", 422)
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    row_errors = []
    for line_no, row in enumerate(reader, 2):
        try:
            key = (row["platform_code"].strip(), row["platform_order_no"].strip())
            if not all(key):
                raise ServiceError("平台代码和平台订单号不能为空")
            if key not in grouped:
                customer = db.query_one(
                    "SELECT id FROM base_customer WHERE code=? AND status='启用'",
                    (row["customer_code"].strip(),),
                )
                channel = db.query_one(
                    "SELECT id FROM base_channel WHERE code=? AND status='启用'",
                    (row["channel_code"].strip(),),
                ) if row["channel_code"].strip() else None
                grouped[key] = {
                    "platform_code": key[0],
                    "platform_order_no": key[1],
                    "customer_id": customer["id"] if customer else None,
                    "consignee_id": row["consignee_id"].strip(),
                    "dest_country": row["dest_country"].strip(),
                    "channel_id": channel["id"] if channel else None,
                    "source": "文件导入",
                    "items": [],
                }
            grouped[key]["items"].append(
                {
                    "sku": row["sku"].strip(),
                    "qty": row["qty"].strip(),
                    "declared_price": row["declared_price"].strip(),
                    "declared_name": row["declared_name"].strip(),
                    "hs_code": row["hs_code"].strip(),
                }
            )
        except Exception as exc:
            row_errors.append({"line": line_no, "error": str(exc)})
    successes, failures = [], []
    for order in grouped.values():
        try:
            result = create_order(user, order, ip)
            successes.append(result)
        except (ServiceError, sqlite3.IntegrityError) as exc:
            message = exc.message if isinstance(exc, ServiceError) else "客户或渠道数据不合法，无法生成订单"
            failures.append(
                {"platform_order_no": order["platform_order_no"], "error": message}
            )
    audit(
        user["username"], "订单管理", "批量导入",
        f"{len(successes)}/{len(successes) + len(failures)}", failures, ip,
    )
    return {
        "success_count": len(successes),
        "failure_count": len(failures) + len(row_errors),
        "successes": successes,
        "failures": failures + row_errors,
    }


def export_orders_csv(user: dict[str, Any], ip: str = "") -> str:
    result = list_orders(user, page=1, page_size=200)
    output = io.StringIO()
    fields = [
        "order_no", "customer_name", "consignee_name", "dest_country", "status",
        "declared_total", "batch_no", "package_no", "waybill_no", "created_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in result["items"]:
        writer.writerow(row)
    audit(user["username"], "订单管理", "导出订单", str(len(result["items"])), "CSV", ip)
    return "\ufeff" + output.getvalue()


def list_packages(
    user: dict[str, Any],
    keyword: str = "",
    status: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "warehouse")
    where, params = ["1=1"], []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(package_no LIKE ? OR order_no LIKE ? OR customer_name LIKE ? OR waybill_no LIKE ?)")
        params.extend([like] * 4)
    if status:
        where.append("status=?")
        params.append(status)
    if user.get("data_scope") == "customer":
        where.append("customer_id=?")
        params.append(user.get("customer_id"))
    return {
        "items": db.query(
            "SELECT * FROM v_package_summary WHERE " + " AND ".join(where)
            + " ORDER BY id DESC LIMIT 300",
            params,
        )
    }


def _round_weight(value: float, rule: str) -> float:
    number = Decimal(str(value))
    if rule == "ceil_0.1":
        result = (number / Decimal("0.1")).to_integral_value(rounding=ROUND_CEILING) * Decimal("0.1")
    elif rule == "round_0.5":
        result = (number / Decimal("0.5")).to_integral_value(rounding=ROUND_HALF_UP) * Decimal("0.5")
    else:
        result = (number / Decimal("0.5")).to_integral_value(rounding=ROUND_CEILING) * Decimal("0.5")
    return float(result)


def calculate_chargeable_weight(
    actual_weight: float,
    length: float,
    width: float,
    height: float,
    volume_factor: float,
    rounding_rule: str,
    min_chargeable: float,
) -> dict[str, float]:
    volume = max(0, length) * max(0, width) * max(0, height)
    volume_weight = volume / volume_factor if volume_factor > 0 else 0
    base = max(actual_weight, volume_weight)
    rounded = _round_weight(base, rounding_rule)
    return {
        "volume": round(volume, 3),
        "volume_weight": round(volume_weight, 3),
        "raw_chargeable": round(base, 3),
        "chargeable_weight": round(max(rounded, min_chargeable), 3),
    }


def package_action(
    user: dict[str, Any],
    package_no: str,
    action: str,
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "warehouse")
    action = {
        "收货": "receive", "receive": "receive",
        "称重": "measure", "measure": "measure",
        "上架": "stock", "stock": "stock",
        "拣货": "pick", "pick": "pick",
        "打包": "pack", "pack": "pack",
        "出库": "outbound", "outbound": "outbound",
    }.get(action, action)
    allowed = {
        "receive": ("待收货", "已收货"),
        "measure": ("已收货", "已称重量方"),
        "stock": ("已称重量方", "已上架"),
        "pick": ("已上架", "拣货中"),
        "pack": ("拣货中", "已打包"),
        "outbound": ("已打包", "已出库"),
    }
    if action not in allowed:
        raise ServiceError("不支持的仓储动作")
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT p.*, o.order_no, o.channel_id, o.customer_id, o.status AS order_status "
            "FROM wms_package p JOIN ord_order o ON o.id=p.order_id WHERE p.package_no=?",
            (package_no,),
        ).fetchone()
        if not row:
            raise ServiceError("包裹不存在", 404)
        package = dict(row)
        if user.get("data_scope") == "customer" and package["customer_id"] != user.get("customer_id"):
            raise ServiceError("无权操作其他客户包裹", 403)
        required_from, to_status = allowed[action]
        if package["status"] != required_from:
            raise ServiceError(f"包裹当前状态为「{package['status']}」，不能执行该操作", 409)
        detail = ""
        if action == "measure":
            weight = as_float(data.get("actual_weight"))
            length = as_float(data.get("length_cm"))
            width = as_float(data.get("width_cm"))
            height = as_float(data.get("height_cm"))
            if weight <= 0 or min(length, width, height) <= 0:
                raise ServiceError("实际重量和长宽高必须大于 0", 422)
            channel = conn.execute(
                "SELECT * FROM base_channel WHERE id=?", (package["channel_id"],)
            ).fetchone()
            if not channel:
                raise ServiceError("包裹未配置渠道")
            metrics = calculate_chargeable_weight(
                weight, length, width, height, channel["volume_factor"],
                channel["rounding_rule"], channel["min_chargeable"],
            )
            conn.execute(
                """
                UPDATE wms_package SET actual_weight=?, length_cm=?, width_cm=?,
                       height_cm=?, volume_cm3=?, chargeable_weight=?,
                       status=?, measured_at=? WHERE id=?
                """,
                (
                    weight, length, width, height, metrics["volume"],
                    metrics["chargeable_weight"], to_status, db.now_text(), package["id"],
                ),
            )
            detail = (
                f"实际重 {weight:.3f} kg，体积重 {metrics['volume_weight']:.3f} kg，"
                f"计费重 {metrics['chargeable_weight']:.3f} kg"
            )
        elif action == "stock":
            location = str(data.get("location_code") or "").strip()
            require(data, "location_code")
            location_row = conn.execute(
                "SELECT * FROM base_location WHERE warehouse_id=? AND code=? AND status<>'停用'",
                (package["warehouse_id"], location),
            ).fetchone()
            if not location_row:
                raise ServiceError("库位不存在或已停用", 422)
            item_rows = conn.execute(
                "SELECT i.sku, i.qty FROM ord_order_item i WHERE i.order_id=(SELECT order_id FROM wms_package WHERE id=?)",
                (package["id"],),
            ).fetchall()
            for item in item_rows:
                conn.execute(
                    """
                    INSERT INTO wms_stock(warehouse_id, location_code, sku, quantity, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(warehouse_id, location_code, sku)
                    DO UPDATE SET quantity=quantity+excluded.quantity, updated_at=excluded.updated_at
                    """,
                    (package["warehouse_id"], location, item["sku"], item["qty"], db.now_text()),
                )
            conn.execute("UPDATE base_location SET status='占用' WHERE id=?", (location_row["id"],))
            conn.execute(
                "UPDATE wms_package SET location_code=?, status=?, stocked_at=? WHERE id=?",
                (location, to_status, db.now_text(), package["id"]),
            )
            detail = f"上架库位 {location}"
        elif action == "pack":
            item_rows = conn.execute(
                "SELECT i.sku, i.qty FROM ord_order_item i WHERE i.order_id=?",
                (package["order_id"],),
            ).fetchall()
            for item in item_rows:
                stock = conn.execute(
                    "SELECT * FROM wms_stock WHERE warehouse_id=? AND location_code=? AND sku=?",
                    (package["warehouse_id"], package["location_code"], item["sku"]),
                ).fetchone()
                if not stock or stock["quantity"] < item["qty"]:
                    raise ServiceError(f"库存不足：{item['sku']}", 409)
                conn.execute(
                    "UPDATE wms_stock SET quantity=quantity-?, updated_at=? WHERE id=?",
                    (item["qty"], db.now_text(), stock["id"]),
                )
            conn.execute(
                "UPDATE wms_package SET status=?, packed_at=? WHERE id=?",
                (to_status, db.now_text(), package["id"]),
            )
            detail = "扫码校验完成，打包确认"
        elif action == "outbound":
            handover_person = str(data.get("handover_person") or user["display_name"]).strip()
            conn.execute(
                "UPDATE wms_package SET status=?, outbound_at=?, handover_person=? WHERE id=?",
                (to_status, db.now_text(), handover_person, package["id"]),
            )
            detail = f"出库交接人：{handover_person}"
        elif action == "receive":
            conn.execute(
                "UPDATE wms_package SET status=?, received_at=? WHERE id=?",
                (to_status, db.now_text(), package["id"]),
            )
            detail = "扫码收货完成"
        elif action == "pick":
            conn.execute(
                "UPDATE wms_package SET status=? WHERE id=?",
                (to_status, package["id"]),
            )
            detail = "已生成拣货任务"
        else:
            raise ServiceError("仓储动作处理失败")
        conn.execute(
            """
            INSERT INTO wms_package_event
            (package_no, from_status, to_status, operator, device, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                package_no, required_from, to_status, user["username"],
                data.get("device") or ("电子秤" if action == "measure" else "扫码枪"),
                detail, db.now_text(),
            ),
        )
        order = conn.execute("SELECT * FROM ord_order WHERE id=?", (package["order_id"],)).fetchone()
        order = dict(order)
        new_order_status = "已出库" if action == "outbound" else "作业中"
        _set_order_status(conn, order, new_order_status, user["username"], package_no, "仓储作业")
        if action == "receive":
            conn.execute("UPDATE ord_batch SET status='作业中' WHERE id=?", (package["batch_id"],))
        if action == "outbound":
            pending = conn.execute(
                "SELECT COUNT(*) AS n FROM wms_package WHERE batch_id=? AND status<>'已出库'",
                (package["batch_id"],),
            ).fetchone()["n"]
            if pending == 0:
                conn.execute("UPDATE ord_batch SET status='已出库' WHERE id=?", (package["batch_id"],))
        audit(
            user["username"], "仓储作业", f"包裹{to_status}", package_no,
            {"from": required_from, "to": to_status, "detail": detail}, ip, conn,
        )
    return {"package_no": package_no, "status": to_status, "detail": detail}


def create_handover(
    user: dict[str, Any], batch_id: int, handover_person: str, ip: str = ""
) -> dict[str, Any]:
    ensure_permission(user, "warehouse")
    require({"handover_person": handover_person}, "handover_person")
    with db.transaction() as conn:
        batch = conn.execute(
            "SELECT b.*, c.carrier_name FROM ord_batch b "
            "JOIN base_channel c ON c.id=b.channel_id WHERE b.id=?",
            (batch_id,),
        ).fetchone()
        if not batch:
            raise ServiceError("批次不存在", 404)
        packages = conn.execute(
            "SELECT package_no FROM wms_package WHERE batch_id=? AND status='已出库'",
            (batch_id,),
        ).fetchall()
        if not packages:
            raise ServiceError("该批次没有可交接的已出库包裹", 409)
        prefix = "JJ" + datetime.now(db.BJ_TZ).strftime("%Y%m%d")
        handover_no = next_serial(conn, "wms_handover", "handover_no", prefix, 4)
        conn.execute(
            """
            INSERT INTO wms_handover
            (handover_no, batch_id, package_count, handover_person,
             carrier_name, created_by, signed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                handover_no, batch_id, len(packages), handover_person.strip(),
                batch["carrier_name"], user["username"], db.now_text(),
            ),
        )
        audit(
            user["username"], "仓储作业", "出库交接", handover_no,
            {"batch": batch["batch_no"], "packages": [p["package_no"] for p in packages]}, ip, conn,
        )
    return {
        "handover_no": handover_no,
        "package_count": len(packages),
        "package_numbers": [p["package_no"] for p in packages],
    }


def list_inventory(user: dict[str, Any], keyword: str = "") -> dict[str, Any]:
    ensure_permission(user, "warehouse")
    where, params = " WHERE 1=1", []
    if keyword.strip():
        where += " AND (sku LIKE ? OR location_code LIKE ?)"
        params = [f"%{keyword.strip()}%"] * 2
    return {
        "items": db.query(
            "SELECT * FROM wms_stock" + where + " ORDER BY updated_at DESC LIMIT 300",
            params,
        )
    }


def _load_rate_context(conn, customer_id: int, channel_id: int, country: str):
    rate = conn.execute(
        """
        SELECT r.*, c.code AS channel_code, c.name AS channel_name,
               c.volume_factor, c.transit_days, c.on_time_rate,
               c.min_weight AS channel_min_weight, c.max_weight AS channel_max_weight
          FROM base_rate r JOIN base_channel c ON c.id=r.channel_id
         WHERE r.channel_id=? AND r.country=? AND r.status='启用'
           AND r.effective_date<=? AND c.status='启用'
         ORDER BY r.effective_date DESC LIMIT 1
        """,
        (channel_id, country.upper(), db.today_text()),
    ).fetchone()
    if not rate:
        return None
    result = dict(rate)
    customer = conn.execute(
        "SELECT * FROM base_customer WHERE id=?", (customer_id,)
    ).fetchone()
    result["customer_discount"] = float(customer["discount_rate"]) if customer else 1
    return result


def _quote_rate(
    rate: dict[str, Any],
    actual_weight: float,
    length: float,
    width: float,
    height: float,
    remote: bool = False,
) -> dict[str, Any]:
    metrics = calculate_chargeable_weight(
        actual_weight, length, width, height, rate["volume_factor"],
        rate["rounding_rule"], max(rate["min_chargeable"], rate["channel_min_weight"]),
    )
    weight = metrics["chargeable_weight"]
    excess = max(weight - rate["first_weight"], 0)
    additional_units = math.ceil(excess / rate["add_step"] - 1e-9)
    freight = rate["first_price"] + additional_units * rate["add_price"]
    discount = rate["discount_rate"] * rate["customer_discount"]
    freight = round(freight * discount, 2)
    fuel = round(freight * rate["fuel_rate"], 2)
    remote_fee = float(rate["remote_fee"]) if remote else 0
    overweight = float(rate["overweight_fee"]) if actual_weight > rate["channel_max_weight"] else 0
    total = round(freight + fuel + remote_fee + overweight, 2)
    cost = round(freight * 0.82 + fuel * 0.75, 2)
    return {
        "channel_id": rate["channel_id"],
        "channel_code": rate["channel_code"],
        "channel_name": rate["channel_name"],
        "transit_days": rate["transit_days"],
        "on_time_rate": rate["on_time_rate"],
        "actual_weight": round(actual_weight, 3),
        "volume_weight": metrics["volume_weight"],
        "chargeable_weight": weight,
        "first_weight_price": rate["first_price"],
        "additional_units": additional_units,
        "freight": freight,
        "fuel_surcharge": fuel,
        "remote_surcharge": round(remote_fee, 2),
        "overweight_surcharge": round(overweight, 2),
        "total_amount": total,
        "estimated_cost": cost,
    }


def quote_channels(
    user: dict[str, Any],
    data: dict[str, Any],
    conn=None,
) -> dict[str, Any]:
    ensure_permission(user, "transport")
    close = conn is None
    conn = conn or db.connect()
    try:
        package_no = str(data.get("package_no") or "").strip()
        if package_no:
            package = dict(conn.execute(
                "SELECT p.*, o.customer_id, o.dest_country FROM wms_package p "
                "JOIN ord_order o ON o.id=p.order_id WHERE p.package_no=?",
                (package_no,),
            ).fetchone() or {})
            if not package:
                raise ServiceError("包裹不存在", 404)
            if user.get("data_scope") == "customer" and package["customer_id"] != user.get("customer_id"):
                raise ServiceError("无权访问其他客户包裹", 403)
            customer_id = package["customer_id"]
            country = package["dest_country"]
            actual_weight = float(package["actual_weight"] or data.get("actual_weight") or 0)
            length = float(package["length_cm"] or data.get("length_cm") or 0)
            width = float(package["width_cm"] or data.get("width_cm") or 0)
            height = float(package["height_cm"] or data.get("height_cm") or 0)
        else:
            customer_id = customer_scope_id(user, data.get("customer_id"))
            country = str(data.get("dest_country") or "").upper()
            actual_weight = as_float(data.get("actual_weight"))
            length = as_float(data.get("length_cm"))
            width = as_float(data.get("width_cm"))
            height = as_float(data.get("height_cm"))
        if not customer_id or not re.fullmatch(r"[A-Z]{2}", country):
            raise ServiceError("客户与目的国不能为空")
        if actual_weight <= 0 or min(length, width, height) <= 0:
            raise ServiceError("实际重量和长宽高必须大于 0")
        channels = conn.execute(
            "SELECT id FROM base_channel WHERE status='启用' AND (',' || countries || ',') LIKE ? ORDER BY id",
            (f"%,{country},%",),
        ).fetchall()
        candidates = []
        for channel in channels:
            rate = _load_rate_context(conn, customer_id, channel["id"], country)
            if not rate:
                continue
            quote = _quote_rate(
                rate, actual_weight, length, width, height,
                bool(data.get("remote")),
            )
            candidates.append(quote)
        if not candidates:
            raise ServiceError(f"目的国 {country} 暂无可用运价", 422)
        min_freight = min(x["freight"] for x in candidates)
        max_freight = max(x["freight"] for x in candidates)
        min_days = min(x["transit_days"] for x in candidates)
        max_days = max(x["transit_days"] for x in candidates)
        for item in candidates:
            freight_score = 1.0 if max_freight == min_freight else 1 - (
                (item["freight"] - min_freight) / (max_freight - min_freight)
            )
            time_score = 1.0 if max_days == min_days else 1 - (
                (item["transit_days"] - min_days) / (max_days - min_days)
            )
            item["freight_score"] = round(freight_score, 4)
            item["time_score"] = round(time_score, 4)
            item["stability_score"] = round(item["on_time_rate"], 4)
            item["overall_score"] = round(
                0.5 * freight_score + 0.3 * time_score + 0.2 * item["on_time_rate"], 4
            )
        mode = data.get("mode") or "综合评分"
        if mode in ("运费优先", "freight"):
            candidates.sort(key=lambda x: (x["freight"], x["transit_days"]))
        elif mode in ("时效优先", "time"):
            candidates.sort(key=lambda x: (x["transit_days"], x["freight"]))
        else:
            candidates.sort(key=lambda x: x["overall_score"], reverse=True)
        for item in candidates:
            item["recommended"] = item is candidates[0]
        return {
            "country": country,
            "candidates": candidates,
            "recommended_channel": candidates[0]["channel_code"],
            "strategy": mode,
        }
    finally:
        if close:
            conn.close()


def create_waybill(
    user: dict[str, Any],
    package_no: str,
    channel_id: int,
    data: dict[str, Any] | None = None,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "transport")
    data = data or {}
    with db.transaction() as conn:
        package = conn.execute(
            """
            SELECT p.*, o.customer_id, o.status AS order_status, o.order_no
              FROM wms_package p JOIN ord_order o ON o.id=p.order_id
             WHERE p.package_no=?
            """,
            (package_no,),
        ).fetchone()
        if not package:
            raise ServiceError("包裹不存在", 404)
        package = dict(package)
        if user.get("data_scope") == "customer" and package["customer_id"] != user.get("customer_id"):
            raise ServiceError("无权操作其他客户包裹", 403)
        if package["status"] != "已出库":
            raise ServiceError("仅已出库包裹可生成运单", 409)
        if conn.execute(
            "SELECT 1 FROM tms_waybill WHERE package_no=?", (package_no,)
        ).fetchone():
            raise ServiceError("该包裹已生成运单，请勿重复提交", 409)
        channel = conn.execute(
            "SELECT * FROM base_channel WHERE id=? AND status='启用'", (channel_id,)
        ).fetchone()
        if not channel:
            raise ServiceError("承运渠道不存在或已停用", 422)
        prefix = f"{channel['carrier_code']}{datetime.now(db.BJ_TZ):%Y%m%d}"
        waybill_no = next_serial(conn, "tms_waybill", "waybill_no", prefix, 6)
        carrier_no = "MOCK-" + waybill_no
        label_path = f"/api/waybills/{waybill_no}/label"
        conn.execute(
            """
            INSERT INTO tms_waybill
            (waybill_no, package_no, carrier_no, channel_id, label_path,
             status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, '已生成', ?, ?)
            """,
            (waybill_no, package_no, carrier_no, channel_id, label_path, db.now_text(), db.now_text()),
        )
        conn.execute("UPDATE ord_order SET channel_id=? WHERE id=?", (channel_id, package["order_id"]))
        order = conn.execute("SELECT * FROM ord_order WHERE id=?", (package["order_id"],)).fetchone()
        _set_order_status(conn, dict(order), "已交运", user["username"], waybill_no, "承运商接口")
        interface_log(
            "EI-02", "发送/接收", waybill_no,
            {"package_no": package_no, "channel_id": channel_id},
            {"carrier_no": carrier_no, "label_path": label_path},
            conn=conn,
        )
        audit(
            user["username"], "国际运输", "运单生成", waybill_no,
            {"package_no": package_no, "channel": channel["code"]}, ip, conn,
        )
    return {
        "waybill_no": waybill_no,
        "carrier_no": carrier_no,
        "label_path": label_path,
        "status": "已生成",
        "message": "已通过模拟承运商适配器取号；未配置生产账号时使用本地沙箱数据。",
    }


def print_waybill(
    user: dict[str, Any],
    waybill_no: str,
    reason: str = "",
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "transport")
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM tms_waybill WHERE waybill_no=?", (waybill_no,)
        ).fetchone()
        if not row:
            raise ServiceError("运单不存在", 404)
        count = int(row["printed_count"]) + 1
        print_type = "首次打印" if count == 1 else "补打"
        if count > 1 and not reason.strip():
            raise ServiceError("补打面单必须填写原因", 422)
        status = "已打印" if row["status"] == "已生成" else row["status"]
        conn.execute(
            "UPDATE tms_waybill SET printed_count=?, status=?, updated_at=? WHERE waybill_no=?",
            (count, status, db.now_text(), waybill_no),
        )
        conn.execute(
            """
            INSERT INTO tms_print_log(waybill_no, print_type, reason, operator, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (waybill_no, print_type, reason.strip(), user["username"], db.now_text()),
        )
        interface_log(
            "EI-10", "发送", waybill_no,
            {"print_type": print_type, "reason": reason},
            {"printed_count": count},
            conn=conn,
        )
        audit(
            user["username"], "国际运输", print_type, waybill_no,
            {"printed_count": count, "reason": reason}, ip, conn,
        )
    return {"printed_count": count, "print_type": print_type, "status": status}


def get_label(user: dict[str, Any], waybill_no: str) -> dict[str, Any]:
    ensure_permission(user, "transport")
    row = db.query_one(
        """
        SELECT w.*, p.package_no, p.actual_weight, p.chargeable_weight,
               o.order_no, o.customer_id, o.dest_country,
               c.name AS customer_name, co.name AS channel_name,
               cs.name AS consignee_name, cs.phone, cs.address, cs.city,
               cs.state, cs.postcode, cs.country
          FROM tms_waybill w
          JOIN wms_package p ON p.package_no=w.package_no
          JOIN ord_order o ON o.id=p.order_id
          JOIN base_customer c ON c.id=o.customer_id
          JOIN base_channel co ON co.id=w.channel_id
          JOIN base_consignee cs ON cs.id=o.consignee_id
         WHERE w.waybill_no=?
        """,
        (waybill_no,),
    )
    if not row:
        raise ServiceError("运单不存在", 404)
    if user.get("data_scope") == "customer" and row["customer_id"] != user.get("customer_id"):
        raise ServiceError("无权查看其他客户面单", 403)
    return row


def normalize_track_node(raw: str) -> str:
    text = raw.strip()
    if text in TRACK_NODES:
        return text
    mappings = [
        ("派送失败", "派送失败"), ("签收", "已签收"), ("退回", "退回"),
        ("丢失", "丢失"), ("派送", "派送中"), ("清关", "清关中"),
        ("到达", "到达目的国"), ("干线", "干线运输"), ("运输", "干线运输"),
        ("上网", "已上网"), ("揽收", "已揽收"),
    ]
    for keyword, node in mappings:
        if keyword in text:
            return node
    return text or "未知"


def add_track(
    user: dict[str, Any],
    waybill_no: str,
    node_code: str,
    node_time: str,
    raw_desc: str = "",
    source: str = "承运商接口",
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "tracking")
    require({"node_code": node_code}, "node_code")
    node = normalize_track_node(node_code)
    if node not in TRACK_NODES:
        raise ServiceError("未知的轨迹节点，请使用标准节点编码", 422)
    timestamp = node_time or db.now_text()
    try:
        datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ServiceError("轨迹时间格式应为 yyyy-MM-dd HH:mm:ss", 422) from exc
    with db.transaction() as conn:
        waybill = conn.execute(
            "SELECT * FROM tms_waybill WHERE waybill_no=?", (waybill_no,)
        ).fetchone()
        if not waybill:
            raise ServiceError("运单不存在", 404)
        try:
            conn.execute(
                """
                INSERT INTO tms_track
                (waybill_no, node_code, node_time, raw_desc, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (waybill_no, node, timestamp, raw_desc or node, source, db.now_text()),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc):
                return {"duplicate": True, "node_code": node, "node_time": timestamp}
            raise
        status_map = {
            "已揽收": "已揽收", "已上网": "已上网", "干线运输": "已上网",
            "到达目的国": "已上网", "清关中": "已上网", "派送中": "派送中",
            "已签收": "已签收", "退回": "退回", "丢失": "丢失",
        }
        waybill_status = status_map.get(node, waybill["status"])
        if node == "派送失败":
            waybill_status = waybill["status"]
        conn.execute(
            "UPDATE tms_waybill SET status=?, updated_at=? WHERE waybill_no=?",
            (waybill_status, db.now_text(), waybill_no),
        )
        if node in ("已签收", "退回", "丢失"):
            package = conn.execute(
                "SELECT p.*, o.id AS oid FROM wms_package p JOIN ord_order o ON o.id=p.order_id "
                "WHERE p.package_no=?", (waybill["package_no"],)
            ).fetchone()
            if package:
                order = conn.execute("SELECT * FROM ord_order WHERE id=?", (package["oid"],)).fetchone()
                order_status = "已签收" if node == "已签收" else "异常处理中"
                _set_order_status(conn, dict(order), order_status, user["username"], node, "承运商轨迹")
        elif node in ("已揽收", "已上网", "干线运输", "到达目的国", "清关中", "派送中"):
            package = conn.execute(
                "SELECT order_id FROM wms_package WHERE package_no=?", (waybill["package_no"],)
            ).fetchone()
            if package:
                order = conn.execute("SELECT * FROM ord_order WHERE id=?", (package["order_id"],)).fetchone()
                _set_order_status(conn, dict(order), "运输中", user["username"], node, "承运商轨迹")
        audit(
            user["username"], "轨迹跟踪", "新增轨迹", waybill_no,
            {"node": node, "node_time": timestamp}, ip, conn,
        )
    return {"duplicate": False, "node_code": node, "node_time": timestamp}


def sync_track(
    user: dict[str, Any],
    waybill_no: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "tracking")
    waybill = db.query_one("SELECT * FROM tms_waybill WHERE waybill_no=?", (waybill_no,))
    if not waybill:
        raise ServiceError("运单不存在", 404)
    next_node = {
        "已生成": ("已揽收", "模拟承运商接口：包裹已揽收"),
        "已打印": ("已揽收", "模拟承运商接口：包裹已揽收"),
        "已揽收": ("已上网", "模拟承运商接口：包裹已上网"),
        "已上网": ("干线运输", "模拟承运商接口：干线运输中"),
        "派送中": ("已签收", "模拟承运商接口：收件人已签收"),
        "退回": ("退回", "模拟承运商接口：退回节点重复"),
        "丢失": ("丢失", "模拟承运商接口：丢失节点重复"),
        "已签收": ("已签收", "模拟承运商接口：签收节点重复"),
    }.get(waybill["status"])
    if not next_node:
        raise ServiceError("当前运单状态无可同步的下一节点", 409)
    result = add_track(
        user, waybill_no, next_node[0], db.now_text(), next_node[1], "模拟承运商", ip
    )
    interface_log(
        "EI-03", "接收", waybill_no,
        {"waybill_no": waybill_no},
        result,
    )
    return result


def get_tracking(user: dict[str, Any], waybill_no: str) -> dict[str, Any]:
    ensure_permission(user, "tracking")
    row = db.query_one(
        """
        SELECT w.*, o.customer_id, o.order_no, c.name AS customer_name,
               ch.name AS channel_name
          FROM tms_waybill w JOIN wms_package p ON p.package_no=w.package_no
          JOIN ord_order o ON o.id=p.order_id
          JOIN base_customer c ON c.id=o.customer_id
          JOIN base_channel ch ON ch.id=w.channel_id
         WHERE w.waybill_no=?
        """,
        (waybill_no,),
    )
    if not row:
        raise ServiceError("运单不存在", 404)
    if user.get("data_scope") == "customer" and row["customer_id"] != user.get("customer_id"):
        raise ServiceError("无权查询其他客户轨迹", 403)
    row["tracks"] = db.query(
        "SELECT * FROM tms_track WHERE waybill_no=? ORDER BY node_time DESC, id DESC",
        (waybill_no,),
    )
    return row


def list_tracking(user: dict[str, Any], keyword: str = "") -> dict[str, Any]:
    ensure_permission(user, "tracking")
    where, params = ["1=1"], []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(w.waybill_no LIKE ? OR o.order_no LIKE ? OR c.name LIKE ?)")
        params.extend([like] * 3)
    if user.get("data_scope") == "customer":
        where.append("o.customer_id=?")
        params.append(user.get("customer_id"))
    return {
        "items": db.query(
            """
            SELECT w.*, o.order_no, c.name AS customer_name, ch.name AS channel_name,
                   (SELECT node_code FROM tms_track t WHERE t.waybill_no=w.waybill_no
                    ORDER BY node_time DESC, id DESC LIMIT 1) AS latest_node,
                   (SELECT node_time FROM tms_track t WHERE t.waybill_no=w.waybill_no
                    ORDER BY node_time DESC, id DESC LIMIT 1) AS latest_time
              FROM tms_waybill w
              JOIN wms_package p ON p.package_no=w.package_no
              JOIN ord_order o ON o.id=p.order_id
              JOIN base_customer c ON c.id=o.customer_id
              JOIN base_channel ch ON ch.id=w.channel_id
             WHERE """
            + " AND ".join(where)
            + " ORDER BY w.id DESC LIMIT 300",
            params,
        )
    }


def detect_exceptions(user: dict[str, Any], ip: str = "") -> dict[str, Any]:
    ensure_permission(user, "tracking")
    unposted_hours = int((db.query_one(
        "SELECT param_value FROM sys_param WHERE param_key='unposted_hours'"
    ) or {"param_value": "48"})["param_value"])
    stale_days = int((db.query_one(
        "SELECT param_value FROM sys_param WHERE param_key='stale_track_days'"
    ) or {"param_value": "7"})["param_value"])
    now = datetime.now(db.BJ_TZ).replace(tzinfo=None)
    findings = []
    created = 0
    with db.transaction() as conn:
        waybills = conn.execute(
            "SELECT * FROM tms_waybill WHERE status NOT IN ('已签收','退回','丢失')"
        ).fetchall()
        for waybill in waybills:
            tracks = conn.execute(
                "SELECT * FROM tms_track WHERE waybill_no=? ORDER BY node_time, id",
                (waybill["waybill_no"],),
            ).fetchall()
            if not tracks:
                continue
            first = tracks[0]
            latest = tracks[-1]
            first_time = datetime.strptime(first["node_time"], "%Y-%m-%d %H:%M:%S")
            latest_time = datetime.strptime(latest["node_time"], "%Y-%m-%d %H:%M:%S")
            reasons = []
            nodes = {track["node_code"] for track in tracks}
            if first["node_code"] == "已揽收" and "已上网" not in nodes:
                if (now - first_time).total_seconds() > unposted_hours * 3600:
                    reasons.append(f"揽收后超过 {unposted_hours} 小时未上网")
            if (now - latest_time).days > stale_days:
                reasons.append(f"超过 {stale_days} 天无新轨迹")
            if "派送失败" in nodes:
                reasons.append("出现派送失败节点")
            if "退回" in nodes and waybill["status"] != "退回":
                reasons.append("出现退回节点")
            if not reasons:
                continue
            existing = conn.execute(
                "SELECT ticket_no FROM cus_ticket WHERE waybill_no=? AND status<>'已关闭'",
                (waybill["waybill_no"],),
            ).fetchone()
            finding = {
                "waybill_no": waybill["waybill_no"],
                "reasons": reasons,
                "ticket_no": existing["ticket_no"] if existing else None,
            }
            findings.append(finding)
            package = conn.execute(
                "SELECT order_id FROM wms_package WHERE package_no=?",
                (waybill["package_no"],),
            ).fetchone()
            if package:
                order = conn.execute("SELECT * FROM ord_order WHERE id=?", (package["order_id"],)).fetchone()
                _set_order_status(
                    conn, dict(order), "异常处理中", user["username"],
                    "；".join(reasons), "异常识别",
                )
            if not existing:
                prefix = "GD" + datetime.now(db.BJ_TZ).strftime("%Y%m%d")
                ticket_no = next_serial(conn, "cus_ticket", "ticket_no", prefix, 4)
                conn.execute(
                    """
                    INSERT INTO cus_ticket
                    (ticket_no, waybill_no, title, description, category, status,
                     assignee, created_by, created_at, updated_at)
                    VALUES (?, ?, ?, ?, '异常识别', '待处理', 'operator', ?, ?, ?)
                    """,
                    (
                        ticket_no, waybill["waybill_no"],
                        "轨迹异常：" + "；".join(reasons),
                        f"运单 {waybill['waybill_no']} 自动识别异常，请客服跟进。",
                        user["username"], db.now_text(), db.now_text(),
                    ),
                )
                finding["ticket_no"] = ticket_no
                created += 1
        audit(
            user["username"], "轨迹跟踪", "异常识别",
            f"{len(findings)} 个异常", {"created_tickets": created}, ip, conn,
        )
    return {"findings": findings, "created_tickets": created}


def list_tickets(user: dict[str, Any], status: str = "") -> dict[str, Any]:
    ensure_permission(user, "tracking")
    where, params = " WHERE 1=1", []
    if status:
        where += " AND status=?"
        params.append(status)
    return {
        "items": db.query(
            "SELECT * FROM cus_ticket" + where + " ORDER BY id DESC LIMIT 300",
            params,
        )
    }


def update_ticket(
    user: dict[str, Any],
    ticket_id: int,
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "tracking")
    status = data.get("status") or "处理中"
    if status not in ("待处理", "处理中", "已关闭"):
        raise ServiceError("工单状态不合法")
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM cus_ticket WHERE id=?", (ticket_id,)).fetchone()
        if not row:
            raise ServiceError("工单不存在", 404)
        conn.execute(
            """
            UPDATE cus_ticket SET status=?, assignee=?, resolution=?, updated_at=?
             WHERE id=?
            """,
            (
                status, data.get("assignee") or row["assignee"],
                data.get("resolution") or row["resolution"],
                db.now_text(), ticket_id,
            ),
        )
        audit(
            user["username"], "客服工单", "更新工单", row["ticket_no"],
            {"from": row["status"], "to": status, "resolution": data.get("resolution", "")},
            ip, conn,
        )
    return {"status": status}


def create_claim(
    user: dict[str, Any],
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "tracking")
    require(data, "waybill_no", "reason")
    amount = as_float(data.get("amount"), 0)
    if amount < 0:
        raise ServiceError("赔付金额不能为负")
    with db.transaction() as conn:
        if not conn.execute(
            "SELECT 1 FROM tms_waybill WHERE waybill_no=?", (data["waybill_no"],)
        ).fetchone():
            raise ServiceError("运单不存在", 404)
        prefix = "LP" + datetime.now(db.BJ_TZ).strftime("%Y%m%d")
        claim_no = next_serial(conn, "cus_claim", "claim_no", prefix, 4)
        conn.execute(
            """
            INSERT INTO cus_claim
            (claim_no, waybill_no, amount, reason, evidence, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                claim_no, data["waybill_no"], amount, data["reason"],
                data.get("evidence", ""), user["username"], db.now_text(), db.now_text(),
            ),
        )
        audit(
            user["username"], "理赔管理", "登记理赔", claim_no,
            {"waybill_no": data["waybill_no"], "amount": amount}, ip, conn,
        )
    return {"claim_no": claim_no, "status": "待处理"}


def list_claims(user: dict[str, Any]) -> dict[str, Any]:
    ensure_permission(user, "tracking")
    return {"items": db.query("SELECT * FROM cus_claim ORDER BY id DESC LIMIT 200")}


def generate_declaration(
    user: dict[str, Any],
    waybill_no: str,
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "customs")
    with db.transaction() as conn:
        info = conn.execute(
            """
            SELECT w.*, p.order_id, o.dest_country, o.declared_total
              FROM tms_waybill w JOIN wms_package p ON p.package_no=w.package_no
              JOIN ord_order o ON o.id=p.order_id WHERE w.waybill_no=?
            """,
            (waybill_no,),
        ).fetchone()
        if not info:
            raise ServiceError("运单不存在", 404)
        existing = conn.execute(
            "SELECT * FROM cus_declaration WHERE waybill_no=?", (waybill_no,)
        ).fetchone()
        if existing:
            return {"declaration_no": existing["declaration_no"], "status": existing["status"], "duplicate": True}
        items = conn.execute(
            "SELECT * FROM ord_order_item WHERE order_id=?", (info["order_id"],)
        ).fetchall()
        issues = []
        for item in items:
            if not HS_PATTERN.match(item["hs_code"] or ""):
                issues.append(f"{item['sku']} HS 编码缺失或格式错误")
            if not item["declared_name"]:
                issues.append(f"{item['sku']} 申报品名缺失")
            if item["declared_price"] < 0 or item["qty"] <= 0:
                issues.append(f"{item['sku']} 申报数量或价值错误")
        if issues:
            raise ServiceError("申报资料校验失败", 422, {"issues": issues})
        prefix = "BG" + datetime.now(db.BJ_TZ).strftime("%Y%m%d")
        declaration_no = next_serial(conn, "cus_declaration", "declaration_no", prefix, 4)
        conn.execute(
            """
            INSERT INTO cus_declaration
            (declaration_no, waybill_no, dest_country, declared_value,
             status, doc_path, created_at, updated_at)
            VALUES (?, ?, ?, ?, '资料已生成', ?, ?, ?)
            """,
            (
                declaration_no, waybill_no, info["dest_country"], info["declared_total"],
                f"/api/declarations/{waybill_no}/document", db.now_text(), db.now_text(),
            ),
        )
        audit(
            user["username"], "清关合规", "生成报关资料", declaration_no,
            {"waybill_no": waybill_no}, ip, conn,
        )
    return {"declaration_no": declaration_no, "status": "资料已生成", "duplicate": False}


def list_declarations(user: dict[str, Any], keyword: str = "") -> dict[str, Any]:
    ensure_permission(user, "customs")
    where, params = ["1=1"], []
    if keyword.strip():
        like = f"%{keyword.strip()}%"
        where.append("(declaration_no LIKE ? OR waybill_no LIKE ?)")
        params.extend([like] * 2)
    if user.get("data_scope") == "customer":
        where.append("o.customer_id=?")
        params.append(user.get("customer_id"))
    return {
        "items": db.query(
            """
            SELECT d.*, o.order_no, c.name AS customer_name
              FROM cus_declaration d
              JOIN tms_waybill w ON w.waybill_no=d.waybill_no
              JOIN wms_package p ON p.package_no=w.package_no
              JOIN ord_order o ON o.id=p.order_id
              JOIN base_customer c ON c.id=o.customer_id
             WHERE """
            + " AND ".join(where)
            + " ORDER BY d.id DESC LIMIT 300",
            params,
        )
    }


def update_declaration(
    user: dict[str, Any],
    declaration_no: str,
    data: dict[str, Any],
    ip: str = "",
) -> dict[str, Any]:
    ensure_permission(user, "customs")
    status = data.get("status")
    if status not in ("资料已生成", "已提交", "查验中", "已放行", "已退单"):
        raise ServiceError("清关状态不合法")
    reason = str(data.get("reject_reason") or "").strip()
    if status == "已退单" and not reason:
        raise ServiceError("退单必须填写原因", 422)
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM cus_declaration WHERE declaration_no=?", (declaration_no,)
        ).fetchone()
        if not row:
            raise ServiceError("清关单不存在", 404)
        conn.execute(
            """
            UPDATE cus_declaration SET status=?, reject_reason=?, attachment=?,
                   updated_at=? WHERE declaration_no=?
            """,
            (status, reason, data.get("attachment", row["attachment"]), db.now_text(), declaration_no),
        )
        if status == "已退单":
            prefix = "GD" + datetime.now(db.BJ_TZ).strftime("%Y%m%d")
            ticket_no = next_serial(conn, "cus_ticket", "ticket_no", prefix, 4)
            conn.execute(
                """
                INSERT INTO cus_ticket
                (ticket_no, waybill_no, title, description, category, status, created_by)
                VALUES (?, ?, '清关退单待处理', ?, '清关退单', '待处理', ?)
                """,
                (ticket_no, row["waybill_no"], reason, user["username"]),
            )
        audit(
            user["username"], "清关合规", "更新清关状态", declaration_no,
            {"from": row["status"], "to": status, "reason": reason}, ip, conn,
        )
    return {"status": status}


def get_declaration_document(user: dict[str, Any], waybill_no: str) -> dict[str, Any]:
    ensure_permission(user, "customs")
    row = db.query_one(
        """
        SELECT d.*, o.order_no, o.customer_id, c.name AS customer_name,
               cs.name AS consignee_name, cs.address, cs.country,
               w.channel_id, ch.name AS channel_name
          FROM cus_declaration d
          JOIN tms_waybill w ON w.waybill_no=d.waybill_no
          JOIN wms_package p ON p.package_no=w.package_no
          JOIN ord_order o ON o.id=p.order_id
          JOIN base_customer c ON c.id=o.customer_id
          JOIN base_consignee cs ON cs.id=o.consignee_id
          JOIN base_channel ch ON ch.id=w.channel_id
         WHERE d.waybill_no=?
        """,
        (waybill_no,),
    )
    if not row:
        raise ServiceError("清关单不存在", 404)
    if user.get("data_scope") == "customer" and row["customer_id"] != user.get("customer_id"):
        raise ServiceError("无权查看其他客户单证", 403)
    row["items"] = db.query(
        "SELECT i.* FROM ord_order_item i WHERE i.order_id=(SELECT id FROM ord_order WHERE order_no=?)",
        (row["order_no"],),
    )
    return row
