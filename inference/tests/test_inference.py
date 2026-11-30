from fastapi.testclient import TestClient

from app.main import app
from model.train import train


def test_health(model_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", model_path)
    with TestClient(app) as c:   # "with" déclenche le chargement du modèle
        assert c.get("/health").json() == {"status": "ok"}


def test_infer_setosa(model_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", model_path)
    with TestClient(app) as c:
        r = c.post("/infer", json={"features": [5.1, 3.5, 1.4, 0.2]})
        assert r.status_code == 200
        assert r.json() == {"class_id": 0, "label": "setosa"}


def test_infer_invalid(model_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", model_path)
    with TestClient(app) as c:
        assert c.post("/infer", json={"features": [1, 2]}).status_code == 422


def test_model_quality(tmp_path):
    """Test de qualité : l'accuracy doit dépasser un seuil (Student 4 l'utilise dans Jenkins)."""
    accuracy = train(str(tmp_path / "model.pkl"))
    assert accuracy >= 0.85