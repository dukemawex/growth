'use client';

import { useState } from 'react';

const TONES = {
  high: '#1f8f4e',
  medium: '#b8860b',
  low: '#8a4b4b',
  approved: '#1f8f4e',
  rejected: '#8a4b4b',
  pending: '#3454b4',
  sent: '#2b7',
};

const INPUT_STYLE = {
  display: 'block',
  width: 'min(100%,360px)',
  marginTop: 6,
  padding: 8,
  background: '#0b1020',
  color: '#e8ecf4',
  border: '1px solid #34405f',
  borderRadius: 6,
};

function Badge({ children, tone }) {
  const color = TONES[tone] || '#334';
  return (
    <span
      style={{
        background: color,
        padding: '2px 8px',
        borderRadius: 12,
        fontSize: 12,
        marginLeft: 6,
      }}
    >
      {children}
    </span>
  );
}

export default function Board({ opps, sent }) {
  const [feedback, setFeedback] = useState({});
  const [token, setToken] = useState('');
  const [recipients, setRecipients] = useState({});

  async function act(id, status) {
    setFeedback((current) => ({ ...current, [id]: 'working' }));
    const payload = {
      opp_id: id,
      status: status,
      recipient: recipients[id] || '',
    };

    try {
      const response = await fetch('/api/approve', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-approve-token': token,
        },
        body: JSON.stringify(payload),
      });
      const data = await response.json().catch(() => ({}));
      const message = response.ok ? status : data.error || 'request failed';
      setFeedback((current) => ({ ...current, [id]: message }));
    } catch (error) {
      const message = error.message || 'request failed';
      setFeedback((current) => ({ ...current, [id]: message }));
    }
  }

  const pending = opps.filter(
    (opportunity) =>
      opportunity.subject &&
      (opportunity.approval_status === 'pending' || opportunity.approval_status === ''),
  );
  const pendingIds = new Set(pending.map((opportunity) => opportunity.id));
  const rest = opps.filter((opportunity) => !pendingIds.has(opportunity.id));

  return (
    <>
      <div style={{ marginTop: 20, padding: 12, background: '#121a35', borderRadius: 8 }}>
        <label
          htmlFor="approval-token"
          style={{ display: 'block', fontSize: 14, marginBottom: 6 }}
        >
          Approval token
        </label>
        <input
          id="approval-token"
          type="password"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          autoComplete="off"
          placeholder="Required APPROVE_TOKEN"
          style={INPUT_STYLE}
        />
      </div>

      <Section title={`Awaiting approval (${pending.length})`}>
        {pending.map((opportunity) => {
          const id = opportunity.id;
          const recipient = recipients[id] || '';
          const working = feedback[id] === 'working';
          return (
            <Card key={id} opportunity={opportunity}>
              <div
                style={{
                  marginTop: 10,
                  padding: 10,
                  background: '#0f1630',
                  borderRadius: 8,
                }}
              >
                <b>{opportunity.subject}</b>
                <pre
                  style={{
                    whiteSpace: 'pre-wrap',
                    fontFamily: 'inherit',
                    color: '#c7d0e6',
                    margin: '6px 0 0',
                  }}
                >
                  {opportunity.body}
                </pre>
              </div>

              <label style={{ display: 'block', marginTop: 10, fontSize: 14 }}>
                Approved recipient
                <input
                  type="email"
                  required
                  value={recipient}
                  onChange={(event) =>
                    setRecipients((current) => ({
                      ...current,
                      [id]: event.target.value,
                    }))
                  }
                  placeholder="name@example.org"
                  aria-label={`Recipient for ${opportunity.title}`}
                  style={INPUT_STYLE}
                />
              </label>

              <div
                style={{
                  marginTop: 10,
                  display: 'flex',
                  gap: 8,
                  flexWrap: 'wrap',
                }}
              >
                <button
                  onClick={() => act(id, 'approved')}
                  disabled={working || !token || !recipient.trim()}
                  style={buttonStyle('#1f8f4e')}
                >
                  Approve and send next cycle
                </button>
                <button
                  onClick={() => act(id, 'rejected')}
                  disabled={working || !token}
                  style={buttonStyle('#7a3b3b')}
                >
                  Reject
                </button>
                {feedback[id] && !working ? (
                  <span role="status" style={{ alignSelf: 'center', color: '#c7d0e6' }}>
                    {feedback[id]}
                  </span>
                ) : null}
              </div>
            </Card>
          );
        })}
        {pending.length === 0 ? <Empty>Nothing awaiting approval.</Empty> : null}
      </Section>

      <Section title={`All opportunities (${rest.length})`}>
        {rest.map((opportunity) => (
          <Card key={opportunity.id} opportunity={opportunity} />
        ))}
        {rest.length === 0 ? (
          <Empty>No opportunities yet. The agent will populate these each cycle.</Empty>
        ) : null}
      </Section>

      <Section title={`Sent log (${sent.length})`}>
        {sent.map((item, index) => (
          <div
            key={`${item.opp_id}-${item.created}-${index}`}
            style={{
              padding: '8px 12px',
              borderBottom: '1px solid #1b2340',
              fontSize: 14,
            }}
          >
            <span style={{ color: '#8b97b3' }}>
              {new Date(item.created * 1000).toLocaleString()}
            </span>
            {` ${item.subject} to ${item.to_email} `}
            <Badge tone="sent">{`tier ${item.tier}`}</Badge>
          </div>
        ))}
        {sent.length === 0 ? <Empty>Nothing sent yet.</Empty> : null}
      </Section>
    </>
  );
}

