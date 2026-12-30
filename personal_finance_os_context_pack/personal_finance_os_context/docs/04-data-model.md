# 04 — Data Model and Financial Rules

## Entities
`users`, `accounts`, `categories`, `documents`, `import_batches`, `transactions`, `budgets`, `recurring_rules`, `savings_goals`, `goal_contributions`, `conversations`, `messages`, `agent_proposals`, `approvals`, `audit_logs`.

## Key fields
### accounts
id, user_id, institution_name, account_name, account_type, currency, optional masked external reference, optional opening_balance, is_active, timestamps.

### documents
id, user_id, account_id, original_filename, mime_type, private storage_key, file_hash, optional statement period, detected institution/format, processing_status, extraction_method, created_at.

### import_batches
id, user_id, account_id, optional document_id, source_type (`csv`, `pdf`, `manual`), adapter_name/version, status (`uploaded`, `processing`, `needs_review`, `ready`, `committed`, `failed`), row counts, error summary, timestamps.

### transactions
id, user_id, account_id, import_batch_id, transaction_date, optional booking_date, description_original, optional merchant_normalized, amount NUMERIC(14,2), currency, transaction_type, optional category_id, is_internal_transfer, optional transfer_group_id, status, optional source_reference, deduplication_hash, categorization_source/confidence, timestamps.

### budgets
id, user_id, category_id, period_type, amount NUMERIC(14,2), currency, date range, is_active.

### recurring_rules
id, user_id, optional account_id, merchant_pattern, optional expected_amount, cadence, optional next_expected_date, user_confirmed, active.

### savings_goals
id, user_id, name, target_amount NUMERIC(14,2), currency, optional target_date, status.

### agent proposals and approvals
Store proposal type, proposed change, rationale, evidence references, immutable version, status, expiry, approver, applied timestamp.

### audit_logs
Actor, action, entity, timestamp, outcome and relevant import/proposal reference. Do not log full statement content.

## Invariants
- Use Python Decimal and PostgreSQL NUMERIC; never float.
- Positive amount = inflow; negative = outflow.
- Currency explicit; never aggregate currencies without an explicit dated FX source.
- Preserve original description and source provenance.
- Keep transaction date and booking date distinct.
- Internal transfers excluded from income/expense totals.
- Refunds are inflows; define and document how they are linked to original spending.
- Do not infer a live balance from transaction sums without known opening balance and coverage.
- Avoid duplicate transactions across overlapping statement periods.

## Deduplication
Priority: stable bank reference; exact fingerprint using account/dates/amount/currency/normalized description/source attributes; then similarity-based candidate detection for human review. Never auto-merge merely similar transactions.

## Transfer detection
Match possible opposite-signed entries across own accounts by amount, date proximity and description. Detection is not proof; user confirmation is supported.

## Review
Each extracted row carries normalized candidate fields, original source text, source page/row, quality flags, validation warnings and duplicate-candidate status. User can edit, exclude or accept before commit.

## Reconciliation
Only claim opening + posted transactions = closing when statement coverage supports it. Show discrepancies; never silently adjust amounts.
