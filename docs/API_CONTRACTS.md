# Cognify API Contracts

- **Base path:** `/v1` (except public `/health`).
- **Authentication:** All `/v1/*` routes require `Authorization: Bearer <Supabase JWT>` unless explicitly noted.
- **Isolation:** Accessing or mutating another user's resource returns **`404 Not Found`** (never `403`).
- **Error Envelope:** Every error shares one consistent shape:

```json
{
  "code": "analysis_not_found",
  "message": "The requested analysis does not exist.",
  "request_id": "req_01JXYZ...",
  "fields": null
}
```

---

## 1. Status Codes

| Code | Meaning |
|---|---|
| `200` | Read or update succeeded |
| `201` | Resource created |
| `202` | Async run started or retried |
| `204` | Resource deleted |
| `401` | Missing, malformed, or expired JWT |
| `404` | Missing resource or owned by another user |
| `409` | Invalid state transition (e.g., starting an already running analysis) |
| `422` | Input validation error |
| `429` | Daily run limit or rate limit reached |
| `503` | Upstream LLM or search provider unavailable |

---

## 2. Endpoints

### System
| Method & Path | Auth | Response | Description |
|---|---|---|---|
| `GET /health` | None | `200 { status, version, environment, timestamp }` | Liveness & readiness probe (Phase 1 implemented) |
| `GET /v1/agents` | Bearer | `200 AgentCatalogItem[]` | Returns versioned agent catalogue & lock rules |

### Profile & Settings
| Method & Path | Request Body | Response |
|---|---|---|
| `GET /v1/me` | — | `200 Profile` |
| `PATCH /v1/me` | `{ display_name }` | `200 Profile` |
| `POST /v1/me/onboarding` | `{ display_name, default_depth }` | `200 Profile` |
| `DELETE /v1/me` | `{ confirmation: "DELETE" }` | `202 { status: "accepted" }` |
| `GET /v1/settings` | — | `200 UserSettings` (includes read-only `daily_limit`) |
| `PATCH /v1/settings` | `{ default_depth?, default_agents? }` | `200 UserSettings` |

### Projects
| Method & Path | Request Body | Response |
|---|---|---|
| `GET /v1/projects` | — | `200 Project[]` |
| `POST /v1/projects` | `{ name, context_summary? }` | `201 Project` |
| `GET /v1/projects/{id}` | — | `200 ProjectDetail` |
| `PATCH /v1/projects/{id}` | `{ name?, context_summary? }` | `200 Project` |
| `DELETE /v1/projects/{id}` | — | `204` (linked analyses kept with `project_id = null`) |

### Analyses & Execution
| Method & Path | Request Body / Headers | Response |
|---|---|---|
| `POST /v1/analyses` | `{ question (20–4000), category, depth, agents[], project_id? }` | `201 AnalysisDraft` (up to 3 clarifying questions) |
| `POST /v1/analyses/{id}/start` | Header `Idempotency-Key`; Body `{ answers: [{ id, text }] }` | `202 { id, status: "queued" }` |
| `POST /v1/analyses/{id}/cancel` | — | `200 { id, status }` |
| `POST /v1/analyses/{id}/retry` | — | `202 { id, status: "queued" }` |
| `GET /v1/analyses` | Query: `search`, `category`, `status`, `saved`, `cursor` | `200 Page<AnalysisSummary>` |
| `GET /v1/analyses/{id}` | — | `200 Analysis` |
| `PATCH /v1/analyses/{id}` | `{ title?, is_saved?, project_id? }` | `200 Analysis` |
| `DELETE /v1/analyses/{id}` | — | `204` |
| `GET /v1/analyses/{id}/events` | Header `Last-Event-ID` (optional) | `text/event-stream` (SSE) |
| `GET /v1/analyses/{id}/activity` | — | `200 AgentExecution[]` |
| `GET /v1/analyses/{id}/report` | — | `200 Report` |

### Analytics
| Method & Path | Query | Response |
|---|---|---|
| `GET /v1/analytics/summary` | `range=7d\|30d\|90d` | `200 AnalyticsSummary` (counts, p50/p95 latency, tokens, cost USD, quality scores, agent failures) |

---

## 3. Core Payload Shapes

```text
AnalysisCreate   { question, category, depth, agents[], project_id? }
AnalysisDraft    { id, status, clarifying_questions: [{ id, text }] }   // max 3
AnalysisStart    { answers: [{ id, text }] }                            // + Idempotency-Key header
AnalysisSummary  { id, title, category, status, degraded, is_saved, project_id, created_at }
AgentExecution   { agent_key, round, status, summary, findings[], risks[], started_at, ended_at }
Report           { summary, breakdown, contributions[], claims[], conflicts[], options[],
                   comparison[], recommendation, would_change_if[], confidence,
                   limitations[], sources[] }
Page<T>          { items: T[], next_cursor: string | null }
Error            { code, message, request_id, fields? }
```

### Claim & Objection Contracts
```text
Claim      { id, text, type: "source-cited" | "assumption" | "estimate" | "opinion", source_ids[], agent_key, is_key_claim }
Objection  { id, target_claim_id, argument, severity: "low" | "medium" | "high", status: "open" | "addressed" | "unresolved" }
```
> Code checks only that referenced `source_ids` exist in supplied evidence, so code-checked claims use **`source-cited`** (not `verified`). Fixture sources always carry `is_synthetic: true`. Objection severity is strictly `low`, `medium`, or `high`.

---

## 4. SSE Event Stream Protocol

- Connected via **`fetch()`** stream (so `Authorization: Bearer <JWT>` stays in headers, never query strings).
- Every event carries a monotonic integer `id:` (`seq`) for seamless replay via `Last-Event-ID`.
- Server emits a comment heartbeat (`: ping\n\n`) every **15 seconds**.
- Event types:
  - `run.status`
  - `agent.started`
  - `agent.completed`
  - `agent.failed`
  - `conflict.found`
  - `report.ready`
  - `run.failed`

---

## 5. Type Sharing Strategy

FastAPI generates the canonical OpenAPI schema (`/openapi.json`). Frontend TypeScript API types in `apps/web/src/lib/api/` are generated from that OpenAPI schema once Phase 3 domain endpoints come online.

