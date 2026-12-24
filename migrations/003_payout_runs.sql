-- The ledger is never edited. These tables record which run paid each entry.
CREATE TABLE payout_runs (
    month     TEXT PRIMARY KEY CHECK (month ~ '^\d{4}-\d{2}$'),
    closed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

-- The primary key is what stops an entry being paid twice.
CREATE TABLE payout_items (
    ledger_id BIGINT PRIMARY KEY REFERENCES ledger(id),
    month     TEXT NOT NULL REFERENCES payout_runs(month)
);
CREATE INDEX idx_payout_items_month ON payout_items (month);

CREATE TABLE payout_lines (
    month             TEXT NOT NULL REFERENCES payout_runs(month),
    ambassador_id     BIGINT NOT NULL REFERENCES ambassadors(id),
    carried_in_cents  BIGINT NOT NULL CHECK (carried_in_cents <= 0),
    bounty_cents      BIGINT NOT NULL,
    commission_cents  BIGINT NOT NULL,
    reversal_cents    BIGINT NOT NULL,
    total_cents       BIGINT NOT NULL CHECK (total_cents >= 0),
    carried_out_cents BIGINT NOT NULL CHECK (carried_out_cents <= 0),
    PRIMARY KEY (month, ambassador_id),
    CHECK (carried_in_cents + bounty_cents + commission_cents + reversal_cents = total_cents + carried_out_cents)
);
