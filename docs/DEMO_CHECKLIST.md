# Evidence checklist (screenshots / video required by the brief)

Save screenshots in `docs/screenshots/` (name them as below) and commit them.

## 0. Git proof (run before the defense)
```bash
git shortlog -sn --all          # every student must appear
git branch -a                   # main + dev (+ feature/*)
```
- [ ] At least 2 merged pull requests (GitHub > Pull requests > Closed) -> `01-pull-requests.png`
- [ ] Commits from all 5 students (GitHub > Insights > Contributors) -> `02-contributors.png`

## 1. Docker Compose
```bash
cp .env.example .env
docker compose up -d --build
docker compose ps               # 3 containers healthy
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
```
- [ ] `03-compose-ps.png`, `04-compose-predict.png`
- [ ] Persistence: predict, `docker compose down` (no `-v`), `docker compose up -d`, `GET /predictions` still returns it -> `05-compose-persistence.png`

## 2. Image sizes (optimization proof)
```bash
docker images | grep mlops
```
Optional "before": build a single-stage version (`FROM python:3.11` full image) and compare.

| Image | Before | After (multi-stage, slim) |
|---|---|---|
| mlops-api | ? MB | ? MB |
| mlops-inference | ? MB | ? MB |

## 3. Jenkins (the 4 mandatory demos)
- [ ] Successful run, all stages green -> `06-jenkins-success.png`
- [ ] Failed run: break a test on purpose, push to `main`; Test is red, later stages skipped -> `07-jenkins-fail.png`
- [ ] Cluster still on previous tag: `kubectl get deploy api -o jsonpath='{.spec.template.spec.containers[0].image}'` -> `08-no-deploy-on-fail.png`
- [ ] Update after a code change (e.g. new response field), visible in the running app -> `09-jenkins-update.png`

## 4. Registry
- [ ] Docker Hub page with commit-ID tags for both images -> `10-dockerhub-api.png`, `11-dockerhub-inference.png`

## 5. Kubernetes
```bash
./k8s/demo.sh        # runs every step with pauses
```
- [ ] `kubectl get pods,svc,pvc` -> `12-k8s-pods.png`
- [ ] Scale `api` to 2 replicas -> `13-k8s-scale.png`
- [ ] Delete a pod, new one appears -> `14-k8s-recovery.png`
- [ ] Delete the db pod, data still there -> `15-k8s-persistence.png`
- [ ] `kubectl top pods`, `kubectl logs deploy/api` -> `16-k8s-monitoring.png`

## 6. Defense preparation
- [ ] Each student can explain the whole flow (code > GitHub > Jenkins > tests > images > registry > Kubernetes)
- [ ] Practice one small live change (e.g. add a field in `/predict`), push to `main`, watch Jenkins deploy it
- [ ] Short video (2-3 min) of items 1 to 5 as a backup
