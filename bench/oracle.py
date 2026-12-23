"""What one partner's ambassador SHOULD be owed. Deliberately imports nothing from app/.

Rule: commission is floored per order; reversals are floored on the CUMULATIVE refunded revenue.
"""


def expected_cents(orders: list[dict], bps: int) -> int:
    total = 0
    for o in orders:
        refunded = min(sum(o["refunds"]), o["revenue"])
        total += o["revenue"] * bps // 10_000 - refunded * bps // 10_000
    return total