function Section({ title, children }) {
  return (
    <section style={{ marginTop: 28 }}>
      <h2
        style={{
          fontSize: 18,
          borderBottom: '1px solid #1b2340',
          paddingBottom: 6,
        }}
      >
        {title}
      </h2>
      {children}
    </section>
  );
}

function Empty({ children }) {
  return <p style={{ color: '#6b7799' }}>{children}</p>;
}

function buttonStyle(background) {
  return {
    background,
    color: '#fff',
    border: 0,
    padding: '8px 12px',
    borderRadius: 8,
    cursor: 'pointer',
  };
}

function evidenceItems(value) {
  if (Array.isArray(value)) {
    return value;
  }
  if (typeof value !== 'string' || !value) {
    return [];
  }
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function Card({ opportunity, children }) {
  const evidence = evidenceItems(opportunity.evidence);
  return (
    <div
      style={{
        background: '#121a35',
        border: '1px solid #1b2340',
        borderRadius: 10,
        padding: 16,
        margin: '12px 0',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap' }}>
        <b>
          <a
            href={opportunity.source_url}
            target="_blank"
            rel="noreferrer"
            style={{ color: '#e8ecf4' }}
          >
            {opportunity.title}
          </a>
        </b>
        <span>
          {opportunity.score != null ? (
            <Badge tone={opportunity.band}>
              {`score ${opportunity.score} · ${opportunity.band}`}
            </Badge>
          ) : null}
          <Badge>{opportunity.category}</Badge>
          {opportunity.approval_status ? (
            <Badge tone={opportunity.approval_status}>{opportunity.approval_status}</Badge>
          ) : null}
        </span>
      </div>

      {opportunity.approval_recipient ? (
        <p style={{ color: '#8b97b3', fontSize: 13, margin: '6px 0 0' }}>
          {`Approved recipient: ${opportunity.approval_recipient}`}
        </p>
      ) : null}
      {opportunity.rationale ? (
        <p style={{ color: '#c7d0e6', margin: '8px 0 0' }}>{opportunity.rationale}</p>
      ) : null}
      {evidence.length > 0 ? (
        <ul style={{ color: '#8b97b3', fontSize: 13, margin: '6px 0 0' }}>
          {evidence.map((item, index) => (
            <li key={`${item.source_url}-${index}`}>
              <a
                href={item.source_url}
                target="_blank"
                rel="noreferrer"
                style={{ color: '#7fa6ff' }}
              >
                {item.claim || item.source_url}
              </a>
            </li>
          ))}
        </ul>
      ) : null}
      {children}
    </div>
  );
}
