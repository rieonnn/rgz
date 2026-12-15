#!/usr/bin/env bash
# Smoke-тест развёрнутого окружения: /health, создание заявки и одно действие.
set -euo pipefail

URL="${APP_URL:-http://localhost:8000}"
HEADERS=(-H "X-Role: initiator" -H "X-Actor: smoke-test")

for attempt in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' "$URL/health" || true)
    [ "$code" = "200" ] && break
    echo "Waiting for application ($attempt), code=$code"
    sleep 2
done
[ "$code" = "200" ]

need_by=$(date -d '+30 days' +%F)
id=$(curl -fsS -X POST "$URL/api/v1/purchase-requests" "${HEADERS[@]}" \
    -H "Content-Type: application/json" \
    -d "{\"title\":\"Smoke\",\"department\":\"qa\",\"amount\":\"1000.00\",\"need_by_date\":\"$need_by\",\"justification\":\"smoke test\"}" \
    | jq -er .id)

status=$(curl -fsS -X POST "$URL/api/v1/purchase-requests/$id/actions/submit" "${HEADERS[@]}" \
    | jq -er .status)

echo "Request $id, status: $status"
[ "$status" = "on_manager_review" ]
