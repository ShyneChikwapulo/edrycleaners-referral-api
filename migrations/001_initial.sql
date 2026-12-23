-- Behaviour-preserving port of the SQLite schema. New guarantees go in later files.
CREATE TABLE ambassadors (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            TEXT NOT NULL,
    contact         TEXT,
    code            TEXT NOT NULL UNIQUE,
    dashboard_token TEXT NOT NULL UNIQUE,
    commission_bps  INTEGER NOT NULL CHECK (commission_bps BETWEEN 0 AND 10000),
    window_months   INTEGER NOT NULL CHECK (window_months >= 0),
    bounty_cents    BIGINT NOT NULL CHECK (bounty_cents >= 0),
    active          SMALLINT NOT NULL DEFAULT 1,
    created_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE referrals (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ambassador_id BIGINT NOT NULL REFERENCES ambassadors(id),
    referee_type  TEXT NOT NULL CHECK (referee_type IN ('provider', 'driver')),
    referee_ref   TEXT NOT NULL,
    referee_name  TEXT,
    status        TEXT NOT NULL DEFAULT 'signed_up' CHECK (status IN ('signed_up', 'approved')),
    signed_up_at  TIMESTAMPTZ NOT NULL,
    approved_at   TIMESTAMPTZ,
    UNIQUE (referee_type, referee_ref)
);

CREATE TABLE ledger (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ambassador_id BIGINT NOT NULL REFERENCES ambassadors(id),
    referral_id   BIGINT NOT NULL REFERENCES referrals(id),
    kind          TEXT NOT NULL CHECK (kind IN ('bounty', 'commission', 'reversal')),
    amount_cents  BIGINT NOT NULL,
    order_ref     TEXT NOT NULL DEFAULT '',
    occurred_at   TIMESTAMPTZ NOT NULL,
    payout_month  TEXT NOT NULL CHECK (payout_month ~ '^\d{4}-\d{2}$'),
    UNIQUE (referral_id, kind, order_ref)
);
CREATE INDEX idx_ledger_month ON ledger (payout_month, ambassador_id);
