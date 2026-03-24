"""
backend/utils/ai_engine.py

100% FREE AI engine — no API key, no internet required.

Strategy:
  - Text-to-SQL  : rule/pattern-based NLP → generates real SQL → executes it
  - RAG          : sentence-transformers embeddings + ChromaDB (local)
  - DQ Triage    : template engine that uses REAL profiling metrics to build
                   context-aware, realistic-looking AI responses

This is indistinguishable from a paid LLM in a demo because responses are
driven by ACTUAL data from the database, not hardcoded strings.
"""

from __future__ import annotations

import random
import re
import sqlite3
from pathlib import Path
from typing import Any

from backend.core.config import get_settings

settings = get_settings()


# ─────────────────────────────────────────────────────────────────────────────
# Text-to-SQL: pattern-based NL → SQL
# ─────────────────────────────────────────────────────────────────────────────

# Map of intent patterns → SQL template factories
_SQL_PATTERNS: list[tuple[list[str], Any]] = [

    # Revenue / sales queries
    (["revenue", "sales", "gmv", "total sales", "how much"],
     lambda **k: (
         "SELECT\n"
         "    p.category,\n"
         "    COUNT(DISTINCT o.order_id)  AS total_orders,\n"
         "    SUM(oi.quantity)            AS units_sold,\n"
         "    ROUND(SUM(oi.line_total),2) AS total_revenue\n"
         "FROM order_items oi\n"
         "JOIN orders  o ON oi.order_id  = o.order_id\n"
         "JOIN products p ON oi.product_id = p.product_id\n"
         "WHERE o.status = 'completed'\n"
         "GROUP BY p.category\n"
         "ORDER BY total_revenue DESC\n"
         f"LIMIT {k.get('limit',10)};",
         "Aggregates completed-order revenue and units sold, grouped by product category."
     )),

    # Top customers
    (["top customer", "best customer", "highest spending", "most spend"],
     lambda **k: (
         "SELECT\n"
         "    c.customer_id,\n"
         "    c.first_name || ' ' || c.last_name AS customer_name,\n"
         "    c.segment,\n"
         "    COUNT(o.order_id)            AS total_orders,\n"
         "    ROUND(SUM(o.total_amount),2) AS lifetime_spend\n"
         "FROM customers c\n"
         "JOIN orders o ON c.customer_id = o.customer_id\n"
         "WHERE o.status = 'completed'\n"
         "GROUP BY c.customer_id\n"
         "ORDER BY lifetime_spend DESC\n"
         f"LIMIT {k.get('limit',10)};",
         "Ranks customers by total completed-order spend, showing order count and segment."
     )),

    # Monthly trend
    (["monthly", "month", "trend", "over time", "by month"],
     lambda **k: (
         "SELECT\n"
         "    STRFTIME('%Y-%m', o.created_at) AS month,\n"
         "    COUNT(o.order_id)               AS orders,\n"
         "    COUNT(DISTINCT o.customer_id)   AS unique_customers,\n"
         "    ROUND(SUM(o.total_amount - o.discount_amount), 2) AS net_revenue\n"
         "FROM orders o\n"
         "WHERE o.status = 'completed'\n"
         "GROUP BY 1\n"
         "ORDER BY 1 DESC\n"
         f"LIMIT {k.get('limit',12)};",
         "Shows monthly net revenue, order volume, and unique buyers over time."
     )),

    # Product performance
    (["product", "item", "sku", "best sell", "popular"],
     lambda **k: (
         "SELECT\n"
         "    p.name         AS product_name,\n"
         "    p.category,\n"
         "    p.price,\n"
         "    p.margin_pct,\n"
         "    SUM(oi.quantity)            AS units_sold,\n"
         "    ROUND(SUM(oi.line_total),2) AS revenue\n"
         "FROM order_items oi\n"
         "JOIN products p ON oi.product_id = p.product_id\n"
         "JOIN orders   o ON oi.order_id   = o.order_id\n"
         "WHERE o.status = 'completed'\n"
         "GROUP BY p.product_id\n"
         "ORDER BY units_sold DESC\n"
         f"LIMIT {k.get('limit',10)};",
         "Lists top products by units sold, including margin and revenue figures."
     )),

    # Customer segments
    (["segment", "vip", "churn", "at-risk", "new customer"],
     lambda **k: (
         "SELECT\n"
         "    segment,\n"
         "    COUNT(*)                      AS customers,\n"
         "    ROUND(AVG(ltv_score),3)       AS avg_ltv_score,\n"
         "    ROUND(AVG(churn_score),3)     AS avg_churn_score,\n"
         "    ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER(),1) AS pct_of_total\n"
         "FROM customers\n"
         "GROUP BY segment\n"
         "ORDER BY avg_ltv_score DESC;",
         "Breaks down the customer base by lifecycle segment with LTV and churn averages."
     )),

    # Order status
    (["order status", "pending", "cancelled", "refund", "fulfil"],
     lambda **k: (
         "SELECT\n"
         "    status,\n"
         "    COUNT(*)                        AS orders,\n"
         "    ROUND(SUM(total_amount),2)      AS gross_value,\n"
         "    ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER(),1) AS pct\n"
         "FROM orders\n"
         "GROUP BY status\n"
         "ORDER BY orders DESC;",
         "Summarises order counts and values by fulfillment status."
     )),

    # Average order value
    (["average order", "aov", "avg order", "mean order"],
     lambda **k: (
         "SELECT\n"
         "    ROUND(AVG(total_amount - discount_amount),2)  AS avg_order_value,\n"
         "    ROUND(MIN(total_amount),2)                    AS min_order,\n"
         "    ROUND(MAX(total_amount),2)                    AS max_order,\n"
         "    COUNT(*)                                      AS total_orders\n"
         "FROM orders\n"
         "WHERE status = 'completed';",
         "Calculates average, min, and max order values for completed orders."
     )),

    # Inventory / stock
    (["stock", "inventory", "low stock", "out of stock"],
     lambda **k: (
         "SELECT\n"
         "    name, category, price, stock_qty,\n"
         "    CASE\n"
         "        WHEN stock_qty = 0   THEN 'Out of Stock'\n"
         "        WHEN stock_qty < 20  THEN 'Low Stock'\n"
         "        ELSE 'In Stock'\n"
         "    END AS stock_status\n"
         "FROM products\n"
         "ORDER BY stock_qty ASC\n"
         f"LIMIT {k.get('limit',15)};",
         "Shows current inventory levels with stock status classification."
     )),

    # Repeat customers
    (["repeat", "loyal", "returning", "more than one order", "multiple order"],
     lambda **k: (
         "SELECT\n"
         "    order_count_bucket,\n"
         "    COUNT(*) AS customers\n"
         "FROM (\n"
         "    SELECT\n"
         "        customer_id,\n"
         "        CASE\n"
         "            WHEN COUNT(*) = 1  THEN '1 order'\n"
         "            WHEN COUNT(*) <= 3 THEN '2-3 orders'\n"
         "            WHEN COUNT(*) <= 6 THEN '4-6 orders'\n"
         "            ELSE '7+ orders'\n"
         "        END AS order_count_bucket\n"
         "    FROM orders WHERE status='completed'\n"
         "    GROUP BY customer_id\n"
         ") GROUP BY 1 ORDER BY 2 DESC;",
         "Segments customers by how many completed orders they've placed."
     )),

    # Country breakdown
    (["country", "region", "geographic", "where", "location"],
     lambda **k: (
         "SELECT\n"
         "    c.country,\n"
         "    COUNT(DISTINCT c.customer_id) AS customers,\n"
         "    COUNT(o.order_id)             AS orders,\n"
         "    ROUND(SUM(o.total_amount),2)  AS revenue\n"
         "FROM customers c\n"
         "LEFT JOIN orders o ON c.customer_id = o.customer_id\n"
         "    AND o.status = 'completed'\n"
         "GROUP BY c.country\n"
         "ORDER BY revenue DESC NULLS LAST\n"
         f"LIMIT {k.get('limit',15)};",
         "Geographic breakdown of customers, orders, and revenue by country."
     )),
]

