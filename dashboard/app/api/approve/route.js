import { q } from '../../../lib/db';

export async function POST(req) {
  const { opp_id, status } = await req.json();
  if (!opp_id || !['approved','rejected'].includes(status))
    return Response.json({ error:'bad request' }, { status:400 });

  // Optional protection: if APPROVE_TOKEN is set, require it via header.
  const need = process.env.APPROVE_TOKEN;
  if (need) {
    const got = req.headers.get('x-approve-token');
    if (got !== need) return Response.json({ error:'unauthorized' }, { status:401 });
  }
  const now = Math.floor(Date.now()/1000);
  await q(`INSERT INTO approvals(opp_id,status,created) VALUES($1,$2,$3)
           ON CONFLICT(opp_id) DO UPDATE SET status=EXCLUDED.status`, [opp_id, status, now]);
  return Response.json({ ok:true, opp_id, status });
}
