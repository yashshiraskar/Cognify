# Cognify System Architecture

## 1. High-Level System Diagram

```mermaid
flowchart TD
    Browser["Browser"]
    Web["Next.js on Netlify (apps/web)"]
    Auth["Supabase Auth"]
    API["FastAPI on Render (apps/api)"]
    Worker["In-Process Worker Loop"]
    DB["Supabase Postgres (RLS + Private Checkpoint Schema)"]
    Graph["LangGraph Fixed Pipeline"]
    LLM["LLM Provider Interface (Gemini default)"]
    Search["Search Tool Interface (Tavily)"]

    Browser --> Web
    Web -- "sign in / session" --> Auth
    Web -- "REST + SSE (Bearer JWT)" --> API
    API -- "Scoped role + JWT claims" --> DB
    API --> Worker
    Worker -- "Worker role (FOR UPDATE SKIP LOCKED)" --> DB
    Worker --> Graph
    Graph --> LLM
    Graph --> Search
```

**Core principle:** All product data reads and writes go through **FastAPI**, establishing a single authorization path backed by PostgreSQL Row Level Security (RLS). The frontend uses Supabase solely for authentication sessions.

---

## 2. Backend & Frontend Separation

- **`apps/web` (Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui):**
  - Renders public marketing landing page (`/`), auth pages, and signed-in application routes.
  - Holds **only** public environment variables (`NEXT_PUBLIC_*`).
  - Uses fetch-based SSE streaming so the Bearer JWT travels in the `Authorization` header — **never** in query strings/URLs.
- **`apps/api` (Python, FastAPI, Pydantic v2, async SQLAlchemy):**
  - Owns JWT signature verification (Supabase JWKS, issuer, audience, expiry).
  - Owns authorization, input validation, rate limits, cost caps, background job loop, and LangGraph orchestration.
  - Isolates all LLM API keys, search API keys, and Supabase secret keys.

---

## 3. Multi-Agent Orchestration (Fixed LangGraph DAG)

No open conversational agent chat is allowed. Agents never message each other directly; each node reads typed fields from shared state and writes a validated Pydantic object back.

```mermaid
flowchart TD
    P["Planner (node, not persona)"]
    R["Research (Search + Page Fetch)"]
    F["Financial (if relevant, Python calculator)"]
    S["Strategist (options & trade-offs)"]
    DA["Devil's Advocate (claim-linked objections)"]
    RV["Revise Once (conditional: serious objection, first time)"]
    J["Judge (evidence rulings & recommendation)"]
    V["Verifier (code-only citation check)"]
    REP["Final Report"]

    P --> R
    R --> F
    R --> S
    F --> DA
    S --> DA
    DA -- "serious objection, round 0" --> RV
    DA -- "otherwise" --> J
    RV --> J
    J --> V
    V --> REP
```

### Depth Configurations

| Depth | Agents | Search Budget | Revision Round | Model Assignment (Normal Runs) |
|---|---|---|---|---|
| `quick` | Planner, Research, Strategist, Judge, Verifier | 3 searches | None | Planner: `gemini-3.5-flash-lite`; others: `gemini-3.8-flash` |
| `standard` | All relevant agents | 6 searches | Max 1 | Planner: `gemini-3.5-flash-lite`; others: `gemini-3.8-flash` |
| `deep` | All relevant agents | 10 searches | Max 1 | Planner: `gemini-3.5-flash-lite`; others: `gemini-3.8-flash` |

In **evaluation runs**, every agent (including Planner) and the single-prompt baseline are forced onto `gemini-3.8-flash` at **Standard depth** for strict fairness.

Devil's Advocate and Judge cannot be disabled in `standard` or `deep`.

### Deterministic Rules
- **Confidence Rule (computed in Python — key claims = claims the recommendation relies on):**
  - `low`: Research failed or is unavailable, **no key claims exist**, `< 50%` of key claims are sourced, or any `high`-severity objection remains unresolved.
  - `high`: `≥ 80%` of key claims are sourced and `0` `medium`/`high` objections are unresolved.
  - `medium`: All other cases.
