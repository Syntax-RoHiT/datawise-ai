"""
backend/db/seed_data.py
Generates a realistic e-commerce SQLite database using Faker.
100% free — no internet, no API key needed.
Run: python -m backend.db.seed_data
"""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

fake = Faker("en_IN")   # Indian locale for Odisha-relevant demo
Faker.seed(42)
random.seed(42)

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH  = BASE_DIR / "data" / "processed" / "datawise.db"

CATEGORIES  = ["Electronics", "Clothing", "Home & Garden", "Sports", "Books", "Beauty", "Toys", "Food"]
STATUSES    = ["completed", "shipped", "pending", "cancelled", "refunded"]
STATUS_W    = [50, 20, 15, 10, 5]
SEGMENTS    = ["VIP", "Regular", "At-Risk", "New", "Churned"]
COUNTRIES   = ["IN", "US", "UK", "DE", "SG", "AE", "AU", "CA"]
EVENT_TYPES = ["page_view", "product_view", "search", "add_to_cart", "checkout_start", "purchase"]

START = datetime(2023, 1, 1)
END   = datetime(2025, 6, 1)


def rand_dt(start=START, end=END) -> str:
    delta = int((end - start).total_seconds())
    return (start + timedelta(seconds=random.randint(0, delta))).strftime("%Y-%m-%d %H:%M:%S")


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    DROP TABLE IF EXISTS events;
    DROP TABLE IF EXISTS order_items;
    DROP TABLE IF EXISTS orders;
    DROP TABLE IF EXISTS products;
    DROP TABLE IF EXISTS customers;

    CREATE TABLE customers (
        customer_id  INTEGER PRIMARY KEY AUTOINCREMENT,
        email        TEXT NOT NULL UNIQUE,
        first_name   TEXT NOT NULL,
        last_name    TEXT NOT NULL,
        segment      TEXT NOT NULL,
        country      TEXT NOT NULL DEFAULT 'IN',
        city         TEXT,
        created_at   TEXT NOT NULL,
        ltv_score    REAL,
        churn_score  REAL
    );

    CREATE TABLE products (
        product_id  INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL,
        category    TEXT NOT NULL,
        price       REAL NOT NULL,
        cost        REAL NOT NULL,
        margin_pct  REAL,
        stock_qty   INTEGER NOT NULL DEFAULT 0,
        created_at  TEXT NOT NULL
    );

    CREATE TABLE orders (
        order_id        INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id     INTEGER NOT NULL REFERENCES customers(customer_id),
        status          TEXT NOT NULL,
        total_amount    REAL NOT NULL,
        discount_amount REAL NOT NULL DEFAULT 0,
        created_at      TEXT NOT NULL,
        shipped_at      TEXT,
        delivered_at    TEXT
    );

    CREATE TABLE order_items (
        item_id     INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id    INTEGER NOT NULL REFERENCES orders(order_id),
        product_id  INTEGER NOT NULL REFERENCES products(product_id),
        quantity    INTEGER NOT NULL,
        unit_price  REAL NOT NULL,
        line_total  REAL NOT NULL
    );

    CREATE TABLE events (
        event_id    INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER REFERENCES customers(customer_id),
        session_id  TEXT NOT NULL,
        event_type  TEXT NOT NULL,
        page_url    TEXT,
        product_id  INTEGER REFERENCES products(product_id),
        created_at  TEXT NOT NULL
    );

    CREATE INDEX idx_orders_cust    ON orders(customer_id);
    CREATE INDEX idx_orders_created ON orders(created_at);
    CREATE INDEX idx_items_order    ON order_items(order_id);
    CREATE INDEX idx_events_cust    ON events(customer_id);
    """)
    print("  ✓ Schema created")


def seed_customers(conn: sqlite3.Connection, n: int = 5000) -> list[int]:
    print(f"  Seeding {n:,} customers…")
    rows = []
    emails_seen: set[str] = set()

    for _ in range(n):
        email = fake.unique.email()
        if email in emails_seen:
            continue
        emails_seen.add(email)

        seg   = random.choice(SEGMENTS)
        ltv   = round(random.betavariate(2, 5), 4)    # right-skewed realistic
        churn = round(random.betavariate(1.5, 4) if seg != "Churned" else random.betavariate(4, 2), 4)

        rows.append((
            fake.first_name(), fake.last_name(), email, seg,
            random.choice(COUNTRIES), fake.city(),
            rand_dt(START, END), ltv, churn,
        ))

    conn.executemany(
        "INSERT INTO customers(first_name,last_name,email,segment,country,city,created_at,ltv_score,churn_score)"
        " VALUES (?,?,?,?,?,?,?,?,?)", rows
    )
    ids = [r[0] for r in conn.execute("SELECT customer_id FROM customers").fetchall()]
    print(f"  ✓ {len(ids):,} customers")
    return ids


def seed_products(conn: sqlite3.Connection, n: int = 300) -> list[int]:
    print(f"  Seeding {n} products…")
    adjectives = ["Premium", "Essential", "Ultra", "Classic", "Pro", "Mini", "Lite", "Deluxe"]
    nouns      = ["Kit", "Bundle", "Set", "Pack", "Edition", "Series", "Collection", "Box"]
    rows = []

    for i in range(n):
        cat   = random.choice(CATEGORIES)
        price = round(random.uniform(99, 15000), 2)    # INR-like range
        cost  = round(price * random.uniform(0.35, 0.72), 2)
        margin = round((price - cost) / price * 100, 2)
        rows.append((
            f"{random.choice(adjectives)} {cat} {random.choice(nouns)} {i+1}",
            cat, price, cost, margin,
            random.randint(0, 500),
            rand_dt(START, datetime(2024, 6, 1)),
        ))

    conn.executemany(
        "INSERT INTO products(name,category,price,cost,margin_pct,stock_qty,created_at) VALUES (?,?,?,?,?,?,?)",
        rows
    )
    ids = [r[0] for r in conn.execute("SELECT product_id FROM products").fetchall()]
    print(f"  ✓ {len(ids)} products")
    return ids


def seed_orders(conn: sqlite3.Connection, customer_ids: list[int], product_ids: list[int], n: int = 20000) -> None:
    print(f"  Seeding {n:,} orders + line items…")
    orders, items = [], []

    for _ in range(n):
        cid     = random.choice(customer_ids)
        status  = random.choices(STATUSES, weights=STATUS_W)[0]
        created = rand_dt()
        shipped = delivered = None

        if status in ("shipped", "completed"):
            shipped = (datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
                       + timedelta(days=random.randint(1, 4))).strftime("%Y-%m-%d %H:%M:%S")
        if status == "completed":
            delivered = (datetime.strptime(shipped, "%Y-%m-%d %H:%M:%S")
                         + timedelta(days=random.randint(2, 8))).strftime("%Y-%m-%d %H:%M:%S")

        discount = round(random.uniform(50, 500), 2) if random.random() < 0.35 else 0.0
        n_items  = random.randint(1, 4)
        total    = 0.0
        order_items_batch = []

        for _ in range(n_items):
            pid   = random.choice(product_ids)
            qty   = random.randint(1, 3)
            price = round(random.uniform(99, 5000), 2)
            line  = round(qty * price, 2)
            total += line
            order_items_batch.append((pid, qty, price, line))

        orders.append((cid, status, round(total, 2), discount, created, shipped, delivered))
        items.append(order_items_batch)

    conn.executemany(
        "INSERT INTO orders(customer_id,status,total_amount,discount_amount,created_at,shipped_at,delivered_at)"
        " VALUES (?,?,?,?,?,?,?)", orders
    )

    order_ids = [r[0] for r in conn.execute("SELECT order_id FROM orders").fetchall()]
    flat_items = []
    for oid, batch in zip(order_ids, items):
        for pid, qty, price, line in batch:
            flat_items.append((oid, pid, qty, price, line))

    conn.executemany(
        "INSERT INTO order_items(order_id,product_id,quantity,unit_price,line_total) VALUES (?,?,?,?,?)",
        flat_items
    )
    print(f"  ✓ {len(orders):,} orders, {len(flat_items):,} line items")


def seed_events(conn: sqlite3.Connection, customer_ids: list[int], product_ids: list[int], n: int = 80000) -> None:
    print(f"  Seeding {n:,} events…")
    rows = []
    for _ in range(n):
        cid  = random.choice(customer_ids) if random.random() > 0.25 else None
        pid  = random.choice(product_ids)  if random.random() > 0.4  else None
        rows.append((
            cid,
            f"sess_{random.randint(1, 20000)}",
            random.choice(EVENT_TYPES),
            f"/p/{pid}" if pid else "/home",
            pid,
            rand_dt(),
        ))
    conn.executemany(
        "INSERT INTO events(customer_id,session_id,event_type,page_url,product_id,created_at) VALUES (?,?,?,?,?,?)",
        rows
    )
    print(f"  ✓ {n:,} events")


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    print(f"\n🌱 Seeding database → {DB_PATH}\n")
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    create_schema(conn)
    cids = seed_customers(conn)
    pids = seed_products(conn)
    seed_orders(conn, cids, pids)
    seed_events(conn, cids, pids)

    conn.commit()
    conn.close()

    size_mb = DB_PATH.stat().st_size / 1_048_576
    print(f"\n✅ Database ready — {size_mb:.1f} MB")
    print(f"   Path: {DB_PATH}\n")


if __name__ == "__main__":
    main()
