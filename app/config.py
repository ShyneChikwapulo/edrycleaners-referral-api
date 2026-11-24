"""Settings are read lazily from the environment so tests can override them."""
import os


def db_path() -> str:
    return os.getenv("REFERRAL_DB", "referral.db")


def app_api_key() -> str:
    """Key the E Dry Cleaners backend sends (server-to-server only)."""
    return os.getenv("APP_API_KEY", "dev-app-key")


def admin_api_key() -> str:
    """Key for the founder / admin endpoints."""
    return os.getenv("ADMIN_API_KEY", "dev-admin-key")


# Defaults for NEW ambassadors. These are negotiation placeholders, not decisions.
def default_commission_bps() -> int:
    """Share of E Dry's own revenue on a referred partner's orders, in basis points (1000 = 10%)."""
    return int(os.getenv("DEFAULT_COMMISSION_BPS", "1000"))


def default_window_months() -> int:
    """How long after approval commission keeps accruing."""
    return int(os.getenv("DEFAULT_WINDOW_MONTHS", "12"))


def default_bounty_cents() -> int:
    """One-off payment per approved referral (the current offer is R100 = 10000 cents)."""
    return int(os.getenv("DEFAULT_BOUNTY_CENTS", "0"))


def webhook_secret() -> str:
    """If set, every state-changing app request must carry a valid X-Signature header."""
    return os.getenv("WEBHOOK_SECRET", "")
