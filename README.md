# Personal Finance OS

Private financial operating system. This repository currently contains the Phase 0 foundation, the Phase 1 ledger, Phase 2 generic CSV import, and Phase 3 PDF statement import with a sample-driven BNP Paribas adapter.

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

## Statement import (CSV and PDF)

Use synthetic fixtures such as `backend/tests/fixtures/csv/known_signed.csv` or the generated PDF builder under `backend/tests/fixtures/pdf/`.

1. Open Imports.
2. Choose an existing seeded account and a CSV or PDF file.
3. For CSV, confirm column mapping, date format, and decimal separator. For PDF, review parsed rows, source pages, warnings, and the read-only extracted text panel.
4. Assign categories if needed, then commit.

Re-uploading the same file for the same account reuses the existing import and does not add transactions again. Do not commit real bank PDFs to this public repository.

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

Phase 3 adds local PDF text extraction with OCR fallback, BNP layout parsing, and preview provenance. Analytics, budgets, and AI are later phases. Seeded rows and test fixtures are synthetic and are not a live bank feed.
