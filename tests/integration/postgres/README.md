# Isolated PostgreSQL 16 Integration Test Environment

Disposable local PostgreSQL 16 setup for Cognify Phase 4 integration testing.
Bound exclusively to `127.0.0.1:54329` with `tmpfs` storage (all data is lost when the container stops).

## Files

- `docker-compose.yml` — disposable `postgres:16` service (`cognify-pg-test`).
- `.env.example` — placeholder-only test environment template.
- `00_supabase_bootstrap.sql` — test-only `auth` schema, `auth.users`, `auth.uid()`, and roles (`anon`, `authenticated`, `cognify_app`, `cognify_worker`).
- `01_test_grants.sql` — test-only least-privilege grants applied after production migrations.

## `SECURITY DEFINER` Function Ownership

The three existing migrations create these `SECURITY DEFINER` functions with `set search_path = ''`:

1. `public.get_global_daily_spend_state()` (`20261229000002_analysis_events_and_global_spend_fn.sql`)
2. `public.emit_analysis_queued_event()` (`20261229000002_analysis_events_and_global_spend_fn.sql`)
3. `public.emit_analysis_cancelled_event()` (`20261229000002_analysis_events_and_global_spend_fn.sql`)

In PostgreSQL, a `SECURITY DEFINER` function executes with the privileges of the **role that created it**.
All migrations must therefore be executed by the migration-owner role (`postgres` in this isolated container, which has `BYPASSRLS` just like Supabase's migration owner).

- `cognify_app` (`NOBYPASSRLS`) assumes `authenticated` per transaction and can execute `get_global_daily_spend_state()` to read only aggregate spend numbers without gaining cross-user table `SELECT`.
- `cognify_worker` (`BYPASSRLS`, no superuser/`CREATEDB`/`CREATEROLE`) is kept separate and never used for API requests.
- `public.enforce_owner_cancel_columns()` (`20261229000001_analyses_enqueue_cancel_rls.sql`) is `SECURITY INVOKER` (default), so `current_user = 'authenticated'` accurately identifies request-role cancellations.

## Startup (Windows PowerShell)

1. Copy the template to a gitignored local `.env` and fill in random disposable passwords:

   ```powershell
   Copy-Item tests/integration/postgres/.env.example tests/integration/postgres/.env
   ```

2. Start the disposable database (bound only to `127.0.0.1:54329`):

   ```powershell
   docker compose --env-file tests/integration/postgres/.env -f tests/integration/postgres/docker-compose.yml up -d
   ```

3. Verify readiness:

   ```powershell
   docker compose --env-file tests/integration/postgres/.env -f tests/integration/postgres/docker-compose.yml ps
   ```

## Bootstrap & Migrations (Run in M3D.3 — Not Applied Yet)

Apply in exact order inside the container using `docker exec`:

1. `00_supabase_bootstrap.sql` (passing `cognify_app_password` and `cognify_worker_password` as `psql -v` variables)
2. `supabase/migrations/20261228000001_initial_schema.sql`
3. `supabase/migrations/20261229000001_analyses_enqueue_cancel_rls.sql`
4. `supabase/migrations/20261229000002_analysis_events_and_global_spend_fn.sql`
5. `01_test_grants.sql`

## Cleanup

Stop and remove the disposable container and anonymous volumes:

```powershell
docker compose --env-file tests/integration/postgres/.env -f tests/integration/postgres/docker-compose.yml down -v
```

Delete the local `.env` when finished:

```powershell
Remove-Item tests/integration/postgres/.env -ErrorAction SilentlyContinue
```
