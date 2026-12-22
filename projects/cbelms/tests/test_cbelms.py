# -*- coding: utf-8 -*-
"""CBELMS 核心业务单元测试。

每个测试用例使用独立临时 SQLite 数据库，不读取或修改正式 cbelms.db。
测试重点覆盖业务规则、状态流转、权限边界与幂等约束。
"""
from __future__ import annotations

import csv
import gc
import io
import json
import shutil
import sqlite3
import time
import unittest
import uuid
from pathlib import Path

import core
import database as db
import finance
import operations
import server
import system_admin


class CBELMSTestCase(unittest.TestCase):
    """公共临时数据库和业务数据构造工具。"""

    @classmethod
    def setUpClass(cls):
        cls._original_db_path = db.DB_PATH
        cls._work_dir = Path(__file__).resolve().parent / "work"
        cls._work_dir.mkdir(parents=True, exist_ok=True)
        cls._template_path = cls._work_dir / f"template-{uuid.uuid4().hex}.db"
        db.DB_PATH = cls._template_path
        db.init_db(reset=True)

    @classmethod
    def tearDownClass(cls):
        db.DB_PATH = cls._original_db_path
        try:
            cls._template_path.unlink(missing_ok=True)
        except OSError:
            pass

    def setUp(self):
        self._case_path = self._work_dir / f"case-{uuid.uuid4().hex}.db"
        shutil.copy2(self._template_path, self._case_path)
        db.DB_PATH = self._case_path
        self.admin = core.get_user(1)
        self.operator = core.get_user(2)
        self.finance = core.get_user(3)
        self.customer = core.get_user(4)

    def tearDown(self):
        db.DB_PATH = self._template_path
        for _ in range(5):
            try:
                self._case_path.unlink(missing_ok=True)
                break
            except OSError:
                gc.collect()
                time.sleep(0.05)

    def valid_order_payload(self, **overrides):
        payload = {
            "customer_id": 1,
            "consignee_id": 1,
            "platform_code": "UT",
            "platform_order_no": "UT-" + uuid.uuid4().hex,
            "dest_country": "US",
            "warehouse_id": 1,
            "channel_id": 1,
            "source": "客服录入",
            "items": [
                {
                    "sku": "SKU-EAR-001",
                    "qty": 2,
                    "declared_price": 35.0,
                    "declared_name": "无线蓝牙耳机",
                    "hs_code": "8518300000",
                }
            ],
        }
        payload.update(overrides)
        return payload

    def create_order(self, **overrides):
        return operations.create_order(self.operator, self.valid_order_payload(**overrides))

    def approve_and_batch(self, count=1):
        order_ids = []
        for _ in range(count):
            created = self.create_order()
            operations.review_order(self.operator, created["id"], "通过")
            order_ids.append(created["id"])
        batch = operations.batch_orders(self.operator, order_ids)
        return batch, order_ids

    def advance_package_to_outbound(self, package_no):
        steps = [
            ("receive", {}),
            (
                "measure",
                {
                    "actual_weight": 2.1,
                    "length_cm": 30,
                    "width_cm": 20,
                    "height_cm": 10,
                },
            ),
            ("stock", {"location_code": "A-04"}),
            ("pick", {}),
            ("pack", {}),
            ("outbound", {"handover_person": "王操作"}),
        ]
        for action, data in steps:
            operations.package_action(self.operator, package_no, action, data)

    def create_outbound_package(self):
        batch, _ = self.approve_and_batch()
        package_no = batch["package_numbers"][0]
        self.advance_package_to_outbound(package_no)
        return package_no

    def create_waybill(self):
        package_no = self.create_outbound_package()
        waybill = operations.create_waybill(self.operator, package_no, 1)
        return package_no, waybill["waybill_no"]


