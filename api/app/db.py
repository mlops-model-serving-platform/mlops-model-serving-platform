"""PostgreSQL persistence layer for prediction logging and retrieval."""

from datetime import datetime
import os
import time
from urllib.parse import quote

import psycopg2
from psycopg2.extras import Json, RealDictCursor

_CREATE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    input JSONB NOT NULL,
    class_id INT NOT NULL,
    label TEXT NOT NULL,
    latency_ms FLOAT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_predictions_created_at
    ON predictions (created_at DESC);
"""

_schema_initialized = False


def get_database_url() -> str:
    """Return the PostgreSQL connection URL from environment variables."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url

    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    db_name = os.getenv("POSTGRES_DB")
    if user and password and db_name:
        host = os.getenv("POSTGRES_HOST", "db")
        port = os.getenv("POSTGRES_PORT", "5432")
        return f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}@{host}:{port}/{quote(db_name, safe='')}"

    raise RuntimeError(
        "DATABASE_URL (or POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB) must be set"
    )


def connect_with_retry(
    max_attempts: int | None = None,
    delay_seconds: float | None = None,
):
    """Connect to PostgreSQL, retrying while the database is still starting up."""
    attempts = max_attempts if max_attempts is not None else int(os.getenv("DB_CONNECT_RETRIES", "5"))
    delay = delay_seconds if delay_seconds is not None else float(os.getenv("DB_CONNECT_DELAY", "2.0"))
    dsn = get_database_url()

    last_error: Exception | None = None
    for attempt in range(1, max(attempts, 1) + 1):
        try:
            return psycopg2.connect(dsn)
        except psycopg2.OperationalError as exc:
            last_error = exc
            if attempt >= attempts:
                break
            time.sleep(delay)

    raise last_error  # type: ignore[misc]


def ensure_schema(conn) -> None:
    """Create the predictions table and index if they do not already exist."""
    global _schema_initialized
    if _schema_initialized:
        return

    with conn.cursor() as cur:
        cur.execute(_CREATE_SCHEMA_SQL)
    conn.commit()
    _schema_initialized = True


def _get_ready_connection():
    """Return an open PostgreSQL connection with the predictions schema ready."""
    conn = connect_with_retry()
    try:
        ensure_schema(conn)
        return conn
    except Exception:
        conn.close()
        raise


def save_prediction(
    features: list[float],
    class_id: int,
    label: str,
    latency_ms: float,
) -> int:
    """Insert a prediction record into PostgreSQL and return its generated id."""
    conn = _get_ready_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO predictions (input, class_id, label, latency_ms)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                    """,
                    (Json({"features": features}), class_id, label, latency_ms),
                )
                row = cur.fetchone()
                return int(row[0])
    finally:
        conn.close()


def get_predictions(limit: int = 10) -> list[dict]:
    """Return the most recent logged predictions ordered newest first."""
    conn = _get_ready_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, input, class_id, label, latency_ms, created_at
                FROM predictions
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    results: list[dict] = []
    for row in rows:
        item = dict(row)
        created_at = item.get("created_at")
        if isinstance(created_at, datetime):
            item["created_at"] = created_at.isoformat()
        results.append(item)
    return results
