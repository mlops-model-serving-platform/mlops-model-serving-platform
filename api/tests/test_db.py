from datetime import datetime, timezone
import psycopg2
import pytest

from app import db


class _FakeCursor:
    def __init__(self, fetchone_result=None, fetchall_result=None):
        self.executed: list[tuple[str, tuple | None]] = []
        self._fetchone_result = fetchone_result
        self._fetchall_result = fetchall_result or []

    def execute(self, query, params=None):
        self.executed.append((query, params))

    def fetchone(self):
        return self._fetchone_result

    def fetchall(self):
        return self._fetchall_result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeConnection:
    def __init__(self, cursor: _FakeCursor):
        self._cursor = cursor
        self.committed = False
        self.closed = False

    def cursor(self, cursor_factory=None):
        return self._cursor

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


@pytest.fixture(autouse=True)
def reset_schema_flag(monkeypatch):
    monkeypatch.setattr(db, "_schema_initialized", False)


def test_get_database_url_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/mydb")
    assert db.get_database_url() == "postgresql://u:p@db:5432/mydb"


def test_get_database_url_built_from_postgres_vars(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_USER", "mlops")
    monkeypatch.setenv("POSTGRES_PASSWORD", "s3cr@t pass")
    monkeypatch.setenv("POSTGRES_DB", "predictions_db")
    assert db.get_database_url() == "postgresql://mlops:s3cr%40t%20pass@db:5432/predictions_db"


def test_get_database_url_missing_raises(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_USER", raising=False)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.delenv("POSTGRES_DB", raising=False)
    with pytest.raises(RuntimeError):
        db.get_database_url()


def test_connect_with_retry_succeeds_after_transient_errors(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/mydb")
    monkeypatch.setattr(db.time, "sleep", lambda _: None)

    fake_conn = _FakeConnection(_FakeCursor())
    calls = {"count": 0}

    def flaky_connect(dsn):
        calls["count"] += 1
        if calls["count"] < 3:
            raise psycopg2.OperationalError("db starting up")
        return fake_conn

    monkeypatch.setattr(db.psycopg2, "connect", flaky_connect)
    assert db.connect_with_retry(max_attempts=4, delay_seconds=0.01) is fake_conn
    assert calls["count"] == 3


def test_connect_with_retry_exhausts_attempts(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/mydb")
    monkeypatch.setattr(db.time, "sleep", lambda _: None)

    def always_fail(dsn):
        raise psycopg2.OperationalError("db down")

    monkeypatch.setattr(db.psycopg2, "connect", always_fail)
    with pytest.raises(psycopg2.OperationalError):
        db.connect_with_retry(max_attempts=2, delay_seconds=0.01)


def test_save_prediction_inserts_row_and_returns_id(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/mydb")
    cursor = _FakeCursor(fetchone_result=(42,))
    conn = _FakeConnection(cursor)
    monkeypatch.setattr(db.psycopg2, "connect", lambda dsn: conn)

    pred_id = db.save_prediction([5.1, 3.5, 1.4, 0.2], 0, "setosa", 12.34)

    assert pred_id == 42
    assert conn.committed is True
    assert conn.closed is True
    assert any("INSERT INTO predictions" in sql for sql, _ in cursor.executed)


def test_get_predictions_returns_iso_formatted_rows(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/mydb")
    ts = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
    cursor = _FakeCursor(
        fetchall_result=[
            {
                "id": 2,
                "input": {"features": [6.0, 2.9, 4.5, 1.5]},
                "class_id": 1,
                "label": "versicolor",
                "latency_ms": 9.5,
                "created_at": ts,
            }
        ]
    )
    conn = _FakeConnection(cursor)
    monkeypatch.setattr(db.psycopg2, "connect", lambda dsn: conn)

    rows = db.get_predictions(limit=5)

    assert len(rows) == 1
    assert rows[0]["id"] == 2
    assert rows[0]["label"] == "versicolor"
    assert rows[0]["created_at"] == ts.isoformat()
    assert conn.closed is True
