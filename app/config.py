"""Settings are read lazily from the environment so tests can override them."""
import os

SECRETS = ("APP_API_KEY", "ADMIN_API_KEY", "WEBHOOK_SECRET")
MIN_SECRET_LENGTH = 32


def check() -> None:
    """Refuse to start with unsafe settings. Only APP_ENV=development allows the defaults."""
    if os.getenv("APP_ENV") == "development":
        return
    problems = [f"{name} must be set to at least {MIN_SECRET_LENGTH} characters"
                for name in SECRETS if len(os.getenv(name, "")) < MIN_SECRET_LENGTH]
    used = [name for name in SECRETS if os.getenv(name)]
    if len({os.getenv(name) for name in used}) < len(used):
        problems.append(f"{', '.join(used)} must all differ")
    url = os.getenv("DATABASE_URL", "")
    if not url or "local-dev-only" in url:
        problems.append("DATABASE_URL must be set, without the local development password")
    if problems:  # names only: never put a value in an error or a log
        raise RuntimeError("Refusing to start: " + "; ".join(problems))


def database_url() -> str:
    """Defaults to the local docker-compose database."""
    return os.getenv("DATABASE_URL", "postgresql://referral:local-dev-only@localhost:5433/referral")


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
