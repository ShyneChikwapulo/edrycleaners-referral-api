# API reference

Interactive docs are served by the app itself: `/docs` (Swagger UI) and `/openapi.json`.

## Conventions

- **Money** is integer cents in ZAR. R45.00 is `4500`. Never floats.
- **Timestamps** are ISO 8601 (`2026-02-10T10:00:00Z` or with an offset). Naive timestamps are treated as UTC.
  When an event omits its timestamp, "now" is used.
- **Partners** are identified by `referee_type` (`provider` or `driver`) plus `referee_ref`, the partner's id
  in the E Dry Cleaners system (any string).
- **Idempotent events.** Send a unique `event_id` (1 to 200 characters) with every event. A redelivery
  changes nothing. Without an `event_id`, events with identical contents count as one, so two equal part
  refunds need either ids or different `refunded_at` values.
- **Early events** answer `pending`. They are stored and applied when the event they depend on arrives.
- **Conflicts** answer `409`: an `event_id` reused with different contents, or an `order_ref` reported
  again with different revenue.
- **Business outcomes are `200`.** "Not referred", "outside the window" and similar come back as
  `200 {"outcome": ...}` so a webhook queue never retries them forever. Only malformed or unauthorised
  requests return `4xx`.
- **Errors:** `401` bad or missing credentials, `404` unknown referral code, `422` validation
  (`{"detail": [...]}` from FastAPI).

## Authentication

| Header | Who | Used for |
|---|---|---|
| `X-API-Key` | E Dry Cleaners backend | code validation, attribution, events |
| `X-Admin-Key` | Founder / admin | create ambassadors, list, payouts |
| `X-Ambassador-Token` | One ambassador | their own statement |
| `X-Signature`, `X-Timestamp` | E Dry Cleaners backend | optional HMAC on state-changing app calls (see below) |

Keys come from the environment (`APP_API_KEY`, `ADMIN_API_KEY`). The defaults (`dev-app-key`,
`dev-admin-key`) work only with `APP_ENV=development`. Otherwise the service refuses to start unless
`APP_API_KEY`, `ADMIN_API_KEY` and `WEBHOOK_SECRET` are different, each at least 32 characters, and
`DATABASE_URL` is set without the development password.

## Commission model

- `bounty_cents`: one-off amount when a referred partner is approved (0 = none).
- `commission_bps`: share of **E Dry's revenue** on the partner's orders, in basis points (1000 = 10%).
  The app reports that revenue as `platform_revenue_cents` (for example its 25% cut). Commission is
  `platform_revenue_cents * commission_bps / 10000`, rounded down to whole cents.
- `window_months`: commission accrues only for orders completed from the approval date until that many
  calendar months later.
- Refunds append negative `reversal` entries. Nothing in the ledger is ever edited or deleted.
- An entry belongs to the month it happened in, in South African time (`payout_month`). A reversal
  belongs to the month of the refund, not of the original order.

## Meta

### `GET /health`
`200 {"ok": true}` while the process is running. No auth.

### `GET /ready`
`200 {"ready": true}`, or `503` when the database is unreachable. No auth.

### Logs
One JSON line per request on stdout, plus one per event with its `event_id` and `outcome`. Every response
carries `X-Request-ID`; send your own (up to 64 letters, digits, `.`, `_` or `-`) to trace a call across
systems. Bodies, keys, referral codes and names are not logged, so don't put personal data in an id.

## Admin (`X-Admin-Key`)

### `POST /v1/ambassadors`
Create an ambassador. All terms are optional and fall back to `DEFAULT_COMMISSION_BPS`,
`DEFAULT_WINDOW_MONTHS` and `DEFAULT_BOUNTY_CENTS`.

```json
{ "name": "Shine", "contact": "shine@example.com", "commission_bps": 1000, "window_months": 12, "bounty_cents": 10000 }
```

`201`:

```json
{ "id": 1, "name": "Shine", "code": "SHINE-5CMF", "dashboard_token": "…",
  "commission_bps": 1000, "window_months": 12, "bounty_cents": 10000 }
```

`dashboard_token` is returned once, at creation. Give it to the ambassador for `/v1/me/statement`.
Validation: `commission_bps` 0..10000, `window_months` 0..120, `bounty_cents` >= 0.

### `GET /v1/ambassadors`
List ambassadors with `referrals` and `approved` counts.

### `GET /v1/payouts?month=YYYY-MM&format=json|csv`
For a closed month, what the run paid. For an open month, what closing it now would pay, including
anything earlier that is unpaid (pay by the 7th of the next month). `closed` says which it is.
`total_cents` is never negative: a shortfall is `carried_out_cents` and reduces the next run.

```json
{ "month": "2026-02", "total_cents": 11000, "total": "R110.00",
  "ambassadors": [ { "id": 1, "name": "Shine", "contact": "…", "code": "SHINE-5CMF",
    "bounty_cents": 10000, "commission_cents": 1000, "reversal_cents": 0, "total_cents": 11000 } ] }
```

