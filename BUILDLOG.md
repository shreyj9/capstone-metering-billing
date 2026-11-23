# BUILDLOG — AI assistance disclosure

- **Initial scaffold:** ChatGPT assisted with the Phase 1 architecture, initial FastAPI models/routes, migrations, Stripe webhook flow, Docker setup, tests, and documentation.
- **Human ownership:** The intern must review the code, run the tests, execute Stripe's test Checkout locally, inspect behavior, and record any changes and shortcomings before submission.
- **Known design tradeoffs:** Shared demo API key is not per-tenant authentication; local worker prints alerts instead of sending emails; pinned prices are illustrative. SQLite is convenient for tests, while PostgreSQL is required for concurrent quota locking.
- **AI errors found / corrections:** Not yet assessed in a real local run. Add actual findings here after testing; do not claim testing that has not happened.
