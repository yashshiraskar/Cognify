grant update (default_depth, default_agents, updated_at)
  on public.user_settings
  to authenticated;

create policy user_settings_owner_update on public.user_settings
  for update
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
