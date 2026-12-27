# Cognify agent rules

- `docs/PLAN.md` is the source of truth. The Build Specification (Section 14 onwards) wins where earlier sections differ.
- `design/index.html` and `docs/DESIGN_SYSTEM.md` are the approved visual foundation. Preserve them untouched; do not redesign.
- Work on one phase at a time. Propose a task list and wait for approval.
- Do not start the next phase until the current phase's done criteria pass.
- Never add a dependency, service, or database table that the plan lacks without asking.
- Never expose secret keys to `apps/web`. Only `NEXT_PUBLIC_*` variables belong in the frontend. Never commit `.env` files.
- Every database table must have Row Level Security (RLS) enabled and a two-user isolation test.
- All LLM output must be validated with Pydantic. No live LLM calls in unit tests.
- Database changes go through new Supabase CLI SQL migrations only; SQLAlchemy models map to them.
- Run lint, type checks, and tests; report real results including any failures.
- After each task, explain what changed, why, and what I should understand.