class ChargeableWeightTests(CBELMSTestCase):
    def test_actual_weight_dominates_volume_weight(self):
        """实际重量大于体积重时按实际重量计算计费重"""
        result = operations.calculate_chargeable_weight(
            2.1, 30, 20, 10, 5000, "ceil_0.5", 0.5
        )
        self.assertAlmostEqual(result["volume"], 6000.0)
        self.assertAlmostEqual(result["volume_weight"], 1.2)
        self.assertEqual(result["chargeable_weight"], 2.5)

    def test_volume_weight_dominates_actual_weight(self):
        """体积重较大时按体积重计算并向上进位"""
        result = operations.calculate_chargeable_weight(
            1.0, 50, 40, 30, 5000, "ceil_0.1", 0.5
        )
        self.assertAlmostEqual(result["volume_weight"], 12.0)
        self.assertEqual(result["chargeable_weight"], 12.0)

    def test_rounding_rules_and_minimum(self):
        """三种进货规则和最低计费重均符合报告算法"""
        cases = [
            ("ceil_0.1", 1.21, 1.3),
            ("ceil_0.5", 1.21, 1.5),
            ("round_0.5", 1.21, 1.0),
            ("round_0.5", 1.26, 1.5),
            ("ceil_0.1", 0.11, 0.5),
        ]
        for rule, actual, expected in cases:
            with self.subTest(rule=rule, actual=actual):
                result = operations.calculate_chargeable_weight(
                    actual, 0, 0, 0, 5000, rule, 0.5
                )
                self.assertEqual(result["chargeable_weight"], expected)

    def test_zero_volume_factor_is_safe(self):
        """体积系数为零时不会发生除零异常"""
        result = operations.calculate_chargeable_weight(
            1.2, 10, 10, 10, 0, "ceil_0.1", 0.5
        )
        self.assertEqual(result["volume_weight"], 0)
        self.assertEqual(result["chargeable_weight"], 1.2)


class AuthenticationTests(CBELMSTestCase):
    def test_login_and_session_lifecycle(self):
        """正确账号可以创建会话，退出后会话失效"""
        token, user = core.login("admin", "admin123", "127.0.0.1")
        self.assertTrue(token)
        self.assertEqual(user["role_code"], "ADMIN")
        self.assertEqual(core.session_user(token)["username"], "admin")
        core.logout(token, user, "127.0.0.1")
        self.assertIsNone(core.session_user(token))

    def test_password_is_salted_hash(self):
        """数据库不保存明文密码且使用独立盐值"""
        row = db.query_one("SELECT password_hash, password_salt FROM sys_user WHERE username='admin'")
        self.assertNotEqual(row["password_hash"], "admin123")
        self.assertGreaterEqual(len(row["password_salt"]), 32)

    def test_failed_login_locks_account(self):
        """连续五次密码错误锁定账号并阻止正确密码登录"""
        for attempt in range(1, 5):
            with self.subTest(attempt=attempt):
                with self.assertRaises(core.ServiceError) as ctx:
                    core.login("operator", "wrong-password")
                self.assertEqual(ctx.exception.status, 401)
        with self.assertRaises(core.ServiceError) as ctx:
            core.login("operator", "wrong-password")
        self.assertEqual(ctx.exception.status, 423)
        with self.assertRaises(core.ServiceError) as ctx:
            core.login("operator", "op123456")
        self.assertEqual(ctx.exception.status, 423)

    def test_permission_and_customer_scope(self):
        """角色权限和数据范围阻止财务人员越权及客户查看他人数据"""
        with self.assertRaises(core.ServiceError) as ctx:
            operations.list_packages(self.finance)
        self.assertEqual(ctx.exception.status, 403)
        own_orders = operations.list_orders(self.customer)
        self.assertTrue(own_orders["items"])
        self.assertTrue(all(row["customer_id"] == 1 for row in own_orders["items"]))
        other_order = db.query_one("SELECT id FROM ord_order WHERE customer_id=2 LIMIT 1")
        with self.assertRaises(core.ServiceError) as ctx:
            operations.get_order(self.customer, other_order["id"])
        self.assertEqual(ctx.exception.status, 404)


