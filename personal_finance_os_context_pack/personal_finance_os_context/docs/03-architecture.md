# 03 — Technical Architecture

## Style
Modular monolith: one backend deployment, one relational database, domain modules with clear boundaries. Avoid microservices until a real need appears.

## Stack
- Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL.
- PyMuPDF for text-based PDF extraction.
- OCRmyPDF + Tesseract for scanned-PDF fallback.
- React, TypeScript, Vite, Tailwind CSS, Recharts.
- Docker Compose, pytest, Ruff, mypy/pyright, structured logs.
- APScheduler for simple scheduled tasks initially.
Pin compatible dependency versions; avoid unnecessary major upgrades.

## Backend boundaries
- API: HTTP routes, authentication, request validation.
- Domain services: accounts, ledger, imports, budgets, analytics, forecasts.
- Repositories: database access.
- Ingestion adapters: bank- and format-specific extraction/normalization.
- AI layer: orchestration and tool schemas; no direct database access.
- Workers: document processing and scheduled analysis.

## Suggested structure
```text
backend/app/
  api/routes/
  core/
  db/
  models/
  schemas/
  repositories/
  services/accounts/
  services/ledger/
  services/imports/
  services/budgets/
  services/analytics/
  services/forecasts/
  ingestion/contracts.py
  ingestion/registry.py
  ingestion/csv/
  ingestion/pdf/
  ingestion/banks/bnp_paribas/
  agents/orchestrator.py
  agents/tools/
  agents/policies.py
  workers/
frontend/src/
  app/
  components/
  features/overview/
  features/accounts/
  features/transactions/
  features/imports/
  features/budgets/
  features/goals/
  features/forecast/
  features/assistant/
  lib/
```

## Ingestion contracts
Separate:
1. DocumentExtractor — extracts text/layout from PDF or rows from CSV.
2. BankStatementParser — interprets a bank's representation.
3. Normalizer — maps parsed output to canonical transaction objects.
4. ImportValidator — validates normalized rows.
5. Deduplicator — detects likely duplicates.
6. ImportService — preview, commit, and provenance.

Adapter methods can be `supports(metadata) -> DetectionResult`, `parse(document) -> ParseResult`, `normalize(parsed) -> list[NormalizedTransaction]`. BNP is one adapter, not special-case logic in generic services.

## Data flow
Upload → validate file → create document/import batch → detect format → extract → parse → normalize → validate → deduplicate → preview → user confirms → persist → analytics.

Parsers return candidates. Only ImportService can commit to the ledger.

## AI
Start with one orchestrator and deterministic tools. Analyst/planner/monitor can be Python modules, not separate LLM agents. AI may select approved tools, summarize results, explain trends, and draft proposals. It may not run arbitrary SQL, invent financial data, silently mutate ledger records, or initiate money movement.

## Cost
Keep PDF processing local. Make LLM usage optional, small, and metered. Start locally with Docker Compose; add paid infrastructure only when justified.
