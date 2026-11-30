import os
from contextlib import asynccontextmanager

import joblib
from fastapi import FastAPI
from pydantic import BaseModel, Field

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Le modèle est chargé UNE fois au démarrage, pas à chaque requête
    path = os.getenv("MODEL_PATH", "model/model.pkl")
    bundle = joblib.load(path)
    state["model"] = bundle["model"]
    state["labels"] = bundle["target_names"]
    yield
    state.clear()


app = FastAPI(title="Inference service", lifespan=lifespan)


class InferRequest(BaseModel):
    features: list[float] = Field(min_length=4, max_length=4)


class InferResponse(BaseModel):
    class_id: int
    label: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/infer", response_model=InferResponse)
def infer(req: InferRequest):
    class_id = int(state["model"].predict([req.features])[0])
    return {"class_id": class_id, "label": state["labels"][class_id]}