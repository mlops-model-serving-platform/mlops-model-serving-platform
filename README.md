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

## Technologies used

| Area | Technology |
|---|---|
| Services | Python 3.11, FastAPI, Pydantic, httpx |
| Machine learning | scikit-learn (RandomForest on Iris), joblib |
| Database | PostgreSQL 16 (`psycopg2`) |
| Tests | pytest, FastAPI TestClient |
| Containers | Docker (multi-stage builds), Docker Compose |
| CI/CD | Jenkins (Jenkinsfile, Poll SCM), Trivy (vulnerability scan) |
| Registry | Docker Hub |
| Orchestration | Kubernetes (k3s or Minikube), `kubectl`, metrics-server |
| Monitoring | `kubectl logs/top/describe`, Prometheus metrics on `/metrics` |

## Architecture

```mermaid
flowchart LR
    Client([Client]) -->|HTTP :8000| API[api<br/>FastAPI :8000]
    API -->|POST /infer| INF[inference<br/>FastAPI + scikit-learn :8001]
    API -->|INSERT / SELECT| DB[(db<br/>PostgreSQL :5432<br/>PVC db-pvc)]
```

```mermaid
flowchart LR
    GH[GitHub main] --> J[Jenkins]
    J --> T[Tests]
    T --> B[Docker build]
    B --> S[Trivy scan]
    S --> R[Docker Hub<br/>tag = commit ID]
    R --> K[kubectl set image]
    K --> C[(Kubernetes)]
```

Services call each other by service name (`http://inference:8001`, `db:5432`), in Docker Compose and in Kubernetes.

## Quick start

```bash
git clone <repo-url> && cd mlops-model-serving-platform
cp .env.example .env            # fake local values, never commit .env
docker compose up -d --build    # local deployment (see Docker section)
bash run_tests.sh               # all tests
```
For Kubernetes see the Kubernetes section below.

## Application (Student 1)

### Services

| Service | Port | Role |
|---|---|---|
| `api` (FastAPI) | 8000 | Validates requests, calls the inference service, stores predictions in the database |
| `inference` (FastAPI + scikit-learn) | 8001 | Loads the Iris model (RandomForest) at startup and predicts the class |

The model is trained by `inference/model/train.py` and saved with joblib as `model.pkl`. This file is not committed: it is generated during the Docker build.

### API endpoints (port 8000)

- `GET /health`: returns `{"status": "ok"}`
- `POST /predict`: request `{"features": [5.1, 3.5, 1.4, 0.2]}`, response `{"id": 1, "class_id": 0, "label": "setosa", "latency_ms": 12.3, "model_version": "iris-v1"}`
- `GET /predictions?limit=10`: latest stored predictions (limit between 1 and 100)
- `GET /metrics`: Prometheus metrics (`predict_requests_total`, `predict_latency_seconds`)

Swagger UI is available at `http://localhost:8000/docs`.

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
- **Kubernetes (`k8s/postgres.yaml`)**: `PersistentVolumeClaim` `db-pvc` (`1Gi`, `ReadWriteOnce`) with `subPath: pgdata` and the `Recreate` strategy, `ConfigMap` `db-init` (`k8s/db-init-configmap.yaml`, same SQL as `db/init.sql`), and a `Service` named `db` on port `5432`.
- **Secrets**: no real password in Git. `.env.example` provides fake values for Docker Compose (`.env` is excluded by `.gitignore`). For Kubernetes, `k8s/create-secret.sh` creates the real `mlops-secret` in the cluster with a random password, and `k8s/examples/secret.example.yaml` shows the format with fake values.
- **Backup (production idea)**: a Kubernetes `CronJob` running `pg_dump` to object storage (MinIO/S3).

### Verification and tests

- **CI tests**: 7 unit tests with mocks in `api/tests/test_db.py`, and endpoint test isolation in `api/tests/conftest.py`.
- **Check the table under Docker Compose**:

```bash
docker compose exec db psql -U mlops_user -d mlops_db -c "SELECT * FROM predictions;"
```

- **Check persistence**: send a `POST /predict` request, run `docker compose down` (without `-v`) then `docker compose up -d`, and check that `GET /predictions` still returns the record.
- **Check the table under Kubernetes**:

