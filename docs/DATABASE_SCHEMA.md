# Cognify Database Schema

> **Source of Truth:** Supabase CLI SQL migrations under `supabase/migrations/`. SQLAlchemy models in `apps/api/app/db/models/` strictly map to these migrations and never run destructive auto-DDL.

Every `id` column is `uuid` with `default gen_random_uuid()`. Every table includes `created_at timestamptz not null default now()`; mutable tables also include `updated_at timestamptz not null default now()`.

---

## 1. Entity Relationship Diagram

```mermaid
erDiagram
    profiles ||--|| user_settings : has
    profiles ||--o{ projects : owns
    profiles ||--o{ analyses : owns
    profiles ||--o{ usage_records : tracks
    projects ||--o{ analyses : groups
    analyses ||--o{ agent_executions : logs
    analyses ||--o{ analysis_events : emits
    analyses ||--o| decision_reports : produces
    analyses ||--o{ usage_records : incurs
    decision_reports ||--o{ report_evidence : cites
```

> `agents` and `agent_messages` tables are **intentionally omitted**: agent definitions live in versioned code (`apps/api/app/agents/`) and typed outputs live in `agent_executions.output`.

---

## 2. Table Specifications

### `profiles`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK FK auth.users(id) ON DELETE CASCADE` | Matches Supabase Auth user ID |
| `display_name` | `text CHECK (char_length(display_name) BETWEEN 1 AND 80)` | Editable by owner |
| `onboarded_at` | `timestamptz NULL` | Set by `POST /v1/me/onboarding` |
| `created_at`, `updated_at` | `timestamptz NOT NULL DEFAULT now()` | |

### `user_settings`
| Column | Type & Constraints | Notes |
|---|---|---|
| `user_id` | `uuid PK FK profiles(id) ON DELETE CASCADE` | One row per user |
| `default_depth` | `text NOT NULL DEFAULT 'standard' CHECK (default_depth IN ('quick','standard','deep'))` | User editable |
| `default_agents` | `text[] NOT NULL DEFAULT ARRAY['planner','research','financial','strategist','devils_advocate','judge','verifier']` | User editable |
| `daily_limit` | `int NOT NULL DEFAULT 10 CHECK (daily_limit >= 0)` | **Server-set only** (RLS blocks client updates) |
| `created_at`, `updated_at` | `timestamptz NOT NULL DEFAULT now()` | |

### `projects`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `user_id` | `uuid NOT NULL FK profiles(id) ON DELETE CASCADE` | |
| `name` | `text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 100)` | |
| `context_summary` | `text CHECK (char_length(context_summary) <= 2000)` | Short user-approved summary |
| `created_at`, `updated_at` | `timestamptz NOT NULL DEFAULT now()` | |
- **Constraints:** `UNIQUE (id, user_id)` (supports cross-user composite FK from `analyses`).
- **Index:** `(user_id, created_at DESC)`.

### `analyses`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `user_id` | `uuid NOT NULL FK profiles(id) ON DELETE CASCADE` | |
| `project_id` | `uuid NULL` | Deleting project sets `NULL` (keeps analysis) |
| `title` | `text NOT NULL` | Short display title |
| `question` | `text NOT NULL CHECK (char_length(question) BETWEEN 20 AND 4000)` | Raw decision prompt |
| `category` | `text NOT NULL CHECK (category IN ('business','product','technical','financial','career','other'))` | |
| `context` | `jsonb NOT NULL DEFAULT '{}'::jsonb` | Clarifying Q&A + constraints |
| `depth` | `text NOT NULL CHECK (depth IN ('quick','standard','deep'))` | |
| `agents` | `text[] NOT NULL` | Selected pipeline agents |
| `status` | `text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','queued','running','completed','failed','cancelled'))` | Server-controlled |
| `degraded` | `boolean NOT NULL DEFAULT false` | True if cost cap skipped revision or optional agent failed |
| `is_saved` | `boolean NOT NULL DEFAULT false` | Bookmark flag |
| `attempt` | `int NOT NULL DEFAULT 0` | Retry counter |
| `heartbeat_at` | `timestamptz NULL` | Updated by worker loop |
| `started_at`, `completed_at` | `timestamptz NULL` | |
| `error_code` | `text NULL` | Machine-readable failure reason |
| `idempotency_key` | `text NULL` | Prevents duplicate start runs |
| `created_at`, `updated_at` | `timestamptz NOT NULL DEFAULT now()` | |
- **Cross-user protection:** Composite FK `FOREIGN KEY (project_id, user_id) REFERENCES projects(id, user_id) ON DELETE SET NULL (project_id)`.
- **Indexes:** `(user_id, created_at DESC)`, `(status)` (for worker queue), `UNIQUE (user_id, idempotency_key) WHERE idempotency_key IS NOT NULL`.

