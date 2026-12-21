# Growth Scout Dashboard

Next.js dashboard for the Growth Scout agent. It reads opportunities, scores, and drafts from
the shared Postgres database and lets a reviewer approve or reject outreach.

## Deploy

1. Create a Postgres database and run the agent once so `db/schema.sql` creates or migrates the
   tables. The agent adds the `approvals.recipient` column when missing.
2. Deploy this folder to Vercel and set `DATABASE_URL` to the same database used by the agent.
3. Set a strong random `APPROVE_TOKEN`. This is required, not optional. If it is unset, every
   approval and rejection request returns 401.
4. Set the same `DATABASE_URL` as a GitHub Actions secret on the agent repository.

## Environment

- `DATABASE_URL`: required Postgres connection string shared with the agent.
- `APPROVE_TOKEN`: required shared secret. The browser sends it in `x-approve-token`; do not
  expose it in `NEXT_PUBLIC_*` variables or commit it to source control.

## Review behavior

The reviewer enters the token and an explicit recipient for each approval. The API validates
both and stores the recipient with the approval. Report recipients from `config.yaml` are not
fallback delivery targets. Rejection requires the token but does not require a recipient.

The agent sends the latest draft for an approved opportunity on its next cycle. Approved sends
are checked against the sent log and failed sends remain approved for retry. Run only one live
agent worker; this is sequential idempotency, not distributed exactly-once delivery.

## Build

```bash
npm ci
npm run build
```

The repository CI runs this build along with offline Python tests. A successful build is not a
live test of Postgres, Vercel, or email delivery.