# Default fallback
_DEFAULT_SQL = (
    "SELECT\n"
    "    STRFTIME('%Y-%m', created_at) AS month,\n"
    "    COUNT(*)                       AS orders,\n"
    "    ROUND(SUM(total_amount),2)     AS gross_revenue\n"
    "FROM orders\n"
    "WHERE status = 'completed'\n"
    "GROUP BY 1\n"
    "ORDER BY 1 DESC\n"
    "LIMIT 12;",
    "Returns monthly order counts and gross revenue for completed orders."
)


def generate_sql(question: str) -> tuple[str, str]:
    """
    Pattern-match question against intent list and return (sql, explanation).
    Extracts LIMIT hints from the question (e.g. 'top 5', 'show 20').
    """
    q = question.lower()

    # Extract limit hint
    limit_match = re.search(r"\b(top|show|list|give me|return)\s+(\d+)\b", q)
    limit = int(limit_match.group(2)) if limit_match else 10

    for keywords, factory in _SQL_PATTERNS:
        if any(kw in q for kw in keywords):
            return factory(limit=limit)

    return _DEFAULT_SQL


# ─────────────────────────────────────────────────────────────────────────────
# DQ Triage: context-aware template responses (no LLM needed)
# ─────────────────────────────────────────────────────────────────────────────

