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
| Student 5 (Roumaissa-Kenn-H)| Kubernetes et monitoring |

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

## Docker et Docker Compose (Student 3)

### Conteneurisation (Dockerfiles multi-stage)

- **`api/Dockerfile`** : build multi-stage basé sur `python:3.11-slim` (étape `builder` pour installer les dépendances dans `/install`, puis image finale allégée exécutée sous l'utilisateur non-root `appuser`, exposant le port `8000`).
- **`inference/Dockerfile`** : build multi-stage basé sur `python:3.11-slim`, exécute `python model/train.py` pendant le build pour générer `/app/model/model.pkl`, puis tourne sous l'utilisateur non-root `appuser` (port `8001`).
- **`.dockerignore`** dans `api/` et `inference/` : exclut les tests, environnements virtuels, caches et fichiers `.env` du contexte de build.

### Orchestration (`docker-compose.yml`)

- **Services** : `db` (`postgres:16-alpine`), `inference` (port interne `8001`) et `api` (port publié `8000:8000`), reliés par le réseau bridge `mlops-net`.
- **Persistance** : volume nommé `pgdata` pour PostgreSQL et montage en lecture seule de `./db/init.sql`.
- **Healthchecks et ordre de démarrage** : `pg_isready` pour `db` et sondes HTTP Python (`urllib.request`) sur `/health` pour `inference` et `api` ; `api` attend `condition: service_healthy` sur `db` et `inference`.

### Instructions d'exécution

1. Copier le fichier d'environnement exemple (ne jamais commiter `.env`) :

```bash
cp .env.example .env
```

2. Construire et lancer la plateforme en arrière-plan :

```bash
docker compose up -d --build
```

3. Vérifier que les trois conteneurs sont au statut `healthy` :

```bash
docker compose ps
```

4. Tester les endpoints de l'API (Linux/Git Bash) :

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
curl "http://localhost:8000/predictions?limit=5"
curl http://localhost:8000/metrics
```

*(Sous Windows PowerShell, utiliser `Invoke-RestMethod` pour le `POST /predict` :)*

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body '{"features": [5.1, 3.5, 1.4, 0.2]}'
```

5. Arrêter les conteneurs (ajouter `-v` uniquement pour réinitialiser la base de données) :

```bash
docker compose down
```

## Base de données et stockage (Student 2)

### Schéma PostgreSQL (`db/init.sql`)

La table `predictions` stocke chaque requête d'inférence, son résultat et sa latence :

| Colonne | Type | Rôle |
|---|---|---|
| `id` | `SERIAL PRIMARY KEY` | Identifiant unique auto-incrémenté |
| `input` | `JSONB NOT NULL` | Vecteur d'entrée (`{"features": [...]}`) |
| `class_id` | `INT NOT NULL` | Classe prédite (`0`, `1` ou `2`) |
| `label` | `TEXT NOT NULL` | Nom de l'espèce Iris |
| `latency_ms` | `FLOAT NOT NULL` | Latence mesurée côté API (ms) |
| `created_at` | `TIMESTAMP NOT NULL DEFAULT now()` | Horodatage d'enregistrement |

Un index `idx_predictions_created_at` sur `predictions (created_at DESC)` accélère la lecture des dernières prédictions (`GET /predictions`).

### Couche d'accès et résilience (`api/app/db.py`)

- **Bibliothèque** : `psycopg2-binary` (déclarée dans `api/requirements.txt`).
- **Connexion** : lecture de `DATABASE_URL` (ou construction encodée via `urllib.parse.quote` à partir de `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST`, `POSTGRES_PORT`).
- **Tolérance au démarrage** : `connect_with_retry()` réessaie la connexion sur `OperationalError` (`DB_CONNECT_RETRIES=5`, `DB_CONNECT_DELAY=2.0` par défaut) si la base démarre après l'API.
- **Initialisation idempotente** : `ensure_schema()` exécute `CREATE TABLE IF NOT EXISTS` et crée l'index dès la première connexion en complément de `db/init.sql`.
- **Fonctions exposées** : `save_prediction(features, class_id, label, latency_ms) -> int` et `get_predictions(limit=10) -> list[dict]`.

### Persistance, secrets et sauvegarde

- **Docker Compose** : volume nommé `pgdata` monté sur `/var/lib/postgresql/data` et montage en lecture seule de `./db/init.sql` dans `/docker-entrypoint-initdb.d/init.sql`.
- **Kubernetes (`k8s/postgres.yaml`)** : `PersistentVolumeClaim` `db-pvc` (`1Gi`, `ReadWriteOnce`) avec `subPath: pgdata` et stratégie `Recreate`, `ConfigMap` `db-init` pour `db/init.sql`, et `Service` `db` sur le port `5432`.
- **Secrets** : aucun mot de passe réel dans Git ; `.env.example` fournit des valeurs factices pour Docker Compose (`.env` est exclu par `.gitignore`) et `k8s/secret.example.yaml` sert de modèle pour Kubernetes.

Créer le `ConfigMap` et le `Secret` avant d'appliquer `k8s/` :

```bash
kubectl create configmap db-init --from-file=init.sql=db/init.sql
kubectl create secret generic mlops-secret \
  --from-literal=POSTGRES_USER=mlops_user \
  --from-literal=POSTGRES_PASSWORD='<password>' \
  --from-literal=POSTGRES_DB=mlops_db \
  --from-literal=DATABASE_URL='postgresql://mlops_user:<password>@db:5432/mlops_db'
```

- **Sauvegarde (production)** : automatisable via un `CronJob` Kubernetes exécutant `pg_dump` vers un stockage objet (MinIO/S3).

### Vérification et tests

- **Tests CI** : 7 tests unitaires avec mocks dans `api/tests/test_db.py` et isolation des tests d'endpoints dans `api/tests/conftest.py`.
- **Vérifier la table sous Docker Compose** :

```bash
docker compose exec db psql -U mlops_user -d mlops_db -c "SELECT * FROM predictions;"
```

- **Vérifier la persistance** : envoyer une requête `POST /predict`, exécuter `docker compose down` (sans `-v`) puis `docker compose up -d`, et vérifier que `GET /predictions` retourne toujours l'enregistrement.
- **Vérifier la table sous Kubernetes** :

```bash
kubectl exec -it <db-pod> -- psql -U <user> -d <db> -c "\d predictions"
```

## Sections à compléter par l'équipe

- Pipeline Jenkins (Student 4)
- Déploiement Kubernetes (Student 5)
