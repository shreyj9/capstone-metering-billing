# Phase 1 — one-page design

## Problem
A multi-tenant SaaS needs exact per-tenant, per-month usage accounting, quota enforcement, integer-safe cost calculations, and Stripe test-mode subscription syncing.

## Data model
- `plans`: `id`, monthly API call/token quota.
- `tenants`: `id`, `name`, currently mirrored plan.
- `subscriptions`: tenant, Stripe identifiers, payment status, event timestamp.
- `usage_events`: immutable billable record, unique `(tenant_id, idempotency_key)`, request fingerprint, token category counts, cost in micro-USD, stored replay response.
- `stripe_events`: Stripe event ID primary key to ignore replays.
- `background_jobs`: durable quota-alert tasks, unique per tenant/month/threshold, retries and failure logs.

## API contract
All tenant routes require `X-API-Key` (demo-only shared secret); billable POST also requires `Idempotency-Key`. POST `/tenants/{id}/generate` records one API call and simulated token counts, returning the same response on retry. GET `/tenants/{id}/usage` rolls up the UTC calendar month. POST `/tenants/{id}/checkout` creates Stripe test Checkout. POST `/webhooks/stripe` validates signed raw bodies and mirrors subscription state.

## Architecture
HTTP validation → service layer / per-tenant lock → relational database. Stripe webhook → signature verification → event deduplication → subscription mirror. Database-backed alert jobs → separate worker.

## Concurrency and safety
PostgreSQL `SELECT FOR UPDATE` on the tenant row serializes quota checks and event insertion for each tenant, in a single transaction. Unique `(tenant_id, idempotency_key)` prevents duplicates. Payload hash mismatch on a reused key returns 409. Costs are integer micro-USD; cached input is a subset of input and reasoning is a subset of output.

## Deliberate non-goal
No real payments, invoices, hosted dashboards, or real LLM calls. Prices are explicitly **illustrative** rather than live provider rates. Stripe keys must be test-only.
