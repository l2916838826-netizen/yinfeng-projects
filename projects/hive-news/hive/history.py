"""本地 SQLite 记录与复核。数据库只保留显式保存的分类。"""
from __future__ import annotations

import csv
import io
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .text import LABELS


class History:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created TEXT NOT NULL, text TEXT NOT NULL,
                    model TEXT NOT NULL, label TEXT NOT NULL, confidence REAL,
                    elapsed_ms REAL NOT NULL, result TEXT NOT NULL,
                    correction TEXT
                );
                CREATE INDEX IF NOT EXISTS entries_model ON entries(model);
                CREATE INDEX IF NOT EXISTS entries_label ON entries(label);
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        return db

    def add(self, items):
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(self.connect()) as db, db:
            for text, result in items:
                cur = db.execute(
                    """INSERT INTO entries(created,text,model,label,confidence,elapsed_ms,result)
                       VALUES (?,?,?,?,?,?,?)""",
                    (timestamp, text, result["model"], result["label"], result["confidence"],
                     result["elapsed_ms"], json.dumps(result, ensure_ascii=False, allow_nan=False)))
                result["id"] = cur.lastrowid
                result["created"] = timestamp

    @staticmethod
    def where(q="", label="", model="", review_state="0"):
        conditions, values = ["1=1"], []
        if q:
            conditions.append("instr(lower(text), lower(?)) > 0")
            values.append(q)
        if label:
            conditions.append("label = ?")
            values.append(label)
        if model:
            conditions.append("model = ?")
            values.append(model)
        if review_state == "1":
            conditions.append("correction IS NOT NULL")
        elif review_state in ("pending", "unreviewed"):
            conditions.append("correction IS NULL")
            if review_state == "pending":
                conditions.append("COALESCE(json_extract(result, '$.review'), '') <> ''")
        return " WHERE " + " AND ".join(conditions), values

    def page(self, limit=10, offset=0, **filters):
        clause, args = self.where(**filters)
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            total = db.execute("SELECT count(*) FROM entries" + clause, args).fetchone()[0]
            rows = db.execute(
                "SELECT id,created,text,model,label,confidence,elapsed_ms,correction,"
                "json_extract(result,'$.review') AS review FROM entries" +
                clause + " ORDER BY id DESC LIMIT ? OFFSET ?", (*args, limit, offset))
            return {"total": total, "rows": [dict(r) for r in rows], "offset": offset, "limit": limit}

    def get(self, entry_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM entries WHERE id=?", (entry_id,)).fetchone()
            if not row:
                return None
            result = json.loads(row["result"])
            return {**result, "id": entry_id, "created": row["created"], "text": row["text"],
                    "correction": row["correction"]}

    def correct(self, entry_id, label):
        if label is not None and label not in LABELS:
            raise ValueError("请选择已有频道")
        with closing(self.connect()) as db, db:
            return db.execute("UPDATE entries SET correction=? WHERE id=?", (label, entry_id)).rowcount

    def delete(self, entry_id):
        with closing(self.connect()) as db, db:
            return db.execute("DELETE FROM entries WHERE id=?", (entry_id,)).rowcount

    def export(self, **filters):
        clause, args = self.where(**filters)
        yield "\ufeff" + csv_line(["text", "label", "prediction", "confidence", "model", "elapsed_ms",
                                  "created_utc", "reviewed"])
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT text,label,confidence,model,elapsed_ms,created,correction FROM entries" +
                clause + " ORDER BY id DESC", args)
            for row in rows:
                yield csv_line([row["text"], row["correction"] or row["label"], row["label"],
                                row["confidence"], row["model"], row["elapsed_ms"],
                                row["created"], int(row["correction"] is not None)])


def csv_line(values):
    buf = io.StringIO(newline="")
    safe = []
    for x in values:
        if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")):
            x = "'" + x
        safe.append(x)
    csv.writer(buf).writerow(safe)
    return buf.getvalue()
