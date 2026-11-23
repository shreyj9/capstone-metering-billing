#!/usr/bin/env bash
set -euo pipefail
API_KEY="${API_KEY:?Set API_KEY in environment}" 
curl -sS -X POST http://localhost:8000/tenants/demo/generate \
  -H "X-API-Key: $API_KEY" -H 'Idempotency-Key: demo-request-001' \
  -H 'Content-Type: application/json' \
  -d '{"input_tokens":100,"cached_input_tokens":20,"output_tokens":50,"reasoning_tokens":10}'
echo
curl -sS -H "X-API-Key: $API_KEY" http://localhost:8000/tenants/demo/usage
echo
