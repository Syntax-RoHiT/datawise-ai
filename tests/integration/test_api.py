"""
tests/integration/test_api.py
Integration tests using FastAPI TestClient against live seeded DB.
No mocking — tests hit the actual engine with real data.
"""
import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


class TestHealth:
    def test_health_ok(self):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
        assert "free-demo" in r.json()["mode"]

    def test_root(self):
        r = client.get("/")
        # Returns dashboard HTML or JSON
        assert r.status_code == 200


class TestSchema:
    def test_schema_returns_tables(self):
        r = client.get("/api/query/schema")
        assert r.status_code == 200
        tables = r.json()["tables"]
        names  = [t["name"] for t in tables]
        assert "orders" in names
        assert "customers" in names
        assert "products" in names

    def test_tables_have_row_counts(self):
        r = client.get("/api/query/schema")
        for t in r.json()["tables"]:
            assert t["row_count"] > 0, f"Table {t['name']} has 0 rows"


class TestTextToSQL:
    def test_revenue_query_returns_results(self):
        r = client.post("/api/query", json={
            "question": "Top 5 categories by revenue",
            "execute": True, "max_rows": 5
        })
        assert r.status_code == 200
        d = r.json()
        assert d["sql"] is not None
        assert "SELECT" in d["sql"].upper()
        assert d["columns"] is not None
        assert len(d["rows"]) > 0
        assert d["execution_time_ms"] > 0

    def test_sql_only_no_execute(self):
        r = client.post("/api/query", json={
            "question": "Monthly revenue trend",
            "execute": False
        })
        assert r.status_code == 200
        d = r.json()
        assert d["sql"] is not None
        assert d["rows"] is None
        assert d["columns"] is None

    def test_multiple_question_types(self):
        questions = [
            "Top customers by spend",
            "Average order value",
            "Show order status breakdown",
            "Customer segment analysis",
            "Low stock inventory items",
        ]
        for q in questions:
            r = client.post("/api/query", json={"question": q, "execute": True, "max_rows": 10})
            assert r.status_code == 200, f"Failed for: {q}"
            d = r.json()
            assert d["sql"], f"No SQL for: {q}"
            assert d["row_count"] is not None

    def test_rejects_too_short_question(self):
        r = client.post("/api/query", json={"question": "Hi"})
        assert r.status_code == 422

    def test_max_rows_respected(self):
        r = client.post("/api/query", json={
            "question": "Top customers by lifetime spend",
            "execute": True, "max_rows": 3
        })
        assert r.status_code == 200
        assert r.json()["row_count"] <= 3


class TestRAG:
    def test_ltv_question(self):
        r = client.post("/api/docs/ask", json={"question": "How is ltv_score calculated?"})
        assert r.status_code == 200
        d = r.json()
        assert len(d["answer"]) > 50
        assert "ltv" in d["answer"].lower() or "lifetime" in d["answer"].lower()

    def test_churn_question(self):
        r = client.post("/api/docs/ask", json={"question": "What is churn_score?"})
        assert r.status_code == 200
        assert "churn" in r.json()["answer"].lower()

    def test_gmv_question(self):
        r = client.post("/api/docs/ask", json={"question": "What is GMV?"})
        assert r.status_code == 200
        assert "GMV" in r.json()["answer"] or "gross" in r.json()["answer"].lower()

    def test_list_docs(self):
        r = client.get("/api/docs/list")
        assert r.status_code == 200
        assert "total_chunks" in r.json()
        assert "status" in r.json()

    def test_unknown_question_graceful(self):
        r = client.post("/api/docs/ask", json={"question": "Tell me about quantum physics"})
        assert r.status_code == 200
        assert len(r.json()["answer"]) > 10  # returns something, not empty


class TestDQAgent:
    def test_list_tables(self):
        r = client.get("/api/dq/tables")
        assert r.status_code == 200
        assert "orders" in r.json()["tables"]

    def test_scan_orders_table(self):
        r = client.post("/api/dq/run", json={
            "table_name": "orders",
            "checks": ["nulls"]
        })
        assert r.status_code == 200
        d = r.json()
        assert d["table_name"] == "orders"
        assert d["rows_scanned"] > 0
        assert "nulls" in d["checks_run"]
        assert isinstance(d["alerts"], list)
        assert isinstance(d["triage_results"], list)
        assert len(d["summary"]) > 10
        assert d["duration_ms"] > 0

    def test_all_checks_run(self):
        r = client.post("/api/dq/run", json={
            "table_name": "customers",
            "checks": ["all"]
        })
        assert r.status_code == 200
        d = r.json()
        assert set(d["checks_run"]) == {"nulls", "duplicates", "outliers", "schema_drift"}

    def test_triage_has_required_fields(self):
        r = client.post("/api/dq/run", json={
            "table_name": "orders", "checks": ["outliers"]
        })
        assert r.status_code == 200
        for t in r.json()["triage_results"]:
            assert t["root_cause_hypothesis"]
            assert t["impact_assessment"]
            assert t["alert"]["severity"] in ("CRITICAL", "WARNING", "INFO")

    def test_invalid_table_returns_error(self):
        r = client.post("/api/dq/run", json={
            "table_name": "nonexistent_table_xyz",
            "checks": ["nulls"]
        })
        assert r.status_code in (422, 500)