class OrderValidationTests(CBELMSTestCase):
    def test_valid_order_is_pending_review(self):
        """完整订单校验通过并进入待审核状态"""
        result = self.create_order()
        self.assertEqual(result["status"], "待审核")
        self.assertEqual(result["issues"], [])
        order = operations.get_order(self.operator, result["id"])
        self.assertEqual(order["declared_total"], 70.0)
        self.assertEqual(order["items"][0]["sku"], "SKU-EAR-001")

    def test_bad_phone_and_hs_code_enter_exception_pool(self):
        """电话格式或 HS 编码错误时订单进入异常处理状态"""
        with db.transaction() as conn:
            conn.execute("UPDATE base_consignee SET phone='invalid' WHERE id=1")
            conn.execute("UPDATE base_goods SET hs_code='ABC' WHERE sku='SKU-EAR-001'")
        result = self.create_order(
            items=[
                {
                    "sku": "SKU-EAR-001",
                    "qty": 2,
                    "declared_price": 35.0,
                    "declared_name": "无线蓝牙耳机",
                    "hs_code": "ABC",
                }
            ]
        )
        self.assertEqual(result["status"], "异常处理中")
        self.assertTrue(any("电话格式" in issue for issue in result["issues"]))
        self.assertTrue(any("HS 编码" in issue for issue in result["issues"]))

    def test_channel_country_and_restricted_goods_are_checked(self):
        """渠道目的国不匹配和禁限运货品都会被校验拦截"""
        mismatch = self.create_order(dest_country="JP", channel_id=1)
        self.assertEqual(mismatch["status"], "异常处理中")
        self.assertTrue(any("不支持目的国" in issue for issue in mismatch["issues"]))
        restricted = self.create_order(
            items=[
                {
                    "sku": "SKU-CUP-005",
                    "qty": 1,
                    "declared_price": 16,
                    "declared_name": "不锈钢保温杯",
                    "hs_code": "9617000000",
                }
            ]
        )
        self.assertEqual(restricted["status"], "异常处理中")
        self.assertTrue(any("不可发往 US" in issue for issue in restricted["issues"]))

    def test_duplicate_platform_order_is_rejected(self):
        """平台代码与平台订单号联合唯一，重复接入返回 409"""
        payload = self.valid_order_payload(platform_order_no="UT-DUPLICATE-001")
        first = operations.create_order(self.operator, payload)
        self.assertEqual(first["status"], "待审核")
        with self.assertRaises(core.ServiceError) as ctx:
            operations.create_order(self.operator, payload)
        self.assertEqual(ctx.exception.status, 409)

    def test_review_reject_and_cancel_rules(self):
        """审核、驳回与取消必须满足状态和原因约束"""
        approved = self.create_order()
        self.assertEqual(
            operations.review_order(self.operator, approved["id"], "通过")["status"],
            "已审核",
        )
        with self.assertRaises(core.ServiceError) as ctx:
            operations.review_order(self.operator, approved["id"], "通过")
        self.assertEqual(ctx.exception.status, 409)
        rejecting = self.create_order()
        with self.assertRaises(core.ServiceError) as ctx:
            operations.review_order(self.operator, rejecting["id"], "驳回")
        self.assertEqual(ctx.exception.status, 422)
        self.assertEqual(
            operations.review_order(
                self.operator, rejecting["id"], "驳回", "申报资料需要客户确认"
            )["status"],
            "异常处理中",
        )

    def test_customer_self_order_forces_own_customer(self):
        """客户账号不能代其他客户下单"""
        payload = self.valid_order_payload(customer_id=2)
        with self.assertRaises(core.ServiceError) as ctx:
            operations.create_order(self.customer, payload)
        self.assertEqual(ctx.exception.status, 403)
        own = operations.create_order(
            self.customer,
            self.valid_order_payload(customer_id=1),
        )
        order = operations.get_order(self.customer, own["id"])
        self.assertEqual(order["source"], "客户自助")


