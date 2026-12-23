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
