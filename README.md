# MLOps Model Serving Platform

Final project for DevOps & Cloud Computing, 5th year Software Engineering, UMBB.

An application that exposes a machine learning model (Iris, scikit-learn) through a REST API, records every prediction in PostgreSQL, and is deployed automatically with Docker, Jenkins and Kubernetes.

## Team and responsibilities

| Student | Role |
|---|---|
| Student 1 (roumeyssabennai-oss) | Application: API, inference service, tests, `/metrics` |
| Student 2 (asma00ik) | Database and storage (PostgreSQL) |
| Student 3 (lizaslm) | Containerization (Dockerfiles, Docker Compose) |
| Student 4 (hadjerSilmi-0000) | CI/CD (Jenkins, image registry) |
| Student 5 (Roumaissa-Kenn-H) | Kubernetes and monitoring |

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

| Service | Port | Role |
|---|---|---|
| `api` (FastAPI) | 8000 | Validates requests, calls the inference service, stores predictions in the database |
| `inference` (FastAPI + scikit-learn) | 8001 | Loads the Iris model (RandomForest) at startup and predicts the class |

The model is trained by `inference/model/train.py` and saved with joblib as `model.pkl`. This file is not committed: it is generated during the Docker build.

### API endpoints (port 8000)

- `GET /health`: returns `{"status": "ok"}`
- `POST /predict`: request `{"features": [5.1, 3.5, 1.4, 0.2]}`, response `{"id": 1, "class_id": 0, "label": "setosa", "latency_ms": 12.3}`
- `GET /predictions?limit=10`: latest stored predictions (limit between 1 and 100)
- `GET /metrics`: Prometheus metrics (`predict_requests_total`, `predict_latency_seconds`)

### Inference service (port 8001)

- `GET /health`: returns `{"status": "ok"}`
- `POST /infer`: request `{"features": [...]}`, response `{"class_id": 0, "label": "setosa"}`

### Error handling

- `422`: invalid input (exactly 4 numbers are required)
- `503`: inference service unavailable

### Environment variables

`INFERENCE_URL`, `MODEL_PATH`, `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`. See `.env.example` (never commit `.env`).

### Tests

```bash
bash run_tests.sh
```

19 tests for the API (including the database tests with mocks) and 4 for the inference service, including a model quality test (accuracy >= 0.85).

## Docker and Docker Compose (Student 3)

### Containerization (multi-stage Dockerfiles)

- **`api/Dockerfile`**: multi-stage build based on `python:3.11-slim` (a `builder` stage installs the dependencies into `/install`, then a slim final image runs as the non-root user `appuser` and exposes port `8000`).
- **`inference/Dockerfile`**: multi-stage build based on `python:3.11-slim`, runs `python model/train.py` during the build to generate `/app/model/model.pkl`, then runs as the non-root user `appuser` (port `8001`).
- **`.dockerignore`** in `api/` and `inference/`: excludes tests, virtual environments, caches and `.env` files from the build context.

### Orchestration (`docker-compose.yml`)

- **Services**: `db` (`postgres:16-alpine`), `inference` (internal port `8001`) and `api` (published port `8000:8000`), connected by the bridge network `mlops-net`.
- **Persistence**: named volume `pgdata` for PostgreSQL and a read-only mount of `./db/init.sql`.
- **Healthchecks and start order**: `pg_isready` for `db` and Python HTTP probes (`urllib.request`) on `/health` for `inference` and `api`; `api` waits for `condition: service_healthy` on `db` and `inference`.

### How to run

1. Copy the example environment file (never commit `.env`):

```bash
cp .env.example .env
```

2. Build and start the platform in the background:

```bash
docker compose up -d --build
```

3. Check that the three containers are `healthy`:

```bash
docker compose ps
```

4. Test the API endpoints (Linux/Git Bash):

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
curl "http://localhost:8000/predictions?limit=5"
curl http://localhost:8000/metrics
```

*(On Windows PowerShell, use `Invoke-RestMethod` for `POST /predict`:)*

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body '{"features": [5.1, 3.5, 1.4, 0.2]}'
```

