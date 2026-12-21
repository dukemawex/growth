const { q } = require('./db');

async function getBoard() {
  const opps = await q(`
    SELECT o.id, o.category, o.title, o.source_url, o.summary,
           s.score, s.band, s.rationale, s.evidence, s.recommended_action,
           d.subject, d.body, d.kind,
           COALESCE(a.status,'') AS approval_status,
           a.recipient AS approval_recipient
    FROM opportunities o
    LEFT JOIN LATERAL (
      SELECT * FROM scores WHERE opp_id=o.id ORDER BY created DESC,id DESC LIMIT 1
    ) s ON true
    LEFT JOIN LATERAL (
      SELECT * FROM drafts WHERE opp_id=o.id ORDER BY created DESC,id DESC LIMIT 1
    ) d ON true
    LEFT JOIN approvals a ON a.opp_id=o.id
    ORDER BY s.score DESC NULLS LAST,o.id
  `);
  const sent = await q(
    'SELECT opp_id,to_email,subject,tier,created FROM sent_log ORDER BY created DESC,id DESC LIMIT 50'
  );
  return { opps, sent };
}
module.exports = { getBoard };
