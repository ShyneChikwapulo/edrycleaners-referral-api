# Delivery benchmark

All data is **synthetic**. Run with `python -m bench.simulate --label <name>`.

## Method
500 partners per scenario, 3 orders each, about 30% of orders refunded, seed 42,
8 concurrent senders. Balances are read through the public API and compared with
`bench/oracle.py`, which imports nothing from the application.

## Baseline environment (v0.2.0 application code, SQLite)
macOS 12.7, Intel i5-5287U 2.90 GHz (4 logical CPUs), 16 GB RAM, Python 3.12.4,
FastAPI 0.165.0, one uvicorn 0.54.0 worker. Raw output is in `results/`.

## Baseline, median of 3 runs

| Scenario | Partners wrong | Overpaid | Underpaid | Events/s | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|---|---|---|
| control | 0 | R0.00 | R0.00 | 325.5 | 22.21 | 38.06 | 72.72 |
| duplicates | 0 | R0.00 | R0.00 | 329.1 | 22.59 | 37.85 | 64.16 |
| reordered | 86 | R227.47 | R416.91 | 328.8 | 22.48 | 37.83 | 60.55 |
| multi_refund | 341 | R1233.03 | R0.00 | 328.0 | 22.85 | 35.92 | 60.63 |
| mixed | 224 | R650.59 | R326.83 | 328.4 | 22.49 | 37.31 | 67.66 |

## Limitations
- Fault rates are chosen test conditions, not observed production rates.
- Client and server share one laptop, and background load was not controlled.
- Events for one partner are sent in sequence, so same-partner races are not measured.
- Webhook signing is switched off during the run.

## PostgreSQL port (same business rules)

PostgreSQL 16 in Docker Desktop, app on the Mac, psycopg pool. Mixed scenario, median of 3 runs:

| Database | Events/s | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|
| SQLite | 328.4 | 22.5 | 37.3 | 67.7 |
| PostgreSQL | 169.2 | 44.3 | 72.7 | 116.9 |

Wrong balances are identical in every scenario. **The port made this workload slower.**

### Diagnosis (one run each, 200 partners, `results/diag-*`)

| Senders | Database | Events/s | p50 ms | p95 ms |
|---|---|---|---|---|
| 1 | SQLite | 176.5 | 5.2 | 8.2 |
| 1 | PostgreSQL | 82.7 | 11.6 | 16.6 |
| 8 | SQLite | 137.9 | 42.5 | 156.5 |
| 8 | PostgreSQL | 162.5 | 44.9 | 76.2 |

A `SELECT 1` from the Mac took about 1.25 ms (measured by hand, raw output not kept). A commission
event makes about five round trips, which is consistent with the 6.4 ms gap at one sender.
The 8-sender SQLite run is far below the 3-run baseline, so that pair is not a reliable comparison.

## Event inbox

Same workload and seed. All five scenarios ended with **0 of 500 partners wrong** in all three runs.

| Mixed scenario, median of 3 | Partners wrong | Events/s | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|---|
| SQLite baseline | 224 | 328.4 | 22.5 | 37.3 | 67.7 |
| PostgreSQL port | 224 | 169.2 | 44.3 | 72.7 | 116.9 |
| Event inbox | 0 | 118.8 | 65.2 | 102.1 | 158.3 |

Correctness cost throughput: an order event now makes about ten database round trips, up from five.
Not covered: events arriving before signup, and same-partner concurrency (tested in
`tests/test_delivery.py`, not simulated).

## Fewer round trips

An order event went from eight SQL statements to five. Both sets of runs were made back to back on the
same laptop (`results/trips-*`). Mixed scenario, median of 3:

| | Events/s | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|
| Before | 114.2 | 66.8 | 110.8 | 171.0 |
| After | 124.8 | 60.1 | 98.7 | 159.7 |

No partner balance was wrong in any run. The before and after ranges do not overlap for events/s, p50
or p95; they do for p99. The gain is much smaller than the cut in statements, so round trips are not
the main cost under 8 concurrent senders. The cause has not been profiled.
