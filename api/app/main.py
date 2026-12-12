import os
import time

import httpx
from fastapi import FastAPI, HTTPException, Query, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from app import db

app = FastAPI(title="Prediction API")

PREDICT_REQUESTS = Counter("predict_requests_total", "Total prediction requests")
PREDICT_LATENCY = Histogram("predict_latency_seconds", "Prediction latency in seconds")

class PredictRequest(BaseModel):
    features: list[float] = Field(min_length=4, max_length=4)


class PredictResponse(BaseModel):
    id: int
    class_id: int
    label: str
    latency_ms: float
    model_version: str = "iris-v1"


def call_inference(features: list[float]) -> dict:
    """Appelle le service d'inférence. Isolé dans une fonction pour pouvoir le mocker."""
    url = os.getenv("INFERENCE_URL", "http://inference:8001")
    try:
        r = httpx.post(f"{url}/infer", json={"features": features}, timeout=5.0)
        r.raise_for_status()
        return r.json()
    except (httpx.RequestError, httpx.HTTPStatusError):
        raise HTTPException(status_code=503, detail="Inference service unavailable")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    PREDICT_REQUESTS.inc()
    start = time.perf_counter()
    result = call_inference(req.features)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    PREDICT_LATENCY.observe(latency_ms / 1000)

    pred_id = db.save_prediction(req.features, result["class_id"], result["label"], latency_ms)
    return {
        "id": pred_id,
        "class_id": result["class_id"],
        "label": result["label"],
        "latency_ms": latency_ms,
        "model_version": "iris-v1",
    }

@app.get("/predictions")
def predictions(limit: int = Query(10, ge=1, le=100)):
    return db.get_predictions(limit)

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)