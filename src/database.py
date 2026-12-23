import os

from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

load_dotenv()


def get_connection() -> psycopg.Connection:
    """Open a new connection to the PostgreSQL database."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL is not set in the .env file.")
    return psycopg.connect(database_url, row_factory=dict_row)


def init_db() -> None:
    """Create required tables if they do not already exist."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    order_id VARCHAR(20) PRIMARY KEY,
                    item VARCHAR(150) NOT NULL,
                    amount_usd NUMERIC(10, 2) NOT NULL,
                    status VARCHAR(30) NOT NULL,
                    days_since_order INTEGER NOT NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS refund_audit_logs (
                    id SERIAL PRIMARY KEY,
                    order_id VARCHAR(20) NOT NULL,
                    decision VARCHAR(40) NOT NULL,
                    amount_usd NUMERIC(10, 2),
                    reason TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )


def seed_orders() -> None:
    """Insert initial sample orders safely (skips existing rows)."""
    sample_orders = [
        ("ORD-4821", "Wireless Headphones", 89.99, "delayed", 5),
        ("ORD-1024", "Mechanical Keyboard", 120.00, "delivered", 20),
        ("ORD-7730", "USB-C Hub", 35.00, "in_transit", 2),
        ("ORD-5500", "27-inch Gaming Monitor", 450.00, "delayed", 6),
    ]

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO orders (order_id, item, amount_usd, status, days_since_order)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (order_id) DO NOTHING;
                """,
                sample_orders,
            )


def fetch_order(order_id: str) -> dict | None:
    """Fetch a single order by its ID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT order_id, item, amount_usd, status, days_since_order
                FROM orders
                WHERE order_id = %s;
                """,
                (order_id.upper(),),
            )
            row = cur.fetchone()
            if not row:
                return None
            row["amount_usd"] = float(row["amount_usd"])
            return row


def record_refund_decision(
    order_id: str,
    decision: str,
    reason: str,
    amount_usd: float | None = None,
    mark_as_refunded: bool = False,
) -> None:
    """Log every refund decision and optionally mark the order as refunded in one transaction."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            if mark_as_refunded:
                cur.execute(
                    "UPDATE orders SET status = 'refunded' WHERE order_id = %s;",
                    (order_id.upper(),),
                )
            cur.execute(
                """
                INSERT INTO refund_audit_logs (order_id, decision, amount_usd, reason)
                VALUES (%s, %s, %s, %s);
                """,
                (order_id.upper(), decision, amount_usd, reason),
            )

def reset_db() -> None:
    """Clear tables and restore initial sample orders for repeatable evals."""
    init_db()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE orders, refund_audit_logs RESTART IDENTITY;")
    seed_orders()

def fetch_all_orders() -> list[dict]:
    """Return all orders sorted by order_id."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT order_id, item, amount_usd, status, days_since_order
                FROM orders
                ORDER BY order_id;
                """
            )
            rows = cur.fetchall()
            for row in rows:
                row["amount_usd"] = float(row["amount_usd"])
            return rows


def fetch_audit_logs(limit: int = 20) -> list[dict]:
    """Return the most recent refund audit log entries."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, order_id, decision, amount_usd, reason, created_at
                FROM refund_audit_logs
                ORDER BY id DESC
                LIMIT %s;
                """,
                (limit,),
            )
            rows = cur.fetchall()
            for row in rows:
                if row["amount_usd"] is not None:
                    row["amount_usd"] = float(row["amount_usd"])
            return rows


if __name__ == "__main__":
    init_db()
    seed_orders()
    print("Database initialized and seeded successfully!")
    print("Sample check (ORD-4821):", fetch_order("ORD-4821"))