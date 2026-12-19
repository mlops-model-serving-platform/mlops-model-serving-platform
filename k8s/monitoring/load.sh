#!/usr/bin/env bash
# Sends prediction requests so the dashboard has data.
# Requires: kubectl port-forward service/api 8000:8000   (in another terminal)
N="${1:-200}"
for i in $(seq 1 "$N"); do
  curl -s -o /dev/null -X POST http://localhost:8000/predict \
    -H "Content-Type: application/json" -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
  sleep 0.1
done
echo "Sent $N requests"
