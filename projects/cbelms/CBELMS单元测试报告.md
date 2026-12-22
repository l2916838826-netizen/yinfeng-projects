# CBELMS 跨境电商物流管理系统单元测试报告

- 测试时间：2026-12-08 15:02:51
- 测试结论：**通过**
- 用例总数：40
- 通过：40
- 失败：0
- 错误：0
- 通过率：100.00%
- 执行耗时：5.670 秒
- 核心模块语句覆盖率：51.15%

## 测试环境

- 操作系统：Windows-11-10.0.26300-SP0
- Python：3.13.15
- SQLite：3.50.4
- 测试框架：unittest
- 数据策略：每个用例独立临时 SQLite 数据库，正式数据库未修改

## 覆盖率

| 模块 | 职责 | 可执行行 | 已覆盖行 | 覆盖率 |
| --- | --- | ---: | ---: | ---: |
| database.py | 数据访问与初始化 | 269 | 224 | 83.27% |
| core.py | 认证、权限、审计与主数据 | 351 | 174 | 49.57% |
| operations.py | 订单、仓储、运输与轨迹 | 1457 | 847 | 58.13% |
| finance.py | 计费、账单与报表 | 443 | 151 | 34.09% |
| system_admin.py | 系统管理与运维 | 270 | 31 | 11.48% |
| 合计 | 核心业务模块 | 2790 | 1427 | 51.15% |

## 测试用例

