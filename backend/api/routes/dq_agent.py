"""backend/api/routes/dq_agent.py"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException
from backend.models.schemas import DQRequest, DQResponse
from backend.services.dq_agent.engine import get_dq_agent
from backend.db.database import get_connection

router = APIRouter(prefix="/dq", tags=["Data Quality Agent"])


@router.post("/run", response_model=DQResponse,
    summary="Run AI-powered data quality checks on a table")
async def run_dq(req: DQRequest) -> DQResponse:
    """
    **AI Data Quality Agent** — Profiles a table and triages issues.

    Available tables: `customers`, `orders`, `products`, `order_items`, `events`

    Checks: `nulls`, `duplicates`, `outliers`, `schema_drift`, `all`
    """
    try:
        return get_dq_agent().run(req)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not profile '{req.table_name}': {exc}") from exc


@router.get("/tables", summary="List available tables for DQ profiling")
async def list_tables():
    with get_connection() as conn:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()]
    return {"tables": tables, "count": len(tables)}