```bash
kubectl exec -it deploy/db -- psql -U mlops_user -d mlops_db -c "\d predictions"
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

Stages run in order, so a failure stops everything after it. A `post` block prints a clear message on success or failure.

### Image tagging and registry

Images are published on Docker Hub, user `hadjersilmi0000`:

- https://hub.docker.com/r/hadjersilmi0000/mlops-api (`docker.io/hadjersilmi0000/mlops-api:<commit-id>`)
- https://hub.docker.com/r/hadjersilmi0000/mlops-inference (`docker.io/hadjersilmi0000/mlops-inference:<commit-id>`)

The tag is the short commit ID (for example `69ac7ab`), so every image maps to exactly one commit and `latest` is never used. The tag written in `k8s/api.yaml` and `k8s/inference.yaml` is only the initial version: Jenkins replaces it at each deployment.

### Deployment

The Deploy stage updates the existing Deployments `api` and `inference` (the container names are also `api` and `inference`) to the new image tag. Kubernetes performs a rolling update, and `kubectl rollout status` waits until the new pods are ready. The database Deployment is not touched, so its data persists.

### Demonstrated scenarios

| Scenario | Evidence |
|---|---|
| Successful pipeline with automatic trigger | Builds #19 and #22 ("Started by an SCM change") |
| Failing test stops the pipeline | Build #21: Test is red, build, tag, push and deploy are skipped, and the cluster stays on the previous tag |
| Update after a code change | Build #20: a `model_version` field was added to `/predict` and is visible in the running app |
| Vulnerability scan | Build #23: Trivy report in the stage log |

Screenshots are in `docs/screenshots/` (see `docs/DEMO_CHECKLIST.md`).

### Difficulties encountered

- **Docker containers could not resolve DNS**, so image builds failed on `pip install`. Fixed by adding DNS servers (`8.8.8.8`, `1.1.1.1`) in `/etc/docker/daemon.json`.
- **Pod traffic blocked in k3s.** Docker sets the `FORWARD` policy to `DROP`, so pods could not resolve service names. Fixed with iptables rules for the pod network `10.42.0.0/16`, applied at boot by the `k3s-forward-fix` systemd service.
- **Credentials created in the wrong store.** A credential created from the user page is not visible to jobs. It must be created in the System store.
- **PostgreSQL pod stuck at 100% CPU** on this machine. Running the container as the `postgres` user (`runAsUser: 70`, now in `k8s/postgres.yaml`) fixed it.
- **Slow network:** pip uses `--retries 10 --timeout 60` in the Build stage.

## Kubernetes (Student 5)

The application runs on a local Kubernetes cluster: k3s on the Jenkins host, or Minikube (Docker driver). The same manifests work on both. All deployment files are in the `k8s/` folder.

### Files in `k8s/`

| File | Content |
|---|---|
| `configmap.yaml` | Non-secret configuration (`INFERENCE_URL`, `MODEL_PATH`) |
| `db-init-configmap.yaml` | SQL script that creates the `predictions` table |
| `postgres.yaml` | PVC `db-pvc`, Deployment `db`, Service `db` (port 5432) |
| `inference.yaml` | Deployment and Service `inference` (port 8001) |
| `api.yaml` | Deployment and Service `api` (port 8000, NodePort) |
| `create-secret.sh` | Creates the Secret `mlops-secret` with a random password |
| `examples/secret.example.yaml` | Example Secret with fake values (never applied) |
| `demo.sh` | Scripted demo for the defense (scaling, recovery, persistence, update, monitoring) |
| `monitoring/` | Prometheus and Grafana (bonus, see below) |

The Deployments and containers are named `api`, `inference` and `db`. The Jenkins Deploy stage uses these names. The image tag written in `api.yaml` and `inference.yaml` is only the initial version: Jenkins replaces it at each deployment, so do not run `kubectl apply -f k8s/` again after a Jenkins deployment (it would put the old tag back).

### Prerequisites

Docker, `kubectl` and a local cluster (Minikube or k3s).

### Deploy from scratch

```bash
# Minikube only:
minikube start --driver=docker
# Then (Minikube or k3s):
./k8s/create-secret.sh
kubectl apply -f k8s/
kubectl get pods,svc,pvc
```

`create-secret.sh` creates the database password inside the cluster. It is never written in the repository. The 3 pods should reach `1/1 Running` in 1 to 2 minutes (the `api` pod may restart once while the database starts).

`k8s/examples/` and `k8s/monitoring/` are not applied, because `kubectl apply -f k8s/` does not read sub-folders.

### Test the application

```bash
kubectl port-forward service/api 8000:8000
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
```

Check that the prediction is stored in PostgreSQL:

```bash
kubectl exec -it deploy/db -- psql -U mlops_user -d mlops_db -c "SELECT id, label FROM predictions;"
```

### Images and update

Images come from Docker Hub: `hadjersilmi0000/mlops-api:<tag>` and `hadjersilmi0000/mlops-inference:<tag>`, where the tag is the first 7 characters of the Git commit ID. Jenkins updates the deployment like this:

```bash
kubectl set image deployment/api api=hadjersilmi0000/mlops-api:<tag>
kubectl set image deployment/inference inference=hadjersilmi0000/mlops-inference:<tag>
kubectl rollout status deployment/api --timeout=300s
kubectl rollout status deployment/inference --timeout=300s
```

Kubernetes replaces the pods one by one (rolling update). If the rollout fails, the Jenkins stage fails.

### Probes and resources

`api` and `inference` have a readiness probe and a liveness probe on `/health`. Every container has CPU and memory requests and limits.

### Scaling and recovery

```bash
kubectl scale deployment api --replicas=2
kubectl get pods -o wide
kubectl delete pod <api-pod-name>
kubectl get pods
```

After the deletion, the Deployment automatically creates a new pod.

### Data persistence

The database uses a persistent volume (PVC `db-pvc`, 1Gi). Predictions survive the deletion of the database pod:

```bash
kubectl delete pod -l app=db
kubectl exec -it deploy/db -- psql -U mlops_user -d mlops_db -c "SELECT id, label FROM predictions;"
```

### Basic monitoring

```bash
# Minikube only (metrics-server is already included in k3s):
minikube addons enable metrics-server
kubectl top pods
kubectl top nodes
kubectl logs deploy/api --tail=20
kubectl describe pod -l app=api
```

### Defense demo script

`./k8s/demo.sh` runs every step with pauses: cluster state, app access, service communication, scaling, pod recovery, data persistence, rolling update and monitoring.

### Security

No password, token or kubeconfig is committed. The real Secrets (`mlops-secret`, `grafana-secret`) are created in the cluster by scripts.

### Cleanup

```bash
kubectl delete -f k8s/monitoring/   # if installed
kubectl delete -f k8s/
# Minikube: minikube stop
```

## Bonus features

Bonus 1 — Trivy vulnerability scanning
Implemented
Jenkins pipeline:
- Scans Docker images.
- Detects HIGH and CRITICAL vulnerabilities.
- Reports vulnerabilities.
- Fails the security gate when fixable CRITICAL vulnerabilities are found.
Annex pages 9–10 show the scan and its results

Bonus 2 — Prometheus and Grafana
Implemented
implementation includes:
- Prometheus scraping API metrics.
- cAdvisor container metrics.
- Grafana dashboard.
- Request rate and p95 latency.
- CPU and memory monitoring.
- Two alert rules: ApiDown and HighPredictionLatency.
- Actual alert testing by scaling the API to zero replicas.
Annex pages 22–23 contain the monitoring evidence.

### Prometheus and Grafana (Student 5)

Lightweight manifests (no Helm chart) so everything runs on a student laptop. They are in a sub-folder, so `kubectl apply -f k8s/` does not deploy them: monitoring is installed after the mandatory parts.

- **Prometheus** scrapes `/metrics` of every `api` pod (`predict_requests_total`, `predict_latency_seconds`) and the CPU and memory of all containers (cAdvisor).
- **Grafana** has the Prometheus datasource and the dashboard "MLOps Model Serving" provisioned automatically: API pods up, requests per second, p95 latency, CPU and memory per pod.
- **Alerts** (Prometheus rules, visible in the Prometheus UI > Alerts): `ApiDown` (no api pod reachable for 30 s) and `HighPredictionLatency` (p95 above 500 ms for 1 min).
- The Grafana admin password is created in the cluster by `create-grafana-secret.sh`, never stored in Git.

```bash
./k8s/monitoring/create-grafana-secret.sh      # prints the admin password
kubectl apply -f k8s/monitoring/
kubectl port-forward service/grafana 3000:3000        # http://localhost:3000
kubectl port-forward service/prometheus 9090:9090     # http://localhost:9090
kubectl port-forward service/api 8000:8000 &
./k8s/monitoring/load.sh 200                          # generates traffic
```

Alert demo: `kubectl scale deployment api --replicas=0`, wait about 1 minute, `ApiDown` is firing in Prometheus > Alerts; then `kubectl scale deployment api --replicas=1`.


