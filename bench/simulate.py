"""Black-box delivery simulator: synthetic events against a real uvicorn server.

Each partner's events are sent in sequence and partners run concurrently, so disorder
only happens where it is injected and balances are reproducible from the seed.
"""
import argparse, json, os, platform, random, socket, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from bench.oracle import expected_cents
from bench.tmpdb import temporary_database

BPS = 1000
APP = {"X-API-Key": "bench-app"}
ADMIN = {"X-Admin-Key": "bench-admin"}
SCENARIOS = {  # fault probabilities
    "control": {},
    "duplicates": {"duplicate": 0.2},
    "reordered": {"reorder": 0.1},
    "multi_refund": {"multi": 1.0},
    "mixed": {"duplicate": 0.2, "reorder": 0.1, "multi": 0.5},
}


def plan(rng, ref, faults):
    """One partner: the true orders, and the deliveries describing them."""
    who = {"referee_type": "provider", "referee_ref": ref}
    events = [("approved", {**who, "event_id": f"{ref}-a", "approved_at": "2026-01-10T09:00:00Z"})]
    orders = []
    for n in range(3):
        oid, revenue = f"{ref}-o{n}", rng.randint(2000, 20000)
        events.append(("order-completed", {**who, "event_id": oid, "order_ref": oid,
                       "platform_revenue_cents": revenue, "completed_at": "2026-02-01T10:00:00Z"}))
        refunds = []
        if rng.random() < 0.3:
            parts = 2 if rng.random() < faults.get("multi", 0) else 1
            for p in range(parts):
                amount = rng.randint(1, revenue // parts)
                refunds.append(amount)
                events.append(("order-refunded", {**who, "event_id": f"{oid}-r{p}", "order_ref": oid,
                               "platform_revenue_reversed_cents": amount,
                               "refunded_at": f"2026-03-0{p + 1}T10:00:00Z"}))
        orders.append({"revenue": revenue, "refunds": refunds})
    for i in range(len(events) - 1):
        if rng.random() < faults.get("reorder", 0):
            events[i], events[i + 1] = events[i + 1], events[i]
    deliveries = []
    for e in events:
        deliveries.append(e)
        if rng.random() < faults.get("duplicate", 0):
            deliveries.append(e)
    return orders, deliveries


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pct(values, p):
    return round(sorted(values)[min(len(values) - 1, int(p / 100 * len(values)))], 2)


def run(name, faults, partners, workers, seed):
    with temporary_database() as url:
        return run_against(url, name, faults, partners, workers, seed)


def run_against(url, name, faults, partners, workers, seed):
    rng = random.Random(f"{seed}-{name}")
    plans = [plan(rng, f"{name}-{i}", faults) for i in range(partners)]
    port = free_port()
    env = {**os.environ, "DATABASE_URL": url, "APP_ENV": "development",
           "APP_API_KEY": "bench-app", "ADMIN_API_KEY": "bench-admin",
           "WEBHOOK_SECRET": "", "DEFAULT_BOUNTY_CENTS": "0"}
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "critical"],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30) as c:
            for _ in range(100):
                try:
                    c.get("/health")
                    break
                except httpx.TransportError:
                    time.sleep(0.1)
            tokens = []
            for i in range(partners):
                amb = c.post("/v1/ambassadors", headers=ADMIN,
                             json={"name": "Synthetic", "commission_bps": BPS}).raise_for_status().json()
                c.post("/v1/referrals", headers=APP, json={"code": amb["code"], "referee_type": "provider",
                       "referee_ref": f"{name}-{i}"}).raise_for_status()
                tokens.append(amb["dashboard_token"])

            latencies, errors = [], []

            def deliver(p):
                for path, body in p[1]:
                    for _ in range(5):  # at-least-once sender retries 5xx
                        t = time.perf_counter()
                        r = c.post(f"/v1/events/{path}", headers=APP, json=body)
                        latencies.append((time.perf_counter() - t) * 1000)
                        if r.status_code < 500:
                            break
                        errors.append(r.status_code)
                    if r.status_code >= 400:
                        errors.append(f"gave up: {r.status_code}")

            start = time.perf_counter()
            with ThreadPoolExecutor(workers) as ex:
                list(ex.map(deliver, plans))
            elapsed = time.perf_counter() - start

            over = under = wrong = 0
            for (orders, _), token in zip(plans, tokens):
                got = c.get("/v1/me/statement",
                            headers={"X-Ambassador-Token": token}).raise_for_status().json()["total_cents"]
                diff = got - expected_cents(orders, BPS)
                over += max(diff, 0)
                under += max(-diff, 0)
                wrong += diff != 0
    finally:
        server.terminate()
        server.wait()
    return {"scenario": name, "faults": faults, "deliveries": sum(len(p[1]) for p in plans),
            "partners": partners, "partners_wrong": wrong, "overpaid_cents": over, "underpaid_cents": under,
            "failed_responses": len(errors), "events_per_second": round(len(latencies) / elapsed, 1),
            "p50_ms": pct(latencies, 50), "p95_ms": pct(latencies, 95), "p99_ms": pct(latencies, 99)}


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--partners", type=int, default=500)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--label", default="run")
    a = ap.parse_args()
    meta = {"data": "synthetic", "app_commit": git("log", "-1", "--format=%h", "--", "app"),
            "app_dirty": bool(git("status", "--porcelain", "--", "app")), "python": platform.python_version(),
            "os": platform.platform(), "cpus": os.cpu_count(), "workers": a.workers, "seed": a.seed}
    results = []
    for name, faults in SCENARIOS.items():
        results.append(run(name, faults, a.partners, a.workers, a.seed))
        print(json.dumps(results[-1]), flush=True)
    out = Path("bench/results")
    out.mkdir(exist_ok=True)
    path = out / f"{a.label}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"meta": meta, "results": results}, indent=2) + "\n")
    print("saved", path)


if __name__ == "__main__":
    main()
