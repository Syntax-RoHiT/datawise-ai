"""backend/api/routes/rag.py"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException
from backend.models.schemas import RAGRequest, RAGResponse
from backend.services.rag.engine import get_rag_engine

router = APIRouter(prefix="/docs", tags=["RAG Documentation"])


@router.post("/ask", response_model=RAGResponse,
    summary="Ask questions about the data catalog using RAG")
async def ask_docs(req: RAGRequest) -> RAGResponse:
    """
    **RAG Documentation Assistant** — Ask questions about data definitions.

    Examples:
    - *"How is ltv_score calculated?"*
    - *"What does churn_score mean?"*
    - *"Explain the customer segments"*
    - *"What is GMV and how is it calculated?"*
    - *"What events are tracked in the funnel?"*
    """
    try:
        return get_rag_engine().ask(req.question, top_k=req.top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/list", summary="List indexed documents in the vector store")
async def list_docs():
    return get_rag_engine().list_docs()
