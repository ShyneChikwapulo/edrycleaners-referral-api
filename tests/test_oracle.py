from bench.oracle import expected_cents


def test_partial_refunds_accumulate():
    assert expected_cents([{"revenue": 10000, "refunds": [4000, 4000]}], 1000) == 200


def test_rounding_is_on_the_cumulative_refund():
    assert expected_cents([{"revenue": 1999, "refunds": [5, 5]}], 1000) == 198


def test_refunds_cannot_exceed_revenue():
    assert expected_cents([{"revenue": 1000, "refunds": [900, 900]}], 1000) == 0
