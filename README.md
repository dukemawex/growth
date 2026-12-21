# Growth Scout

Growth Scout sources Nigerian EdTech opportunities, scores them against the startup ICP,
drafts outreach, and keeps a leadership review board. It supports SQLite for local use and
Postgres for the shared live dashboard.

## Safety model

- Report recipients in `config.yaml` receive cycle reports only. They are never used as
  placeholders for outreach delivery.
- Tier-0 follow-ups require both `SEND_ENABLED` and an explicit valid opportunity recipient.
  A follow-up without one goes to human approval instead.
- Dashboard approval requires a configured `APPROVE_TOKEN` and an explicit recipient email.
  Legacy approvals with no recipient are skipped.
- Approved delivery uses the latest draft for the opportunity. Sending is sequentially
  idempotent per opportunity, recipient, and subject. Failed sends remain approved for retry.
- This is not distributed exactly-once email. Run only one live worker; the scheduled workflow
  has non-cancelling concurrency for this reason. A crash between SMTP acceptance and the
  sent-log write can still require manual reconciliation.
- Evidence URLs must match the opportunity's actual HTTP(S) source. Ungrounded outreach is
  downgraded to intel-only.
- `--dry-run` uses stub opportunities and scores, in-memory SQLite, no network, and no email,
  even when `DATABASE_URL` is set.

## Configure

1. Copy `.env.example` values into your local environment or GitHub Actions secrets/variables.
2. Edit `config.yaml` with the startup, sender, report recipients, and target categories.
3. For a live shared dashboard, set the same Postgres `DATABASE_URL` in the agent and dashboard.
4. Set a strong random `APPROVE_TOKEN` in the dashboard. Approval is rejected if it is unset.
5. Install dependencies with `pip install -r requirements.txt`.

Required live secrets are `DATABASE_URL`, `NIMBLE_API_KEY`, `OPENROUTER_API_KEY`, `GMAIL_USER`,
and `GMAIL_APP_PASSWORD`. The live workflow fails before sourcing if any is missing.

## Run

```bash
# Offline smoke test: no sourcing, model calls, database file, or email
python scripts/growth_scout.py --dry-run

# Live cycle: uses configured external services and may send email
python scripts/growth_scout.py --cycle daily
```

The scheduled workflow runs daily at 08:00 UTC. Monday scheduled runs use the weekly cycle.
Do not manually dispatch it unless the external side effects are intended.

## Dashboard

See `dashboard/README.md` for deployment. The Next.js board reads the shared Postgres database,
requires the approval token, and records the recipient supplied by the reviewer.

## Verification

```bash
python -m unittest discover -s tests -v
python -m py_compile src/*.py scripts/growth_scout.py
```

CI runs the unit tests, offline dry run, and dashboard production build. It never runs the live
scout. The unit tests use mocked mail and model responses; they are not live validation of
Nimble, OpenRouter, Gmail, Postgres, or Vercel.