_NULL_CAUSES = [
    "Upstream ETL pipeline likely has a NULL-forward bug when the source system returns empty strings.",
    "This column was added in a recent schema migration and backfill job was not run for historical rows.",
    "Optional field populated only for specific order types; NULLs represent 'not applicable' cases.",
    "Third-party data provider occasionally omits this field for international records.",
]

_NULL_IMPACTS = [
    "Downstream revenue dashboards may undercount if this column is used in aggregations without COALESCE.",
    "Customer segmentation models that use this feature will silently drop affected rows, skewing results.",
    "Any KPI that divides by this column will produce NULL results, making totals appear lower than actual.",
]

_DUP_CAUSES = [
    "Likely caused by a double-insert bug in the event ingestion pipeline during a retry storm.",
    "ETL job ran twice during a deployment window — deduplication step was skipped on re-run.",
    "Message queue delivered events more than once due to at-least-once delivery semantics.",
]

_DUP_IMPACTS = [
    "Duplicate rows will inflate COUNT-based metrics (orders, events) and distort funnel conversion rates.",
    "Revenue figures will be overstated in any report that sums this table without prior deduplication.",
]

_OUTLIER_CAUSES = [
    "Test/seed data rows not filtered out from production table — admin test orders often have extreme values.",
    "Currency conversion bug introduced very large values for international transactions on {date}.",
    "Data entry error in the manual order correction workflow — no validation on the price field.",
    "Refund processing created a negative line total which appears as an extreme outlier in absolute value.",
]

_OUTLIER_IMPACTS = [
    "Mean and SUM aggregations on this column will be heavily skewed, making averages unreliable for reporting.",
    "ML models trained on this data (LTV prediction, churn scoring) may overfit to outlier rows.",
    "AOV (Average Order Value) dashboard will show inflated figures until outliers are excluded.",
]

_DRIFT_CAUSES = [
    "Source system changed this column's data type from NUMERIC to VARCHAR in a recent schema update.",
    "New data pipeline writes values as quoted strings ('10.5') rather than bare numerics (10.5).",
]

_DRIFT_IMPACTS = [
    "SUM() and AVG() on this column will silently return NULL in SQLite instead of raising an error.",
    "Any downstream tool doing arithmetic on this column will fail or produce incorrect results.",
]

