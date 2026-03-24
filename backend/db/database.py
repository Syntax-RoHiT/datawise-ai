"""
backend/db/database.py
Simple synchronous SQLite connection manager.
No ORM overhead — direct sqlite3 for maximum reliability.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from backend.core.config import get_settings

settings = get_settings()


def _resolve_db_path() -> Path:
    """Find the SQLite file relative to the project root."""
    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "processed" / "datawise.db"
    return path


@contextmanager
def get_connection() -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection with row_factory and WAL mode."""
    db_path = _resolve_db_path()
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path}. Run: python -m backend.db.seed_data"
        )
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
    finally:
        conn.close()


def get_db_path() -> Path:
    return _resolve_db_path()


def table_exists(table: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
    return row is not None
