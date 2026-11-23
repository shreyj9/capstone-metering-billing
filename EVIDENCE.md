# EVIDENCE — fill with actual local test output before submitting

The examples below are **test instructions**, not proof. Run the commands and paste observed outputs. FlyRank requires real evidence for every item.

## 1. Idempotent metering
Run `pytest -q tests/test_metering.py -k idempotent`. Paste terminal output. Send one request twice with the same `Idempotency-Key`; the second response must equal the first and the event count must remain one.

## 2. Quota boundary and status codes
Run `pytest -q tests/test_metering.py -k quota` and paste output showing the 1,000th Free call accepted and the 1,001st blocked with `429`. Also show a payment-blocked tenant receiving `402`.

## 3. Cost calculations
Run `pytest -q tests/test_metering.py -k pricing` and paste output. Pricing is pinned in `app/config.py` in micro-USD, with cached input counted as input subset and reasoning as output subset.

## 4. Tenant separation, validation, persistence
Run the full test suite. Capture `GET /tenants/demo/usage` with an authenticated request after seed and metering, and capture a `422` invalid-token input response. Show tenant-scoped data isolation.

## 5. Stripe Checkout and webhook integrity
Run Stripe CLI in a separate terminal: `stripe listen --forward-to localhost:8000/webhooks/stripe`. Copy the printed `whsec_...` to `.env` and restart the API; create a test `price_...`, set `STRIPE_PRO_PRICE_ID` and `STRIPE_SECRET_KEY=sk_test_...` in `.env`. Call `POST /tenants/demo/checkout`, open returned URL and complete with test card `4242 4242 4242 4242`, any future expiry and CVC. Paste (redacted) Checkout response, signed webhook logs, and subsequent GET `/usage` showing Pro limits. Replay a signed webhook and confirm duplicate ignored; send invalid signature and record `400` with no DB mutation.

## 6. Worker, migrations, safety, documentation
Capture `docker compose ps`, `alembic current`, a worker log showing a quota alert, `.env` ignored (`git check-ignore .env`), and a successful `docker compose exec -T api pytest -q` run. If anything fails, record failure and fix before checking it off.
