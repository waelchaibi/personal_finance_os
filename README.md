# Personal Finance OS

Private financial operating system. This repository currently contains the Phase 0 foundation plus the Phase 1 ledger: user-scoped accounts, categories, transactions, document and import-batch tables, read APIs, synthetic fixtures, and a basic transactions screen.

Product requirements and architecture live in the context pack. Do not move or edit those files unless a decision changes:

- `personal_finance_os_context_pack/personal_finance_os_context/README.md`
- `personal_finance_os_context_pack/personal_finance_os_context/docs/`
- `personal_finance_os_context_pack/personal_finance_os_context/prompts/`

## Local start

```bash
cp .env.example .env
docker compose up --build
```

Then seed the synthetic local ledger:

```bash
docker compose exec backend python -m app.db.seed
```

Then open:

- Frontend: http://localhost:5173
- Backend liveness: http://localhost:8000/health
- Backend readiness (PostgreSQL ping): http://localhost:8000/health/ready
- Accounts: http://localhost:8000/accounts
- Transactions: http://localhost:8000/transactions

The browser calls the backend at `http://localhost:8000`. Ledger reads are scoped to `LOCAL_USER_EMAIL`. There is no login in Phase 1.

If host ports 5432, 8000, or 5173 are already in use, keep using a local uncommitted Compose override. Do not commit that override.

## Migrations

```bash
docker compose exec backend alembic upgrade head
```

## Tests

Backend tests need PostgreSQL and `DATABASE_URL`. They apply migrations themselves.

```bash
cd backend && python -m pytest && python -m ruff check .
cd frontend && npm ci && npm run typecheck && npm run build
```

Phase 1 does not include statement import, PDF parsing, analytics, budgets, or AI. The seeded rows are synthetic and are not a live bank feed.
