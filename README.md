# Cognify

**Think Deeper. Decide Smarter.**

Multi-agent decision intelligence for startup founders, developers, and small-business owners. Cognify turns an unclear decision into options, source-linked evidence, visible disagreements, and a recommendation you can audit.

> **Current Status:** Phase 0–1 Engineering Foundation complete. Approved visual prototype preserved at [`design/index.html`](./design/index.html).

---

## Documentation

- [Product Plan & Roadmap](./docs/PLAN.md)
- [System Architecture](./docs/ARCHITECTURE.md)
- [Database Schema & RLS](./docs/DATABASE_SCHEMA.md)
- [API Contracts](./docs/API_CONTRACTS.md)
- [Approved Design System](./docs/DESIGN_SYSTEM.md)
- [Repository Agent Rules](./AGENTS.md)

## Quick Start (Local)

### 1. Backend (`apps/api`)
```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```
- Health check: `http://127.0.0.1:8000/health`
- API docs: `http://127.0.0.1:8000/docs`
- Tests & lint: `pytest` and `ruff check .`

### 2. Frontend (`apps/web`)
```powershell
cd apps/web
npm install
npm run dev
```
- App: `http://localhost:3000`
- Checks: `npm run typecheck`, `npm run lint`, `npm run build`

## Environment Configuration

Copy values from [`.env.example`](./.env.example):
- Frontend variables (`NEXT_PUBLIC_*`) go in `apps/web/.env.local`.
- Backend secrets go in `apps/api/.env`. Never expose secrets to `apps/web` or commit `.env` files.

## Next Milestone

**Phase 2 — AI Core & Baseline:** Build the Pydantic report/state schemas, provider interface, single-prompt baseline, fixed LangGraph pipeline, and CLI runner evaluated across 10 fixed decision cases.

