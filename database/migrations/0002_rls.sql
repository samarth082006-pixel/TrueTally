-- Row Level Security: a signed-in user can only reach rows they own, and can
-- only point child rows (documents, reminders, ...) at parents they own.

alter table public.profiles        enable row level security;
alter table public.purchases       enable row level security;
alter table public.documents       enable row level security;
alter table public.warranties      enable row level security;
alter table public.return_policies enable row level security;
alter table public.subscriptions   enable row level security;
alter table public.reminders       enable row level security;
alter table public.purchase_events enable row level security;
alter table public.agent_runs      enable row level security;

-- Data API access is granted explicitly; anon gets nothing.
revoke all on all tables in schema public from anon;
grant usage on schema public to authenticated, service_role;
grant select, insert, update, delete on
  public.profiles, public.purchases, public.documents, public.warranties,
  public.return_policies, public.subscriptions, public.reminders to authenticated;
-- History and agent logs are append-only for users.
-- Hosted projects grant everything by default, so take it back explicitly.
revoke update, delete, truncate on public.purchase_events, public.agent_runs from authenticated;
revoke truncate, references, trigger on all tables in schema public from authenticated;
grant select, insert on public.purchase_events, public.agent_runs to authenticated;
grant all on all tables in schema public to service_role;

create policy "own profile" on public.profiles for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

create policy "own purchases" on public.purchases for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

create policy "own documents" on public.documents for all to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and split_part(file_path, '/', 1) = (select auth.uid())::text
    and (purchase_id is null or exists (
      select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())))
  );

create policy "own warranties" on public.warranties for all to authenticated
  using (exists (select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())))
  with check (
    exists (select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid()))
    and (source_document_id is null or exists (
      select 1 from public.documents d where d.id = source_document_id and d.user_id = (select auth.uid())))
  );

create policy "own return policies" on public.return_policies for all to authenticated
  using (exists (select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())))
  with check (exists (select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())));

create policy "own subscriptions" on public.subscriptions for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

create policy "own reminders" on public.reminders for all to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and (purchase_id is null or exists (
      select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())))
    and (subscription_id is null or exists (
      select 1 from public.subscriptions s where s.id = subscription_id and s.user_id = (select auth.uid())))
  );

create policy "read own events" on public.purchase_events for select to authenticated
  using (exists (select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())));
create policy "add own events" on public.purchase_events for insert to authenticated
  with check (exists (select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())));

create policy "read own agent runs" on public.agent_runs for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "add own agent runs" on public.agent_runs for insert to authenticated
  with check (
    (select auth.uid()) = user_id
    and (purchase_id is null or exists (
      select 1 from public.purchases p where p.id = purchase_id and p.user_id = (select auth.uid())))
  );
