CREATE TABLE IF NOT EXISTS opportunities (
  id TEXT PRIMARY KEY,
  category TEXT, title TEXT, source_url TEXT, source_domain TEXT,
  summary TEXT, first_seen BIGINT, last_seen BIGINT
);
CREATE TABLE IF NOT EXISTS scores (
  id BIGSERIAL PRIMARY KEY, opp_id TEXT, score INT, band TEXT, rationale TEXT,
  evidence JSONB, recommended_action TEXT, created BIGINT
);
CREATE TABLE IF NOT EXISTS drafts (
  id BIGSERIAL PRIMARY KEY, opp_id TEXT, kind TEXT, subject TEXT, body TEXT, created BIGINT
);
CREATE TABLE IF NOT EXISTS sent_log (
  id BIGSERIAL PRIMARY KEY, opp_id TEXT, to_email TEXT, subject TEXT, tier TEXT, created BIGINT
);
CREATE TABLE IF NOT EXISTS approvals (
  opp_id TEXT PRIMARY KEY, status TEXT, created BIGINT, recipient TEXT
);
CREATE INDEX IF NOT EXISTS sent_log_dedupe_idx
  ON sent_log(opp_id, to_email, subject);
