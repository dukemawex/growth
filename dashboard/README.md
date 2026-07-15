# Growth Scout — Dashboard (Vercel)

Next.js dashboard for the Growth Scout agent. Reads opportunities/scores/drafts from the
shared Postgres DB and lets leadership approve or reject outreach drafts. Approved drafts
are sent by the agent on its next scheduled cycle.

## Deploy
1. Create a Vercel Postgres store; copy its `DATABASE_URL`.
2. Deploy this folder to Vercel; set env `DATABASE_URL` (and optional `APPROVE_TOKEN`).
3. Set the same `DATABASE_URL` as a GitHub Actions secret on the agent repo so the engine writes there.

## Env
- `DATABASE_URL` — Postgres connection string (shared with the agent).
- `APPROVE_TOKEN` — optional. If set, approve/reject requires header `x-approve-token`.
