"""
backend/services/text_to_sql/engine.py
Full Text-to-SQL pipeline — no API key needed.
Uses pattern-based NLP → generates real SQL → executes against live DB.
"""
from __future__ import annotations

import re
import time
import logging
from typing import Any

from backend.db.database import get_connection
from backend.utils.ai_engine import generate_sql

logger = logging.getLogger(__name__)

BLOCKED = frozenset(["DROP","DELETE","UPDATE","INSERT","CREATE","ALTER","TRUNCATE","REPLACE","VACUUM"])


class TextToSQLEngine:

    def run(self, question: str, max_rows: int = 50) -> dict[str, Any]:
        """Generate SQL from question and execute it. Returns full result dict."""
        sql, explanation = generate_sql(question)
        sql = self._inject_limit(sql, max_rows)

        start = time.perf_counter()
        try:
            self._validate(sql)
            with get_connection() as conn:
                cur  = conn.execute(sql)
                cols = [d[0] for d in cur.description] if cur.description else []
                rows = [list(r) for r in cur.fetchall()]
        except Exception as exc:
            logger.error("SQL exec error: %s", exc)
            return {
                "sql": sql, "explanation": explanation,
                "columns": [], "rows": [], "row_count": 0,
                "execution_time_ms": 0, "error": str(exc),
            }

        elapsed = round((time.perf_counter() - start) * 1000, 2)
        logger.info("Query executed: %d rows in %.1fms", len(rows), elapsed)
        return {
            "sql": sql, "explanation": explanation,
            "columns": cols, "rows": rows,
            "row_count": len(rows), "execution_time_ms": elapsed, "error": None,
        }

    @staticmethod
    def _validate(sql: str) -> None:
        clean = re.sub(r"--[^\n]*", "", sql)
        clean = re.sub(r"/\*.*?\*/", "", clean, flags=re.DOTALL).upper()
        for kw in BLOCKED:
            if re.search(rf"\b{kw}\b", clean):
                raise ValueError(f"Blocked keyword: {kw}")

    @staticmethod
    def _inject_limit(sql: str, limit: int) -> str:
        m = re.search(r'\bLIMIT\s+(\d+)', sql, re.IGNORECASE)
        if m:
            effective = min(int(m.group(1)), limit)
            return re.sub(r'\bLIMIT\s+\d+', f'LIMIT {effective}', sql, flags=re.IGNORECASE)
        return sql.rstrip(";").rstrip() + f"\nLIMIT {limit};"

    def get_schema(self) -> list[dict]:
        """Return full schema info for the /schema endpoint."""
        with get_connection() as conn:
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()]
            result = []
            for t in tables:
                rc   = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                cols = conn.execute(f"PRAGMA table_info({t})").fetchall()
                result.append({
                    "name": t,
                    "row_count": rc,
                    "columns": [
                        {"name": c[1], "type": c[2], "nullable": not c[3], "pk": bool(c[5])}
                        for c in cols
                    ]
                })
        return result


_engine: TextToSQLEngine | None = None

def get_text_to_sql_engine() -> TextToSQLEngine:
    global _engine
    if _engine is None:
        _engine = TextToSQLEngine()
    return _engine
