# E Dry Cleaners: Referral & Ambassador API

A standalone service that handles **attribution, a commission ledger and payout reporting** for brand
ambassadors, so referrals stop being tracked by hand. It runs next to the E Dry Cleaners backend and
talks to it over HTTP. It needs no changes to the existing database.

Full reference: [docs/API.md](docs/API.md). Release notes: [CHANGELOG.md](CHANGELOG.md).

**Measured:** under injected duplicates, reordering and partial refunds, the first version got 224 of 500
synthetic partners' balances wrong; this one gets none wrong. See the [case study](docs/CASE_STUDY.md),
including what that cost in speed.

## Quickstart (macOS / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
docker compose up -d --wait                 # local PostgreSQL on port 5433

python -m pytest -q                         # run the tests
APP_ENV=development python -m uvicorn app.main:app --reload --port 8000   # start the API
```

In a second terminal:

```bash
curl http://localhost:8000/health
./demo.sh                                   # full walkthrough: ambassador -> signup -> approval -> orders -> payout
```

Open <http://localhost:8000/docs> for the interactive docs. Migrations run at startup;
`docker compose down -v` deletes the local data.

## Run everything in Docker

    docker compose --profile app up -d --build --wait
    bash demo.sh

This uses development keys and listens only on your machine. The image itself sets no `APP_ENV`, so
anywhere else it refuses to start without real secrets.

## Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | unset | `development` allows the defaults below; otherwise real secrets are required |
| `DATABASE_URL` | the local Docker database | PostgreSQL connection URL |
| `APP_API_KEY` | `dev-app-key` | Key for the E Dry Cleaners backend |
| `ADMIN_API_KEY` | `dev-admin-key` | Key for admin endpoints |
| `WEBHOOK_SECRET` | unset | Required outside development; app POSTs must be HMAC-signed |
| `DEFAULT_COMMISSION_BPS` | `1000` | Default commission (10%) of E Dry's revenue |
| `DEFAULT_WINDOW_MONTHS` | `12` | Default commission window after approval |
| `DEFAULT_BOUNTY_CENTS` | `0` | Default one-off bounty per approved referral |

The defaults for new ambassadors are negotiation placeholders, not recommendations.

## Design

- Integer cents everywhere. The ledger is append-only by design: corrections are new rows.
- Every event is stored in an inbox and applied once, in one transaction that locks the partner's row.
  Early events wait as `pending`.
- First touch wins: a partner belongs to one ambassador for good.
- Commission is a share of **E Dry's own revenue** on the order, so it can never exceed what the company earned.
- The commission window is enforced on the order's date.

## Branching and releases

Feature work happens on short-lived branches (`feat/...`, `docs/...`, `ci/...`, `chore/...`) merged into
`main` with `--no-ff`. Commits follow Conventional Commits. Releases are annotated tags (`v0.1.0`, ...).

## Not done yet (before production)

- **Known gaps:** events that arrive before the partner's signup are ignored, and a closed payout run
  cannot be undone.
- Rate limiting, key rotation, an admin audit trail and a data retention policy.
- An ambassador dashboard UI (`/v1/me/statement` already returns what it needs).
- Fraud checks: self-referral and duplicate-business detection.
- Customer-referral rewards.
- This service stores only names, contact details, partner and order references, events and ledger rows. It never touches the ID documents,
  police clearances or bank letters the main app collects, which keeps POPIA exposure low.