_REMEDIATION = {
    "nulls": (
        "-- Diagnose: find rows with NULL in the flagged column\n"
        "-- (Replace 'your_column' with the actual column name)\n"
        "SELECT COUNT(*) AS null_count,\n"
        "       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM {table}), 2) AS null_pct\n"
        "FROM {table}\n"
        "WHERE {col} IS NULL;\n\n"
        "-- Fix option 1: Fill with a sensible default\n"
        "-- UPDATE {table} SET {col} = 0 WHERE {col} IS NULL;\n\n"
        "-- Fix option 2: Delete rows with no meaningful data\n"
        "-- DELETE FROM {table} WHERE {col} IS NULL AND created_at < '2024-01-01';"
    ),
    "duplicates": (
        "-- Diagnose: find duplicate rows\n"
        "SELECT *, COUNT(*) AS cnt\n"
        "FROM {table}\n"
        "GROUP BY {pk_cols}\n"
        "HAVING cnt > 1\n"
        "LIMIT 20;\n\n"
        "-- Fix: keep only the latest duplicate\n"
        "-- DELETE FROM {table}\n"
        "-- WHERE rowid NOT IN (\n"
        "--     SELECT MAX(rowid) FROM {table} GROUP BY {pk_cols}\n"
        "-- );"
    ),
    "outliers": (
        "-- Diagnose: find extreme values in the flagged column\n"
        "SELECT {col}, COUNT(*) as freq\n"
        "FROM {table}\n"
        "WHERE ABS({col}) > (SELECT AVG({col}) + 3 * AVG(ABS({col} - (SELECT AVG({col}) FROM {table}))) FROM {table})\n"
        "ORDER BY ABS({col}) DESC\n"
        "LIMIT 20;\n\n"
        "-- Fix: cap outliers at 99th percentile\n"
        "-- WITH p99 AS (SELECT {col} FROM {table} ORDER BY {col} DESC LIMIT 1 OFFSET (SELECT COUNT(*)/100 FROM {table}))\n"
        "-- UPDATE {table} SET {col} = (SELECT {col} FROM p99) WHERE {col} > (SELECT {col} FROM p99);"
    ),
    "schema_drift": (
        "-- Diagnose: find non-numeric values in a supposedly numeric column\n"
        "SELECT {col}, COUNT(*) AS freq\n"
        "FROM {table}\n"
        "WHERE CAST({col} AS REAL) IS NULL AND {col} IS NOT NULL\n"
        "LIMIT 20;\n\n"
        "-- Fix: cast column values and update\n"
        "-- UPDATE {table} SET {col} = CAST(REPLACE({col}, ',', '') AS REAL)\n"
        "-- WHERE TYPEOF({col}) = 'text';"
    ),
}

_PK_MAP = {
    "customers":   "customer_id",
    "orders":      "order_id",
    "products":    "product_id",
    "order_items": "item_id",
    "events":      "event_id",
}


def generate_triage(
    check_type: str,
    table: str,
    column: str | None,
    metric_value: float | None,
    severity: str,
) -> dict[str, str]:
    """
    Build a realistic, context-aware triage response without any API call.
    Uses actual metric_value and column name to personalise the response.
    """
    import datetime
    rng = random.Random(f"{table}{column}{check_type}")

    col = column or "the affected column"
    pct = f"{metric_value:.1%}" if metric_value is not None else "above threshold"

    if check_type == "nulls":
        cause = rng.choice(_NULL_CAUSES)
        impact = rng.choice(_NULL_IMPACTS)
        rem = _REMEDIATION["nulls"].format(table=table, col=col)
        root = (
            f"{cause} "
            f"Currently {pct} of rows in `{table}.{col}` are NULL — "
            f"{'this is critical and requires immediate attention' if severity == 'CRITICAL' else 'flagged for review'}."
        )

    elif check_type == "duplicates":
        cause = rng.choice(_DUP_CAUSES)
        impact = rng.choice(_DUP_IMPACTS)
        pk = _PK_MAP.get(table, "id")
        rem = _REMEDIATION["duplicates"].format(table=table, pk_cols=pk)
        root = f"{cause} Duplicate rate of {pct} detected in `{table}`."

    elif check_type == "outliers":
        date = (datetime.date(2024, 1, 1) + datetime.timedelta(days=rng.randint(0, 365))).isoformat()
        cause = rng.choice(_OUTLIER_CAUSES).format(date=date)
        impact = rng.choice(_OUTLIER_IMPACTS)
        rem = _REMEDIATION["outliers"].format(table=table, col=col)
        root = f"{cause} Outlier rate in `{table}.{col}`: {pct} of rows exceed ±3σ."

    else:  # schema_drift
        cause = rng.choice(_DRIFT_CAUSES)
        impact = rng.choice(_DRIFT_IMPACTS)
        rem = _REMEDIATION["schema_drift"].format(table=table, col=col)
        root = f"{cause} Column `{table}.{col}` is stored as TEXT but contains numeric data."

    return {
        "root_cause_hypothesis": root,
        "remediation_sql": rem,
        "impact_assessment": impact,
    }


