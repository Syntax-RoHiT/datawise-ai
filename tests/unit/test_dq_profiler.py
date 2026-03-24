"""tests/unit/test_dq_profiler.py — Unit tests for DQ Agent profiling logic."""
import numpy as np
import pandas as pd
import pytest
from backend.models.schemas import Severity
from backend.services.dq_agent.engine import DQAgent


def make_agent():
    return DQAgent()


class TestNullChecks:
    def test_flags_high_null_rate(self):
        df    = pd.DataFrame({"col": [None] * 30 + list(range(70))})
        agent = make_agent()
        alerts = agent._check_nulls(df)
        assert len(alerts) == 1
        assert alerts[0].column == "col"
        assert alerts[0].check_type == "nulls"

    def test_critical_above_20pct(self):
        df    = pd.DataFrame({"x": [None] * 25 + list(range(75))})
        agent = make_agent()
        alerts = agent._check_nulls(df)
        assert alerts[0].severity == Severity.CRITICAL

    def test_warning_between_5_and_20(self):
        df    = pd.DataFrame({"x": [None] * 10 + list(range(90))})
        agent = make_agent()
        alerts = agent._check_nulls(df)
        assert alerts[0].severity == Severity.WARNING

    def test_no_alert_below_threshold(self):
        df    = pd.DataFrame({"x": list(range(100))})
        agent = make_agent()
        assert agent._check_nulls(df) == []


class TestDuplicateChecks:
    def test_detects_duplicates(self):
        df    = pd.DataFrame({"a": [1, 1, 1, 2, 3, 4, 5, 6, 7, 8]})
        agent = make_agent()
        alerts = agent._check_duplicates(df, "test_table")
        assert len(alerts) == 1
        assert alerts[0].check_type == "duplicates"

    def test_no_alert_unique_data(self):
        df    = pd.DataFrame({"a": range(100)})
        agent = make_agent()
        assert agent._check_duplicates(df, "test_table") == []


class TestOutlierChecks:
    def test_detects_outliers(self):
        values = list(range(1, 100)) + [99999]
        df     = pd.DataFrame({"price": values})
        agent  = make_agent()
        alerts = agent._check_outliers(df)
        assert any(a.column == "price" for a in alerts)

    def test_skips_short_series(self):
        df    = pd.DataFrame({"tiny": [1, 2, 99999]})
        agent = make_agent()
        assert agent._check_outliers(df) == []

    def test_skips_zero_std(self):
        df    = pd.DataFrame({"flat": [5.0] * 50})
        agent = make_agent()
        assert agent._check_outliers(df) == []


class TestSchemaDrift:
    def test_flags_numeric_in_text_col(self):
        df    = pd.DataFrame({"amount": ["10.5", "20.0", "30.1"] * 40})
        agent = make_agent()
        alerts = agent._check_schema_drift(df)
        assert any(a.column == "amount" for a in alerts)

    def test_no_drift_true_text(self):
        df    = pd.DataFrame({"status": ["active", "inactive", "pending"] * 34})
        agent = make_agent()
        assert agent._check_schema_drift(df) == []
