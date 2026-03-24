"""tests/conftest.py — Shared fixtures."""
import os
import pytest
os.environ.setdefault("APP_ENV", "testing")

@pytest.fixture(scope="session", autouse=True)
def ensure_db():
    """Ensure the database is seeded before integration tests run."""
    from backend.db.database import get_db_path
    db = get_db_path()
    if not db.exists():
        from backend.db.seed_data import main
        main()
    yield
