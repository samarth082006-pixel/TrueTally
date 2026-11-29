-- Saves a confirmed purchase and everything hanging off it in one transaction.
-- SECURITY INVOKER: every statement below is still subject to RLS.
create function public.save_purchase(
  p_purchase_id uuid,      -- null creates
  p_fields      jsonb,
  p_warranty    jsonb,     -- null removes
  p_return      jsonb,     -- null removes
  p_reminders   jsonb,     -- full desired set of system reminders
  p_event       jsonb,
  p_document_id uuid default null
) returns uuid
language plpgsql security invoker set search_path = '' as $$
declare
  v_id uuid;
begin
  if p_purchase_id is null then
    insert into public.purchases (user_id, product_name, category, merchant, purchase_price, currency,
      purchase_date, invoice_number, status, extraction_status, is_demo, metadata)
    values (
      (select auth.uid()), p_fields ->> 'product_name', coalesce(p_fields ->> 'category', 'Other'),
      p_fields ->> 'merchant', (p_fields ->> 'purchase_price')::numeric, coalesce(p_fields ->> 'currency', 'INR'),
      (p_fields ->> 'purchase_date')::date, p_fields ->> 'invoice_number', coalesce(p_fields ->> 'status', 'active'),
      coalesce(p_fields ->> 'extraction_status', 'manual'), coalesce((p_fields ->> 'is_demo')::boolean, false),
      coalesce(p_fields -> 'metadata', '{}'::jsonb))
    returning id into v_id;
  else
    update public.purchases set
      product_name   = p_fields ->> 'product_name',
      category       = coalesce(p_fields ->> 'category', 'Other'),
      merchant       = p_fields ->> 'merchant',
      purchase_price = (p_fields ->> 'purchase_price')::numeric,
      currency       = coalesce(p_fields ->> 'currency', 'INR'),
      purchase_date  = (p_fields ->> 'purchase_date')::date,
      invoice_number = p_fields ->> 'invoice_number',
      status         = p_fields ->> 'status',
      metadata       = coalesce(p_fields -> 'metadata', '{}'::jsonb)
    where id = p_purchase_id
    returning id into v_id;
    if v_id is null then
      raise exception 'purchase not found' using errcode = 'P0002';
    end if;
  end if;

  if p_document_id is not null then
    -- The status condition makes confirming the same document twice fail.
    update public.documents
       set purchase_id = v_id, processing_status = 'confirmed'
     where id = p_document_id and purchase_id is null;
    if not found then
      raise exception 'document already confirmed or not found' using errcode = 'P0002';
    end if;
  end if;

  if p_warranty is null or p_warranty = 'null'::jsonb then
    delete from public.warranties where purchase_id = v_id;
  else
    insert into public.warranties (purchase_id, provider, start_date, end_date, duration_months,
      coverage_details, source_document_id, verification_status)
    values (v_id, p_warranty ->> 'provider', (p_warranty ->> 'start_date')::date, (p_warranty ->> 'end_date')::date,
      (p_warranty ->> 'duration_months')::integer, p_warranty ->> 'coverage_details',
      (p_warranty ->> 'source_document_id')::uuid, p_warranty ->> 'verification_status')
    on conflict (purchase_id) do update set
      provider = excluded.provider, start_date = excluded.start_date, end_date = excluded.end_date,
      duration_months = excluded.duration_months, coverage_details = excluded.coverage_details,
      source_document_id = excluded.source_document_id, verification_status = excluded.verification_status;
  end if;

  if p_return is null or p_return = 'null'::jsonb then
    delete from public.return_policies where purchase_id = v_id;
  else
    insert into public.return_policies (purchase_id, return_deadline, replacement_deadline, policy_text,
      policy_source, verification_status)
    values (v_id, (p_return ->> 'return_deadline')::date, (p_return ->> 'replacement_deadline')::date,
      p_return ->> 'policy_text', p_return ->> 'policy_source', p_return ->> 'verification_status')
    on conflict (purchase_id) do update set
      return_deadline = excluded.return_deadline, replacement_deadline = excluded.replacement_deadline,
      policy_text = excluded.policy_text, policy_source = excluded.policy_source,
      verification_status = excluded.verification_status;
  end if;

  -- Reminders that no longer follow from the confirmed facts go away.
  delete from public.reminders r
   where r.purchase_id = v_id and r.source = 'system'
     and not exists (
       select 1 from jsonb_array_elements(coalesce(p_reminders, '[]'::jsonb)) x
        where x ->> 'reminder_type' = r.reminder_type);

  insert into public.reminders (user_id, purchase_id, title, description, reminder_type, due_date, due_at, source, dedupe_key)
  select (select auth.uid()), v_id, x ->> 'title', x ->> 'description', x ->> 'reminder_type',
         (x ->> 'due_date')::date, (x ->> 'due_at')::timestamptz, 'system',
         'purchase:' || v_id || ':' || (x ->> 'reminder_type')
    from jsonb_array_elements(coalesce(p_reminders, '[]'::jsonb)) x
  on conflict (user_id, dedupe_key) do update set
    title = excluded.title, description = excluded.description, due_at = excluded.due_at,
    -- a handled reminder only comes back if its date actually moved
    status = case when public.reminders.due_date = excluded.due_date then public.reminders.status else 'pending' end,
    due_date = excluded.due_date;

  if p_event is not null then
    insert into public.purchase_events (purchase_id, event_type, description, metadata)
    values (v_id, p_event ->> 'event_type', p_event ->> 'description', coalesce(p_event -> 'metadata', '{}'::jsonb));
  end if;

  return v_id;
end $$;

revoke all on function public.save_purchase(uuid, jsonb, jsonb, jsonb, jsonb, jsonb, uuid) from public, anon;
grant execute on function public.save_purchase(uuid, jsonb, jsonb, jsonb, jsonb, jsonb, uuid) to authenticated;
