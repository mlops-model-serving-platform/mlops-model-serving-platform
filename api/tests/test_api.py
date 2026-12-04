import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_predict_valid(monkeypatch):
    # On mocke l'appel à l'inférence : pas besoin du vrai service
    monkeypatch.setattr(main, "call_inference", lambda f: {"class_id": 0, "label": "setosa"})
    r = client.post("/predict", json={"features": [5.1, 3.5, 1.4, 0.2]})
    assert r.status_code == 200
    body = r.json()
    assert body["label"] == "setosa"
    assert body["class_id"] == 0
    assert "id" in body and "latency_ms" in body


@pytest.mark.parametrize("payload", [
    {"features": [1, 2, 3]},   # trop court
    {"features": "abc"},       # mauvais type
    {},                        # champ manquant
])
def test_predict_invalid_input(payload):
    assert client.post("/predict", json=payload).status_code == 422


def test_predict_inference_down(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(main.httpx, "post", boom)
    r = client.post("/predict", json={"features": [5.1, 3.5, 1.4, 0.2]})
    assert r.status_code == 503


def test_predictions_list(monkeypatch):
    monkeypatch.setattr(main, "call_inference", lambda f: {"class_id": 1, "label": "versicolor"})
    client.post("/predict", json={"features": [6.0, 2.9, 4.5, 1.5]})
    r = client.get("/predictions?limit=5")
    assert r.status_code == 200
    assert isinstance(r.json(), list)

def test_predictions_limit_out_of_bounds():
    assert client.get("/predictions?limit=0").status_code == 422
    assert client.get("/predictions?limit=101").status_code == 422


def test_predict_too_many_features():
    r = client.post("/predict", json={"features": [1, 2, 3, 4, 5]})
    assert r.status_code == 422


def test_predict_null_feature():
    r = client.post("/predict", json={"features": [1, 2, None, 4]})
    assert r.status_code == 422


def test_predict_negative_values(monkeypatch):
    monkeypatch.setattr(main, "call_inference", lambda f: {"class_id": 0, "label": "setosa"})
    r = client.post("/predict", json={"features": [-1.0, -2.0, -3.0, -4.0]})
    assert r.status_code == 200


def test_metrics_endpoint(monkeypatch):
    monkeypatch.setattr(main, "call_inference", lambda f: {"class_id": 0, "label": "setosa"})
    client.post("/predict", json={"features": [5.1, 3.5, 1.4, 0.2]})
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "predict_requests_total" in r.text
    assert "predict_latency_seconds" in r.text