-- =============================================================================
-- Cognify Manual Role & Least-Privilege Grant Provisioning (Hosted Supabase)
--
-- EXECUTION INSTRUCTIONS:
-- - Manual execution ONLY. Never run automatically by app startup or migrations.
-- - Run AFTER applying all supabase/migrations/*.sql files in chronological order.
-- - Run as the migration-owner role (`postgres`), which owns the SECURITY DEFINER
--   functions created by the migrations and holds BYPASSRLS.
-- - Replace both password placeholders with unique, randomly generated strong
--   passwords before executing. NEVER commit real passwords to version control.
-- =============================================================================

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'cognify_app') then
    create role cognify_app login nosuperuser nocreatedb nocreaterole nobypassrls;
  end if;

  if not exists (select 1 from pg_roles where rolname = 'cognify_worker') then
    create role cognify_worker login nosuperuser nocreatedb nocreaterole bypassrls;
  end if;
end;
$$;

-- Enforce least-privilege role attributes on re-runs
alter role cognify_app login nosuperuser nocreatedb nocreaterole nobypassrls;
alter role cognify_worker login nosuperuser nocreatedb nocreaterole bypassrls;

-- Replace placeholders with unique strong passwords before running manually
alter role cognify_app with password '<REPLACE_WITH_STRONG_APP_PASSWORD>';
alter role cognify_worker with password '<REPLACE_WITH_STRONG_WORKER_PASSWORD>';

-- Allow request login role to execute `SET LOCAL ROLE authenticated`
grant authenticated to cognify_app;

-- Keep schema public locked down from PUBLIC and anon
revoke create on schema public from public;
revoke all on all tables in schema public from public, anon;

-- -----------------------------------------------------------------------------
-- authenticated role (enforces RLS on every row via JWT claims)
-- -----------------------------------------------------------------------------
grant usage on schema public to authenticated;

grant select, insert, update, delete on public.profiles to authenticated;
grant select, insert, update, delete on public.projects to authenticated;
grant select, insert, update, delete on public.analyses to authenticated;

grant select on public.user_settings to authenticated;
grant select on public.agent_executions to authenticated;
grant select on public.analysis_events to authenticated;
grant select on public.decision_reports to authenticated;
grant select on public.report_evidence to authenticated;
grant select on public.usage_records to authenticated;

-- -----------------------------------------------------------------------------
-- cognify_worker role (BYPASSRLS; no superuser, CREATEDB, or CREATEROLE)
-- Explicitly excludes DELETE on all tables, INSERT on analyses, and any access
-- to auth.users, public.profiles, public.user_settings, or public.projects.
-- Column-level SELECT (id, created_at) satisfies SQLAlchemy INSERT ... RETURNING.
-- -----------------------------------------------------------------------------
grant usage on schema public to cognify_worker;

grant select, update on public.analyses to cognify_worker;
grant select, insert on public.decision_reports to cognify_worker;
grant select, insert on public.analysis_events to cognify_worker;

grant insert on public.report_evidence to cognify_worker;
grant select (id, created_at) on public.report_evidence to cognify_worker;

grant insert on public.agent_executions to cognify_worker;
grant select (id, created_at) on public.agent_executions to cognify_worker;

grant insert on public.usage_records to cognify_worker;
grant select (id, created_at) on public.usage_records to cognify_worker;

-- Function execution permissions
revoke all on function public.get_global_daily_spend_state() from public, anon;
grant execute on function public.get_global_daily_spend_state() to authenticated;

revoke all on function public.emit_analysis_queued_event() from public, anon, authenticated;
revoke all on function public.emit_analysis_cancelled_event() from public, anon, authenticated;
revoke all on function public.handle_new_auth_user() from public, anon, authenticated;

-- Default privilege hardening for future tables created by migration owner
alter default privileges in schema public revoke all on tables from public, anon;
