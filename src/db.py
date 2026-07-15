import sqlite3
import hashlib
import json
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS opportunities (
  id TEXT PRIMARY KEY,
  category TEXT, title TEXT, source_url TEXT, source_domain TEXT,
  summary TEXT, first_seen INTEGER, last_seen INTEGER
);
CREATE TABLE IF NOT EXISTS scores (
  opp_id TEXT, score INTEGER, band TEXT, rationale TEXT,
  evidence TEXT, recommended_action TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS drafts (
  opp_id TEXT, kind TEXT, subject TEXT, body TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS sent_log (
  opp_id TEXT, to_email TEXT, subject TEXT, tier TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS approvals (
  opp_id TEXT PRIMARY KEY, status TEXT, created INTEGER
);
"""


def opp_hash(title, source_domain):
    return hashlib.sha256(f"{title.strip().lower()}|{source_domain.strip().lower()}".encode()).hexdigest()[:16]


def connect(path="growthscout.db"):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def upsert_opportunity(con, opp):
    oid = opp_hash(opp["title"], opp["source_domain"])
    now = int(time.time())
    existing = con.execute("SELECT id FROM opportunities WHERE id=?", (oid,)).fetchone()
    if existing:
        con.execute("UPDATE opportunities SET last_seen=? WHERE id=?", (now, oid))
        con.commit()
        return oid, False
    con.execute(
        "INSERT INTO opportunities(id,category,title,source_url,source_domain,summary,first_seen,last_seen) VALUES(?,?,?,?,?,?,?,?)",
        (oid, opp["category"], opp["title"], opp["source_url"], opp["source_domain"], opp.get("summary", ""), now, now),
    )
    con.commit()
    return oid, True


def save_score(con, oid, sc):
    con.execute(
        "INSERT INTO scores(opp_id,score,band,rationale,evidence,recommended_action,created) VALUES(?,?,?,?,?,?,?)",
        (oid, sc["score"], sc["confidence_band"], sc["rationale"], json.dumps(sc["evidence"]), sc["recommended_action"], int(time.time())),
    )
    con.commit()


def save_draft(con, oid, kind, subject, body):
    con.execute("INSERT INTO drafts(opp_id,kind,subject,body,created) VALUES(?,?,?,?,?)", (oid, kind, subject, body, int(time.time())))
    con.commit()


def log_sent(con, oid, to_email, subject, tier):
    con.execute("INSERT INTO sent_log(opp_id,to_email,subject,tier,created) VALUES(?,?,?,?,?)", (oid, to_email, subject, tier, int(time.time())))
    con.commit()


def set_approval(con, oid, status):
    con.execute("INSERT INTO approvals(opp_id,status,created) VALUES(?,?,?) ON CONFLICT(opp_id) DO UPDATE SET status=excluded.status", (oid, status, int(time.time())))
    con.commit()
