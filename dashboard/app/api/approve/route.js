import { q } from '../../../lib/db';

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export async function POST(req) {
  // Approval is always protected. An unset server token must not disable auth.
  const needed = process.env.APPROVE_TOKEN;
  const supplied = req.headers.get('x-approve-token');
  if (!needed || !supplied || supplied !== needed) {
    return Response.json({ error: 'APPROVE_TOKEN is required' }, { status: 401 });
  }

  let body;
  try { body = await req.json(); } catch {
    return Response.json({ error: 'invalid JSON body' }, { status: 400 });
  }
  const { opp_id, status } = body;
  const recipient = typeof body.recipient === 'string' ? body.recipient.trim() : '';
  if (typeof opp_id !== 'string' || !opp_id || !['approved', 'rejected'].includes(status)) {
    return Response.json({ error: 'bad request' }, { status: 400 });
  }
  if (status === 'approved' && (recipient.length > 254 || !EMAIL.test(recipient))) {
    return Response.json({ error: 'a valid explicit recipient is required' }, { status: 400 });
  }

  if (status === 'approved') {
    const drafts = await q(
      'SELECT id FROM drafts WHERE opp_id=$1 ORDER BY created DESC,id DESC LIMIT 1',
      [opp_id],
    );
    if (!drafts.length) {
      return Response.json({ error: 'no draft is available for this opportunity' }, { status: 409 });
    }
  }

  const now = Math.floor(Date.now() / 1000);
  await q(
    `INSERT INTO approvals(opp_id,status,created,recipient) VALUES($1,$2,$3,$4)
     ON CONFLICT(opp_id) DO UPDATE SET status=EXCLUDED.status,
       recipient=EXCLUDED.recipient,created=EXCLUDED.created`,
    [opp_id, status, now, status === 'approved' ? recipient : null],
  );
  return Response.json({ ok: true, opp_id, status, recipient: status === 'approved' ? recipient : null });
}
