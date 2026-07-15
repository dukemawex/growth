import { getBoard } from '../lib/data';
import Board from './Board';

export const dynamic = 'force-dynamic';

export default async function Page() {
  let data = { opps: [], sent: [] }, err = null;
  try { data = await getBoard(); } catch (e) { err = e.message; }
  return (
    <main style={{maxWidth:960,margin:'0 auto',padding:'32px 20px'}}>
      <h1 style={{margin:'0 0 4px'}}>Growth Scout</h1>
      <p style={{color:'#8b97b3',marginTop:0}}>Autonomous market-research & growth agent · leadership dashboard</p>
      {err
        ? <p style={{color:'#f88'}}>Database not reachable yet: {err}. Set DATABASE_URL and run the agent once.</p>
        : <Board opps={data.opps} sent={data.sent} />}
    </main>
  );
}
