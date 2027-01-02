revoke update on public.analyses from cognify_worker;
grant update (status, degraded, attempt, heartbeat_at, started_at, completed_at, error_code, updated_at)
  on public.analyses
  to cognify_worker;

alter policy analyses_owner_select on public.analyses to authenticated;
alter policy analyses_owner_insert_draft on public.analyses to authenticated;
alter policy analyses_owner_insert_queued on public.analyses to authenticated;
alter policy analyses_owner_cancel on public.analyses to authenticated;
alter policy analyses_owner_delete on public.analyses to authenticated;
alter policy analysis_events_owner_select on public.analysis_events to authenticated;
alter policy decision_reports_owner_select on public.decision_reports to authenticated;
alter policy report_evidence_owner_select on public.report_evidence to authenticated;
alter policy agent_executions_owner_select on public.agent_executions to authenticated;
alter policy usage_records_owner_select on public.usage_records to authenticated;

create policy analyses_worker_select on public.analyses
  for select
  to cognify_worker
  using (status in ('queued', 'running', 'cancelled', 'completed', 'failed'));

create policy analyses_worker_update on public.analyses
  for update
  to cognify_worker
  using (status in ('queued', 'running'))
  with check (status in ('queued', 'running', 'completed', 'failed'));

create policy analysis_events_worker_select on public.analysis_events
  for select
  to cognify_worker
  using (true);

create policy analysis_events_worker_insert on public.analysis_events
  for insert
  to cognify_worker
  with check (
    analysis_events.type in ('run.status', 'report.ready', 'run.failed')
    and exists (
      select 1
      from public.analyses a
      where a.id = analysis_events.analysis_id
        and a.status in ('running', 'completed', 'failed', 'cancelled')
    )
  );

create policy decision_reports_worker_select on public.decision_reports
  for select
  to cognify_worker
  using (true);

create policy decision_reports_worker_insert on public.decision_reports
  for insert
  to cognify_worker
  with check (
    exists (
      select 1
      from public.analyses a
      where a.id = decision_reports.analysis_id
        and a.status in ('running', 'completed')
    )
  );

create policy report_evidence_worker_select on public.report_evidence
  for select
  to cognify_worker
  using (true);

create policy report_evidence_worker_insert on public.report_evidence
  for insert
  to cognify_worker
  with check (
    exists (
      select 1
      from public.decision_reports r
      join public.analyses a on a.id = r.analysis_id
      where r.id = report_evidence.report_id
        and a.status in ('running', 'completed')
    )
  );

create policy agent_executions_worker_select on public.agent_executions
  for select
  to cognify_worker
  using (true);

create policy agent_executions_worker_insert on public.agent_executions
  for insert
  to cognify_worker
  with check (
    exists (
      select 1
      from public.analyses a
      where a.id = agent_executions.analysis_id
        and a.status in ('running', 'completed')
    )
  );

create policy usage_records_worker_select on public.usage_records
  for select
  to cognify_worker
  using (true);

create policy usage_records_worker_insert on public.usage_records
  for insert
  to cognify_worker
  with check (
    usage_records.analysis_id is not null
    and exists (
      select 1
      from public.analyses a
      where a.id = usage_records.analysis_id
        and a.user_id = usage_records.user_id
        and a.status in ('running', 'completed', 'failed', 'cancelled')
    )
  );
