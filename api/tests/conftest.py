from datetime import datetime, timezone
import pytest

from app import db


@pytest.fixture(autouse=True)
def isolate_api_tests_from_db(request, monkeypatch):
    """Keep API endpoint unit tests independent of a running PostgreSQL server."""
    if request.module.__name__.endswith("test_db"):
        return

    store: list[dict] = []

    def fake_save_prediction(features: list[float], class_id: int, label: str, latency_ms: float) -> int:
        row = {
            "id": len(store) + 1,
            "input": {"features": features},
            "class_id": class_id,
            "label": label,
            "latency_ms": latency_ms,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        store.append(row)
        return row["id"]

    def fake_get_predictions(limit: int = 10) -> list[dict]:
        return list(reversed(store))[:limit]

    monkeypatch.setattr(db, "save_prediction", fake_save_prediction)
    monkeypatch.setattr(db, "get_predictions", fake_get_predictions)
