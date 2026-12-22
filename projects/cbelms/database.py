# -*- coding: utf-8 -*-
"""CBELMS 数据访问层。

集中管理 SQLite 连接、事务、密码散列与演示数据初始化。业务层只调用
query/execute/transaction，不直接拼装连接代码。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
DB_PATH = Path(os.environ.get("CBELMS_DB_PATH", BASE_DIR / "cbelms.db"))

BJ_TZ = timezone(timedelta(hours=8))
PASSWORD_ITERATIONS = 210_000


def now_text() -> str:
    return datetime.now(BJ_TZ).strftime("%Y-%m-%d %H:%M:%S")


def today_text() -> str:
    return datetime.now(BJ_TZ).strftime("%Y-%m-%d")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def transaction():
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query(sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    conn = connect()
    try:
        return [dict(row) for row in conn.execute(sql, tuple(params)).fetchall()]
    finally:
        conn.close()


def query_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: Iterable[Any] = ()) -> int:
    with transaction() as conn:
        cur = conn.execute(sql, tuple(params))
        return int(cur.lastrowid or 0)


def execute_many(sql: str, rows: Iterable[Iterable[Any]]) -> None:
    with transaction() as conn:
        conn.executemany(sql, rows)


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """PBKDF2-HMAC-SHA256，返回 (hash, salt)，数据库中不保存明文密码。"""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PASSWORD_ITERATIONS
    )
    return digest.hex(), salt


def verify_password(password: str, expected_hash: str, salt: str) -> bool:
    actual, _ = hash_password(password, salt)
    return hmac.compare_digest(actual, expected_hash)


def _insert_user(
    conn: sqlite3.Connection,
    username: str,
    display_name: str,
    password: str,
    department: str,
    position: str,
    role_id: int,
    customer_id: int | None = None,
) -> None:
    pwd_hash, salt = hash_password(password)
    conn.execute(
        """
        INSERT INTO sys_user
        (username, display_name, password_hash, password_salt, department,
         position, role_id, customer_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (username, display_name, pwd_hash, salt, department, position, role_id, customer_id),
    )


def _schema_ready(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='sys_role'"
    ).fetchone()
    if not row:
        return False
    return conn.execute("SELECT COUNT(*) FROM sys_role").fetchone()[0] > 0


def init_db(reset: bool = False) -> None:
    """初始化数据库。reset 仅供测试调用，并明确针对本模块数据库路径。"""
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if not _schema_ready(conn):
            seed(conn)
        conn.commit()
    finally:
        conn.close()


