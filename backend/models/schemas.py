"""backend/models/schemas.py — All Pydantic v2 request/response models."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class TextToSQLRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=500,
        examples=["What are the top 5 product categories by revenue?"])
    execute: bool = Field(default=True)
    max_rows: int = Field(default=50, ge=1, le=500)


class TextToSQLResponse(BaseModel):
    question: str
    sql: str
    explanation: str
    columns: Optional[list[str]] = None
    rows: Optional[list[list[Any]]] = None
    row_count: Optional[int] = None
    execution_time_ms: Optional[float] = None
    error: Optional[str] = None


class RAGRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=500,
        examples=["How is ltv_score calculated?"])
    top_k: int = Field(default=4, ge=1, le=10)


class SourceChunk(BaseModel):
    document: str
    chunk_index: int
    content: str
    similarity_score: float


class RAGResponse(BaseModel):
    question: str
    answer: str
    sources: list[SourceChunk]
    context_used: int


class DQCheckType(str, Enum):
    nulls        = "nulls"
    duplicates   = "duplicates"
    outliers     = "outliers"
    schema_drift = "schema_drift"
    all          = "all"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING  = "WARNING"
    INFO     = "INFO"


class DQRequest(BaseModel):
    table_name: str = Field(..., examples=["orders"])
    checks: list[DQCheckType] = Field(default=[DQCheckType.all])
    sample_size: Optional[int] = Field(default=None, ge=100, le=50000)


class DQAlert(BaseModel):
    check_type: str
    severity: Severity
    column: Optional[str]
    message: str
    metric_value: Optional[float]
    threshold: Optional[float]


class DQTriageResult(BaseModel):
    alert: DQAlert
    root_cause_hypothesis: str
    remediation_sql: Optional[str]
    impact_assessment: str


class DQResponse(BaseModel):
    table_name: str
    rows_scanned: int
    checks_run: list[str]
    alerts: list[DQAlert]
    triage_results: list[DQTriageResult]
    summary: str
    run_timestamp: datetime = Field(default_factory=datetime.utcnow)
    duration_ms: float
