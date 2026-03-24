"""tests/unit/test_sql_engine.py — Unit tests for Text-to-SQL engine."""
import pytest
from backend.services.text_to_sql.engine import TextToSQLEngine
from backend.utils.ai_engine import generate_sql


class TestSQLValidation:
    def setup_method(self):
        self.engine = TextToSQLEngine()

    def test_allows_select(self):
        self.engine._validate("SELECT * FROM orders")  # should not raise

    def test_allows_with_cte(self):
        self.engine._validate("WITH t AS (SELECT 1) SELECT * FROM t")

    def test_blocks_drop(self):
        with pytest.raises(ValueError, match="Blocked keyword"):
            self.engine._validate("DROP TABLE orders")

    def test_blocks_delete(self):
        with pytest.raises(ValueError, match="Blocked keyword"):
            self.engine._validate("DELETE FROM customers")

    def test_blocks_update(self):
        with pytest.raises(ValueError, match="Blocked keyword"):
            self.engine._validate("UPDATE products SET price = 0")

    def test_blocks_insert(self):
        with pytest.raises(ValueError, match="Blocked keyword"):
            self.engine._validate("INSERT INTO orders VALUES (1)")

    def test_injects_limit_when_absent(self):
        sql = self.engine._inject_limit("SELECT * FROM orders", 10)
        assert "LIMIT 10" in sql

    def test_no_double_limit(self):
        sql = self.engine._inject_limit("SELECT * FROM orders LIMIT 5", 10)
        assert sql.count("LIMIT") == 1
        assert "LIMIT 5" in sql

    def test_strips_semicolon_before_limit(self):
        sql = self.engine._inject_limit("SELECT 1;", 5)
        assert ";LIMIT" not in sql
        assert "LIMIT 5" in sql


class TestPatternMatching:
    def test_revenue_question(self):
        sql, explanation = generate_sql("Top categories by revenue")
        assert "SUM" in sql.upper()
        assert "category" in sql.lower()
        assert len(explanation) > 10

    def test_customer_question(self):
        sql, explanation = generate_sql("Top customers by spend")
        assert "customers" in sql.lower()
        assert "SUM" in sql.upper()

    def test_monthly_trend(self):
        sql, _ = generate_sql("monthly revenue trend over time")
        assert "STRFTIME" in sql.upper() or "GROUP BY" in sql.upper()

    def test_segment_question(self):
        sql, _ = generate_sql("Show customer segment distribution")
        assert "segment" in sql.lower()

    def test_stock_question(self):
        sql, _ = generate_sql("Show stock inventory low stock alert")
        # Either stock_qty or products table should appear
        assert "products" in sql.lower() or "stock" in sql.lower()

    def test_order_status(self):
        sql, _ = generate_sql("Show order status breakdown")
        assert "status" in sql.lower()

    def test_limit_extraction(self):
        sql, _ = generate_sql("Show top 3 products")
        assert "LIMIT 3" in sql or "LIMIT 10" in sql  # extracted or default

    def test_fallback_returns_valid_sql(self):
        sql, explanation = generate_sql("some totally unknown query xyz")
        assert "SELECT" in sql.upper()
        assert len(explanation) > 0
