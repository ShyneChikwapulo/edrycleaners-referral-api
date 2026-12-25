# Changelog

## Unreleased

- **Breaking:** runs on PostgreSQL; `DATABASE_URL` replaces `REFERRAL_DB`. SQLite data is not imported.
- Versioned SQL migrations and pooled connections
- Delivery fault simulator, independent commission oracle and recorded benchmarks
- **Breaking:** early events answer `pending`; conflicting retries answer `409`
- Event inbox with optional `event_id`, and several partial refunds per order
- Fixed: lost out-of-order events, duplicate approvals and errors on simultaneous signups
- **Breaking, security:** signatures now cover the time, method and path, and need `X-Timestamp`.
  Previously a captured signed order could be replayed as a full refund
- Payout runs: close a month, pay late entries in the next run, carry negative balances forward
- **Breaking:** months use South African time; report totals are never negative and open months
  include earlier unpaid entries
- **Breaking, security:** refuses to start without real secrets unless `APP_ENV=development`
- JSON request and event logs with `X-Request-ID`, and a `GET /ready` check
- Docker image (non-root) and a CI job that builds it and runs the demo
- An order event takes five SQL statements instead of eight

## 0.2.0

- Optional HMAC-SHA256 request signing (`X-Signature`) for state-changing app calls
- API reference (`docs/API.md`), README quickstart and a portable demo script
- GitHub Actions CI

## 0.1.0

First working version.

- Ambassadors with unique referral codes and per-ambassador terms (commission rate, window, bounty)
- Attribution of provider/driver signups (first touch wins, safe to retry)
- Approval event: starts the commission window and pays the optional one-off bounty
- Order events: commission as a share of E Dry's revenue, window enforced on the order date, refunds claw back
- Monthly payout report (JSON/CSV) and a self-service ambassador statement
- Append-only integer-cents ledger; every event is idempotent
