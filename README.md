# FlyRank Backend Capstone — Usage Metering & Billing Engine

A small, tenant-aware SaaS metering service with idempotent billable requests, monthly quotas, exact integer money math, Stripe test-mode subscription Checkout, and signature-verified idempotent webhooks.

**Status:** Implementation scaffold; run the tests and Stripe end-to-end test before claiming completion. No real charges; no real AI API calls.

## Architecture

```text
Demo Client / Swagger (X-API-Key)
             |
        FastAPI routes
       /      |       \\
  Metering  Usage GET   Stripe checkout
     |        |            |
     +--- PostgreSQL <--- Stripe signed webhook
              |
      durable alert jobs ---> separate retrying worker
```

Service logic lives in `app/services.py`, HTTP validation in `app/main.py`, models in `app/models.py`, schema migration in `alembic/versions/`.

## One-command startup + seed

1. Install Docker Desktop. Copy `.env.example` to `.env` and replace `API_KEY` with a long random string. For Stripe integration set `STRIPE_SECRET_KEY=sk_test_...` and `STRIPE_PRO_PRICE_ID=price_...` only in `.env`; leave placeholder values for metering-only work. **Never commit `.env`**.
2. `docker compose up --build -d`
3. `docker compose exec -T api python -m app.seed`
4. Open `http://localhost:8000/docs`. Click **Authorize** and enter your `API_KEY`, or pass the `X-API-Key` header in curl.

One-line start command: `docker compose up --build -d`. Seed command is separate, as required by `capstone.yaml`.

## Try the API

```bash
export API_KEY='the-value-from-your-env-file'
curl -sS -X POST http://localhost:8000/tenants/demo/generate \
  -H "X-API-Key: $API_KEY" -H 'Idempotency-Key: example-1' \
  -H 'Content-Type: application/json' \
  -d '{"input_tokens":100,"cached_input_tokens":20,"output_tokens":50,"reasoning_tokens":10}'
curl -sS -H "X-API-Key: $API_KEY" http://localhost:8000/tenants/demo/usage
```

Replay the same POST and verify that usage has **not increased twice**. Changing its body while reusing the same key yields `409`. Invalid token categories yield `422`. Quota overflow yields `429`; lapsed payment states yield `402`.

## Plans

| Plan | API calls/month | Tokens/month |
|---|---:|---:|
| Free | 1,000 | 100,000 |
| Pro | 10,000 | 1,000,000 |

UTC calendar month is used. A request consumes one call and `(input_tokens + output_tokens)` tokens; cached input is **already included** in input, reasoning is **already included** in output. One request exactly at its limit succeeds, next request fails.

## Pinned illustrative pricing

Configured in `app/config.py` (micro-USD = 1 millionth USD): input **$2/M**, cached input **$0.50/M**, output including reasoning **$8/M**, and **$0.0001 per API call**. These are **demo rates, not up-to-date provider quotes**. Cost = rounded-to-integer-micro-USD `[(input - cached)*inputRate + cached*cachedRate + output*outputRate]/1,000,000 + perCallRate`. Summed events form monthly cost. No binary floating-point money math.

## Stripe test mode (no real money)

1. Create a Stripe **test-mode** product with a recurring Pro price. Put its `price_...` ID in `.env`; use `sk_test_...` for the secret key. Restart API with `docker compose up -d --force-recreate api`.
2. Install Stripe CLI and run `stripe login`, then `stripe listen --forward-to localhost:8000/webhooks/stripe`. Set the printed `whsec_...` in `.env` and restart API.
3. POST `/tenants/demo/checkout` with `X-API-Key`. Open the returned Checkout URL and use Stripe's test card 4242 4242 4242 4242, any future expiry, and any CVC.
4. Check Stripe CLI events, then GET `/tenants/demo/usage` to confirm `plan: pro`, higher limits. `/webhooks/stripe` accepts **only** signature-valid payloads and tracks processed event IDs for idempotent replays.

Do not use live credentials or switch Stripe to live mode. The webhook needs raw bytes for signature verification.

## Tests / evidence

`docker compose exec -T api pytest -q` (or locally `pytest -q`). `EVIDENCE.md` contains the evidence capture checklist; replace instructions with genuine pasted output. `BUILDLOG.md` discloses AI assistance honestly. `DESIGN.md` is the Phase 1 design. `capstone.yaml` contains machine-run commands.

## Limitations / non-goals

- **Demo auth:** one environment API key protects tenant endpoints but does not provide per-tenant roles or identities. This is NOT production-grade tenant authorization.
- No invoicing, proration, overage billing, user-facing dashboard, or actual LLM usage; prices are illustrative.
- Quota-alert background worker writes logs, retries failed jobs, and emits an actionable failure log instead of email delivery. Multiple workers should use a job-claim mechanism for stronger exactly-once delivery.
- PostgreSQL tenant row locking is the supported concurrent quota-enforcement mode; SQLite is for lightweight tests only.
- Stripe webhook signature verification uses raw-body HMAC SHA-256 and a five-minute timestamp tolerance; subscription updates are event-time ordered, but full subscription reconciliation with the Stripe API is not implemented (possible eventual-consistency edge cases).
- The integer micro-USD rounding policy is per event; a real billing system would explicitly choose and disclose an invoice-aggregation rounding policy.

## GitHub submission

Push this directory to **one dedicated public GitHub repository**. Do not include `.env` or secrets. Paste the repository link into FlyRank's capstone submission form (not a ZIP upload).
