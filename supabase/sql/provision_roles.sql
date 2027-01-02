do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'cognify_app') then
    create role cognify_app with login;
  end if;

  if not exists (select 1 from pg_roles where rolname = 'cognify_worker') then
    create role cognify_worker with login;
  end if;
end;
$$;

alter role cognify_app with login password '<REPLACE_WITH_STRONG_APP_PASSWORD>';
alter role cognify_worker with login password '<REPLACE_WITH_STRONG_WORKER_PASSWORD>';

grant authenticated to cognify_app;

revoke create on schema public from public;
revoke all on all tables in schema public from public, anon;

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

grant usage on schema public to cognify_worker;

grant select on public.analyses to cognify_worker;
grant update (status, degraded, attempt, heartbeat_at, started_at, completed_at, error_code, updated_at) on public.analyses to cognify_worker;
grant select, insert on public.decision_reports to cognify_worker;
grant select, insert on public.analysis_events to cognify_worker;

grant insert on public.report_evidence to cognify_worker;
grant select (id, created_at) on public.report_evidence to cognify_worker;

grant insert on public.agent_executions to cognify_worker;
grant select (id, created_at) on public.agent_executions to cognify_worker;

grant insert on public.usage_records to cognify_worker;
grant select (id, created_at) on public.usage_records to cognify_worker;

revoke all on function public.get_global_daily_spend_state() from public, anon;
grant execute on function public.get_global_daily_spend_state() to authenticated;

revoke all on function public.emit_analysis_queued_event() from public, anon, authenticated;
revoke all on function public.emit_analysis_cancelled_event() from public, anon, authenticated;
revoke all on function public.handle_new_auth_user() from public, anon, authenticated;

alter default privileges in schema public revoke all on tables from public, anon;
