"""backend/api/routes/text_to_sql.py"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, status
from backend.models.schemas import TextToSQLRequest, TextToSQLResponse
from backend.services.text_to_sql.engine import get_text_to_sql_engine

router = APIRouter(prefix="/query", tags=["Text-to-SQL"])


@router.post("", response_model=TextToSQLResponse,
    summary="Convert plain-English question to SQL and execute it")
async def text_to_sql(req: TextToSQLRequest) -> TextToSQLResponse:
    """
    **Text-to-SQL** — Ask any business question in plain English.

    Examples:
    - *"What are the top 5 product categories by total revenue?"*
    - *"Show me monthly revenue trend for 2024"*
    - *"Which customers have the highest lifetime spend?"*
    - *"What is the average order value?"*
    - *"Show inventory low stock items"*
    """
    engine = get_text_to_sql_engine()
    if not req.execute:
        sql, explanation = __import__("backend.utils.ai_engine", fromlist=["generate_sql"]).generate_sql(req.question)
        return TextToSQLResponse(question=req.question, sql=sql, explanation=explanation)
    try:
        result = engine.run(req.question, max_rows=req.max_rows)
        return TextToSQLResponse(question=req.question, **result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/schema", summary="Get the full database schema", tags=["Text-to-SQL"])
async def get_schema():
    return {"tables": get_text_to_sql_engine().get_schema()}