### `agent_executions`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `analysis_id` | `uuid NOT NULL FK analyses(id) ON DELETE CASCADE` | |
| `agent_key` | `text NOT NULL` | e.g. `planner`, `research`, `financial` |
| `round` | `int NOT NULL DEFAULT 0` | `0` initial, `1` revision |
| `attempt` | `int NOT NULL DEFAULT 1` | Step retry number |
| `status` | `text NOT NULL CHECK (status IN ('running','succeeded','failed','skipped'))` | |
| `output` | `jsonb NULL` | Validated Pydantic payload |
| `error_code` | `text NULL` | |
| `model` | `text NULL` | Configured model ID used |
| `prompt_version` | `text NULL` | Version tag for eval reproducibility |
| `started_at`, `ended_at` | `timestamptz NULL` | |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` | |
- **Unique:** `(analysis_id, agent_key, round, attempt)`.
- **Index:** `(analysis_id, started_at)`.

### `analysis_events`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `analysis_id` | `uuid NOT NULL FK analyses(id) ON DELETE CASCADE` | |
| `seq` | `int NOT NULL` | Monotonic SSE event sequence ID |
| `type` | `text NOT NULL` | `run.status`, `agent.started`, etc. |
| `payload` | `jsonb NOT NULL DEFAULT '{}'::jsonb` | Event metadata |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` | |
- **Unique:** `(analysis_id, seq)`.

### `decision_reports`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `analysis_id` | `uuid NOT NULL UNIQUE FK analyses(id) ON DELETE CASCADE` | One report per analysis |
| `content` | `jsonb NOT NULL` | Full structured report JSON |
| `confidence` | `text NOT NULL CHECK (confidence IN ('low','medium','high'))` | Computed by Python rule |
| `schema_version` | `int NOT NULL DEFAULT 1` | Forward-compatible report versioning |
| `quality_scores` | `jsonb NULL` | Eval rubric scores (optional) |
| `created_at`, `updated_at` | `timestamptz NOT NULL DEFAULT now()` | |

### `report_evidence`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `report_id` | `uuid NOT NULL FK decision_reports(id) ON DELETE CASCADE` | |
| `source_ref` | `text NOT NULL` | Citation key (`S1`, `S2`, ...) |
| `url` | `text NOT NULL` | Validated public URL |
| `title` | `text NOT NULL` | Source document title |
| `excerpt` | `text NOT NULL CHECK (char_length(excerpt) <= 1000)` | Bounded stored excerpt |
| `retrieved_at` | `timestamptz NOT NULL` | Fetch timestamp |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` | |
- **Unique:** `(report_id, source_ref)`.

### `usage_records`
| Column | Type & Constraints | Notes |
|---|---|---|
| `id` | `uuid PK DEFAULT gen_random_uuid()` | |
| `user_id` | `uuid NOT NULL FK profiles(id) ON DELETE CASCADE` | |
| `analysis_id` | `uuid NULL FK analyses(id) ON DELETE SET NULL` | Preserved for billing/audit totals |
| `kind` | `text NOT NULL CHECK (kind IN ('llm','search'))` | |
| `model` | `text NULL` | Model or tool identifier |
| `tokens_in`, `tokens_out` | `int NOT NULL DEFAULT 0` | |
| `cost_usd` | `numeric(10,6) NOT NULL DEFAULT 0` | Reconciled against provider bills |
| `latency_ms` | `int NOT NULL DEFAULT 0` | |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` | |
- **Index:** `(user_id, created_at DESC)`.

---

## 3. Row Level Security (RLS) Policy Matrix

| Table | Select | Insert | Update | Delete |
|---|---|---|---|---|
| `profiles` | `id = auth.uid()` | `id = auth.uid()` | `id = auth.uid()` | Cascades via auth user deletion |
| `user_settings` | `user_id = auth.uid()` | Server only | Owner for prefs only; `daily_limit` server-only | Cascades |
| `projects` | `user_id = auth.uid()` | `user_id = auth.uid()` | `user_id = auth.uid()` | `user_id = auth.uid()` |
| `analyses` | `user_id = auth.uid()` | `user_id = auth.uid()` (draft only) | Owner for `title`, `is_saved`, `project_id` | `user_id = auth.uid()` |
| `agent_executions` | Parent `analyses.user_id = auth.uid()` | Worker/server only | Worker/server only | Cascades |
| `analysis_events` | Parent `analyses.user_id = auth.uid()` | Worker/server only | Denied | Cascades |
| `decision_reports` | Parent `analyses.user_id = auth.uid()` | Worker/server only | Worker/server only | Cascades |
| `report_evidence` | Parent report → analysis owner | Worker/server only | Denied | Cascades |
| `usage_records` | `user_id = auth.uid()` | Server only | Denied | Cascades / retained anonymized |

---

## 4. Private Schema & Retention

- **LangGraph Checkpoints:** Stored in a private PostgreSQL schema (`langgraph_private`) **not exposed** through the Supabase Data API.
- **Retention Policy:**
  - User account deletion cascades across all user-owned records.
  - `analysis_events` and LangGraph checkpoints are purged after **30 days**.
  - Aggregate `usage_records` totals are kept without question text for spend accounting.

