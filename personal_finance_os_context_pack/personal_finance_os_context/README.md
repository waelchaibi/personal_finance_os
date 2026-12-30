# Personal Finance OS — Context Pack

Private AI-powered financial operating system: reliable ledger, statement ingestion, analytics, budgets, goals, forecasts, and approval-controlled AI assistance.

## Decisions
- First bank: BNP Paribas France; architecture must support other banks.
- PDF and CSV are first-class import formats.
- Unified overview across accounts plus per-account views.
- Python/FastAPI/PostgreSQL backend; React/TypeScript frontend; Docker Compose.
- Modular monolith, not microservices.
- AI analyses and proposes; deterministic services calculate and persist.
- Important writes require explicit user approval and audit logs.
- No bank credentials, automatic payments/transfers, or investment execution in MVP.
- Initial operating-cost target: up to €20/month.

## Usage
Keep this pack in the repository. Give Grok all documents before implementation. Follow the roadmap milestone by milestone. Update documents when decisions change.

## Invariants
- Money uses Decimal and PostgreSQL NUMERIC, never float.
- Positive transaction amount = inflow; negative = outflow.
- Preserve original descriptions and import provenance.
- Imports are idempotent.
- Internal transfers are excluded from income/expense totals.
- Do not silently guess unclear dates, signs, currencies, or amounts.
- Do not claim live bank visibility when data comes from manual imports.
- BNP PDF support is sample-driven; do not assume one universal layout.
