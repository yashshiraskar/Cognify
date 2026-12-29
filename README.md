# Cognify

**Think Deeper. Decide Smarter.**

Cognify is a **multi-agent AI decision intelligence platform** for startup founders, developers, and small-business owners. Instead of returning a single unchallenged answer, Cognify decomposes a decision across specialized AI agents that frame criteria, analyze supplied evidence, propose strategic options, run deterministic financial arithmetic, raise structured objections, and synthesize an auditable recommendation.

> **Project Status:** Active development. The multi-agent AI core (LangGraph + Gemini + Pydantic), Supabase-compatible JWT authentication foundation, database foundation (ORM models, RLS context helper, user-scoped repositories), and Next.js workspace UI (landing page, responsive app shell, live dashboard, and New Decision intake form) are implemented. Live PostgreSQL/Supabase connection, two-user RLS integration tests, analysis execution APIs, background workers, SSE progress streaming, and live end-to-end frontend-to-backend submission are planned.

---

## Table of Contents

- [Why Cognify?](#why-cognify)
- [Key Capabilities](#key-capabilities)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started (Windows PowerShell)](#getting-started-windows-powershell)
- [Environment Configuration](#environment-configuration)
- [Testing & Quality Checks](#testing--quality-checks)
- [Security & Responsible Use](#security--responsible-use)
- [Development Status & Roadmap](#development-status--roadmap)
- [Documentation](#documentation)
- [License](#license)

---

## Why Cognify?

Important decisions rarely fail from a lack of opinions—they fail from unexamined assumptions, missing evidence, and confirmation bias. A single LLM prompt tends to agree with the user's framing and blend verified facts with estimates.

Cognify separates those concerns across a fixed, code-controlled workflow:

- **Shared evidence** is passed identically to participating agents so claims trace back to explicit source IDs.
- **Deterministic math** runs in Python rather than inside LLM prose.
- **Adversarial review** surfaces high-severity objections and allows at most one bounded revision round before judgment.
- **Honest labeling** separates `source-cited` claims from `estimate`, `assumption`, and `opinion` statements, and computes confidence tiers deterministically (`low`, `medium`, `high`) rather than inventing percentages.

---

## Key Capabilities

### Implemented

- **Multi-agent LangGraph decision pipeline** (`apps/api/app/agents/`) with conditional routing (`Quick` / `Standard` / `Deep`), parallel Financial & Strategist branches, Devil's Advocate objection review, at most one bounded Revision round, Judge synthesis, and deterministic code verification.
- **Strict Pydantic v2 structured output schemas** (`apps/api/app/schemas/`) with semantic validation, schema repair, and budget-aware Gemini execution (`google-genai`, explicit `max_output_tokens`, shared rate limiting, and exponential backoff).
- **Blind evaluation framework** (`evals/`) with 10 fixed decision cases (including false-premise and prompt-injection cases), frozen rubric SHA-256 verification, and anonymized baseline-vs-graph packets. Evaluation v1 completed; Evaluation v2 is postponed.
- **FastAPI backend service** with shared error envelope, request IDs, CORS configuration, `GET /health`, and `GET /v1/agents`.
- **Supabase-compatible JWT authentication foundation** (`apps/api/app/core/auth.py`) using JWKS asymmetric signature verification (`ES256`, `RS256`), issuer/audience/expiry validation, and fail-closed configuration.
- **Next.js App Router frontend foundation** (`apps/web/`) with approved dark editorial design system, responsive `AppShell` (desktop sidebar + mobile slide-over drawer), reusable UI & decision-domain components (`ConfidenceBadge`, `ClaimCard`, `ConflictCard`, `AgentTimeline`, `SourceDrawer`), live Dashboard (`/dashboard`), and validated New Decision intake form (`/analyses/new`).
- **Database foundation** (`apps/api/app/db/`): SQLAlchemy 2 ORM models mapping to the 9-table Supabase PostgreSQL schema blueprint (`supabase/migrations/20261228000001_initial_schema.sql`), transaction-local RLS context helper, and user-scoped repositories (offline foundation complete; live PostgreSQL/Supabase connection and two-user RLS integration tests remain pending).
- **Automated CI checks** (`.github/workflows/ci.yml`) including Gitleaks secret scanning.

### Planned

- Live Supabase PostgreSQL connection and real two-user RLS integration tests.
- Analysis submission, status, history, cancellation, and report HTTP endpoints (`/v1/analyses/*`).
- DB-backed asynchronous background worker for running the decision pipeline.
- Server-Sent Events (SSE) progress streaming for live agent execution.
- Frontend Supabase Auth flows (`/login`, `/signup`), live execution & report page (`/analyses/[id]`), History, Projects, Analytics, and Settings wiring.
- Live external web search integration (currently uses honest empty/synthetic fixture providers).

---

## Architecture

Cognify separates its browser frontend, API/orchestration backend, AI provider layer, and PostgreSQL/Supabase data layer.

```mermaid
flowchart LR
    User["User (Browser)"] --> Web["Next.js App Router (apps/web)"]
    Web -- "GET /health, GET /v1/agents (Live)" --> API["FastAPI Backend (apps/api)"]
    Web -. "Analysis Submit & SSE (Planned)" .-> API

    API --> Auth["JWT / JWKS Auth (Implemented)"]
    API -. "Repositories & RLS Context (Pending Live DB)" .-> DB["Supabase PostgreSQL (Planned Live)"]
    API -. "DB-Backed Async Worker (Planned)" .-> Graph["LangGraph Pipeline (Implemented)"]

    subgraph Pipeline["Fixed Multi-Agent DAG (apps/api/app/agents)"]
        direction LR
        P["Planner"] --> R["Research"]
        R --> F["Financial + Python Calc"]
        R --> S["Strategist"]
        F --> DA["Devil's Advocate"]
        S --> DA
        DA -. "High Objection (<=1)" .-> Rev["Revision"]
        Rev --> J["Judge"]
        DA --> J
        J --> V["Code Verifier"]
    end

    Graph --> Pipeline
    Pipeline --> Gemini["Gemini API (google-genai)"]
```

- Solid lines represent implemented layers; dashed lines represent layers currently in progress or planned.
- The frontend cannot trigger live multi-agent analyses over HTTP yet because the analysis submission endpoint, background worker, and live database connection are not yet wired.

---

## Technology Stack

### Frontend (`apps/web`)
- **Framework:** Next.js `^15.3.0` (App Router), React `^19.1.0`, TypeScript `^5.8.0`
- **Styling & UI:** Tailwind CSS `^4.1.0`, `clsx`, `tailwind-merge`, `lucide-react` (shadcn/ui configuration via `components.json`)
- **Typography:** Cormorant Garamond, Inter, JetBrains Mono (`next/font/google`)

### Backend (`apps/api`)
- **Framework:** Python `>=3.12`, FastAPI, Uvicorn
- **Validation & Config:** Pydantic v2, `pydantic-settings`
- **Database ORM & Driver:** SQLAlchemy 2 (`sqlalchemy[asyncio]`), `asyncpg`

### AI & Orchestration
- **Orchestration:** LangGraph (`langgraph==1.3.6`)
- **LLM SDK:** Google GenAI (`google-genai==3.12.0`) targeting Gemini models
- **Guardrails:** Deterministic confidence scoring, Python financial calculator, citation-existence verifier, cost budgeting, and model-scoped rate limiting

### Database & Authentication
- **Database Blueprint:** Supabase PostgreSQL SQL migration with Row Level Security (RLS) on all 9 public tables (`supabase/migrations/`)
- **Auth Verification:** `PyJWT[crypto]` (asymmetric JWKS verification for Supabase Auth JWTs)

### Testing & Tooling
- **Backend:** `pytest`, `httpx`, `ruff`
- **Frontend:** `eslint` (`eslint-config-next`), TypeScript (`tsc --noEmit`), `next build`
- **CI:** GitHub Actions (`.github/workflows/ci.yml`) with Gitleaks secret scanning

---

## Project Structure

```text
Cognify/
├── apps/
│   ├── api/                 # FastAPI backend, LangGraph agents, LLM client, DB foundation & pytest suite
│   └── web/                 # Next.js App Router frontend, shared components & feature views
├── design/
│   └── index.html           # Approved standalone HTML visual prototype & design reference
├── docs/                    # Architecture, API contracts, database schema, design system & product plan
├── evals/                   # 10-case blind evaluation suite, synthetic evidence fixtures & frozen rubric
├── supabase/
│   └── migrations/          # SQL migration blueprints (9 tables + RLS policies)
├── .github/workflows/       # CI pipeline & Gitleaks secret scanning
├── .env.example             # Environment variable template (placeholders only)
└── README.md
```

> **`design/index.html`** is the approved standalone visual prototype and design reference. **`apps/web/`** is the actual Next.js application frontend.

---

## Getting Started (Windows PowerShell)

### Prerequisites

- Python `3.12+`
- Node.js `20+` and npm

### 1. Backend (`apps/api`)

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Configure backend environment variables in `apps/api/.env` using placeholders from the root [`.env.example`](./.env.example). **Never commit real `.env` files or API keys.**

Start the FastAPI server:

```powershell
uvicorn app.main:app --reload --port 8000
```

- Health endpoint: `http://127.0.0.1:8000/health`
- Agent catalog endpoint: `http://127.0.0.1:8000/v1/agents`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 2. Frontend (`apps/web`)

In a second PowerShell terminal:

```powershell
cd apps/web
npm install
npm run dev
```

Optionally create `apps/web/.env.local` using only `NEXT_PUBLIC_*` variables from [`.env.example`](./.env.example). By default, `NEXT_PUBLIC_API_URL` falls back to `http://127.0.0.1:8000`.

- Frontend app: `http://localhost:3000`
- Dashboard: `http://localhost:3000/dashboard`
- New Decision Intake: `http://localhost:3000/analyses/new`

> **Note:** End-to-end decision submission from the browser to the multi-agent pipeline is not yet wired. The New Decision form validates input and reads the live agent catalog, while submission stays disabled until Phase 4 analysis endpoints, background execution, and database persistence are completed.

---

## Environment Configuration

See the root [`.env.example`](./.env.example) for the full template.

- **`apps/api/.env` (Server-only — never expose to the browser):**
  - App & CORS: `ENVIRONMENT`, `APP_VERSION`, `ALLOWED_ORIGINS`, `LOG_LEVEL`
  - Database: `DATABASE_URL` (RLS-scoped request role), `WORKER_DATABASE_URL` (separate background worker role)
  - Supabase Auth & JWT: `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_JWT_JWKS_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWT_AUDIENCE`, `SUPABASE_JWT_ALGORITHMS`, `SUPABASE_JWKS_CACHE_SECONDS`, `SUPABASE_JWKS_TIMEOUT_SECONDS`
  - LLM & Search: `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_API_VERSION`, `LLM_MODEL_PLANNER`, `LLM_MODEL_DEFAULT`, `LLM_MODEL_EVAL`, `SEARCH_API_KEY`
  - Guardrails: `RUN_COST_CAP_USD`, `EVAL_TOTAL_CAP_USD`, `DAILY_RUN_LIMIT`, `GLOBAL_DAILY_SPEND_USD`
  - Observability: `SENTRY_DSN`
- **`apps/web/.env.local` (Public browser bundle only):**
  - `NEXT_PUBLIC_API_URL`
  - `NEXT_PUBLIC_SUPABASE_URL`
  - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`
  - `NEXT_PUBLIC_SENTRY_DSN`

Never place secret keys, service-role credentials, or database URLs in `apps/web/.env.local` or prefix them with `NEXT_PUBLIC_`.

---

## Testing & Quality Checks

### Backend (`apps/api`)

```powershell
cd apps/api
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\ruff.exe check .
```

All backend unit tests run offline using mocked LLM providers and mocked JWKS keys—no live Gemini or Supabase credentials are required.

### Frontend (`apps/web`)

```powershell
cd apps/web
npm run lint
npm run typecheck
npm run build
```

---

## Security & Responsible Use

- **Authentication:** `apps/api/app/core/auth.py` implements Supabase-compatible asymmetric JWT verification via JWKS (`ES256`, `RS256`), validating signature, issuer, audience, expiry, and subject while failing closed on missing or unsafe configuration.
- **Database isolation design:** `supabase/migrations/20261228000001_initial_schema.sql` enables Row Level Security (RLS) on all 9 public tables. Live PostgreSQL two-user RLS isolation tests have **not** yet been run against a live Supabase/PostgreSQL instance.
- **Secret isolation:** All LLM keys, database URLs, and privileged Supabase credentials remain backend-only. CI runs Gitleaks secret scanning on pushes and pull requests.
- **Evidence honesty:** Code verification checks that cited `source_ids` exist in the supplied evidence pack—it does **not** prove semantic entailment or real-world truth. Claims are explicitly labeled `source-cited` (never claimed as independently verified) and separated from `estimate`, `assumption`, and `opinion` statements.
- **Decision support, not a guarantee:** Cognify is intended to assist human reasoning and expose trade-offs. Always review assumptions, limitations, and missing evidence before making high-stakes decisions. This project is still under active development and is not yet production-hardened.

---

## Development Status & Roadmap

- [x] **Phase 0–1:** Architecture, technical docs, approved visual prototype, FastAPI & Next.js foundations, Gitleaks CI
- [x] **Phase 2:** Multi-agent LangGraph AI core, Pydantic schemas, Gemini integration, budget/rate limits, Evaluation v1 baseline & reliability Milestones 1–5
- [x] **Phase 3 (UI Foundation):** ESLint fix, responsive `AppShell`, UI & decision-domain components, live Dashboard, New Decision intake form
- [x] **Phase 4, Milestone 1:** Supabase-compatible JWT/JWKS authentication foundation
- [x] **Phase 4, Milestone 2:** SQLAlchemy ORM models, RLS transaction scoping, and user-scoped repositories *(complete; live PostgreSQL/Supabase connection and two-user RLS integration tests pending)*
- [ ] **Phase 4+ *(Planned)*:** Live Supabase integration & two-user RLS tests, analysis HTTP APIs, DB-backed async worker, SSE live execution, frontend auth & report views, and Evaluation v2 *(currently postponed)*

---

## Documentation

- [Product Plan & Roadmap](./docs/PLAN.md) — Product scope, build specification, and phase roadmap
- [System Architecture](./docs/ARCHITECTURE.md) — High-level component boundaries and data flow
- [Database Schema & RLS](./docs/DATABASE_SCHEMA.md) — Table design, relationships, and Row Level Security model
- [API Contracts](./docs/API_CONTRACTS.md) — Endpoint specifications, error envelope, and SSE protocol
- [Design System](./docs/DESIGN_SYSTEM.md) — Approved dark editorial color tokens, typography, and component rules

---

## License

No `LICENSE` file is currently present in this repository. Licensing terms have not yet been specified.
