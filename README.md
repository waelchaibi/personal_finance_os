# Personal Finance OS

Private financial operating system. This repository currently contains the Phase 0 foundation, the Phase 1 ledger, and Phase 2 generic CSV import: inspection, guided mapping, preview, validation, deduplication, and import history.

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
- Imports: http://localhost:8000/imports

The browser calls the backend at `http://localhost:8000`. Ledger reads and imports are scoped to `LOCAL_USER_EMAIL`. There is no login in Phase 2.

If host ports 5432, 8000, or 5173 are already in use, keep using a local uncommitted Compose override. Do not commit that override.

## CSV import

Phase 2 accepts CSV only. Use a synthetic fixture such as `backend/tests/fixtures/csv/known_signed.csv`:

1. Open Imports.
2. Choose an existing seeded account and the CSV file.
3. Confirm column mapping, date format, and decimal separator.
4. Review the preview, assign categories if needed, then commit.

Re-uploading the same file for the same account reuses the existing import and does not add transactions again. PDF uploads are rejected. PDF statement parsing is Phase 3.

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

Phase 2 does not include PDF parsing, a BNP adapter, analytics, budgets, or AI. Seeded rows and CSV fixtures are synthetic and are not a live bank feed.
