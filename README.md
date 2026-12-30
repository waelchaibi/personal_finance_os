# Personal Finance OS

Private financial operating system. This repository currently contains the Phase 0 foundation: FastAPI health endpoints, a React shell, PostgreSQL, Alembic, Docker Compose, and CI.

Product requirements and architecture live in the context pack. Do not move or edit those files unless a decision changes:

- `personal_finance_os_context_pack/personal_finance_os_context/README.md`
- `personal_finance_os_context_pack/personal_finance_os_context/docs/`
- `personal_finance_os_context_pack/personal_finance_os_context/prompts/`

## Local start

```bash
cp .env.example .env
docker compose up --build
```

Then open:

- Frontend: http://localhost:5173
- Backend liveness: http://localhost:8000/health
- Backend readiness (PostgreSQL ping): http://localhost:8000/health/ready

The browser calls the backend at `http://localhost:8000`.

## Migrations

```bash
docker compose exec backend alembic upgrade head
```

## Tests

```bash
cd backend && python -m pytest && python -m ruff check .
cd frontend && npm ci && npm run typecheck && npm run build
```

Phase 0 does not include ledger tables, statement import, or PDF parsing.