5. Stop the containers (add `-v` only to reset the database):

```bash
docker compose down
```

## Database and storage (Student 2)

### PostgreSQL schema (`db/init.sql`)

The `predictions` table stores every inference request, its result and its latency:

| Column | Type | Purpose |
|---|---|---|
| `id` | `SERIAL PRIMARY KEY` | Unique auto-incremented identifier |
| `input` | `JSONB NOT NULL` | Input vector (`{"features": [...]}`) |
| `class_id` | `INT NOT NULL` | Predicted class (`0`, `1` or `2`) |
| `label` | `TEXT NOT NULL` | Iris species name |
| `latency_ms` | `FLOAT NOT NULL` | Latency measured by the API (ms) |
| `created_at` | `TIMESTAMP NOT NULL DEFAULT now()` | Time of insertion |

An index `idx_predictions_created_at` on `predictions (created_at DESC)` speeds up reading the latest predictions (`GET /predictions`).

### Access layer and resilience (`api/app/db.py`)

- **Library**: `psycopg2-binary` (declared in `api/requirements.txt`).
- **Connection**: reads `DATABASE_URL` (or builds an encoded URL with `urllib.parse.quote` from `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST`, `POSTGRES_PORT`).
- **Startup tolerance**: `connect_with_retry()` retries the connection on `OperationalError` (`DB_CONNECT_RETRIES=5`, `DB_CONNECT_DELAY=2.0` by default) if the database starts after the API.
- **Idempotent initialization**: `ensure_schema()` runs `CREATE TABLE IF NOT EXISTS` and creates the index on the first connection, in addition to `db/init.sql`.
- **Exposed functions**: `save_prediction(features, class_id, label, latency_ms) -> int` and `get_predictions(limit=10) -> list[dict]`.

### Persistence, secrets and backup

- **Docker Compose**: named volume `pgdata` mounted on `/var/lib/postgresql/data` and a read-only mount of `./db/init.sql` into `/docker-entrypoint-initdb.d/init.sql`.
- **Kubernetes (`k8s/postgres.yaml`)**: `PersistentVolumeClaim` `db-pvc` (`1Gi`, `ReadWriteOnce`) with `subPath: pgdata` and the `Recreate` strategy, `ConfigMap` `db-init` for `db/init.sql`, and a `Service` named `db` on port `5432`.
- **Secrets**: no real password in Git; `.env.example` provides fake values for Docker Compose (`.env` is excluded by `.gitignore`) and `k8s/secret.example.yaml` is the template for Kubernetes.

Create the `ConfigMap` and the `Secret` before applying `k8s/`:

```bash
kubectl create configmap db-init --from-file=init.sql=db/init.sql
kubectl create secret generic mlops-secret \
  --from-literal=POSTGRES_USER=mlops_user \
  --from-literal=POSTGRES_PASSWORD='<password>' \
  --from-literal=POSTGRES_DB=mlops_db \
  --from-literal=DATABASE_URL='postgresql://mlops_user:<password>@db:5432/mlops_db'
```

- **Backup (production)**: can be automated with a Kubernetes `CronJob` running `pg_dump` to object storage (MinIO/S3).

### Verification and tests

- **CI tests**: 7 unit tests with mocks in `api/tests/test_db.py`, and endpoint test isolation in `api/tests/conftest.py`.
- **Check the table under Docker Compose**:

```bash
docker compose exec db psql -U mlops_user -d mlops_db -c "SELECT * FROM predictions;"
```

- **Check persistence**: send a `POST /predict` request, run `docker compose down` (without `-v`) then `docker compose up -d`, and check that `GET /predictions` still returns the record.
- **Check the table under Kubernetes**:

```bash
kubectl exec -it <db-pod> -- psql -U <user> -d <db> -c "\d predictions"
```

## CI/CD (Student 4)

### Overview

A push or merge to `main` triggers a Jenkins pipeline that tests the code, builds and scans the Docker images, publishes them to Docker Hub and deploys them to Kubernetes (k3s). A failing test stops the pipeline before any image is built or deployed.

