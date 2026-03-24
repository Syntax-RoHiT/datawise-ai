"""
backend/main.py — FastAPI application entry point.
100% free — no API keys, no external services required.
"""
from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from backend.api.routes import text_to_sql, rag, dq_agent
from backend.core.config import get_settings

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
logger   = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("🚀 DataWise AI starting (FREE mode — no API key needed)")
    try:
        from backend.db.database import get_db_path
        db = get_db_path()
        if db.exists():
            logger.info("✅ Database found: %s (%.1f MB)", db, db.stat().st_size / 1_048_576)
        else:
            logger.warning("⚠️  Database not found — run: python -m backend.db.seed_data")
    except Exception as exc:
        logger.warning("Startup check failed: %s", exc)
    yield
    logger.info("👋 DataWise AI shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title="DataWise AI — Free Demo",
        description=(
            "## 🧠 LLM-Powered E-Commerce Analytics Platform\n\n"
            "**100% FREE** — No API key, no internet required after setup.\n\n"
            "### Features\n"
            "- 🔍 **Text-to-SQL** — Ask questions in plain English, get real query results\n"
            "- 📚 **RAG Docs** — Ask about data definitions from the catalog\n"
            "- 🤖 **DQ Agent** — AI-powered data quality profiling & triage\n\n"
            "### Quick Start\n"
            "```bash\n"
            "python -m backend.db.seed_data   # generate demo database\n"
            "uvicorn backend.main:app --reload # start API\n"
            "```"
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ────────────────────────────────────────────────────────
    prefix = settings.api_prefix
    app.include_router(text_to_sql.router, prefix=prefix)
    app.include_router(rag.router,         prefix=prefix)
    app.include_router(dq_agent.router,    prefix=prefix)

    # ── Health ─────────────────────────────────────────────────────────
    @app.get("/health", tags=["Health"])
    async def health():
        from backend.db.database import get_db_path
        db = get_db_path()
        return {
            "status": "ok",
            "version": "1.0.0",
            "mode": "free-demo (no API key)",
            "database": "ready" if db.exists() else "not seeded — run seed_data.py",
            "timestamp": datetime.utcnow().isoformat(),
        }

    @app.get("/", tags=["Health"], include_in_schema=False)
    async def root():
        # Serve the demo dashboard if it exists
        frontend = Path(__file__).resolve().parents[1] / "frontend" / "index.html"
        if frontend.exists():
            return FileResponse(str(frontend))
        return {
            "message": "DataWise AI API — Free Demo",
            "interactive_docs": "/docs",
            "health": "/health",
            "features": {
                "text_to_sql": "POST /api/query",
                "rag_docs":    "POST /api/docs/ask",
                "dq_agent":    "POST /api/dq/run",
            }
        }

    # Serve frontend static files
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
