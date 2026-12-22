-- =============================================================
-- 健身房会员管理系统 · 数据库物理设计（3NF）
-- 核心表：admin / members / coaches / courses / orders / appointments
-- 约束：主键、外键、唯一、CHECK 完整性约束
-- 触发器：购课加课时、预约扣课时、取消退课时、课时不足拦截
-- 视图：课程销量统计、教练工作量分析、财务月报
-- =============================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS admin (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS members (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT    NOT NULL,
    gender             TEXT    NOT NULL DEFAULT '男' CHECK (gender IN ('男', '女')),
    phone              TEXT    NOT NULL UNIQUE,
    join_date          TEXT    NOT NULL DEFAULT (date('now', 'localtime')),
    expire_date        TEXT    NOT NULL,
    remaining_sessions INTEGER NOT NULL DEFAULT 0 CHECK (remaining_sessions >= 0),
    status             TEXT    NOT NULL DEFAULT '正常' CHECK (status IN ('正常', '过期', '冻结'))
);

CREATE TABLE IF NOT EXISTS coaches (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL UNIQUE,
    specialty  TEXT NOT NULL DEFAULT '',
    hire_date  TEXT NOT NULL DEFAULT (date('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS courses (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    coach_id         INTEGER NOT NULL REFERENCES coaches (id),
    price            REAL NOT NULL CHECK (price >= 0),
    duration_minutes INTEGER NOT NULL DEFAULT 60 CHECK (duration_minutes > 0),
    description      TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS orders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id  INTEGER NOT NULL REFERENCES members (id),
    course_id  INTEGER NOT NULL REFERENCES courses (id),
    sessions   INTEGER NOT NULL CHECK (sessions > 0),
    amount     REAL NOT NULL CHECK (amount >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS appointments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id        INTEGER NOT NULL REFERENCES members (id),
    course_id        INTEGER NOT NULL REFERENCES courses (id),
    appointment_date TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT '已预约' CHECK (status IN ('已预约', '已完成', '已取消')),
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ---------------------------------------------------------------
-- 触发器：购课成功后会员剩余课时自动增加
-- ---------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_order_add_sessions
AFTER INSERT ON orders
BEGIN
    UPDATE members
       SET remaining_sessions = remaining_sessions + NEW.sessions
     WHERE id = NEW.member_id;
END;

-- ---------------------------------------------------------------
-- 触发器：预约前校验剩余课时（相当于存储过程中的前置检查）
-- ---------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_appointment_check
BEFORE INSERT ON appointments
WHEN NEW.status <> '已取消'
   AND (SELECT remaining_sessions FROM members WHERE id = NEW.member_id) < 1
BEGIN
    SELECT RAISE(ABORT, '会员剩余课时不足，无法预约');
END;

-- ---------------------------------------------------------------
-- 触发器：预约成功后会员剩余课时自动扣减
-- ---------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_appointment_deduct
AFTER INSERT ON appointments
WHEN NEW.status <> '已取消'
BEGIN
    UPDATE members
       SET remaining_sessions = remaining_sessions - 1
     WHERE id = NEW.member_id;
END;

-- ---------------------------------------------------------------
-- 触发器：预约取消后剩余课时自动退回
-- ---------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_appointment_refund
AFTER UPDATE OF status ON appointments
WHEN OLD.status <> '已取消' AND NEW.status = '已取消'
BEGIN
    UPDATE members
       SET remaining_sessions = remaining_sessions + 1
     WHERE id = NEW.member_id;
END;

-- ---------------------------------------------------------------
-- 触发器：已取消预约被恢复时重新扣减课时（课时不足则拦截）
-- ---------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_appointment_restore
BEFORE UPDATE OF status ON appointments
WHEN OLD.status = '已取消' AND NEW.status <> '已取消'
   AND (SELECT remaining_sessions FROM members WHERE id = NEW.member_id) < 1
BEGIN
    SELECT RAISE(ABORT, '会员剩余课时不足，无法恢复预约');
END;

CREATE TRIGGER IF NOT EXISTS trg_appointment_restore_deduct
AFTER UPDATE OF status ON appointments
WHEN OLD.status = '已取消' AND NEW.status <> '已取消'
BEGIN
    UPDATE members
       SET remaining_sessions = remaining_sessions - 1
     WHERE id = NEW.member_id;
END;

-- ---------------------------------------------------------------
-- 触发器：订单删除时回收课时（课时已被消耗则跳过，避免负值）
-- ---------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_order_remove_sessions
AFTER DELETE ON orders
WHEN (SELECT remaining_sessions FROM members WHERE id = OLD.member_id) >= OLD.sessions
BEGIN
    UPDATE members
       SET remaining_sessions = remaining_sessions - OLD.sessions
     WHERE id = OLD.member_id;
END;

-- ---------------------------------------------------------------
-- 视图：会员有效状态（过期会员状态自动变更的查询层实现）
-- ---------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_members AS
SELECT id, name, gender, phone, join_date, expire_date, remaining_sessions,
       CASE
           WHEN status = '冻结' THEN '冻结'
           WHEN expire_date < date('now', 'localtime') THEN '过期'
           ELSE '正常'
       END AS status
  FROM members;

-- ---------------------------------------------------------------
-- 视图：课程销量统计（多表连接 + 聚合函数）
-- ---------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_course_sales AS
SELECT c.id,
       c.name  AS course_name,
       co.name AS coach_name,
       c.price,
       COUNT(o.id)                  AS order_count,
       COALESCE(SUM(o.sessions), 0) AS sold_sessions,
       COALESCE(SUM(o.amount), 0)   AS revenue
  FROM courses c
  JOIN coaches co ON co.id = c.coach_id
  LEFT JOIN orders o ON o.course_id = c.id
 GROUP BY c.id
 ORDER BY revenue DESC;

-- ---------------------------------------------------------------
-- 视图：教练工作量分析（多表连接 + 条件聚合）
-- ---------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_coach_workload AS
SELECT co.id,
       co.name      AS coach_name,
       co.specialty,
       COUNT(DISTINCT c.id) AS course_count,
       COUNT(a.id)          AS appointment_count,
       COALESCE(SUM(CASE WHEN a.status = '已完成' THEN 1 ELSE 0 END), 0) AS completed_count,
       COALESCE(SUM(CASE WHEN a.status = '已预约' THEN 1 ELSE 0 END), 0) AS upcoming_count
  FROM coaches co
  LEFT JOIN courses c      ON c.coach_id = co.id
  LEFT JOIN appointments a ON a.course_id = c.id AND a.status <> '已取消'
 GROUP BY co.id
 ORDER BY appointment_count DESC;

-- ---------------------------------------------------------------
-- 视图：财务月报（按月份聚合营收，支撑秒级财务统计）
-- ---------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_finance AS
SELECT strftime('%Y-%m', created_at) AS month,
       COUNT(*)    AS order_count,
       SUM(amount) AS revenue
  FROM orders
 GROUP BY month
 ORDER BY month;