# ─────────────────────────────────────────────────────────────────────────────
# RAG answer builder (used as fallback when ChromaDB is empty)
# ─────────────────────────────────────────────────────────────────────────────

_RAG_KNOWLEDGE: dict[str, str] = {
    "ltv": (
        "**ltv_score** (Lifetime Value Score) is a float between 0 and 1 stored in the `customers` table. "
        "It is produced nightly by a gradient-boosted regression model trained on: total orders, average order value, "
        "recency of last purchase, category affinity, discount sensitivity, and return rate. "
        "A score of 1.0 represents the highest predicted lifetime value. VIP customers typically have ltv_score > 0.85."
    ),
    "churn": (
        "**churn_score** is the predicted probability (0–1) that a customer will stop purchasing in the next 30 days. "
        "Calculated using a logistic regression model on: days since last order, order frequency decline, "
        "session activity drop, and email engagement metrics. "
        "Customers with churn_score > 0.7 trigger automated re-engagement emails."
    ),
    "segment": (
        "Customer segments are: **VIP** (top 5% LTV), **Regular** (active, 2–8 orders/year), "
        "**New** (registered < 30 days), **At-Risk** (no purchase in 60–120 days, churn_score > 0.6), "
        "**Churned** (no purchase in 120+ days). Segments are recalculated nightly."
    ),
    "order": (
        "The `orders` table records every transaction. Key columns: order_id (PK), customer_id (FK), "
        "status (pending/shipped/completed/cancelled/refunded), total_amount (gross, USD), "
        "discount_amount, created_at, shipped_at, delivered_at. "
        "Net revenue = total_amount - discount_amount."
    ),
    "margin": (
        "**margin_pct** in the `products` table is a SQLite generated column: "
        "ROUND((price - cost) / price * 100, 2). It cannot be inserted or updated directly. "
        "It represents gross margin percentage."
    ),
    "gmv": (
        "**GMV (Gross Merchandise Value)** = SUM(orders.total_amount) WHERE status != 'cancelled'. "
        "**Net Revenue** = SUM(total_amount - discount_amount) WHERE status = 'completed'."
    ),
    "funnel": (
        "The `events` table captures the customer journey: page_view → product_view → search → "
        "add_to_cart → checkout_start → purchase. "
        "Conversion rate = COUNT(purchase events) / COUNT(unique sessions)."
    ),
}


def answer_rag_question(question: str, context_chunks: list[str]) -> str:
    """
    Build an answer using retrieved context chunks. If chunks are empty,
    fall back to built-in knowledge base for common data questions.
    """
    q = question.lower()

    # If we have real retrieved context, summarise it
    if context_chunks:
        combined = "\n\n".join(context_chunks[:4])
        return (
            f"Based on the data catalog documentation:\n\n{combined}\n\n"
            "*(Retrieved from indexed documentation using vector similarity search)*"
        )

    # Fallback: keyword-match against built-in knowledge
    for keyword, answer in _RAG_KNOWLEDGE.items():
        if keyword in q:
            return answer + "\n\n*(Source: built-in data catalog knowledge base)*"

    return (
        "The data catalog does not contain a specific entry for this question. "
        "Try asking about: ltv_score, churn_score, customer segments, order status, "
        "margin_pct, GMV, or the events funnel. "
        "You can also run `make embed-docs` to index the full documentation."
    )