def seed(conn: sqlite3.Connection) -> None:
    """写入脱敏演示数据，覆盖从待审核到已签收的全流程。"""
    roles = [
        (
            "ADMIN",
            "系统管理员",
            "全部菜单、数据与运维权限",
            [
                "dashboard", "orders", "warehouse", "transport", "customs",
                "tracking", "billing", "reports", "base", "system",
            ],
            "all",
        ),
        (
            "OPERATOR",
            "操作主管",
            "订单、仓储、运输与清关操作",
            ["dashboard", "orders", "warehouse", "transport", "customs", "tracking"],
            "all",
        ),
        (
            "FINANCE",
            "财务人员",
            "费用、账单、报表和只读业务查询",
            ["dashboard", "billing", "reports", "orders"],
            "all",
        ),
        (
            "CUSTOMER",
            "客户卖家",
            "仅可访问自己的订单、轨迹和账单",
            ["dashboard", "orders", "tracking", "billing"],
            "customer",
        ),
    ]
    conn.executemany(
        "INSERT INTO sys_role(code, name, description, permissions, data_scope) VALUES (?, ?, ?, ?, ?)",
        [(code, name, desc, json.dumps(perms, ensure_ascii=False), scope)
         for code, name, desc, perms, scope in roles],
    )

    customers = [
        ("CUS-SH-001", "星河跨境（演示）", "CN", "月结", "CNY", 30, 0.95),
        ("CUS-SZ-002", "远航电商（演示）", "CN", "周结", "CNY", 7, 0.98),
        ("CUS-YW-003", "云帆供应链（演示）", "CN", "月结", "USD", 45, 0.92),
    ]
    conn.executemany(
        """
        INSERT INTO base_customer
        (code, name, country, settlement_method, currency, credit_days, discount_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        customers,
    )
    _insert_user(conn, "admin", "系统管理员", "admin123", "信息部", "系统管理员", 1)
    _insert_user(conn, "operator", "王操作", "op123456", "运营部", "操作主管", 2)
    _insert_user(conn, "finance", "陈财务", "fin123456", "财务部", "财务专员", 3)
    _insert_user(conn, "seller01", "星河卖家", "seller123", "外部客户", "卖家", 4, 1)

    consignees = [
        (1, "演示收件人 A", "+00 000 000 0001", "consignee-a@example.test", "US", "CA", "演示城市", "00001", "演示地址 1 号", 1),
        (1, "演示收件人 B", "+00 000 000 0002", "consignee-b@example.test", "FR", "IDF", "演示城市", "00002", "演示地址 2 号", 0),
        (2, "演示收件人 C", "+00 000 000 0003", "consignee-c@example.test", "GB", "ENG", "演示城市", "00003", "演示地址 3 号", 1),
        (2, "演示收件人 D", "+00 000 000 0004", "consignee-d@example.test", "US", "NY", "演示城市", "00004", "演示地址 4 号", 0),
        (3, "演示收件人 E", "+00 000 000 0005", "consignee-e@example.test", "JP", "13", "演示城市", "00005", "演示地址 5 号", 1),
    ]
    conn.executemany(
        """
        INSERT INTO base_consignee
        (customer_id, name, phone, email, country, state, city, postcode, address, is_default)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        consignees,
    )

    goods = [
        ("SKU-EAR-001", "无线蓝牙耳机", "Wireless Earbuds", "ABS", "消费电子", "Aster", 0.18, 35.0, "8518300000", "件", ""),
        ("SKU-BAG-002", "帆布手提包", "Canvas Tote Bag", "棉", "日用百货", "Nord", 0.42, 18.0, "4202920000", "件", ""),
        ("SKU-LED-003", "便携LED灯", "Portable LED Lamp", "铝合金", "照明用品", "Lumi", 0.36, 22.5, "9405420000", "件", ""),
        ("SKU-SPK-004", "桌面蓝牙音箱", "Bluetooth Speaker", "ABS", "消费电子", "Aster", 0.65, 48.0, "8518220000", "件", ""),
        ("SKU-CUP-005", "不锈钢保温杯", "Steel Vacuum Cup", "不锈钢", "餐饮用品", "Nord", 0.30, 16.0, "9617000000", "件", "US"),
    ]
    conn.executemany(
        """
        INSERT INTO base_goods
        (sku, name_cn, name_en, material, usage_desc, brand, unit_weight,
         declared_price, hs_code, unit, restricted_countries)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        goods,
    )

    warehouses = [
        ("WH-SZ-01", "深圳操作中心", "深圳", "深圳市宝安区物流园 A 区", "深圳宝安机场口岸"),
        ("WH-YW-01", "义乌操作中心", "义乌", "义乌市国际商贸城物流园 B 区", "义乌海关"),
    ]
    conn.executemany(
        "INSERT INTO base_warehouse(code, name, city, address, port) VALUES (?, ?, ?, ?, ?)",
        warehouses,
    )
    locations = []
    for warehouse_id in (1, 2):
        for zone in ("A", "B"):
            for row in range(1, 5):
                locations.append((warehouse_id, f"{zone}-{row:02d}", f"{zone}区{row:02d}位"))
    conn.executemany(
        "INSERT INTO base_location(warehouse_id, code, name) VALUES (?, ?, ?)",
        locations,
    )

    channels = [
        ("US-AIR-STD", "YUN", "云翔国际", "美国空运专线", "US", 0, 30, 120, 5000, "ceil_0.5", 0.5, 7, 0.96),
        ("EU-AIR-STD", "YUN", "云翔国际", "欧洲空运专线", "FR,DE,GB,IT,ES", 0, 25, 120, 5000, "ceil_0.5", 0.5, 8, 0.94),
        ("US-SEA-ECO", "OCN", "海联物流", "美国海运专线", "US", 1, 50, 160, 6000, "ceil_0.1", 1.0, 18, 0.91),
        ("JP-AIR-EXP", "SAK", "樱速物流", "日本空运专线", "JP", 0, 20, 100, 5000, "round_0.5", 0.5, 4, 0.98),
    ]
    conn.executemany(
        """
        INSERT INTO base_channel
        (code, carrier_code, carrier_name, name, countries, min_weight,
         max_weight, max_length, volume_factor, rounding_rule,
         min_chargeable, transit_days, on_time_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        channels,
    )

    rates = [
        (1, "US", 0.5, 48, 0.1, 6.0, 0.5, "ceil_0.5", 0.08, 12, 20, "CNY", 0.95, "2026-01-01"),
        (2, "FR", 0.5, 56, 0.1, 7.2, 0.5, "ceil_0.5", 0.08, 16, 20, "CNY", 0.95, "2026-01-01"),
        (2, "GB", 0.5, 52, 0.1, 7.0, 0.5, "ceil_0.5", 0.08, 15, 20, "CNY", 0.95, "2026-01-01"),
        (2, "DE", 0.5, 58, 0.1, 7.5, 0.5, "ceil_0.5", 0.08, 18, 20, "CNY", 0.95, "2026-01-01"),
        (3, "US", 1.0, 32, 0.5, 5.0, 1.0, "ceil_0.1", 0.05, 10, 30, "CNY", 0.90, "2026-01-01"),
        (4, "JP", 0.5, 42, 0.1, 5.5, 0.5, "round_0.5", 0.06, 8, 16, "CNY", 0.97, "2026-01-01"),
    ]
    conn.executemany(
        """
        INSERT INTO base_rate
        (channel_id, country, first_weight, first_price, add_step, add_price,
         min_chargeable, rounding_rule, fuel_rate, remote_fee, overweight_fee,
         currency, discount_rate, effective_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rates,
    )
    conn.executemany(
        "INSERT INTO base_exchange_rate(currency, rate, rate_date, source) VALUES (?, ?, ?, ?)",
        [
            ("USD", 7.12, "2026-11-03", "每日汇率服务"),
            ("EUR", 7.76, "2026-11-03", "每日汇率服务"),
            ("HKD", 0.915, "2026-11-03", "每日汇率服务"),
        ],
    )

    params = [
        ("unposted_hours", "48", "揽收后最长未上网小时数"),
        ("stale_track_days", "7", "轨迹无更新异常阈值（天）"),
        ("weight_deviation_percent", "20", "称重偏差复核阈值"),
        ("page_size", "20", "列表默认分页大小"),
        ("backup_retention_days", "30", "数据库备份保留天数"),
        ("session_timeout_minutes", "120", "登录会话超时分钟数"),
    ]
    conn.executemany(
        "INSERT INTO sys_param(param_key, param_value, description) VALUES (?, ?, ?)",
        params,
    )

    today = datetime.now(BJ_TZ).date()
    base_time = datetime.now(BJ_TZ) - timedelta(days=14)
    order_rows = [
        # status, customer, consignee, country, warehouse, channel, source, order suffix, days_ago
        ("待审核", 1, 1, "US", 1, 1, "客服录入", "001", 0),
        ("已审核", 2, 3, "GB", 1, 2, "文件导入", "002", 1),
        ("已集运", 3, 5, "JP", 1, 4, "平台接口", "003", 2),
        ("作业中", 1, 2, "FR", 2, 2, "客户自助", "004", 3),
        ("已交运", 2, 4, "US", 1, 1, "客服录入", "005", 5),
        ("运输中", 1, 1, "US", 1, 1, "平台接口", "006", 7),
        ("已签收", 2, 3, "GB", 1, 2, "文件导入", "007", 12),
        ("异常处理中", 3, 5, "JP", 1, 4, "平台接口", "008", 1),
    ]
    order_ids: dict[str, int] = {}
    for i, (status, customer_id, consignee_id, country, warehouse_id, channel_id, source, suffix, ago) in enumerate(order_rows, 1):
        order_no = f"CBEO{today:%Y%m%d}{suffix}"
        created = base_time + timedelta(days=14 - ago)
        platform = ("TIKTOK", "AMAZON", "SHOPEE")[i % 3]
        item_price = [35.0, 18.0, 22.5, 48.0, 16.0][i % 5]
        total = round(item_price * (i % 3 + 1), 2)
        validation = "" if status != "异常处理中" else "申报要素缺失：请补充 HS 编码与用途"
        cur = conn.execute(
            """
            INSERT INTO ord_order
            (order_no, platform_code, platform_order_no, customer_id, consignee_id,
             status, dest_country, warehouse_id, channel_id, declared_total,
             validation_message, source, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_no, platform, f"{platform}-DEMO-{i:03d}", customer_id, consignee_id,
                status, country, warehouse_id, channel_id, total, validation,
                source, "seller01" if source == "客户自助" else "operator",
                created.strftime("%Y-%m-%d %H:%M:%S"), created.strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        order_ids[status] = int(cur.lastrowid)
        qty = i % 3 + 1
        sku, name_cn, hs_code = goods[i % len(goods)][0], goods[i % len(goods)][1], goods[i % len(goods)][8]
        conn.execute(
            """
            INSERT INTO ord_order_item
            (order_id, sku, qty, declared_price, declared_name, hs_code)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (order_ids[status], sku, qty, item_price, name_cn, hs_code),
        )
        conn.execute(
            """
            INSERT INTO ord_order_status_history
            (order_no, from_status, to_status, operator, source, note, created_at)
            VALUES (?, '', ?, 'system', '演示数据', '初始化', ?)
            """,
            (order_no, status, created.strftime("%Y-%m-%d %H:%M:%S")),
        )

    # 为已集运及后续状态的订单建立批次、包裹和后续单据
    progressed = [
        ("已集运", "003", 3, "JP", 4, 1),
        ("作业中", "004", 1, "FR", 2, 2),
        ("已交运", "005", 2, "US", 1, 5),
        ("运输中", "006", 1, "US", 1, 6),
        ("已签收", "007", 2, "GB", 2, 12),
    ]
    for idx, (status, suffix, customer_id, country, channel_id, ago) in enumerate(progressed, 1):
        order_id = order_ids[status]
        order_no = f"CBEO{today:%Y%m%d}{suffix}"
        batch_no = f"JTB{today:%Y%m%d}{idx:04d}"
        package_no = f"CB{today:%Y%m%d}{idx:04d}"
        created = today - timedelta(days=ago)
        conn.execute(
            """
            INSERT INTO ord_batch
            (batch_no, customer_id, dest_country, channel_id, cutoff_time,
             package_count, status, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, 'operator', ?)
            """,
            (
                batch_no, customer_id, country, channel_id,
                f"{created:%Y-%m-%d} 18:00:00",
                "已出库" if status in ("已交运", "运输中", "已签收") else "待作业",
                f"{created} 09:10:00",
            ),
        )
        batch_id = conn.execute("SELECT id FROM ord_batch WHERE batch_no=?", (batch_no,)).fetchone()[0]
        package_status = {
            "已集运": "待收货",
            "作业中": "已称重量方",
            "已交运": "已出库",
            "运输中": "已出库",
            "已签收": "已出库",
        }[status]
        measured = status != "已集运"
        weight = 1.1 + idx * 0.37 if measured else 0
        chargeable = 1.5 + idx * 0.5 if measured else 0
        conn.execute(
            """
            INSERT INTO wms_package
            (package_no, order_id, batch_id, warehouse_id, location_code,
             actual_weight, length_cm, width_cm, height_cm, volume_cm3,
             chargeable_weight, status, received_at, measured_at, stocked_at,
             packed_at, outbound_at, handover_person, created_at)
            VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                package_no, order_id, batch_id, "A-01" if measured else "",
                weight, 28, 20, 8, 4480, chargeable, package_status,
                f"{created} 10:00:00" if measured else None,
                f"{created} 10:20:00" if measured else None,
                f"{created} 11:00:00" if measured else None,
                f"{created} 14:00:00" if status in ("已交运", "运输中", "已签收") else None,
                f"{created} 16:00:00" if status in ("已交运", "运输中", "已签收") else None,
                "李交接" if status in ("已交运", "运输中", "已签收") else "",
                f"{created} 09:10:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO wms_package_event(package_no, from_status, to_status, operator, device, detail, created_at)
            VALUES (?, '', ?, 'operator', '演示数据', '初始化包裹', ?)
            """,
            (package_no, package_status, f"{created} 09:10:00"),
        )
        conn.execute("UPDATE ord_order SET status=? WHERE id=?", ("作业中" if status == "作业中" else status, order_id))
        if status in ("已交运", "运输中", "已签收"):
            waybill_no = f"YUN{today:%Y%m%d}{idx:06d}"
            waybill_status = {"已交运": "已揽收", "运输中": "派送中", "已签收": "已签收"}[status]
            conn.execute(
                """
                INSERT INTO tms_waybill
                (waybill_no, package_no, carrier_no, channel_id, label_path, status, printed_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    waybill_no, package_no, f"CARRIER-{idx}", channel_id,
                    f"/api/waybills/{waybill_no}/label", waybill_status,
                    f"{created} 16:30:00", f"{created} 18:00:00",
                ),
            )
            if status == "运输中":
                conn.executemany(
                    """
                    INSERT INTO tms_track(waybill_no, node_code, node_time, raw_desc, source)
                    VALUES (?, ?, ?, ?, '模拟承运商')
                    """,
                    [
                        (waybill_no, "已揽收", f"{created} 18:00:00", "承运商已揽收"),
                        (waybill_no, "已上网", f"{created} 21:00:00", "包裹已离开始发仓"),
                        (waybill_no, "派送中", f"{today} 08:30:00", "快件正在派送"),
                    ],
                )
                if idx == 4:
                    conn.execute(
                        """
                        INSERT INTO tms_track(waybill_no, node_code, node_time, raw_desc, source)
                        VALUES (?, '派送失败', ?, '收件地址无人签收', '模拟承运商')
                        """,
                        (waybill_no, f"{today - timedelta(days=8)} 12:00:00"),
                    )
            conn.execute(
                """
                INSERT INTO fin_fee_detail
                (biz_no, customer_id, channel_id, fee_item, amount, direction)
                VALUES (?, ?, ?, '运费', ?, 1)
                """,
                (package_no, customer_id, channel_id, round(45 + idx * 6.5, 2)),
            )
            conn.execute(
                """
                INSERT INTO fin_fee_detail
                (biz_no, customer_id, channel_id, fee_item, amount, direction)
                VALUES (?, ?, ?, '承运成本', ?, 2)
                """,
                (package_no, customer_id, channel_id, round(30 + idx * 4.0, 2)),
            )
            if status == "已签收":
                conn.execute(
                    """
                    INSERT INTO cus_declaration
                    (declaration_no, waybill_no, dest_country, declared_value,
                     status, doc_path)
                    VALUES (?, ?, 'GB', 18.0, '已放行', ?)
                    """,
                    (f"BG{today:%Y%m%d}{idx:04d}", waybill_no, f"/api/declarations/{waybill_no}/document"),
                )

    conn.execute(
        """
        INSERT INTO cus_ticket
        (ticket_no, waybill_no, title, description, category, status,
         assignee, created_by, created_at)
        VALUES (?, '', '演示异常件待复核', '包裹申报信息需要客服补充确认',
                '申报异常', '待处理', 'operator', 'system', ?)
        """,
        (f"GD{today:%Y%m%d}0001", now_text()),
    )
