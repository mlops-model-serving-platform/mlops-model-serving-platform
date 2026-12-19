#!/usr/bin/env bash
# Kubernetes demo for the defense. Run from the repo root: ./k8s/demo.sh
# It pauses between steps: press Enter to continue.
set -u
LOCAL_PORT=8095

step() { clear; echo; echo "=================================================="; echo "  $1"; echo "=================================================="; }
pause() { echo; read -r -p "[Enter to continue] " _; }
run() { echo "\$ $*"; "$@"; }

step "1. The cluster and the whole app"
run kubectl get nodes
run kubectl get pods,svc,pvc
pause

step "2. Access the app (api exposed through a tunnel)"
pkill -f "port-forward service/api ${LOCAL_PORT}" 2>/dev/null; sleep 1
kubectl port-forward service/api ${LOCAL_PORT}:8000 >/tmp/pf.log 2>&1 &
PF=$!
trap 'kill $PF 2>/dev/null' EXIT
for i in $(seq 1 15); do
  curl -s -o /dev/null http://localhost:${LOCAL_PORT}/health && break
  sleep 1
done
echo '$ curl http://localhost:8095/health'
curl -s http://localhost:${LOCAL_PORT}/health || { echo "Tunnel failed:"; cat /tmp/pf.log; }
echo
echo '$ curl -X POST http://localhost:8095/predict -H "Content-Type: application/json" -d {"features": [6.7, 3.0, 5.2, 2.3]}'
curl -s -X POST http://localhost:${LOCAL_PORT}/predict -H "Content-Type: application/json" -d '{"features": [6.7, 3.0, 5.2, 2.3]}'
echo
pause

step "3. Service communication: api -> inference -> db"
echo "The api finds inference by its Service name:"
kubectl exec deploy/api -- env | grep INFERENCE_URL
echo
echo "The prediction was saved in PostgreSQL:"
run kubectl exec deploy/db -- psql -U mlops_user -d mlops_db -c "SELECT id, class_id, label FROM predictions;"
pause

step "4. Scaling: api from 1 to 2 replicas"
run kubectl scale deployment api --replicas=2
sleep 15
run kubectl get pods -o wide
pause
run kubectl scale deployment api --replicas=1
pause

step "5. Pod recovery: delete an api pod"
POD=$(kubectl get pods -l app=api -o jsonpath='{.items[0].metadata.name}')
echo "Pod to delete: $POD"
run kubectl delete pod "$POD" --wait=false
run kubectl get pods
echo "Kubernetes created a new pod by itself."
sleep 10
run kubectl get pods
pause

step "6. Data survives: delete the database pod"
run kubectl delete pod -l app=db
run kubectl wait --for=condition=Ready pod -l app=db --timeout=120s
run kubectl exec deploy/db -- psql -U mlops_user -d mlops_db -c "SELECT id, class_id, label FROM predictions;"
echo "The data is still there: the PVC keeps it."
pause

step "7. Rolling update (what Jenkins does in the Deploy stage)"
run kubectl rollout restart deployment/api
run kubectl rollout status deployment/api --timeout=120s
run kubectl get pods
pause

step "8. Basic monitoring"
echo "Waiting for metrics (up to 60 s)..."
for i in $(seq 1 12); do kubectl top pods 2>/dev/null | grep -q "^api" && break; sleep 5; done
run kubectl top pods
run kubectl logs deploy/api --tail=5
echo
echo "Done. Demo finished."