class BatchAndWarehouseTests(CBELMSTestCase):
    def test_batch_creates_one_package_per_order(self):
        """同组订单审核后成功集运，每票订单生成唯一包裹"""
        batch, order_ids = self.approve_and_batch(2)
        self.assertEqual(batch["package_count"], 2)
        self.assertEqual(len(set(batch["package_numbers"])), 2)
        for order_id in order_ids:
            order = operations.get_order(self.operator, order_id)
            self.assertEqual(order["status"], "已集运")
            self.assertTrue(order["package_no"].startswith("CB"))

    def test_mixed_groups_cannot_be_batched(self):
        """客户、目的国、渠道或仓库不同时禁止合并组批"""
        first = self.create_order()
        second = self.create_order(
            customer_id=3,
            dest_country="JP",
            channel_id=4,
            consignee_id=5,
        )
        operations.review_order(self.operator, first["id"], "通过")
        operations.review_order(self.operator, second["id"], "通过")
        with self.assertRaises(core.ServiceError) as ctx:
            operations.batch_orders(self.operator, [first["id"], second["id"]])
        self.assertEqual(ctx.exception.status, 422)

    def test_warehouse_state_machine_and_inventory(self):
        """包裹必须按收货、计量、上架、拣货、打包、出库顺序流转"""
        batch, _ = self.approve_and_batch()
        package_no = batch["package_numbers"][0]
        with self.assertRaises(core.ServiceError) as ctx:
            operations.package_action(
                self.operator,
                package_no,
                "measure",
                {"actual_weight": 1, "length_cm": 10, "width_cm": 10, "height_cm": 10},
            )
        self.assertEqual(ctx.exception.status, 409)
        operations.package_action(self.operator, package_no, "receive", {})
        measured = operations.package_action(
            self.operator,
            package_no,
            "measure",
            {
                "actual_weight": 2.1,
                "length_cm": 30,
                "width_cm": 20,
                "height_cm": 10,
            },
        )
        self.assertEqual(measured["status"], "已称重量方")
        operations.package_action(
            self.operator, package_no, "stock", {"location_code": "A-04"}
        )
        stock = db.query_one(
            "SELECT quantity FROM wms_stock WHERE sku='SKU-EAR-001' "
            "AND warehouse_id=1 AND location_code='A-04'"
        )
        self.assertEqual(stock["quantity"], 2)
        operations.package_action(self.operator, package_no, "pick", {})
        operations.package_action(self.operator, package_no, "pack", {})
        pack_stock = db.query_one(
            "SELECT quantity FROM wms_stock WHERE sku='SKU-EAR-001' "
            "AND warehouse_id=1 AND location_code='A-04'"
        )
        self.assertEqual(pack_stock["quantity"], 0)
        outbound = operations.package_action(
            self.operator,
            package_no,
            "outbound",
            {"handover_person": "王操作"},
        )
        self.assertEqual(outbound["status"], "已出库")

    def test_measure_rejects_invalid_dimensions(self):
        """重量或尺寸不大于零时拒绝提交计量"""
        batch, _ = self.approve_and_batch()
        package_no = batch["package_numbers"][0]
        operations.package_action(self.operator, package_no, "receive", {})
        with self.assertRaises(core.ServiceError) as ctx:
            operations.package_action(
                self.operator,
                package_no,
                "measure",
                {"actual_weight": 0, "length_cm": 10, "width_cm": 10, "height_cm": 10},
            )
        self.assertEqual(ctx.exception.status, 422)


