"""Dual-backend store: SQLite locally or Postgres when DATABASE_URL is set."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time


def opp_hash(title, source_domain):
    return hashlib.sha256(
        f"{title.strip().lower()}|{source_domain.strip().lower()}".encode()
    ).hexdigest()[:16]


def connect(path="growthscout.db", use_postgres=True):
    database_url = os.environ.get("DATABASE_URL") if use_postgres else None
    if database_url:
        import psycopg

        connection = psycopg.connect(database_url, autocommit=True)
        schema = Path(__file__).resolve().parent.parent / "db" / "schema.sql"
        connection.execute(schema.read_text(encoding="utf-8"))
        connection.execute("ALTER TABLE approvals ADD COLUMN IF NOT EXISTS recipient TEXT")
        return _PG(connection)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.executescript(_SQLITE_SCHEMA)
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(approvals)").fetchall()
    }
    if "recipient" not in columns:
        connection.execute("ALTER TABLE approvals ADD COLUMN recipient TEXT")
        connection.commit()
    return _SQLite(connection)


_SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS opportunities (
    id TEXT PRIMARY KEY, category TEXT, title TEXT, source_url TEXT,
    source_domain TEXT, summary TEXT, first_seen INTEGER, last_seen INTEGER
);
CREATE TABLE IF NOT EXISTS scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT, opp_id TEXT, score INTEGER, band TEXT,
    rationale TEXT, evidence TEXT, recommended_action TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, opp_id TEXT, kind TEXT,
    subject TEXT, body TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS sent_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, opp_id TEXT, to_email TEXT,
    subject TEXT, tier TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS approvals (
    opp_id TEXT PRIMARY KEY, status TEXT, created INTEGER, recipient TEXT
);
CREATE INDEX IF NOT EXISTS sent_log_dedupe_idx
    ON sent_log(opp_id, to_email, subject);
"""


class _Base:
    draft_order_column = "id"

    def __init__(self, con):
        self.con = con

    def upsert_opportunity(self, opp):
        oid = opp_hash(opp["title"], opp["source_domain"])
        now = int(time.time())
        if self.fetch_one("SELECT 1 FROM opportunities WHERE id=%s", (oid,)):
            self._x("UPDATE opportunities SET last_seen=%s WHERE id=%s", (now, oid))
            return oid, False
        self._x(
            "INSERT INTO opportunities(id,category,title,source_url,source_domain,"
            "summary,first_seen,last_seen) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                oid, opp["category"], opp["title"], opp["source_url"],
                opp["source_domain"], opp.get("summary", ""), now, now,
            ),
        )
        return oid, True

    def save_score(self, oid, sc):
        self._x(
            "INSERT INTO scores(opp_id,score,band,rationale,evidence,"
            "recommended_action,created) VALUES(%s,%s,%s,%s,%s,%s,%s)",
            (
                oid, sc["score"], sc["confidence_band"], sc["rationale"],
                self._json(sc["evidence"]), sc["recommended_action"], int(time.time()),
            ),
        )

    def save_draft(self, oid, kind, subject, body):
        self._x(
            "INSERT INTO drafts(opp_id,kind,subject,body,created) VALUES(%s,%s,%s,%s,%s)",
            (oid, kind, subject, body, int(time.time())),
        )

    def log_sent(self, oid, to_email, subject, tier):
        self._x(
            "INSERT INTO sent_log(opp_id,to_email,subject,tier,created) VALUES(%s,%s,%s,%s,%s)",
            (oid, to_email, subject, tier, int(time.time())),
        )

    def set_approval(self, oid, status, recipient=None):
        if status not in {"pending", "approved", "rejected", "sent"}:
            raise ValueError(f"invalid approval status: {status}")
        self._x(
            "INSERT INTO approvals(opp_id,status,created,recipient) VALUES(%s,%s,%s,%s) "
            "ON CONFLICT(opp_id) DO UPDATE SET status=EXCLUDED.status,"
            "recipient=EXCLUDED.recipient,created=EXCLUDED.created",
            (oid, status, int(time.time()), recipient),
        )

    def fetch_all(self, sql, args=()):
        raise NotImplementedError

    def fetch_one(self, sql, args=()):
        raise NotImplementedError

    def _json(self, value):
        return json.dumps(value)


class _SQLite(_Base):
    draft_order_column = "rowid"

    def _q(self, sql):
        return sql.replace("%s", "?")

    def _x(self, sql, args=()):
        self.con.execute(self._q(sql), args)
        self.con.commit()

    def fetch_all(self, sql, args=()):
        return self.con.execute(self._q(sql), args).fetchall()

    def fetch_one(self, sql, args=()):
        return self.con.execute(self._q(sql), args).fetchone()


class _PG(_Base):
    draft_order_column = "id"

    def _x(self, sql, args=()):
        self.con.execute(sql, args)

    def fetch_all(self, sql, args=()):
        return self.con.execute(sql, args).fetchall()

    def fetch_one(self, sql, args=()):
        return self.con.execute(sql, args).fetchone()

    def _json(self, value):
        from psycopg.types.json import Json

        return Json(value)


def upsert_opportunity(con, opp):
    return con.upsert_opportunity(opp)


def save_score(con, oid, sc):
    con.save_score(oid, sc)


def save_draft(con, oid, kind, subject, body):
    con.save_draft(oid, kind, subject, body)


def log_sent(con, oid, to_email, subject, tier):
    con.log_sent(oid, to_email, subject, tier)


def set_approval(con, oid, status, recipient=None):
    con.set_approval(oid, status, recipient)
