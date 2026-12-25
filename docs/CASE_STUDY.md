# Case study: a commission ledger that survives messy delivery

**Status:** not deployed. Every figure comes from synthetic data on one laptop.

## Problem
The service pays ambassadors a share of what the business earns from partners they referred. It learns
about approvals, orders and refunds from another backend, which may deliver them twice, late or out of order.
The first version passed 54 tests with 99% branch coverage and still got balances wrong.

## What was wrong
- A refund that arrived before its order was dropped, so the order paid in full.
- Only one refund per order could be recorded.
- A retry with different revenue was acknowledged but not stored.
- A captured signed order could be replayed as a refund and reverse the commission.
- Simultaneous requests caused errors and duplicate approvals.
- Nothing recorded that a month had been paid.

## How it was measured
A simulator sends seeded events to a real server over HTTP, injecting duplicates, reordering and multiple
partial refunds. A separate oracle, which imports nothing from the application, calculates what each
partner's ambassador should be owed. A control scenario with no faults checks that the two agree.

## What changed
- **Event inbox:** events are stored and applied once, in one transaction under a row lock on the partner.
  Early events wait and are applied when their prerequisite arrives.
- **Ledger:** records revenue and rate, and rounds reversals on the cumulative refund.
- **Payout runs:** each ledger entry is paid by exactly one run; negative balances carry forward.
- **Security:** signatures cover time, method, path and body; unsafe configuration stops startup.
- **PostgreSQL**, versioned migrations, JSON logs, a Docker image and CI.

## Result
Mixed-fault scenario, 500 partners, 3,215 deliveries:

| | First version | Now |
|---|---|---|
| Partners with a wrong balance | 224 | 0 |
| Overpaid / underpaid | R650.59 / R326.83 | R0 / R0 |

All five scenarios (14,005 deliveries) ended with no wrong balance in each of three runs.

## What it cost
| Mixed scenario, median of 3 | Events/s | p50 ms | p95 ms |
|---|---|---|---|
| First version (SQLite) | 328.4 | 22.5 | 37.3 |
| PostgreSQL, same rules | 169.2 | 44.3 | 72.7 |
| Event inbox | 118.8 | 65.2 | 102.1 |
| Fewer statements | 124.8 | 60.1 | 98.7 |

The service is much slower than the first version. Some runs were made on different days, so compare rows
loosely; only the last change was measured back to back (before: 114.2, 66.8, 110.8). Cutting an order event
from eight statements to five gained about 10%, so round trips are not the main cost under load.

## Decisions
- **PostgreSQL** for row locks and more than one instance, not for speed.
- **No queue or worker:** the sender retries, and early events are applied by whatever unblocks them.
- **No ORM:** the queries are few and are the interesting part.

## Limits
- Events arriving before a partner's signup are ignored.
- The simulator does not send one partner's events concurrently; tests cover those races.
- Append-only is a rule of the code, not enforced by the database.
- No rate limiting, key rotation or data retention policy.
- Payments are made by hand, and a closed run cannot be undone.

Raw results and method: [bench/README.md](../bench/README.md).
