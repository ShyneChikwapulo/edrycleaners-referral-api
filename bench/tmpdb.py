"""A throwaway PostgreSQL schema, so every test and benchmark scenario starts empty."""
import os
import uuid
from contextlib import contextmanager

import psycopg

BASE_URL = os.getenv("TEST_DATABASE_URL", "postgresql://referral:local-dev-only@localhost:5433/referral")


@contextmanager
def temporary_database():
    """Yield a URL whose connections see only a new, empty schema."""
    schema = f"tmp_{uuid.uuid4().hex}"
    with psycopg.connect(BASE_URL, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        try:
            yield f"{BASE_URL}?options=-csearch_path%3D{schema}"
        finally:
            admin.execute(f"DROP SCHEMA {schema} CASCADE")
