# MLOps Model Serving Platform

Projet final DevOps & Cloud Computing, 5e année Génie Logiciel, UMBB.

Application qui expose un modèle de machine learning (Iris, scikit-learn) via une API REST, enregistre chaque prédiction dans PostgreSQL, et se déploie automatiquement avec Docker, Jenkins et Kubernetes.

## Membres et responsabilités

| Étudiant | Rôle |
|---|---|
| Student 1 (roumeyssabennai-oss) | Application : API, service d'inférence, tests, `/metrics` |
| Student 2 (asma00ik) | Base de données et stockage (PostgreSQL) |
| Student 3 (lizaslm) | Conteneurisation (Dockerfiles, Docker Compose) |
| Student 4 (hadjerSilmi-0000) | CI/CD (Jenkins, registre d'images) |
| Student 5 | Kubernetes et monitoring |

## Architecture

```
Client -> [api :8000] -> [inference :8001]
              |
              v
        [db :5432 PostgreSQL]

GitHub -> Jenkins -> tests -> docker build -> registry -> kubectl -> Kubernetes
```

## Application (Student 1)

### Services

| Service | Port | Rôle |
|---|---|---|
| `api` (FastAPI) | 8000 | Valide les requêtes, appelle l'inférence, enregistre les prédictions en base |
| `inference` (FastAPI + scikit-learn) | 8001 | Charge le modèle Iris (RandomForest) au démarrage et prédit la classe |

Le modèle est entraîné par `inference/model/train.py` et sauvegardé avec joblib dans `model.pkl`. Ce fichier n'est pas commité : il est généré pendant le build Docker.

### Endpoints de l'API (port 8000)

- `GET /health` : retourne `{"status": "ok"}`
- `POST /predict` : requête `{"features": [5.1, 3.5, 1.4, 0.2]}`, réponse `{"id": 1, "class_id": 0, "label": "setosa", "latency_ms": 12.3}`
- `GET /predictions?limit=10` : dernières prédictions enregistrées (limit entre 1 et 100)
- `GET /metrics` : métriques Prometheus (`predict_requests_total`, `predict_latency_seconds`)

### Service d'inférence (port 8001)

- `GET /health` : retourne `{"status": "ok"}`
- `POST /infer` : requête `{"features": [...]}`, réponse `{"class_id": 0, "label": "setosa"}`

### Gestion des erreurs

- `422` : entrée invalide (il faut exactement 4 nombres)
- `503` : service d'inférence indisponible

### Variables d'environnement

`INFERENCE_URL`, `MODEL_PATH`, `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`. Voir `.env.example` (ne jamais commiter `.env`).

### Tests

```bash
bash run_tests.sh
```

19 tests pour l'API (dont les tests de la base avec mocks) et 4 pour l'inférence, dont un test de qualité du modèle (accuracy >= 0.85).

## Sections à compléter par l'équipe

- Base de données et stockage (Student 2)
- Docker et Docker Compose (Student 3)
- Pipeline Jenkins (Student 4)
- Déploiement Kubernetes (Student 5)