| 编号 | 测试类 / 方法 | 测试目的 | 结果 | 耗时(s) |
| --- | --- | --- | --- | ---: |
| UT-001 | AuthenticationTests.test_failed_login_locks_account | 连续五次密码错误锁定账号并阻止正确密码登录 | 通过 | 0.3878 |
| UT-002 | AuthenticationTests.test_login_and_session_lifecycle | 正确账号可以创建会话，退出后会话失效 | 通过 | 0.0919 |
| UT-003 | AuthenticationTests.test_password_is_salted_hash | 数据库不保存明文密码且使用独立盐值 | 通过 | 0.0090 |
| UT-004 | AuthenticationTests.test_permission_and_customer_scope | 角色权限和数据范围阻止财务人员越权及客户查看他人数据 | 通过 | 0.0139 |
| UT-005 | BatchAndWarehouseTests.test_batch_creates_one_package_per_order | 同组订单审核后成功集运，每票订单生成唯一包裹 | 通过 | 0.0423 |
| UT-006 | BatchAndWarehouseTests.test_measure_rejects_invalid_dimensions | 重量或尺寸不大于零时拒绝提交计量 | 通过 | 0.0254 |
| UT-007 | BatchAndWarehouseTests.test_mixed_groups_cannot_be_batched | 客户、目的国、渠道或仓库不同时禁止合并组批 | 通过 | 0.0248 |
| UT-008 | BatchAndWarehouseTests.test_warehouse_state_machine_and_inventory | 包裹必须按收货、计量、上架、拣货、打包、出库顺序流转 | 通过 | 0.0469 |
| UT-009 | ChargeableWeightTests.test_actual_weight_dominates_volume_weight | 实际重量大于体积重时按实际重量计算计费重 | 通过 | 0.0093 |
| UT-010 | ChargeableWeightTests.test_rounding_rules_and_minimum | 三种进货规则和最低计费重均符合报告算法 | 通过 | 0.0091 |
| UT-011 | ChargeableWeightTests.test_volume_weight_dominates_actual_weight | 体积重较大时按体积重计算并向上进位 | 通过 | 0.0084 |
| UT-012 | ChargeableWeightTests.test_zero_volume_factor_is_safe | 体积系数为零时不会发生除零异常 | 通过 | 0.0089 |
| UT-013 | CustomsAndBillingTests.test_bill_lock_and_difference_approval | 账单生成后锁定，差异必须审批并保留下一步状态 | 通过 | 0.0871 |
| UT-014 | CustomsAndBillingTests.test_declaration_generation_and_duplicate | 报关资料校验通过后生成，重复请求返回已有清关单 | 通过 | 0.0555 |
| UT-015 | CustomsAndBillingTests.test_declaration_requires_valid_hs_code | HS 编码缺失或格式错误时阻断报关资料生成 | 通过 | 0.0573 |
| UT-016 | CustomsAndBillingTests.test_difference_requires_locked_bill | 未锁定账单不能登记对账差异 | 通过 | 0.0640 |
| UT-017 | CustomsAndBillingTests.test_fee_calculation_is_idempotent | 包裹费用只计算一次，重复调用返回已有明细 | 通过 | 0.0609 |
| UT-018 | DataIntegrityTests.test_csv_import_returns_partial_success_report | 批量导入按订单返回成功与失败明细，不因单票失败回滚全部 | 通过 | 0.0235 |
| UT-019 | DataIntegrityTests.test_master_data_uses_logical_deactivation | 主数据通过状态停用，停用后不能用于新订单 | 通过 | 0.0199 |
| UT-020 | DataIntegrityTests.test_operation_log_records_business_actions | 订单创建与审核操作写入审计日志 | 通过 | 0.0180 |
| UT-021 | DataIntegrityTests.test_seed_database_passes_integrity_checks | 初始化数据满足外键关联和关键字段完整性要求 | 通过 | 0.0241 |
| UT-022 | OrderExportTests.test_order_export_csv_contains_expected_columns_and_rows | 订单导出生成带 BOM 的 CSV，并包含订单查询结果 | 通过 | 0.0191 |
| UT-023 | OrderExportTests.test_static_export_route_wins_over_dynamic_order_route | 订单导出静态路由不会被订单详情动态路由误匹配 | 通过 | 0.0082 |
| UT-024 | OrderValidationTests.test_bad_phone_and_hs_code_enter_exception_pool | 电话格式或 HS 编码错误时订单进入异常处理状态 | 通过 | 0.0184 |
| UT-025 | OrderValidationTests.test_channel_country_and_restricted_goods_are_checked | 渠道目的国不匹配和禁限运货品都会被校验拦截 | 通过 | 0.0186 |
| UT-026 | OrderValidationTests.test_customer_self_order_forces_own_customer | 客户账号不能代其他客户下单 | 通过 | 0.0197 |
| UT-027 | OrderValidationTests.test_duplicate_platform_order_is_rejected | 平台代码与平台订单号联合唯一，重复接入返回 409 | 通过 | 0.0140 |
| UT-028 | OrderValidationTests.test_review_reject_and_cancel_rules | 审核、驳回与取消必须满足状态和原因约束 | 通过 | 0.0271 |
| UT-029 | OrderValidationTests.test_valid_order_is_pending_review | 完整订单校验通过并进入待审核状态 | 通过 | 0.0187 |
| UT-030 | PublicNetworkTests.test_network_aggregates_current_orders | 公开网络按仓库和目的国聚合当前订单 | 通过 | 0.0180 |
| UT-031 | PublicNetworkTests.test_network_changes_after_new_order | 新增订单后枢纽和线路统计随系统数据变化 | 通过 | 0.0311 |
| UT-032 | PublicNetworkTests.test_network_is_privacy_safe | 公开网络不包含客户、收件人、电话或地址字段 | 通过 | 0.0170 |
| UT-033 | PublicNetworkTests.test_unmapped_destination_is_reported | 没有坐标配置的目的国不会被错误放置在地球上 | 通过 | 0.0253 |
| UT-034 | QuoteTests.test_quote_filters_channels_and_recommends | 美国渠道试算只返回可发美国渠道并标记一个推荐项 | 通过 | 0.0109 |
| UT-035 | QuoteTests.test_quote_supports_time_and_composite_modes | 时效优先和综合评分模式返回合法评分与排序 | 通过 | 0.0143 |
| UT-036 | QuoteTests.test_unsupported_country_has_no_quote | 没有可用运价的目的国返回明确业务错误 | 通过 | 0.0108 |
| UT-037 | WaybillAndTrackingTests.test_invalid_track_nodes_are_rejected | 未知节点和错误时间格式返回 422 | 通过 | 0.0536 |
| UT-038 | WaybillAndTrackingTests.test_print_waybill_requires_reason_for_reprint | 首次打印成功，补打必须填写原因并累计打印次数 | 通过 | 0.0626 |
| UT-039 | WaybillAndTrackingTests.test_track_normalization_and_deduplication | 非标准轨迹描述归一化，重复节点被幂等过滤 | 通过 | 0.0613 |
| UT-040 | WaybillAndTrackingTests.test_waybill_requires_outbound_and_is_idempotent | 未出库包裹不能取号，已取号包裹不能重复生成运单 | 通过 | 0.0594 |

## 发现与修复

### DEF-UT-001 SQLite 查询连接未显式关闭

- 发现：多组测试出现 ResourceWarning，提示 unclosed database connection。
- 修复：修改 database.query()，在 finally 中显式关闭连接。
- 状态：已修复并回归通过

### DEF-UT-002 重复计费返回明细不完整

- 发现：同一包裹第二次计费返回 2 条应收明细，首次返回 3 条应收/应付明细。
- 修复：重复请求改为返回该业务单号全部应收与应付明细。
- 状态：已修复并回归通过

### DEF-UT-003 CSV 坏数据可能中断整批导入

- 发现：无效客户编码可能在数据库外键约束处中断批次，未形成逐单失败结果。
- 修复：捕获 SQLite 完整性异常并转为该订单的失败明细，继续处理后续订单。
- 状态：已修复并回归通过

## 剩余风险

- 外部承运商接口使用模拟适配器，尚未验证真实接口限流、超时和报文差异。
- 本次为业务逻辑单元测试，HTTP 路由、浏览器交互需由集成测试与端到端测试补充。
- 语句覆盖率不等同于分支覆盖、路径覆盖和性能容量测试。

## 结论

共执行 40 个测试，40 个通过，通过率 100.00%。核心业务模块语句覆盖率 51.15%。测试发现的问题已修复并完成回归。