`format=csv` returns `ambassador,contact,code,bounty_zar,commission_zar,reversals_zar,total_zar,carried_in_zar,carried_out_zar`.

### `POST /v1/payouts/YYYY-MM/close`
Records a finished month as paid and returns the same body. It cannot be undone, months close in order,
and repeating it changes nothing. Entries that arrive late join the next run. It moves no money.

## E Dry Cleaners backend (`X-API-Key`, plus `X-Signature` if enabled)

### `GET /v1/codes/{code}`
Use on the signup screen to show "Referred by Shine". Case-insensitive. `200 {"valid": true, "ambassador_name": "Shine"}`
or `404`.

### `POST /v1/referrals`
Call once when a provider or driver signs up with a code.

```json
{ "code": "SHINE-5CMF", "referee_type": "provider", "referee_ref": "prov-101", "referee_name": "Randburg Express Cleaners" }
```

| Response | Meaning |
|---|---|
| `{"attributed": true, "already_attributed": false, "referral_id": 1, "status": "signed_up"}` | New referral |
| `{"attributed": true, "already_attributed": true, ...}` | Retry with the same code |
| `{"attributed": false, "already_attributed": true, ...}` | Already belongs to another ambassador (first touch wins) |

`404` for an unknown or inactive code.

### `POST /v1/events/approved`
Send when the verification team approves **any** provider or driver. `approved_at` is optional.

```json
{ "referee_type": "provider", "referee_ref": "prov-101", "approved_at": "2026-02-03T09:00:00Z" }
```

Outcomes: `approved` (with `bounty_cents`), `duplicate`, `not_attributed`.

### `POST /v1/events/order-completed`
Send for **every** completed order. Only referred, approved partners earn.

```json
{ "referee_type": "provider", "referee_ref": "prov-101", "order_ref": "EDC-10272",
  "platform_revenue_cents": 4500, "completed_at": "2026-02-10T10:00:00Z" }
```

Outcomes: `credited` (with `commission_cents`), `duplicate`, `pending` (partner not approved yet),
`not_attributed`, `outside_window`. `order_ref` must be unique per order.

### `POST /v1/events/order-refunded`
Claw back commission, in full or in several parts. Omit `platform_revenue_reversed_cents` to reverse
everything left. Reversals round down on the cumulative refund and never exceed what was paid.

```json
{ "referee_type": "provider", "referee_ref": "prov-101", "order_ref": "EDC-10272",
  "platform_revenue_reversed_cents": 2250, "refunded_at": "2026-02-12T08:00:00Z" }
```

Outcomes: `reversed` (with `reversal_cents`), `duplicate`, `pending` (order not credited yet),
`not_attributed`, `no_commission_to_reverse`.

## Ambassador (`X-Ambassador-Token`)

### `GET /v1/me/statement?month=YYYY-MM`
The ambassador's terms, referrals (with status) and earnings by month. `month` is optional and limits
the earnings and `total_cents`. Referrals are always listed in full.

## Request signing (optional, recommended in production)

When `WEBHOOK_SECRET` is set, every `POST` from the E Dry Cleaners backend must include

```
X-Timestamp: <current Unix time in seconds>
X-Signature: sha256=<hex HMAC-SHA256, keyed with WEBHOOK_SECRET, of the message below>
```

The message is the timestamp, `POST`, the path and the exact body bytes, separated by newlines.
Requests more than 5 minutes old or early are refused, so sign again on every retry and keep the
sender's clock synchronised. A replay to the same endpoint inside that window changes nothing.
Reads (`GET`) and admin calls don't need a signature.

```bash
BODY='{"referee_type":"provider","referee_ref":"prov-101"}'
TS=$(date +%s)
SIG=$(printf '%s\nPOST\n%s\n%s' "$TS" /v1/events/approved "$BODY" \
  | openssl dgst -sha256 -hmac "$WEBHOOK_SECRET" | awk '{print $NF}')
curl -X POST http://localhost:8000/v1/events/approved \
  -H "X-API-Key: $APP_API_KEY" -H "Content-Type: application/json" \
  -H "X-Timestamp: $TS" -H "X-Signature: sha256=$SIG" -d "$BODY"
```

## Integration checklist for the E Dry Cleaners backend

1. Signup screens (provider and driver): optional "Referral code" field, validated with `GET /v1/codes/{code}`.
2. On account creation with a code: `POST /v1/referrals`.
3. When the verification team approves a partner: `POST /v1/events/approved`.
4. When an order completes: `POST /v1/events/order-completed` with E Dry's revenue on that order.
5. When an order is refunded: `POST /v1/events/order-refunded`.

Make calls 3 to 5 for every partner, not just referred ones. The API ignores partners it doesn't know.
Send them from a background job with retries, so an outage here can never block an order.
