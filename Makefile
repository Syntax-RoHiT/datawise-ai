.PHONY: help install seed dev test lint clean

BLUE  := \033[34m
GREEN := \033[32m
RESET := \033[0m

help:
	@echo "$(BLUE)DataWise AI — Free Demo$(RESET)"
	@echo "  $(GREEN)make install$(RESET)    Install dependencies"
	@echo "  $(GREEN)make seed$(RESET)       Generate demo database"
	@echo "  $(GREEN)make dev$(RESET)        Start API server"
	@echo "  $(GREEN)make test$(RESET)       Run tests"
	@echo "  $(GREEN)make embed-docs$(RESET) Index docs into ChromaDB (optional)"
	@echo "  $(GREEN)make clean$(RESET)      Remove generated files"

install:
	pip install -r requirements.txt

seed:
	python -m backend.db.seed_data

dev:
	uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest tests/ -v

lint:
	ruff check backend/ tests/

embed-docs:
	python -c "from backend.services.rag.engine import get_rag_engine; n=get_rag_engine().ingest_docs(); print(f'Indexed {n} chunks')"

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	rm -rf .pytest_cache .ruff_cache
