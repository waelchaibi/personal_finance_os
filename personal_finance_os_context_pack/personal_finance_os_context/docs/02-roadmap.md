# 02 — Delivery Roadmap

Build vertical slices. Do not start a phase until its acceptance criteria pass.

## Phase 0 — Foundation
- Inspect repository before changing anything.
- Create backend/frontend skeletons, Docker Compose, PostgreSQL, FastAPI health endpoint, React shell, config, SQLAlchemy/Alembic, `.env.example`, basic CI.
Acceptance: services start; frontend calls backend; migration works; no secrets committed.

## Phase 1 — Ledger and accounts
- Users, accounts, categories, transactions, documents, import batches.
- Migrations, repositories, services, account and transaction read APIs.
- Decimal and user-scope tests.
Acceptance: multiple accounts work; consolidated and individual queries work; money uses Decimal/NUMERIC.

## Phase 2 — CSV ingestion
- Generic CSV inspection and guided mapping.
- BNP CSV adapter only after a real sample is available.
- Normalize dates, signs, decimal separators, currency.
- Preview, validation, deduplication, import history, categorization.
Acceptance: known fixtures import correctly; re-import is idempotent; invalid rows are reported; totals match expected fixtures.

## Phase 3 — PDF ingestion and BNP adapter
- Document storage and processing status.
- Detect text PDF vs scanned PDF.
- PyMuPDF extraction; OCRmyPDF/Tesseract fallback.
- BNP parser based on actual samples.
- Preview with source page, warnings and confidence/quality flags.
- Manual correction and tests.
Acceptance: tested BNP layouts reconcile; uncertain rows are flagged; failed extraction is never marked successful; duplicate commits prevented.

## Phase 4 — Analytics and dashboard
- Consolidated and per-account views.
- Monthly income/outflow/net and category breakdown.
- Transfer exclusion, filters, pagination, freshness indicator.
Acceptance: dashboard totals match independent calculations.

## Phase 5 — Budgets, recurring items, goals, forecast
- Category budgets, recurring candidates, savings goals, deterministic cash-flow forecast.
Acceptance: calculations deterministic; user can confirm/dismiss recurring candidates; forecast exposes assumptions.

## Phase 6 — AI assistant
- LLM provider abstraction and typed tool calling.
- Read-only tools first; conversational UI; grounded answers.
Acceptance: no arbitrary SQL; all amounts from backend tools; missing data acknowledged.

## Phase 7 — Agentic workflows
- Structured proposals, immutable versions, approval workflow, audit logs, scheduled summaries.
Acceptance: no consequential write without explicit approval; rejected/expired proposals cannot apply; every action audited.

## Phase 8 — PWA, security, deployment
- Responsive PWA, file security/retention, rate limits, backups and restore test, deployment/monitoring.
Acceptance: usable mobile workflows; tested restore; no bank credentials; documented deletion and privacy policies.

## First two-week sprint
1. Repo and Docker foundation.
2. FastAPI + React skeleton.
3. PostgreSQL + SQLAlchemy + Alembic.
4. User/account/category/transaction models.
5. Account and transaction read APIs.
6. Synthetic fixture dataset and tests.
7. Basic transactions screen.

Do not start PDF parsing before the ledger and import pipeline exist. Do not hard-code BNP layout assumptions before inspecting a real statement.
