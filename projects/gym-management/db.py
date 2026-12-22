# -*- coding: utf-8 -*-
"""
统一数据库工具模块
-----------------
集中封装连接获取、密码散列、事务执行与初始化逻辑，
对应原桌面版中的 JDBC 工具类（DBUtil），避免连接代码散落各处。
"""
import hashlib
import os
import random
import sqlite3
from datetime import date, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "gym.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def get_conn():
    """获取数据库连接（统一入口，集中处理驱动加载与连接异常）。"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def refresh_member_status(conn):
    """过期会员状态自动变更：到期日早于今天的正常会员置为「过期」。"""
    conn.execute(
        "UPDATE members SET status = '过期' "
        "WHERE status = '正常' AND expire_date < date('now', 'localtime')"
    )


def query(sql, params=()):
    """执行查询并返回 dict 列表，查询前自动刷新会员过期状态。"""
    with get_conn() as conn:
        refresh_member_status(conn)
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    """执行写操作并提交事务，返回自增主键；约束/触发器异常向上抛出。"""
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def init_db():
    """建库建表：首次启动时写入演示数据。"""
    first_run = not os.path.exists(DB_PATH)
    with get_conn() as conn:
        with open(SCHEMA_PATH, encoding="utf-8") as f:
            conn.executescript(f.read())
        if first_run:
            seed(conn)
        conn.commit()


def seed(conn):
    """写入演示数据：管理员、教练、课程、会员、订单与预约。"""
    rng = random.Random(42)
    today = date.today()

    conn.execute(
        "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
        ("admin", hash_password("admin123")),
    )

    coaches = [
        ("演示教练甲", "000-0000-0001", "增肌塑形", "2021-03-01"),
        ("演示教练乙", "000-0000-0002", "瑜伽普拉提", "2020-06-15"),
        ("演示教练丙", "000-0000-0003", "搏击格斗", "2022-01-10"),
        ("演示教练丁", "000-0000-0004", "有氧燃脂", "2023-04-20"),
        ("演示教练戊", "000-0000-0005", "产后恢复", "2021-11-05"),
    ]
    conn.executemany(
        "INSERT INTO coaches (name, phone, specialty, hire_date) VALUES (?, ?, ?, ?)",
        coaches,
    )

    courses = [
        ("私教增肌课", 1, 300, 60, "一对一力量训练，定制增肌计划"),
        ("力量塑形团课", 1, 120, 60, "小团课形式，全身力量塑形"),
        ("高温瑜伽", 2, 150, 75, "高温环境下瑜伽练习，深度拉伸"),
        ("普拉提核心床", 2, 180, 60, "器械普拉提，强化核心稳定"),
        ("搏击体能课", 3, 160, 60, "拳击与体能结合的综合训练"),
        ("泰拳入门", 3, 200, 90, "泰拳基础技术与条件实战"),
        ("动感单车", 4, 80, 45, "高强度有氧骑行团课"),
        ("产后修复瑜伽", 5, 160, 60, "产后体态恢复与盆底肌训练"),
    ]
    conn.executemany(
        "INSERT INTO courses (name, coach_id, price, duration_minutes, description)"
        " VALUES (?, ?, ?, ?, ?)",
        courses,
    )

    # 仅使用明确标注为演示记录的数据；公开版本不包含真实姓名或手机号。
    member_names = [
        (f"演示会员{i:02d}", "男" if i % 2 else "女")
        for i in range(1, 13)
    ]
    for i, (name, gender) in enumerate(member_names, start=1):
        join = today - timedelta(days=rng.randint(30, 420))
        if i <= 2:      # 两名已过期会员，用于演示状态自动变更
            expire = today - timedelta(days=rng.randint(5, 40))
        elif i <= 4:    # 两名即将到期会员
            expire = today + timedelta(days=rng.randint(3, 20))
        else:
            expire = today + timedelta(days=rng.randint(60, 400))
        conn.execute(
            "INSERT INTO members (name, gender, phone, join_date, expire_date)"
            " VALUES (?, ?, ?, ?, ?)",
            (name, gender, "000-0000-%04d" % i, join.isoformat(), expire.isoformat()),
        )

    price_map = {c: p for c, p in conn.execute("SELECT id, price FROM courses")}

    # 购课订单：分布在近 180 天，触发器自动为会员累加剩余课时
    for _ in range(48):
        member_id = rng.randint(1, len(member_names))
        course_id = rng.randint(1, len(courses))
        sessions = rng.choice([5, 10, 20])
        created = today - timedelta(days=rng.randint(0, 180))
        created_at = "%s %02d:%02d:00" % (
            created.isoformat(), rng.randint(9, 20), rng.randint(10, 59))
        conn.execute(
            "INSERT INTO orders (member_id, course_id, sessions, amount, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (member_id, course_id, sessions, price_map[course_id] * sessions, created_at),
        )

    # 预约记录：过去的标记为已完成，未来的为已预约，少量取消
    active_members = [
        r[0] for r in conn.execute(
            "SELECT id FROM members WHERE expire_date >= date('now', 'localtime')"
        )
    ]
    for _ in range(26):
        member_id = rng.choice(active_members)
        remaining = conn.execute(
            "SELECT remaining_sessions FROM members WHERE id = ?", (member_id,)
        ).fetchone()[0]
        if remaining < 1:
            continue
        course_id = rng.randint(1, len(courses))
        day = today + timedelta(days=rng.randint(-20, 10))
        roll = rng.random()
        if day < today:
            status = "已完成" if roll > 0.15 else "已取消"
        else:
            status = "已预约" if roll > 0.1 else "已取消"
        conn.execute(
            "INSERT INTO appointments (member_id, course_id, appointment_date, status)"
            " VALUES (?, ?, ?, ?)",
            (member_id, course_id, day.isoformat(), status),
        )

    # 保证今天有预约，仪表盘不为空
    for member_id in active_members[:3]:
        remaining = conn.execute(
            "SELECT remaining_sessions FROM members WHERE id = ?", (member_id,)
        ).fetchone()[0]
        if remaining < 1:
            continue
        conn.execute(
            "INSERT INTO appointments (member_id, course_id, appointment_date, status)"
            " VALUES (?, ?, ?, '已预约')",
            (member_id, rng.randint(1, len(courses)), today.isoformat()),
        )
