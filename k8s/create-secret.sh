#!/usr/bin/env bash
# Creates the real Secret in the cluster. The password is never stored in the repo.
# Usage: ./k8s/create-secret.sh          (random password)
#        NAMESPACE=scratch ./k8s/create-secret.sh
set -euo pipefail
NS="${NAMESPACE:-default}"
PASS="${1:-$(openssl rand -hex 8)}"
kubectl create secret generic mlops-secret -n "$NS" \
  --from-literal=POSTGRES_USER=mlops_user \
  --from-literal=POSTGRES_PASSWORD="$PASS" \
  --from-literal=POSTGRES_DB=mlops_db \
  --from-literal=DATABASE_URL="postgresql://mlops_user:${PASS}@db:5432/mlops_db" \
  --dry-run=client -o yaml | kubectl apply -f - -n "$NS"
echo "Secret mlops-secret ready in namespace $NS"