```
GitHub (main) -> Jenkins (Poll SCM) -> tests -> docker build -> Trivy scan -> tag -> Docker Hub -> kubectl set image -> k3s
```

### Jenkins setup

- Jenkins runs directly on the host (Ubuntu), together with `git`, `python3`, `docker` and `kubectl`. The `jenkins` user is in the `docker` group.
- Job `mlops-pipeline`: Pipeline script from SCM, branch `*/main`, script path `Jenkinsfile`.
- Trigger: Poll SCM every 2 minutes (`H/2 * * * *`). A local Jenkins cannot receive GitHub webhooks, so it polls the repository instead.
- Credentials (stored in Jenkins, never in the repository): `github-token` (clone the private repository), `dockerhub` (registry login with an access token) and `kubeconfig` (secret file used by the Deploy stage).

### Pipeline stages (`Jenkinsfile`)

| # | Stage | What it does |
|---|---|---|
| 1 | Checkout | Gets the source code from GitHub |
| 2 | Build | Creates a Python virtualenv and installs the dependencies of `api` and `inference` |
| 3 | Test | Runs `run_tests.sh` (19 API tests and 4 inference tests, including the model accuracy test) |
| 4 | Build Docker Images | Builds `mlops-api` and `mlops-inference` |
| 5 | Security Scan (Trivy) | Prints HIGH and CRITICAL vulnerabilities, and fails on CRITICAL vulnerabilities that have a fix |
| 6 | Tag Images | Tags both images with the first 7 characters of the Git commit ID |
| 7 | Push Images | Logs in to Docker Hub with the `dockerhub` credential and pushes both tags |
| 8 | Deploy | `kubectl set image` for `api` and `inference`, then `kubectl rollout status` (fails if the rollout fails) |

Stages run in order, so a failure stops everything after it.

### Image tagging and registry

Images are published on Docker Hub, user `hadjersilmi0000`:

- `docker.io/hadjersilmi0000/mlops-api:<commit-id>`
- `docker.io/hadjersilmi0000/mlops-inference:<commit-id>`

The tag is the short commit ID (for example `69ac7ab`), so every image maps to exactly one commit and `latest` is never used.

### Deployment

The Deploy stage updates the existing Deployments `api` and `inference` (the container names are also `api` and `inference`) to the new image tag. Kubernetes performs a rolling update, and `kubectl rollout status` waits until the new pods are ready. The database Deployment is not touched, so its data persists.

### Demonstrated scenarios

| Scenario | Evidence |
|---|---|
| Successful pipeline with automatic trigger | Builds #19 and #22 ("Started by an SCM change") |
| Failing test stops the pipeline | Build #21: Test is red, build, tag, push and deploy are skipped, and the cluster stays on the previous tag |
| Update after a code change | Build #20: a `model_version` field was added to `/predict` and is visible in the running app |
| Vulnerability scan | Build #23: Trivy report in the stage log |

### Difficulties encountered

- **Docker containers could not resolve DNS**, so image builds failed on `pip install`. Fixed by adding DNS servers (`8.8.8.8`, `1.1.1.1`) in `/etc/docker/daemon.json`.
- **Pod traffic blocked in k3s.** Docker sets the `FORWARD` policy to `DROP`, so pods could not resolve service names. Fixed with iptables rules for the pod network `10.42.0.0/16`, applied at boot by the `k3s-forward-fix` systemd service.
- **Credentials created in the wrong store.** A credential created from the user page is not visible to jobs. It must be created in the System store.
- **PostgreSQL pod stuck at 100% CPU** on this machine. Running the container as the `postgres` user (`runAsUser: 70`) fixed it.
- **Slow network:** pip uses `--retries 10 --timeout 60` in the Build stage.

## Kubernetes (Student 5)

See `k8s/README.md` for the manifests, the deployment commands, probes, scaling and recovery. This section is to be completed by Student 5.ubernetes (Student 5)
