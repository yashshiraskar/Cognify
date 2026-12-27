# Cognify: Product Plan and Phase-wise Roadmap

> **Tagline:** Think Deeper. Decide Smarter.  
> **Status:** Approved visual design; engineering foundation (Phase 0–1).  
> **Rule:** Sections 1–13 explain the plan and reasoning. **Section 14 onwards is the build specification**; where they differ, the build specification wins.

---

## 1. Key Decisions & Pushbacks

| Assumption / Idea | Problem | Final Decision |
|---|---|---|
| Agents collaborate via open chat | Costly, hard to test, can loop indefinitely | Fixed LangGraph DAG with at most **one** bounded revision round |
| All agents analyze independently | Financial & strategic analysis needs shared evidence first | Hybrid: Planner → Research → `[Financial \| Strategist]` (parallel) → Devil's Advocate → Judge → Verifier |
| More agents = better decisions | Agents on one model share blind spots | Prove the pipeline beats a single strong prompt (Phase 2 gate) |
| Model-invented confidence % | LLM percentages are uncalibrated | Deterministic tier (`Low`, `Medium`, `High`) computed from evidence coverage & unresolved conflicts |
| Financial Analyst does arithmetic | LLM arithmetic is unreliable | Model proposes inputs; **Python executes the math** |
| Build all UI before backend | Riskiest part (AI quality) tested last | AI core validated before full UI integration (design prototype is already approved) |
| `agents` and `agent_messages` tables | Unneeded in a fixed graph | Agent definitions live in versioned code; outputs live in `agent_executions.output` |
| Users edit agent prompts | Weakens safety, cost control, and evaluation | Users choose depth and optional agents only |

---

## 2. Product Requirements

- **Users:** Startup founders first, then developers and small-business owners.
- **Core job:** Turn an unclear decision into options, evidence, risks, and a recommendation the user can check.
- **Functional scope:** Auth; submit question with category, context, constraints, and depth; clarifying-question step; watch live progress; cancel/retry; read structured report; search, rename, bookmark, delete analyses; group into projects.
- **Quality requirements:** Every factual claim links to a stored source or carries a label (`assumption`, `estimate`, `opinion`). Failed runs never lose finished steps. Hard cost cap per run. Strict cross-user isolation (RLS + two-user tests).
- **Out of scope:** Legal, medical, or investment advice; team collaboration; billing.

---

## 3. Scope Levels

| Level | Includes |
|---|---|
| **1: Core (MVP)** | Auth, one question → one report, five agents + planner/verifier, live SSE progress, history, projects, limits & cost cap |
| **2: Advanced AI** | Web evidence with citation checks, conflict map, evaluation suite, resume after failure, analytics |
| **3: Future** | Document upload with RAG (`pgvector`), report export & sharing, team workspaces, outcome tracking, billing |

---

## 4. Phase-wise Roadmap

| Phase | Outcome | Accept When |
|---|---|---|
| **0 Planning** | Approved plan, docs, design system, ADRs | Plan & docs approved |
| **1 Foundation** | Monorepo skeleton (`apps/web`, `apps/api`, `supabase`), health endpoint, CI | Both apps build, tests pass, health check reachable |
| **2 AI Core** | LangGraph pipeline + single-prompt baseline in terminal | Beats baseline on 10 fixed decision cases |
| **3 Data & API** | Supabase migrations, RLS, JWT verification, SQLAlchemy, core REST routes | Two-user isolation tests pass |
| **4 Execution** | Postgres row-lock worker queue, checkpoints, SSE replay, cancel/retry, caps | Killed run resumes without losing finished steps |
| **5 Frontend** | Full signed-in UI matching approved `design/index.html` & `DESIGN_SYSTEM.md` | Desktop + mobile journey passes on real API + Playwright |
| **6 Evidence** | Search API, page fetch with SSRF protection, citation verifier, conflict map | Every `verified` claim traces to a stored source |
| **7 Evaluation** | ~30 cases, rubric grader calibrated vs human ratings, analytics, model routing | One-command comparison vs previous version works |
| **8 Landing** | Public landing page, real sample report, honest limitations, sign-up | Stranger understands Cognify and can sign up |
| **9 Testing & Security** | Threat model, OWASP LLM checks, dependency/secret scans, load checks | Zero high-severity issues open |
| **10 Production** | Production Supabase, Render API, Netlify web, spend alerts, rollback runbook | Smoke test & rollback pass |
| **11 Portfolio** | README, diagrams, screenshots, 3-min demo, decision story | Every major decision can be explained without notes |

---

## 14. Build Specification & Agent Rules

Refer to [AGENTS.md](../AGENTS.md) for the enforced repository rules. Summary:
- `docs/PLAN.md` (Section 14+) is the source of truth.
- Work one phase at a time; get approval before advancing.
- Do not add unapproved dependencies, services, or tables.
- All LLM output validated with Pydantic; no live LLM calls in unit tests.
- All schema changes via Supabase CLI SQL migrations only.
- Preserve `design/index.html` and `docs/DESIGN_SYSTEM.md` as the approved visual foundation.

---

## 15. Final Technology Decisions

