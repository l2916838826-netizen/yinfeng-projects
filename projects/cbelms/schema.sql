PRAGMA foreign_keys = ON;

-- ============================================================
-- CBELMS 跨境电商物流管理系统
-- 数据库物理设计：主数据、业务单据、费用结算、系统审计
-- ============================================================

CREATE TABLE IF NOT EXISTS sys_role (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    permissions TEXT NOT NULL DEFAULT '[]',
    data_scope  TEXT NOT NULL DEFAULT 'all'
                CHECK (data_scope IN ('all', 'customer', 'warehouse')),
    status      TEXT NOT NULL DEFAULT '启用'
                CHECK (status IN ('启用', '停用'))
);

CREATE TABLE IF NOT EXISTS base_customer (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    code              TEXT NOT NULL UNIQUE,
    name              TEXT NOT NULL,
    country           TEXT NOT NULL DEFAULT 'CN',
    settlement_method TEXT NOT NULL DEFAULT '月结',
    currency          TEXT NOT NULL DEFAULT 'CNY',
    credit_days       INTEGER NOT NULL DEFAULT 30 CHECK (credit_days >= 0),
    discount_rate     REAL NOT NULL DEFAULT 1.0
                       CHECK (discount_rate > 0 AND discount_rate <= 1),
    status            TEXT NOT NULL DEFAULT '启用'
                       CHECK (status IN ('启用', '停用')),
    created_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sys_user (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    username            TEXT NOT NULL UNIQUE,
    display_name        TEXT NOT NULL,
    password_hash       TEXT NOT NULL,
    password_salt       TEXT NOT NULL,
    department          TEXT NOT NULL DEFAULT '',
    position            TEXT NOT NULL DEFAULT '',
    role_id             INTEGER NOT NULL REFERENCES sys_role(id),
    customer_id         INTEGER REFERENCES base_customer(id),
    status              TEXT NOT NULL DEFAULT '启用'
                         CHECK (status IN ('启用', '停用')),
    failed_attempts     INTEGER NOT NULL DEFAULT 0,
    locked_until        TEXT,
    last_login          TEXT,
    password_changed_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    created_at          TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sys_session (
    token      TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES sys_user(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sys_param (
    param_key   TEXT PRIMARY KEY,
    param_value TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    updated_by  TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sys_operation_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    operator      TEXT NOT NULL,
    module        TEXT NOT NULL,
    action        TEXT NOT NULL,
    biz_no        TEXT NOT NULL DEFAULT '',
    before_after  TEXT NOT NULL DEFAULT '',
    ip            TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sys_interface_log (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    interface_code   TEXT NOT NULL,
    direction        TEXT NOT NULL,
    biz_no           TEXT NOT NULL DEFAULT '',
    request_summary  TEXT NOT NULL DEFAULT '',
    response_summary TEXT NOT NULL DEFAULT '',
    duration_ms      INTEGER NOT NULL DEFAULT 0,
    result           TEXT NOT NULL DEFAULT '成功',
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS base_consignee (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES base_customer(id),
    name        TEXT NOT NULL,
    phone       TEXT NOT NULL,
    email       TEXT NOT NULL DEFAULT '',
    country     TEXT NOT NULL,
    state       TEXT NOT NULL DEFAULT '',
    city        TEXT NOT NULL,
    postcode    TEXT NOT NULL,
    address     TEXT NOT NULL,
    is_default  INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    status      TEXT NOT NULL DEFAULT '启用'
                CHECK (status IN ('启用', '停用')),
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS base_goods (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    sku                 TEXT NOT NULL UNIQUE,
    name_cn             TEXT NOT NULL,
    name_en             TEXT NOT NULL DEFAULT '',
    material            TEXT NOT NULL DEFAULT '',
    usage_desc          TEXT NOT NULL DEFAULT '',
    brand               TEXT NOT NULL DEFAULT '',
    unit_weight         REAL NOT NULL DEFAULT 0 CHECK (unit_weight >= 0),
    declared_price      REAL NOT NULL CHECK (declared_price >= 0),
    hs_code             TEXT NOT NULL DEFAULT '',
    unit                TEXT NOT NULL DEFAULT '件',
    restricted_countries TEXT NOT NULL DEFAULT '',
    status              TEXT NOT NULL DEFAULT '启用'
                        CHECK (status IN ('启用', '停用')),
    created_at          TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS base_warehouse (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    code     TEXT NOT NULL UNIQUE,
    name     TEXT NOT NULL,
    city     TEXT NOT NULL,
    address  TEXT NOT NULL DEFAULT '',
    port     TEXT NOT NULL DEFAULT '',
    status   TEXT NOT NULL DEFAULT '启用'
             CHECK (status IN ('启用', '停用')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS base_location (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    warehouse_id INTEGER NOT NULL REFERENCES base_warehouse(id),
    code         TEXT NOT NULL,
    name         TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT '空闲'
                 CHECK (status IN ('空闲', '占用', '停用')),
    UNIQUE (warehouse_id, code)
);

CREATE TABLE IF NOT EXISTS base_channel (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT NOT NULL UNIQUE,
    carrier_code     TEXT NOT NULL,
    carrier_name     TEXT NOT NULL,
    name             TEXT NOT NULL,
    countries        TEXT NOT NULL DEFAULT '',
    min_weight       REAL NOT NULL DEFAULT 0 CHECK (min_weight >= 0),
    max_weight       REAL NOT NULL DEFAULT 30 CHECK (max_weight > 0),
    max_length       REAL NOT NULL DEFAULT 100 CHECK (max_length > 0),
    volume_factor    REAL NOT NULL DEFAULT 5000 CHECK (volume_factor > 0),
    rounding_rule    TEXT NOT NULL DEFAULT 'ceil_0.5'
                     CHECK (rounding_rule IN ('ceil_0.1', 'ceil_0.5', 'round_0.5')),
    min_chargeable   REAL NOT NULL DEFAULT 0.5 CHECK (min_chargeable >= 0),
    transit_days     INTEGER NOT NULL DEFAULT 7 CHECK (transit_days > 0),
    on_time_rate     REAL NOT NULL DEFAULT 0.95
                     CHECK (on_time_rate >= 0 AND on_time_rate <= 1),
    status           TEXT NOT NULL DEFAULT '启用'
                     CHECK (status IN ('启用', '停用')),
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS base_rate (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id      INTEGER NOT NULL REFERENCES base_channel(id),
    country         TEXT NOT NULL,
    first_weight    REAL NOT NULL CHECK (first_weight > 0),
    first_price     REAL NOT NULL CHECK (first_price >= 0),
    add_step        REAL NOT NULL CHECK (add_step > 0),
    add_price       REAL NOT NULL CHECK (add_price >= 0),
    min_chargeable  REAL NOT NULL DEFAULT 0.5 CHECK (min_chargeable >= 0),
    rounding_rule   TEXT NOT NULL DEFAULT 'ceil_0.5'
                    CHECK (rounding_rule IN ('ceil_0.1', 'ceil_0.5', 'round_0.5')),
    fuel_rate       REAL NOT NULL DEFAULT 0 CHECK (fuel_rate >= 0),
    remote_fee      REAL NOT NULL DEFAULT 0 CHECK (remote_fee >= 0),
    overweight_fee  REAL NOT NULL DEFAULT 0 CHECK (overweight_fee >= 0),
    currency        TEXT NOT NULL DEFAULT 'CNY',
    discount_rate   REAL NOT NULL DEFAULT 1.0
                    CHECK (discount_rate > 0 AND discount_rate <= 1),
    effective_date  TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT '启用'
                    CHECK (status IN ('启用', '停用')),
    created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (channel_id, country, effective_date)
);

CREATE TABLE IF NOT EXISTS base_exchange_rate (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    currency   TEXT NOT NULL,
    rate       REAL NOT NULL CHECK (rate > 0),
    rate_date  TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT '手工维护',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (currency, rate_date)
);

CREATE TABLE IF NOT EXISTS ord_order (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no           TEXT NOT NULL UNIQUE,
    platform_code      TEXT NOT NULL,
    platform_order_no  TEXT NOT NULL,
    customer_id        INTEGER NOT NULL REFERENCES base_customer(id),
    consignee_id       INTEGER NOT NULL REFERENCES base_consignee(id),
    status             TEXT NOT NULL DEFAULT '待校验'
                       CHECK (status IN (
                           '待校验', '待审核', '已审核', '已集运', '作业中',
                           '已出库', '已交运', '运输中', '已签收',
                           '异常处理中', '已取消', '归档结算'
                       )),
    dest_country       TEXT NOT NULL,
    warehouse_id       INTEGER REFERENCES base_warehouse(id),
    channel_id         INTEGER REFERENCES base_channel(id),
    declared_total     REAL NOT NULL DEFAULT 0 CHECK (declared_total >= 0),
    review_note        TEXT NOT NULL DEFAULT '',
    validation_message TEXT NOT NULL DEFAULT '',
    source             TEXT NOT NULL DEFAULT '客服录入'
                       CHECK (source IN ('平台接口', '文件导入', '客服录入', '客户自助')),
    created_by         TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at         TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (platform_code, platform_order_no)
);

CREATE TABLE IF NOT EXISTS ord_order_item (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id      INTEGER NOT NULL REFERENCES ord_order(id) ON DELETE CASCADE,
    sku           TEXT NOT NULL,
    qty           INTEGER NOT NULL CHECK (qty > 0),
    declared_price REAL NOT NULL CHECK (declared_price >= 0),
    declared_name TEXT NOT NULL,
    hs_code       TEXT NOT NULL DEFAULT '',
    UNIQUE (order_id, sku)
);

CREATE TABLE IF NOT EXISTS ord_order_status_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no   TEXT NOT NULL,
    from_status TEXT NOT NULL DEFAULT '',
    to_status  TEXT NOT NULL,
    operator   TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT '管理端',
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS ord_batch (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_no    TEXT NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES base_customer(id),
    dest_country TEXT NOT NULL,
    channel_id  INTEGER NOT NULL REFERENCES base_channel(id),
    cutoff_time TEXT NOT NULL,
    package_count INTEGER NOT NULL DEFAULT 0,
    status      TEXT NOT NULL DEFAULT '待作业'
                CHECK (status IN ('待作业', '作业中', '已出库', '已关闭')),
    created_by  TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS wms_package (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    package_no        TEXT NOT NULL UNIQUE,
    order_id          INTEGER NOT NULL UNIQUE REFERENCES ord_order(id),
    batch_id          INTEGER NOT NULL REFERENCES ord_batch(id),
    warehouse_id      INTEGER NOT NULL REFERENCES base_warehouse(id),
    location_code     TEXT NOT NULL DEFAULT '',
    actual_weight     REAL NOT NULL DEFAULT 0 CHECK (actual_weight >= 0),
    length_cm         REAL NOT NULL DEFAULT 0 CHECK (length_cm >= 0),
    width_cm          REAL NOT NULL DEFAULT 0 CHECK (width_cm >= 0),
    height_cm         REAL NOT NULL DEFAULT 0 CHECK (height_cm >= 0),
    volume_cm3        REAL NOT NULL DEFAULT 0 CHECK (volume_cm3 >= 0),
    chargeable_weight REAL NOT NULL DEFAULT 0 CHECK (chargeable_weight >= 0),
    status            TEXT NOT NULL DEFAULT '待收货'
                      CHECK (status IN (
                          '待收货', '已收货', '已称重量方', '已上架',
                          '拣货中', '已打包', '已出库'
                      )),
    received_at       TEXT,
    measured_at       TEXT,
    stocked_at        TEXT,
    packed_at         TEXT,
    outbound_at       TEXT,
    handover_person   TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS wms_package_event (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    package_no  TEXT NOT NULL,
    from_status TEXT NOT NULL DEFAULT '',
    to_status   TEXT NOT NULL,
    operator    TEXT NOT NULL,
    device      TEXT NOT NULL DEFAULT '管理端',
    detail      TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS wms_stock (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    warehouse_id INTEGER NOT NULL REFERENCES base_warehouse(id),
    location_code TEXT NOT NULL,
    sku         TEXT NOT NULL,
    quantity    INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (warehouse_id, location_code, sku)
);

CREATE TABLE IF NOT EXISTS wms_handover (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    handover_no    TEXT NOT NULL UNIQUE,
    batch_id       INTEGER NOT NULL REFERENCES ord_batch(id),
    package_count  INTEGER NOT NULL CHECK (package_count > 0),
    handover_person TEXT NOT NULL,
    carrier_name   TEXT NOT NULL,
    signed_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    created_by     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tms_waybill (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    waybill_no    TEXT NOT NULL UNIQUE,
    package_no    TEXT NOT NULL UNIQUE,
    carrier_no    TEXT NOT NULL,
    channel_id    INTEGER NOT NULL REFERENCES base_channel(id),
    label_path    TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT '待生成'
                  CHECK (status IN (
                      '待生成', '已生成', '已打印', '已揽收', '已上网',
                      '派送中', '已签收', '退回', '丢失'
                  )),
    printed_count INTEGER NOT NULL DEFAULT 0 CHECK (printed_count >= 0),
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS tms_print_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    waybill_no   TEXT NOT NULL,
    print_type   TEXT NOT NULL DEFAULT '首次打印',
    reason       TEXT NOT NULL DEFAULT '',
    operator     TEXT NOT NULL,
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS tms_track (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    waybill_no  TEXT NOT NULL,
    node_code   TEXT NOT NULL,
    node_time   TEXT NOT NULL,
    raw_desc    TEXT NOT NULL DEFAULT '',
    source      TEXT NOT NULL DEFAULT '承运商接口',
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (waybill_no, node_code, node_time)
);

CREATE TABLE IF NOT EXISTS cus_declaration (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    declaration_no TEXT NOT NULL UNIQUE,
    waybill_no     TEXT NOT NULL UNIQUE,
    dest_country   TEXT NOT NULL,
    declared_value REAL NOT NULL CHECK (declared_value >= 0),
    status         TEXT NOT NULL DEFAULT '资料待生成'
                   CHECK (status IN (
                       '资料待生成', '资料已生成', '已提交', '查验中',
                       '已放行', '已退单'
                   )),
    reject_reason  TEXT NOT NULL DEFAULT '',
    doc_path       TEXT NOT NULL DEFAULT '',
    attachment     TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS fin_fee_detail (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    biz_no      TEXT NOT NULL,
    bill_id     INTEGER REFERENCES fin_bill(id),
    customer_id INTEGER REFERENCES base_customer(id),
    channel_id  INTEGER REFERENCES base_channel(id),
    fee_item    TEXT NOT NULL,
    amount      REAL NOT NULL DEFAULT 0,
    currency    TEXT NOT NULL DEFAULT 'CNY',
    exchange_rate REAL NOT NULL DEFAULT 1 CHECK (exchange_rate > 0),
    direction   INTEGER NOT NULL CHECK (direction IN (1, 2)),
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS fin_bill (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_no      TEXT NOT NULL UNIQUE,
    owner_type   INTEGER NOT NULL CHECK (owner_type IN (1, 2)),
    owner_id     INTEGER NOT NULL,
    period       TEXT NOT NULL,
    currency     TEXT NOT NULL DEFAULT 'CNY',
    total_amount REAL NOT NULL DEFAULT 0,
    status       TEXT NOT NULL DEFAULT '草稿'
                 CHECK (status IN ('草稿', '待确认', '已确认', '已对账', '已结算', '有差异')),
    locked       INTEGER NOT NULL DEFAULT 0 CHECK (locked IN (0, 1)),
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    confirmed_at TEXT
);

CREATE TABLE IF NOT EXISTS fin_bill_diff (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_no     TEXT NOT NULL REFERENCES fin_bill(bill_no),
    diff_amount REAL NOT NULL DEFAULT 0,
    reason      TEXT NOT NULL,
    result      TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT '待审批'
                CHECK (status IN ('待审批', '已通过', '已驳回')),
    approver    TEXT NOT NULL DEFAULT '',
    created_by  TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS cus_ticket (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_no   TEXT NOT NULL UNIQUE,
    waybill_no  TEXT NOT NULL DEFAULT '',
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category    TEXT NOT NULL DEFAULT '异常件',
    status      TEXT NOT NULL DEFAULT '待处理'
                CHECK (status IN ('待处理', '处理中', '已关闭')),
    assignee    TEXT NOT NULL DEFAULT '',
    resolution  TEXT NOT NULL DEFAULT '',
    created_by  TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS cus_claim (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_no     TEXT NOT NULL UNIQUE,
    waybill_no   TEXT NOT NULL,
    amount       REAL NOT NULL DEFAULT 0 CHECK (amount >= 0),
    reason       TEXT NOT NULL,
    evidence     TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT '待处理'
                 CHECK (status IN ('待处理', '审核中', '已赔付', '已驳回')),
    result       TEXT NOT NULL DEFAULT '',
    created_by   TEXT NOT NULL,
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_order_customer ON ord_order(customer_id);
CREATE INDEX IF NOT EXISTS idx_order_status ON ord_order(status);
CREATE INDEX IF NOT EXISTS idx_order_created ON ord_order(created_at);
CREATE INDEX IF NOT EXISTS idx_package_batch ON wms_package(batch_id);
CREATE INDEX IF NOT EXISTS idx_track_waybill_time ON tms_track(waybill_no, node_time);
CREATE INDEX IF NOT EXISTS idx_fee_biz_direction ON fin_fee_detail(biz_no, direction);
CREATE INDEX IF NOT EXISTS idx_operation_log_time ON sys_operation_log(created_at);

CREATE VIEW IF NOT EXISTS v_order_summary AS
SELECT o.*,
       c.name AS customer_name,
       cs.name AS consignee_name,
       cs.phone AS consignee_phone,
       cs.country AS consignee_country,
       cs.city AS consignee_city,
       b.batch_no,
       p.package_no,
       w.waybill_no,
       w.status AS waybill_status,
       COALESCE(p.actual_weight, 0) AS actual_weight,
       COALESCE(p.chargeable_weight, 0) AS chargeable_weight,
       COALESCE(p.status, '') AS package_status
  FROM ord_order o
  JOIN base_customer c ON c.id = o.customer_id
  JOIN base_consignee cs ON cs.id = o.consignee_id
  LEFT JOIN wms_package p ON p.order_id = o.id
  LEFT JOIN ord_batch b ON b.id = p.batch_id
  LEFT JOIN tms_waybill w ON w.package_no = p.package_no;

CREATE VIEW IF NOT EXISTS v_package_summary AS
SELECT p.*, o.order_no, o.customer_id, o.channel_id, o.dest_country,
       c.name AS customer_name, ch.code AS channel_code,
       ch.name AS channel_name, b.batch_no, w.waybill_no, w.status AS waybill_status
  FROM wms_package p
  JOIN ord_order o ON o.id = p.order_id
  JOIN base_customer c ON c.id = o.customer_id
  JOIN base_channel ch ON ch.id = o.channel_id
  JOIN ord_batch b ON b.id = p.batch_id
  LEFT JOIN tms_waybill w ON w.package_no = p.package_no;
