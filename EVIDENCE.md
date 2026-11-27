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

## Verified integration tests — November 27, 2026

### Automated test suite
```text
.........                                                                [100%]
=============================== warnings summary ===============================
../usr/local/lib/python3.12/site-packages/fastapi/testclient.py:1
  /usr/local/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 passed, 1 warning in 1.78s
```

### Forged Stripe webhook rejection
```text
HTTP/1.1 400 Bad Request
date: Fri, 27 Nov 2026 09:45:29 GMT
server: uvicorn
content-length: 49
content-type: application/json

{"detail":"Invalid webhook signature or payload"}
```

### Observed manual API results
- Stripe Checkout: Free to Pro, subscription active.
- Pro limits: 10,000 API calls and 1,000,000 tokens.
- Duplicate metering request: 1 API call and 1,500 tokens recorded.
- Monthly cost: USD 0.005800.
- Over-quota request: HTTP 429 with quota_exceeded.
- Different request body using an existing idempotency key: HTTP 409.

## Final acceptance test coverage

The following automated tests passed:
```text
tests/test_metering.py::test_idempotent_and_hash_conflict
tests/test_metering.py::test_quota_boundary
tests/test_metering.py::test_token_boundary_and_payment_required
tests/test_metering.py::test_pricing_and_category_subsets
tests/test_metering.py::test_tenant_isolation_and_auth
tests/test_stripe.py::test_forged_stripe_webhook_rejected
tests/test_stripe.py::test_signed_checkout_event_is_idempotent_and_upgrades
tests/test_stripe.py::test_subscription_change_and_cancel
tests/test_stripe.py::test_valid_signed_webhook_and_replay

=============================== warnings summary ===============================
../usr/local/lib/python3.12/site-packages/fastapi/testclient.py:1
  /usr/local/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 tests collected in 0.00s
```

Automated acceptance tests: 9 passed.
Includes exact quota boundaries, cached/reasoning-token pricing,
tenant isolation, Stripe subscription synchronization,
signature verification, and signed webhook replay handling.
