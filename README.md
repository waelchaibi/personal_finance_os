# Personal Finance OS

Private financial operating system. This repository currently contains the Phase 0 foundation, the Phase 1 ledger, Phase 2 generic CSV import, Phase 3 PDF statement import with a sample-driven BNP Paribas adapter, and Phase 4 historical analytics.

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
- Analytics overview: http://localhost:8000/analytics/overview

The browser calls the backend at `http://localhost:8000`. Ledger reads, imports, and analytics are scoped to `LOCAL_USER_EMAIL`. There is no login.

If host ports 5432, 8000, or 5173 are already in use, keep using a local uncommitted Compose override. Do not commit that override.

## Statement import (CSV and PDF)

Use synthetic fixtures such as `backend/tests/fixtures/csv/known_signed.csv` or the generated PDF builder under `backend/tests/fixtures/pdf/`.

1. Open Imports.
2. Choose an existing seeded account and a CSV or PDF file.
3. For CSV, confirm column mapping, date format, and decimal separator. For PDF, review parsed rows, source pages, warnings, and the read-only extracted text panel.
4. Review suggested categories, override or clear them if needed, then commit. A cleared category stays Uncategorized. Saving a merchant rule is optional and applies to later imports.
5. If a committed PDF import still has mixed descriptions from an older parser, preview description repair on Transactions, then apply it with confirmation. Repair rewrites only `description_original` and the description-based dedup fingerprint. Amounts, dates, accounts, and categories stay unchanged. Recategorize afterward if needed.

Re-uploading the same file for the same account reuses the existing import and does not add transactions again. Do not commit real bank PDFs to this public repository.

When a BNP PDF parser finds statement opening or closing balances, those amounts and any `SOLDE ... AU dd.mm.yyyy` dates are stored on the document. Coverage dates are stored only when both opening and closing as-of dates were found. Coverage is never inferred from the minimum and maximum transaction dates.

## Analytics

The Overview screen reads backend analytics. The backend calculates; the frontend displays money strings.

Rules:

- Amounts use Decimal and PostgreSQL NUMERIC. Positive amounts are inflows.
- Analytics dates use `transaction_date` with inclusive `date_from` and `date_to`.
- If both dates are omitted, the range is the minimum and maximum posted `transaction_date` in scope.
- Pending rows are excluded unless `include_pending=true`.
- Internal transfers (`is_internal_transfer=true`) are excluded from income, expenses, category spend, and cash-flow counts. The overview also reports the excluded transfer count.
- Likely unflagged opposite-signed pairs across accounts produce a warning. They are not auto-confirmed or excluded.
- Unlinked inflows count as income. Refunds are not subtracted from the original expense category until a link to the original spending exists.
- Uncategorized expenses are grouped as `Uncategorized`.
- Mixed currencies are not added together. There is no exchange-rate source.
- A recorded balance is a stored statement closing balance with an as-of date.
- A calculated balance is opening balance plus posted movements only when opening amount, opening as-of date, and statement coverage are known.
- Otherwise the balance is unknown. The app never treats the sum of imported transactions as a current balance.
- If any in-scope account balance is incomplete, the consolidated balance is unknown and a warning is returned.

Analytics endpoints:

- `GET /analytics/overview`
- `GET /analytics/monthly`
- `GET /analytics/categories`
- `GET /analytics/accounts`
- `GET /analytics/insights`

Shared query parameters: `date_from`, `date_to`, `account_id`, `include_pending`.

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

Phase 4 adds historical analytics and a dashboard. Deterministic categorization suggests a category from merchant and user rules. Confirmed description repair can rewrite mixed committed PDF descriptions from the stored file, with an audit row for each change. Recategorize on Transactions updates only uncategorized imported rows and leaves seed and manual categories unchanged. Budgets, forecasts, and AI are later phases. Seeded rows and test fixtures are synthetic and are not a live bank feed.
