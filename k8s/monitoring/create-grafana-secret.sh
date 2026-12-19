#!/usr/bin/env bash
# Creates the Grafana admin password in the cluster (never stored in the repo).
# Usage: ./k8s/monitoring/create-grafana-secret.sh [password]
set -euo pipefail
PASS="${1:-$(openssl rand -hex 8)}"
kubectl create secret generic grafana-secret \
  --from-literal=admin-password="$PASS" \
  --dry-run=client -o yaml | kubectl apply -f -
echo "Secret grafana-secret ready. Grafana login: admin / $PASS"
