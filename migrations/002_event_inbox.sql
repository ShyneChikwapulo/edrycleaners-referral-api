-- Ledger rows written before this file have no recorded revenue, so they could not be refunded correctly.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM ledger) THEN
        RAISE EXCEPTION 'ledger has rows without revenue; reset the local database first';
    END IF;
END $$;

CREATE TABLE events (
    event_id     TEXT PRIMARY KEY,
    kind         TEXT NOT NULL CHECK (kind IN ('approved', 'order_completed', 'order_refunded')),
    referral_id  BIGINT NOT NULL REFERENCES referrals(id),
    order_ref    TEXT NOT NULL DEFAULT '',
    payload      JSONB NOT NULL,
    fingerprint  TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processed')),
    result       JSONB,
    received_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    processed_at TIMESTAMPTZ
);
CREATE INDEX idx_events_order ON events (referral_id, order_ref);

ALTER TABLE ledger
    ADD COLUMN event_id      TEXT REFERENCES events(event_id),
    ADD COLUMN revenue_cents BIGINT,
    ADD COLUMN rate_bps      INTEGER;

-- One rule per kind replaces the single constraint that allowed only one reversal per order.
ALTER TABLE ledger DROP CONSTRAINT ledger_referral_id_kind_order_ref_key;
CREATE UNIQUE INDEX one_bounty_per_referral ON ledger (referral_id) WHERE kind = 'bounty';
CREATE UNIQUE INDEX one_commission_per_order ON ledger (referral_id, order_ref) WHERE kind = 'commission';
CREATE UNIQUE INDEX one_entry_per_event ON ledger (event_id);