- **Citation Verification Rule:** Code checks only whether referenced `source_ids` exist in the supplied evidence pack — never whether the excerpt semantically proves the claim. Code-checked claims are labelled **`source-cited`** (not `verified`). Fixture sources are always marked synthetic (`is_synthetic = true`).
- **Starting Execution Limits:** 90s/model call, 15s/tool call, 8 min/run, max 2 explicit transient retries with backoff, max 1 Pydantic schema repair retry, explicit `max_output_tokens` on every call. Automatic SDK retries are disabled.
- **Cost Guardrail (Atomic Reservations):** Worst-case cost (input + `max_output_tokens` covering thinking + output tokens at date-aware Standard paid-tier rates) is atomically reserved before **every** initial call, parallel branch, retry, and schema repair against `RUN_COST_CAP_USD`. Unused reservation is released upon usage reconciliation. If a reservation cannot be acquired, the call is never sent.
- **SDK 3.12.0 Integration Notes:** `google-genai==3.12.0` defaults to Gemini Developer API `v1` (explicit model IDs only, no `*-latest` aliases) and uses `httpx2` (not `httpx`). SDK-specific imports stay strictly isolated inside `app/llm/gemini.py`.

---

## 4. Background Execution & Live Updates

- **Queue:** The `analyses` table is the durable job queue (no Redis or Celery in MVP).
- **Claiming:** Background worker claims queued rows using `SELECT ... FOR UPDATE SKIP LOCKED`, sets `status = 'running'`, increments `attempt`, and writes periodic `heartbeat_at`.
- **Recovery:** Stale running analyses are resumed from the latest LangGraph Postgres checkpoint (stored in a private non-API schema), at most twice.
- **Streaming:** Server-Sent Events (`GET /v1/analyses/{id}/events`) replay from `analysis_events` using `Last-Event-ID`, sending a heartbeat comment every 15 seconds. Cancel is an ordinary `POST /v1/analyses/{id}/cancel`.

---

## 5. Authentication, Authorization & Security

1. **JWT Verification:** Verify signature against Supabase public keys (JWKS), plus `iss`, `aud`, and `exp`.
2. **The RLS Bypass Trap (Critical):** A direct SQLAlchemy connection with a privileged/superuser role bypasses PostgreSQL RLS.
   - **Request DB session (`DATABASE_URL`):** Must use a non-privileged role and set `authenticated` role + JWT claims (`request.jwt.claims`) per transaction.
   - **Worker DB session (`WORKER_DATABASE_URL`):** Uses a separate restricted role with explicit `user_id` ownership filters on every query.
3. **Cross-user access:** Attempting to read/mutate another user's resource returns `404` (never `403` to avoid ID enumeration).
4. **Prompt Injection & SSRF:** Questions, web pages, and future uploaded files are treated strictly as untrusted data. Research tools are read-only; page fetching blocks private/loopback/link-local IP ranges (RFC 1918, `127.0.0.0/8`, `169.254.0.0/16`, IPv6 loopback/ULA). No agent receives database or secret access.
5. **Logs:** Structured JSON logs carry correlation IDs (`request_id`, `analysis_id`, `user_id`), latency, tokens, cost, and error codes — **never** raw question text, secrets, or tokens.
6. **Rendering:** Model output is always rendered as sanitized text in React (no unsafe raw HTML injection).
7. **Keys:** Use Supabase **publishable** and **secret** keys (replacing retired `anon` / `service_role`).

---

## 6. RAG Strategy

RAG (`pgvector`) is **intentionally deferred to Level 3** (user document uploads). In MVP Levels 1–2, web search returns bounded, short excerpts stored directly in `report_evidence`, so adding embeddings and a vector store would add operational complexity with nothing to retrieve.

---

## 7. Key Architecture Decision Records (Summary)

- **ADR-001:** Separate FastAPI backend from Next.js frontend to keep Python AI orchestration, Pydantic validation, and secret isolation cleanly separated from the web tier.
- **ADR-002:** Fixed LangGraph DAG instead of CrewAI/open chat for deterministic bounds, checkpoint recovery, and testable cost control.
- **ADR-003:** Postgres row locks instead of Celery/Redis until measured concurrency demands an external broker.
- **ADR-004:** Rule-based confidence tiers (`low` / `medium` / `high`) instead of uncalibrated LLM percentages.
- **ADR-005:** No `agent_messages` table; typed state lives in `agent_executions.output`.

