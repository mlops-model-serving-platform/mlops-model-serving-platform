"""Stub en mémoire. Sera remplacé par le vrai db.py de Student 2 (PostgreSQL)."""
from datetime import datetime, timezone

_store: list[dict] = []


def save_prediction(features: list[float], class_id: int, label: str, latency_ms: float) -> int:
    row = {
        "id": len(_store) + 1,
        "input": {"features": features},
        "class_id": class_id,
        "label": label,
        "latency_ms": latency_ms,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _store.append(row)
    return row["id"]


def get_predictions(limit: int = 10) -> list[dict]:
    return list(reversed(_store))[:limit]