| Area | Decision | Rejected Alternative & Why |
|---|---|---|
| **Web** | Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, Lucide, pnpm (or npm locally until pnpm is installed) | Plain React SPA: weaker SEO/landing page support |
| **Charts** | Recharts (analytics page only) | None needed elsewhere |
| **API** | Python 3.12+ (local 3.13.5 compatible), FastAPI, Pydantic v2, async SQLAlchemy | Next.js API routes: splits AI logic from Python ecosystem |
| **Orchestration** | `langgraph==1.3.6` with Postgres checkpointer (Phase 4) | CrewAI / AutoGen: conversational bias, less explicit state control |
| **LLM** | `google-genai==3.12.0` (`v1`, `httpx2`) behind provider interface; Planner normal runs: `gemini-3.5-flash-lite`, all other agents & baseline/eval: `gemini-3.8-flash` | Running multiple providers simultaneously adds cost/test surface |
| **Search** | `HonestEmptySearchTool` (Phase 2 normal runs), `FixtureEvidenceProvider` (Phase 2 evals), Tavily (Phase 6) | Custom scraper: fragile & unsafe |
| **Data & Auth** | Supabase PostgreSQL, Supabase Auth, RLS | Custom auth: unnecessary security risk |
| **Queue** | Postgres row locks (`FOR UPDATE SKIP LOCKED`) | Celery + Redis: not justified at MVP scale |
| **RAG / Storage** | Deferred to Level 3 (document upload) | Nothing to retrieve in MVP web search |
| **Observability** | Structured JSON logs, `usage_records`, Sentry | Extra tracing platform: optional later |
| **Tests** | `pytest`, Vitest, Testing Library, Playwright | — |
| **Hosting** | Netlify (web), Render (API), Supabase (DB/Auth) | — |

### Phase 2 Corrected Specification (Overrides Earlier Notes)
- **Model assignments:** Normal runs use `gemini-3.5-flash-lite` for Planner and `gemini-3.8-flash` for all other agents and baseline. Evaluation runs force `gemini-3.8-flash` on **every** graph agent (including Planner) and baseline at **Standard depth**.
- **Standard paid-tier pricing (date-aware):**
  - `gemini-3.5-flash-lite`: \$0.30 / 1M input, \$2.50 / 1M output.
  - `gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output through **2026-12-31**; \$1.50 / 1M input, \$7.50 / 1M output from **2027-01-01**.
- **Thinking tokens:** Billed at the output token rate and capped together with output tokens inside `max_output_tokens`.
- **Budget cap:** `RUN_COST_CAP_USD=0.50` enforced via atomic, concurrency-safe worst-case reservations before **every** initial call, parallel branch, retry, and schema repair.
- **SDK retries:** Disabled; explicit retries and schema repairs each reserve budget separately.
- **Objection severity:** Strictly `low`, `medium`, `high` (`critical` is prohibited everywhere).
- **Evidence wording:** Code verifies only source ID existence, never semantic entailment — such claims are labelled **`source-cited`**, never `verified`. Synthetic fixtures are always marked `synthetic: true`.
- **Blind Phase 2 evaluation gate:** Graph must score **strictly higher** than baseline on **risk coverage** (≥7/10) and **assumption handling** (≥7/10), with **zero invented citations** in **raw** outputs before verifier cleanup. Ties and baseline 5s do not count as wins.

---

## 16. Repository Structure

```text
cognify/
├── AGENTS.md
├── .env.example
├── .gitignore
├── design/                     # Approved static visual prototype (preserved)
│   └── index.html
├── docs/
│   ├── PLAN.md
│   ├── DESIGN_SYSTEM.md        # Approved design tokens & visual spec (preserved)
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_CONTRACTS.md
│   └── decisions/              # Short ADRs for major engineering choices
├── apps/
│   ├── web/                    # Next.js App Router frontend
│   │   ├── src/
│   │   │   ├── app/
│   │   │   │   ├── (marketing)/
│   │   │   │   ├── (auth)/
│   │   │   │   └── (app)/
│   │   │   ├── features/{dashboard,analysis,report,history,projects,analytics,settings}/
│   │   │   ├── components/{ui,shared}/
│   │   │   └── lib/{api,supabase,sse}/
│   │   ├── tests/
│   │   └── e2e/
│   └── api/                    # FastAPI + LangGraph backend
│       ├── app/
│       │   ├── main.py
│       │   ├── api/v1/
│       │   ├── core/{config,auth,errors,logging,limits}/
│       │   ├── db/{models,repositories}/
│       │   ├── schemas/
│       │   ├── services/
│       │   ├── agents/{graph,state,nodes,prompts}/
│       │   ├── llm/
│       │   ├── tools/
│       │   └── worker/
│       └── tests/{unit,integration,api,security}/
├── supabase/
│   ├── migrations/
│   ├── tests/
│   └── seed.sql
├── evals/{cases,rubrics,results}/
└── .github/workflows/
```

---

## 17. Environment Variables

See [.env.example](../.env.example). Only three public variables (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `NEXT_PUBLIC_API_URL`) plus optional `NEXT_PUBLIC_SENTRY_DSN` may enter `apps/web`. All secrets live exclusively in `apps/api`.

---

## 18–20. Database, API & Agent Contracts

Maintained in dedicated reference specifications:
- [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md)
- [API_CONTRACTS.md](./API_CONTRACTS.md)
- [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 21–24. Quality Targets & Deployment

- **Schema-valid reports:** ≥ 95% of runs
- **Verified claims supported by stored source:** ≥ 90% on manual sample
- **Unknown citation IDs in final reports:** `0`
- **Run success rate:** ≥ 95% (track p50/p95 latency & cost per report)
- **Production notes:** Render free tier sleeps after 15 min idle — upgrade to smallest paid instance before demos. Always apply database changes via forward Supabase CLI migrations; never hand-edit production schema.

