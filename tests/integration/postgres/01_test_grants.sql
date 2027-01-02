-- =============================================================================
-- Test-Only Least-Privilege Grants for Isolated PostgreSQL 16
-- Run AFTER applying supabase/migrations/*.sql as the migration-owner role.
--
-- Does NOT alter any production migration or RLS policy.
-- =============================================================================

-- Keep schema public locked down from PUBLIC and anon
revoke create on schema public from public;
revoke all on all tables in schema public from public, anon;

-- -----------------------------------------------------------------------------
-- authenticated role (enforces RLS; assumed via SET LOCAL ROLE authenticated)
-- -----------------------------------------------------------------------------
grant usage on schema public to authenticated;

grant select, insert, update, delete on public.profiles to authenticated;
grant select, insert, update, delete on public.projects to authenticated;
grant select, insert, update, delete on public.analyses to authenticated;

grant select on public.user_settings to authenticated;
grant update (default_depth, default_agents, updated_at) on public.user_settings to authenticated;
grant select on public.agent_executions to authenticated;
grant select on public.analysis_events to authenticated;
grant select on public.decision_reports to authenticated;
grant select on public.report_evidence to authenticated;
grant select on public.usage_records to authenticated;

-- -----------------------------------------------------------------------------
-- cognify_worker role (BYPASSRLS; no superuser, CREATEDB, or CREATEROLE)
-- Explicitly excludes DELETE on all tables, INSERT on analyses, and any access
-- to auth.users, public.profiles, public.user_settings, or public.projects.
-- -----------------------------------------------------------------------------
grant usage on schema public to cognify_worker;

grant select on public.analyses to cognify_worker;
grant update (status, degraded, attempt, heartbeat_at, started_at, completed_at, error_code, updated_at) on public.analyses to cognify_worker;
grant select, insert on public.decision_reports to cognify_worker;
grant insert on public.report_evidence to cognify_worker;
grant select (id, created_at) on public.report_evidence to cognify_worker;
grant insert on public.agent_executions to cognify_worker;
grant select (id, created_at) on public.agent_executions to cognify_worker;
grant select, insert on public.analysis_events to cognify_worker;
grant insert on public.usage_records to cognify_worker;
grant select (id, created_at) on public.usage_records to cognify_worker;
