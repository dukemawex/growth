"""Dual-backend store: SQLite (local/dry-run/tests) or Postgres (when DATABASE_URL set).

The Postgres path is what the engine and the Vercel dashboard share.
"""
import os
import hashlib
import json
import time

USE_PG = bool(os.environ.get("DATABASE_URL"))


def opp_hash(title, source_domain):
    return hashlib.sha256(f"{title.strip().lower()}|{source_domain.strip().lower()}".encode()).hexdigest()[:16]


# ---------- connection ----------
def connect(path="growthscout.db"):
    if USE_PG:
        import psycopg
        con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        with open(os.path.join(os.path.dirname(__file__), "..", "db", "schema.sql")) as fh:
            con.execute(fh.read())
        return _PG(con)
    import sqlite3
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(_SQLITE_SCHEMA)
    return _SQLite(con)


_SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS opportunities (id TEXT PRIMARY KEY, category TEXT, title TEXT, source_url TEXT, source_domain TEXT, summary TEXT, first_seen INTEGER, last_seen INTEGER);
CREATE TABLE IF NOT EXISTS scores (opp_id TEXT, score INTEGER, band TEXT, rationale TEXT, evidence TEXT, recommended_action TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS drafts (opp_id TEXT, kind TEXT, subject TEXT, body TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS sent_log (opp_id TEXT, to_email TEXT, subject TEXT, tier TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS approvals (opp_id TEXT PRIMARY KEY, status TEXT, created INTEGER);
"""


class _Base:
    def __init__(self, con):
        self.con = con

    def upsert_opportunity(self, opp):
        oid = opp_hash(opp["title"], opp["source_domain"])
        now = int(time.time())
        if self._exists(oid):
            self._x("UPDATE opportunities SET last_seen=%s WHERE id=%s", (now, oid))
            return oid, False
        self._x("INSERT INTO opportunities(id,category,title,source_url,source_domain,summary,first_seen,last_seen) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                (oid, opp["category"], opp["title"], opp["source_url"], opp["source_domain"], opp.get("summary", ""), now, now))
        return oid, True

    def save_score(self, oid, sc):
        self._x("INSERT INTO scores(opp_id,score,band,rationale,evidence,recommended_action,created) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                (oid, sc["score"], sc["confidence_band"], sc["rationale"], self._json(sc["evidence"]), sc["recommended_action"], int(time.time())))

    def save_draft(self, oid, kind, subject, body):
        self._x("INSERT INTO drafts(opp_id,kind,subject,body,created) VALUES(%s,%s,%s,%s,%s)", (oid, kind, subject, body, int(time.time())))

    def log_sent(self, oid, to_email, subject, tier):
        self._x("INSERT INTO sent_log(opp_id,to_email,subject,tier,created) VALUES(%s,%s,%s,%s,%s)", (oid, to_email, subject, tier, int(time.time())))

    def set_approval(self, oid, status):
        self._upsert_approval(oid, status)


class _SQLite(_Base):
    def _q(self, s):
        return s.replace("%s", "?")

    def _x(self, sql, args=()):
        self.con.execute(self._q(sql), args); self.con.commit()

    def _exists(self, oid):
        return self.con.execute("SELECT 1 FROM opportunities WHERE id=?", (oid,)).fetchone() is not None

    def _json(self, v):
        return json.dumps(v)

    def _upsert_approval(self, oid, status):
        self.con.execute("INSERT INTO approvals(opp_id,status,created) VALUES(?,?,?) ON CONFLICT(opp_id) DO UPDATE SET status=excluded.status", (oid, status, int(time.time()))); self.con.commit()


class _PG(_Base):
    def _x(self, sql, args=()):
        self.con.execute(sql, args)

    def _exists(self, oid):
        return self.con.execute("SELECT 1 FROM opportunities WHERE id=%s", (oid,)).fetchone() is not None

    def _json(self, v):
        from psycopg.types.json import Json
        return Json(v)

    def _upsert_approval(self, oid, status):
        self.con.execute("INSERT INTO approvals(opp_id,status,created) VALUES(%s,%s,%s) ON CONFLICT(opp_id) DO UPDATE SET status=EXCLUDED.status", (oid, status, int(time.time())))


# module-level wrappers so existing calls keep working
def upsert_opportunity(con, opp): return con.upsert_opportunity(opp)
def save_score(con, oid, sc): con.save_score(oid, sc)
def save_draft(con, oid, kind, subject, body): con.save_draft(oid, kind, subject, body)
def log_sent(con, oid, to_email, subject, tier): con.log_sent(oid, to_email, subject, tier)
def set_approval(con, oid, status): con.set_approval(oid, status)