class QuoteTests(CBELMSTestCase):
    def test_quote_filters_channels_and_recommends(self):
        """美国渠道试算只返回可发美国渠道并标记一个推荐项"""
        result = operations.quote_channels(
            self.operator,
            {
                "customer_id": 1,
                "dest_country": "US",
                "actual_weight": 2.1,
                "length_cm": 30,
                "width_cm": 20,
                "height_cm": 10,
                "mode": "运费优先",
            },
        )
        self.assertGreaterEqual(len(result["candidates"]), 2)
        self.assertTrue(all(item["channel_code"].startswith("US-") for item in result["candidates"]))
        self.assertEqual(sum(1 for item in result["candidates"] if item["recommended"]), 1)
        self.assertLessEqual(
            result["candidates"][0]["freight"],
            result["candidates"][-1]["freight"],
        )

    def test_quote_supports_time_and_composite_modes(self):
        """时效优先和综合评分模式返回合法评分与排序"""
        base = {
            "customer_id": 1,
            "dest_country": "US",
            "actual_weight": 3.2,
            "length_cm": 40,
            "width_cm": 25,
            "height_cm": 15,
        }
        time_result = operations.quote_channels(self.operator, {**base, "mode": "时效优先"})
        self.assertLessEqual(
            time_result["candidates"][0]["transit_days"],
            time_result["candidates"][-1]["transit_days"],
        )
        score_result = operations.quote_channels(self.operator, {**base, "mode": "综合评分"})
        scores = [item["overall_score"] for item in score_result["candidates"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(all(0 <= score <= 1 for score in scores))

    def test_unsupported_country_has_no_quote(self):
        """没有可用运价的目的国返回明确业务错误"""
        with self.assertRaises(core.ServiceError) as ctx:
            operations.quote_channels(
                self.operator,
                {
                    "customer_id": 1,
                    "dest_country": "CA",
                    "actual_weight": 1,
                    "length_cm": 10,
                    "width_cm": 10,
                    "height_cm": 10,
                },
            )
        self.assertEqual(ctx.exception.status, 422)
        self.assertIn("暂无可用运价", ctx.exception.message)


class WaybillAndTrackingTests(CBELMSTestCase):
    def test_waybill_requires_outbound_and_is_idempotent(self):
        """未出库包裹不能取号，已取号包裹不能重复生成运单"""
        batch, _ = self.approve_and_batch()
        package_no = batch["package_numbers"][0]
        with self.assertRaises(core.ServiceError) as ctx:
            operations.create_waybill(self.operator, package_no, 1)
        self.assertEqual(ctx.exception.status, 409)
        self.advance_package_to_outbound(package_no)
        waybill = operations.create_waybill(self.operator, package_no, 1)
        self.assertTrue(waybill["waybill_no"].startswith("YUN"))
        with self.assertRaises(core.ServiceError) as ctx:
            operations.create_waybill(self.operator, package_no, 1)
        self.assertEqual(ctx.exception.status, 409)

    def test_print_waybill_requires_reason_for_reprint(self):
        """首次打印成功，补打必须填写原因并累计打印次数"""
        _, waybill_no = self.create_waybill()
        first = operations.print_waybill(self.operator, waybill_no)
        self.assertEqual(first["print_type"], "首次打印")
        with self.assertRaises(core.ServiceError) as ctx:
            operations.print_waybill(self.operator, waybill_no)
        self.assertEqual(ctx.exception.status, 422)
        second = operations.print_waybill(self.operator, waybill_no, "面单破损")
        self.assertEqual(second["print_type"], "补打")
        self.assertEqual(second["printed_count"], 2)

    def test_track_normalization_and_deduplication(self):
        """非标准轨迹描述归一化，重复节点被幂等过滤"""
        _, waybill_no = self.create_waybill()
        first = operations.add_track(
            self.operator,
            waybill_no,
            "承运商已经揽收包裹",
            "2026-12-01 09:00:00",
        )
        self.assertEqual(first["node_code"], "已揽收")
        self.assertFalse(first["duplicate"])
        duplicate = operations.add_track(
            self.operator,
            waybill_no,
            "已揽收",
            "2026-12-01 09:00:00",
        )
        self.assertTrue(duplicate["duplicate"])
        detail = operations.get_tracking(self.operator, waybill_no)
        self.assertEqual(len(detail["tracks"]), 1)

    def test_invalid_track_nodes_are_rejected(self):
        """未知节点和错误时间格式返回 422"""
        _, waybill_no = self.create_waybill()
        with self.assertRaises(core.ServiceError) as ctx:
            operations.add_track(
                self.operator, waybill_no, "火星节点", "2026-12-01 09:00:00"
            )
        self.assertEqual(ctx.exception.status, 422)
        with self.assertRaises(core.ServiceError) as ctx:
            operations.add_track(
                self.operator, waybill_no, "已揽收", "2026/12/01"
            )
        self.assertEqual(ctx.exception.status, 422)


class CustomsAndBillingTests(CBELMSTestCase):
    def test_declaration_generation_and_duplicate(self):
        """报关资料校验通过后生成，重复请求返回已有清关单"""
        _, waybill_no = self.create_waybill()
        first = operations.generate_declaration(self.operator, waybill_no)
        self.assertEqual(first["status"], "资料已生成")
        duplicate = operations.generate_declaration(self.operator, waybill_no)
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(duplicate["declaration_no"], first["declaration_no"])

    def test_declaration_requires_valid_hs_code(self):
        """HS 编码缺失或格式错误时阻断报关资料生成"""
        _, waybill_no = self.create_waybill()
        db.execute(
            "UPDATE ord_order_item SET hs_code='BAD' WHERE order_id="
            "(SELECT p.order_id FROM wms_package p JOIN tms_waybill w "
            "ON w.package_no=p.package_no WHERE w.waybill_no=?)",
            (waybill_no,),
        )
        with self.assertRaises(core.ServiceError) as ctx:
            operations.generate_declaration(self.operator, waybill_no)
        self.assertEqual(ctx.exception.status, 422)
        self.assertIn("issues", ctx.exception.details)

    def test_fee_calculation_is_idempotent(self):
        """包裹费用只计算一次，重复调用返回已有明细"""
        package_no = self.create_outbound_package()
        first = finance.calculate_package_fees(self.finance, package_no)
        self.assertFalse(first["duplicate"])
        self.assertTrue(any(item["direction"] == 1 for item in first["items"]))
        self.assertTrue(any(item["direction"] == 2 for item in first["items"]))
        second = finance.calculate_package_fees(self.finance, package_no)
        self.assertTrue(second["duplicate"])
        self.assertEqual(len(first["items"]), len(second["items"]))

    def test_bill_lock_and_difference_approval(self):
        """账单生成后锁定，差异必须审批并保留下一步状态"""
        package_no = self.create_outbound_package()
        finance.calculate_package_fees(self.finance, package_no)
        period = db.now_text()[:7]
        created = finance.generate_bill(
            self.finance, {"owner_type": 1, "owner_id": 1, "period": period}
        )
        self.assertEqual(created["status"], "待确认")
        confirmed = finance.confirm_bill(self.finance, created["bill_no"])
        self.assertTrue(confirmed["locked"])
        difference = finance.add_bill_difference(
            self.finance,
            created["bill_no"],
            {"diff_amount": -2.5, "reason": "演示对账差异"},
        )
        self.assertEqual(difference["status"], "待审批")
        resolved = finance.resolve_bill_difference(
            self.finance, difference["id"], True, "财务复核通过"
        )
        self.assertEqual(resolved["bill_status"], "已对账")
        with self.assertRaises(core.ServiceError) as ctx:
            finance.confirm_bill(self.finance, created["bill_no"])
        self.assertEqual(ctx.exception.status, 409)

    def test_difference_requires_locked_bill(self):
        """未锁定账单不能登记对账差异"""
        package_no = self.create_outbound_package()
        finance.calculate_package_fees(self.finance, package_no)
        bill = finance.generate_bill(
            self.finance,
            {"owner_type": 1, "owner_id": 1, "period": db.now_text()[:7]},
        )
        with self.assertRaises(core.ServiceError) as ctx:
            finance.add_bill_difference(
                self.finance,
                bill["bill_no"],
                {"diff_amount": 1, "reason": "尚未锁定"},
            )
        self.assertEqual(ctx.exception.status, 409)


class DataIntegrityTests(CBELMSTestCase):
    def test_seed_database_passes_integrity_checks(self):
        """初始化数据满足外键关联和关键字段完整性要求"""
        result = system_admin.data_integrity(self.admin)
        self.assertTrue(result["ok"])
        self.assertTrue(all(value == 0 for value in result["checks"].values()))

    def test_master_data_uses_logical_deactivation(self):
        """主数据通过状态停用，停用后不能用于新订单"""
        system_admin_data = core.list_master("goods", self.admin)
        goods = next(item for item in system_admin_data["items"] if item["sku"] == "SKU-EAR-001")
        core.toggle_master("goods", self.admin, goods["id"])
        status = db.query_one(
            "SELECT status FROM base_goods WHERE id=?", (goods["id"],)
        )["status"]
        self.assertEqual(status, "停用")
        result = self.create_order(
            items=[
                {
                    "sku": "SKU-EAR-001",
                    "qty": 2,
                    "declared_price": 35.0,
                    "declared_name": "无线蓝牙耳机",
                    "hs_code": "",
                }
            ]
        )
        self.assertEqual(result["status"], "异常处理中")
        self.assertTrue(any("SKU 已停用" in issue for issue in result["issues"]))

    def test_operation_log_records_business_actions(self):
        """订单创建与审核操作写入审计日志"""
        created = self.create_order()
        operations.review_order(self.operator, created["id"], "通过")
        logs = system_admin.list_operation_logs(self.admin)["items"]
        actions = [(row["module"], row["action"]) for row in logs]
        self.assertIn(("订单管理", "订单接入"), actions)
        self.assertIn(("订单管理", "订单通过"), actions)

    def test_csv_import_returns_partial_success_report(self):
        """批量导入按订单返回成功与失败明细，不因单票失败回滚全部"""
        csv_text = (
            "platform_code,platform_order_no,customer_code,consignee_id,dest_country,"
            "channel_code,sku,qty,declared_price,declared_name,hs_code\n"
            "UTCSV,UTCSV-001,CUS-SH-001,1,US,US-AIR-STD,SKU-EAR-001,1,35,无线蓝牙耳机,8518300000\n"
            "UTCSV,UTCSV-002,UNKNOWN-CUSTOMER,1,US,US-AIR-STD,SKU-EAR-001,1,10,无线蓝牙耳机,8518300000\n"
        )
        result = operations.import_orders_csv(self.operator, csv_text)
        self.assertEqual(result["success_count"], 1)
        self.assertEqual(result["failure_count"], 1)
        self.assertTrue(result["failures"])


class OrderExportTests(CBELMSTestCase):
    def test_static_export_route_wins_over_dynamic_order_route(self):
        """订单导出静态路由不会被订单详情动态路由误匹配"""
        matched = server.match_route("GET", "/api/orders/export")
        self.assertIsNotNone(matched)
        _, handler = matched
        self.assertEqual(handler.__name__, "api_order_export")
        detail = server.match_route("GET", "/api/orders/123")
        self.assertIsNotNone(detail)
        _, detail_handler = detail
        self.assertEqual(detail_handler.__name__, "api_order_get")

    def test_order_export_csv_contains_expected_columns_and_rows(self):
        """订单导出生成带 BOM 的 CSV，并包含订单查询结果"""
        exported = operations.export_orders_csv(self.operator)
        self.assertTrue(exported.startswith("\ufeff"))
        rows = list(csv.DictReader(io.StringIO(exported.lstrip("\ufeff"))))
        expected = operations.list_orders(self.operator, page=1, page_size=200)
        self.assertEqual(len(rows), len(expected["items"]))
        self.assertTrue(
            {
                "order_no",
                "customer_name",
                "consignee_name",
                "dest_country",
                "status",
                "declared_total",
                "batch_no",
                "package_no",
                "waybill_no",
                "created_at",
            }.issubset(rows[0].keys())
        )


class PublicNetworkTests(CBELMSTestCase):
    def test_network_aggregates_current_orders(self):
        """公开网络按仓库和目的国聚合当前订单"""
        network = operations.public_network()
        self.assertEqual(network["summary"]["total_orders"], 8)
        self.assertEqual(network["summary"]["route_count"], 4)
        self.assertEqual(network["summary"]["hub_count"], 6)
        self.assertEqual(network["summary"]["unmapped_route_count"], 0)
        self.assertEqual(
            sum(route["order_count"] for route in network["routes"]),
            network["summary"]["route_orders"],
        )

    def test_network_changes_after_new_order(self):
        """新增订单后枢纽和线路统计随系统数据变化"""
        before = operations.public_network()
        route_before = next(route for route in before["routes"] if route["dest_country"] == "US")
        self.create_order()
        after = operations.public_network()
        route_after = next(route for route in after["routes"] if route["dest_country"] == "US")
        self.assertEqual(after["summary"]["total_orders"], before["summary"]["total_orders"] + 1)
        self.assertEqual(route_after["order_count"], route_before["order_count"] + 1)

    def test_network_is_privacy_safe(self):
        """公开网络不包含客户、收件人、电话或地址字段"""
        serialized = json.dumps(operations.public_network(), ensure_ascii=False)
        for sensitive in ("customer_name", "consignee_name", "phone", "address", "platform_order_no"):
            self.assertNotIn(sensitive, serialized)

    def test_unmapped_destination_is_reported(self):
        """没有坐标配置的目的国不会被错误放置在地球上"""
        self.create_order(dest_country="ZZ")
        network = operations.public_network()
        self.assertEqual(network["summary"]["unmapped_route_count"], 1)
        self.assertEqual(network["unmapped"][0]["dest_country"], "ZZ")


if __name__ == "__main__":
    unittest.main(verbosity=2)
