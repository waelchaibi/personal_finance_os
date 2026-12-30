# 01 — Product Requirements Document

## Vision
A private financial operating system that helps one person understand and organize their financial life. It combines a trusted ledger, planning, explanations, forecasts, and controlled agentic assistance.

## Core user jobs
1. Import statements and consolidate accounts.
2. Understand income, spending, and trends.
3. Identify recurring obligations and upcoming cash-flow pressure.
4. Create budgets and savings goals.
5. Ask natural-language questions grounded in actual financial data.
6. Receive useful alerts and periodic summaries.
7. Review and approve proposed changes.

## MVP — included
- Secure single-user authentication and user-scoped data.
- Multiple accounts, consolidated and per-account views.
- PDF and CSV upload.
- BNP Paribas as first bank adapter; generic adapter contracts for future banks.
- PDF text extraction and OCR fallback for scanned documents.
- Extraction preview, warnings, manual correction, and review before committing uncertain rows.
- Import history, duplicate detection, transaction categorization.
- Transaction list, filters, search, manual edits.
- Monthly inflow/outflow/net analytics and category breakdown.
- Internal transfer detection and exclusion from income/expense totals.
- Basic budgets, savings goals, recurring-item suggestions, and deterministic cash-flow forecast.
- AI assistant using controlled backend tools.
- Approval workflow and audit trail for consequential changes.
- Responsive web application; PWA after core workflows stabilize.

## Excluded
- Direct bank login or credential collection.
- Automatic payments, transfers, or investment trades.
- Tax filing or regulated financial advice.
- Household multi-user sharing and native mobile apps.
- Unrestricted LLM SQL/database access.
- Guaranteed parsing of every BNP PDF variation before sample validation.

## Main navigation
Overview, Transactions, Accounts, Imports/Documents, Budgets, Goals, Forecast, Assistant, Settings.

## Overview content
Consolidated balance with source/freshness, income and spending for selected period, budget status, upcoming recurring obligations, goal progress, recent transactions, and last imported statement date. Never imply manual imports are live bank data.

## Functional requirements
### Accounts
Create/edit/archive accounts; store institution, label, type, currency and optional opening-balance metadata; support consolidated and individual views.

### Imports
Accept PDF/CSV; validate file content and size; associate account and statement period; detect likely bank/format; preview rows and warnings; preserve source document securely; support correction; make re-import idempotent.

### Transactions
Store transaction date and booking date separately when available, original description, normalized merchant, signed amount, currency, category, transfer flag, source reference, and categorization provenance.

### Analytics
Backend deterministic calculations; no float arithmetic; transfers excluded; explicit refund treatment; date/account filters; reconciliation tests.

### Forecast
Use verified balances, recurring items, known income, and user-entered obligations. Label assumptions and uncertainty. Never present estimates as certainty.

### Assistant
Use authorized tools; ground all amounts in tool results; state data period, account scope, and freshness where relevant; acknowledge missing data.

## Non-functional
Security, privacy, idempotency, explainability, structured logs, tests, maintainability, responsive accessibility, pagination, and protected backups.

## Success criteria
A BNP sample and supported CSV can be imported, reviewed, corrected, and committed; duplicate imports do not duplicate transactions; totals reconcile; transfers are excluded; account and consolidated views agree; AI answers are grounded; important changes require approval.
