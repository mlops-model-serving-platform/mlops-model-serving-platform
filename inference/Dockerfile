# ===== Étape 1 : builder =====
FROM python:3.11-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ===== Étape 2 : image finale =====
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 \
    MODEL_PATH=/app/model/model.pkl
WORKDIR /app

COPY --from=builder /install /usr/local
COPY app ./app
COPY model ./model

# Entraîne le modèle : crée /app/model/model.pkl dans l'image
RUN python model/train.py

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]