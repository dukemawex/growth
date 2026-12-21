'use client';
import { useState } from 'react';

function Badge({ children, tone }) {
  const c = { high:'#1f8f4e', medium:'#b8860b', low:'#8a4b4b', approved:'#1f8f4e', rejected:'#8a4b4b', pending:'#3454b4', sent:'#2b7' }[tone] || '#334';
  return <span style={{background:c,padding:'2px 8px',borderRadius:12,fontSize:12,marginLeft:6}}>{children}</span>;
}

export default function Board({ opps, sent }) {
  const [state, setState] = useState({});
  const [token, setToken] = useState('');
  const [recipients, setRecipients] = useState({});

  async function act(id, status) {
    setState(s => ({ ...s, [id]: 'working' }));
    try {
      const payload = {
        opp_id: id,
        status: status,
        recipient: recipients[id] || '',
      };
      const r = await fetch('/api/approve', {
        method: 'POST',
        headers: { 'Content-Type':'application/json', 'x-approve-token':token },
        body: JSON.stringify(payload),
      });
      const data = await r.json().catch(() => ({}));
      setState(s => ({ ...s, [id]: r.ok ? status : (data.error || 'request failed') }));
    } catch (e) {
      setState(s => ({ ...s, [id]: e.message || 'request failed' }));
    }
  }

  const pending = opps.filter(o => o.subject && (o.approval_status==='pending' || o.approval_status===''));
  const rest = opps.filter(o => !pending.includes(o));

  return (
    <>
      <div style={{marginTop:20,padding:12,background:'#121a35',borderRadius:8}}>
        <label htmlFor="approval-token" style={{display:'block',fontSize:14,marginBottom:6}}>Approval token</label>
        <input id="approval-token" type="password" value={token} onChange={e=>setToken(e.target.value)}
          autoComplete="off" placeholder="Required APPROVE_TOKEN"
          style={{width:'min(100%,360px)',padding:8,background:'#0b1020',color:'#e8ecf4',border:'1px solid #34405f',borderRadius:6}} />
      </div>

      <Section title={`Awaiting approval (${pending.length})`}>
        {pending.map(o => (
          <Card key={o.id} o={o}>
            <div style={{marginTop:10,padding:10,background:'#0f1630',borderRadius:8}}>
              <b>{o.subject}</b>
              <pre style={{whiteSpace:'pre-wrap',fontFamily:'inherit',color:'#c7d0e6',margin:'6px 0 0'}}>{o.body}</pre>
            </div>
            <label style={{display:'block',marginTop:10,fontSize:14}>
              Approved recipient
              <input type="email" required value={recipients[o.id] || ''}
                onChange={e=>setRecipients(r => ({...r,[o.id]:e.target.value}))}
                placeholder="name@example.org" aria-label={`Recipient for ${o.title}`}
                style={{display:'block',width:'min(100%,360px)',marginTop:6,padding:8,background:'#0b1020',color:'#e8ecf4',border:'1px solid #34405f',borderRadius:6}} />
            </label>
            <div style={{marginTop:10,display:'flex',gap:8,flexWrap:'wrap'}}>
              <button onClick={()=>act(o.id,'approved')} disabled={state[o.id]==='working' || !token || !(recipients[o.id] || '').trim()} style={btn('#1f8f4e')}>Approve and send next cycle</button>
              <button onClick={()=>act(o.id,'rejected')} disabled={state[o.id]==='working' || !token} style={btn('#7a3b3b')}>Reject</button>
              {state[o.id] && state[o.id]!=='working' && <span style={{alignSelf:'center',color:'#c7d0e6'}}>{state[o.id]}</span>}
            </div>
          </Card>
        ))}
        {pending.length===0 && <Empty>Nothing awaiting approval.</Empty>}
      </Section>

      <Section title={`All opportunities (${rest.length})`}>
        {rest.map(o => <Card key={o.id} o={o} />)}
        {rest.length===0 && <Empty>No opportunities yet. The agent will populate these each cycle.</Empty>}
      </Section>

      <Section title={`Sent log (${sent.length})`}>
        {sent.map((s,i) => <div key={`${s.opp_id}-${s.created}-${i}`} style={{padding:'8px 12px',borderBottom:'1px solid #1b2340',fontSize:14}}>
          <span style={{color:'#8b97b3'}}>{new Date(s.created*1000).toLocaleString()}</span> {s.subject} to {s.to_email} <Badge tone="sent">tier {s.tier}</Badge>
        </div>)}
        {sent.length===0 && <Empty>Nothing sent yet.</Empty>}
      </Section>
    </>
  );
}

function Section({ title, children }) { return <section style={{marginTop:28}}><h2 style={{fontSize:18,borderBottom:'1px solid #1b2340',paddingBottom:6}}>{title}</h2>{children}</section>; }
function Empty({ children }) { return <p style={{color:'#6b7799'}}>{children}</p>; }
function btn(bg){ return {background:bg,color:'#fff',border:0,padding:'8px 12px',borderRadius:8,cursor:'pointer'}; }

function Card({ o, children }) {
  let ev = [];
  try { ev = typeof o.evidence==='string' ? JSON.parse(o.evidence) : (o.evidence||[]); } catch {}
  return (
    <div style={{background:'#121a35',border:'1px solid #1b2340',borderRadius:10,padding:16,margin:'12px 0'}}>
      <div style={{display:'flex',justifyContent:'space-between',flexWrap:'wrap'}}>
        <b><a href={o.source_url} target="_blank" rel="noreferrer" style={{color:'#e8ecf4'}}>{o.title}</a></b>
        <span>{o.score!=null && <Badge tone={o.band}>score {o.score} · {o.band}</Badge>}<Badge>{o.category}</Badge>{o.approval_status && <Badge tone={o.approval_status}>{o.approval_status}</Badge>}</span>
      </div>
      {o.approval_recipient && <p style={{color:'#8b97b3',fontSize:13,margin:'6px 0 0'}}>Approved recipient: {o.approval_recipient}</p>}
      {o.rationale && <p style={{color:'#c7d0e6',margin:'8px 0 0'}}>{o.rationale}</p>}
      {ev.length>0 && <ul style={{color:'#8b97b3',fontSize:13,margin:'6px 0 0'}}>{ev.map((e,i)=><li key={i}><a href={e.source_url} target="_blank" rel="noreferrer" style={{color:'#7fa6ff'}}>{e.claim||e.source_url}</a></li>)}</ul>}
      {children}
    </div>
  );
}
