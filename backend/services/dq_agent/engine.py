"""
backend/services/dq_agent/engine.py
Data Quality Agent — statistical profiling on real DB data,
triage responses generated from actual metrics (no API needed).
"""
from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np
import pandas as pd

from backend.core.config import get_settings
from backend.db.database import get_db_path
from backend.models.schemas import DQAlert, DQRequest, DQResponse, DQTriageResult, Severity
from backend.utils.ai_engine import generate_triage

logger   = logging.getLogger(__name__)
settings = get_settings()


class DQAgent:

    def run(self, request: DQRequest) -> DQResponse:
        t0    = time.perf_counter()
        table = request.table_name
        checks = [c.value for c in request.checks]
        if "all" in checks:
            checks = ["nulls", "duplicates", "outliers", "schema_drift"]

        # ── Load data ──────────────────────────────────────────────────
        import sqlite3
        conn = sqlite3.connect(str(get_db_path()))
        q    = f"SELECT * FROM {table}"
        if request.sample_size:
            q += f" ORDER BY RANDOM() LIMIT {request.sample_size}"
        df   = pd.read_sql_query(q, conn)
        conn.close()

        # ── Run checks ─────────────────────────────────────────────────
        alerts: list[DQAlert] = []
        if "nulls"        in checks: alerts += self._check_nulls(df)
        if "duplicates"   in checks: alerts += self._check_duplicates(df, table)
        if "outliers"     in checks: alerts += self._check_outliers(df)
        if "schema_drift" in checks: alerts += self._check_schema_drift(df)

        # ── AI Triage ─────────────────────────────────────────────────
        priority = {Severity.CRITICAL: 0, Severity.WARNING: 1, Severity.INFO: 2}
        top_alerts = sorted(alerts, key=lambda a: priority.get(a.severity, 3))[:8]

        triage_results: list[DQTriageResult] = []
        for alert in top_alerts:
            t = generate_triage(
                check_type=alert.check_type,
                table=table,
                column=alert.column,
                metric_value=alert.metric_value,
                severity=alert.severity.value,
            )
            triage_results.append(DQTriageResult(
                alert=alert,
                root_cause_hypothesis=t["root_cause_hypothesis"],
                remediation_sql=t["remediation_sql"],
                impact_assessment=t["impact_assessment"],
            ))

        # ── Summary ────────────────────────────────────────────────────
        crit = sum(1 for a in alerts if a.severity == Severity.CRITICAL)
        warn = sum(1 for a in alerts if a.severity == Severity.WARNING)
        if not alerts:
            summary = f"✅ `{table}` passed all {len(checks)} DQ checks — no issues found."
        elif crit:
            summary = f"🚨 `{table}`: {crit} CRITICAL + {warn} WARNING alert(s) across {len(df):,} rows. Immediate action required."
        else:
            summary = f"⚠️  `{table}`: {warn} WARNING alert(s) found. Review triage for remediation steps."

        return DQResponse(
            table_name=table,
            rows_scanned=len(df),
            checks_run=checks,
            alerts=alerts,
            triage_results=triage_results,
            summary=summary,
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    # ── Private checks ─────────────────────────────────────────────────────

    def _check_nulls(self, df: pd.DataFrame) -> list[DQAlert]:
        alerts = []
        for col in df.columns:
            rate = df[col].isna().mean()
            if rate > settings.dq_null_threshold:
                sev = Severity.CRITICAL if rate > 0.20 else Severity.WARNING
                alerts.append(DQAlert(
                    check_type="nulls", severity=sev, column=col,
                    message=f"Column '{col}' has {rate:.1%} null values (threshold: {settings.dq_null_threshold:.0%})",
                    metric_value=round(rate, 4), threshold=settings.dq_null_threshold,
                ))
        return alerts

    def _check_duplicates(self, df: pd.DataFrame, table: str) -> list[DQAlert]:
        total = len(df)
        dupes = total - len(df.drop_duplicates())
        rate  = dupes / total if total else 0
        if rate > settings.dq_duplicate_threshold:
            sev = Severity.CRITICAL if rate > 0.05 else Severity.WARNING
            return [DQAlert(
                check_type="duplicates", severity=sev, column=None,
                message=f"Table '{table}' has {dupes:,} duplicate rows ({rate:.2%})",
                metric_value=round(rate, 4), threshold=settings.dq_duplicate_threshold,
            )]
        return []

    def _check_outliers(self, df: pd.DataFrame) -> list[DQAlert]:
        alerts, z_thresh = [], settings.dq_outlier_zscore
        for col in df.select_dtypes(include=[np.number]).columns:
            s = df[col].dropna()
            if len(s) < 30 or s.std() == 0:
                continue
            z   = np.abs((s - s.mean()) / s.std())
            cnt = int((z > z_thresh).sum())
            if cnt:
                rate = cnt / len(s)
                sev  = Severity.CRITICAL if rate > 0.01 else Severity.WARNING
                alerts.append(DQAlert(
                    check_type="outliers", severity=sev, column=col,
                    message=f"'{col}' has {cnt} outlier(s) (|z|>{z_thresh}) — range [{s.min():.1f}, {s.max():.1f}], mean={s.mean():.1f}",
                    metric_value=round(rate, 4), threshold=z_thresh,
                ))
        return alerts

    def _check_schema_drift(self, df: pd.DataFrame) -> list[DQAlert]:
        alerts = []
        for col in df.select_dtypes(include="object").columns:
            coerced = pd.to_numeric(df[col], errors="coerce")
            if coerced.notna().mean() > 0.80:
                alerts.append(DQAlert(
                    check_type="schema_drift", severity=Severity.WARNING, column=col,
                    message=f"'{col}' stored as TEXT but >80% of values are numeric — possible schema drift",
                    metric_value=None, threshold=None,
                ))
        return alerts


_agent: DQAgent | None = None

def get_dq_agent() -> DQAgent:
    global _agent
    if _agent is None:
        _agent = DQAgent()
    return _agent
