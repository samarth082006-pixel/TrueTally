-- TrueTally schema. Run in order: 0001, 0002, 0003, 0004.

-- gen_random_uuid() is built into Postgres 13+.

-- Profiles -------------------------------------------------------------------
create table public.profiles (
  user_id      uuid primary key references auth.users (id) on delete cascade,
  display_name text check (char_length(display_name) <= 120),
  timezone     text not null default 'Asia/Kolkata' check (char_length(timezone) <= 64),
  currency     text not null default 'INR' check (currency ~ '^[A-Z]{3}$'),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

-- Purchases ------------------------------------------------------------------
create table public.purchases (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null default auth.uid() references auth.users (id) on delete cascade,
  product_name      text not null check (char_length(product_name) between 1 and 300),
  category          text not null default 'Other' check (char_length(category) <= 60),
  merchant          text check (char_length(merchant) <= 200),
  purchase_price    numeric(14, 2) check (purchase_price >= 0),
  currency          text not null default 'INR' check (currency ~ '^[A-Z]{3}$'),
  purchase_date     date,
  invoice_number    text check (char_length(invoice_number) <= 120),
  status            text not null default 'active' check (status in ('active', 'archived', 'returned')),
  extraction_status text not null default 'manual' check (extraction_status in ('manual', 'user_confirmed')),
  is_demo           boolean not null default false,
  metadata          jsonb not null default '{}'::jsonb,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);
create index purchases_user_date_idx     on public.purchases (user_id, purchase_date desc nulls last);
create index purchases_user_price_idx    on public.purchases (user_id, purchase_price);
create index purchases_user_category_idx on public.purchases (user_id, category);
create index purchases_user_merchant_idx on public.purchases (user_id, merchant);

-- Documents ------------------------------------------------------------------
create table public.documents (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null default auth.uid() references auth.users (id) on delete cascade,
  purchase_id       uuid references public.purchases (id) on delete cascade,
  file_name         text not null check (char_length(file_name) <= 255),
  file_path         text not null unique,
  mime_type         text not null check (mime_type in ('image/jpeg', 'image/png', 'application/pdf')),
  size_bytes        bigint not null default 0,
  document_type     text not null default 'receipt' check (document_type in ('receipt', 'invoice', 'order_confirmation', 'warranty', 'other')),
  extracted_text    text,
  processing_status text not null default 'uploaded'
    check (processing_status in ('uploaded', 'reading', 'extracting', 'checking_policies', 'planning', 'ready', 'failed', 'confirmed')),
  ocr_engine        text,
  error_message     text,
  draft             jsonb,
  processing_started_at timestamptz,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);
create index documents_user_idx     on public.documents (user_id, created_at desc);
create index documents_purchase_idx on public.documents (purchase_id);

-- Warranties -----------------------------------------------------------------
create table public.warranties (
  id                  uuid primary key default gen_random_uuid(),
  purchase_id         uuid not null unique references public.purchases (id) on delete cascade,
  provider            text check (char_length(provider) <= 200),
  start_date          date,
  end_date            date,
  duration_months     integer check (duration_months between 1 and 1200),
  coverage_details    text,
  source_document_id  uuid references public.documents (id) on delete set null,
  verification_status text not null default 'user_confirmed' check (verification_status in ('unverified', 'user_confirmed', 'source_verified')),
  check (end_date is null or start_date is null or end_date >= start_date)
);
create index warranties_end_idx    on public.warranties (end_date);
create index warranties_source_idx on public.warranties (source_document_id);

-- Return policies ------------------------------------------------------------
create table public.return_policies (
  id                   uuid primary key default gen_random_uuid(),
  purchase_id          uuid not null unique references public.purchases (id) on delete cascade,
  return_deadline      date,
  replacement_deadline date,
  policy_text          text,
  policy_source        text check (char_length(policy_source) <= 200),
  verification_status  text not null default 'user_confirmed' check (verification_status in ('unverified', 'user_confirmed', 'source_verified'))
);
create index return_policies_deadline_idx on public.return_policies (return_deadline);

-- Subscriptions --------------------------------------------------------------
create table public.subscriptions (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null default auth.uid() references auth.users (id) on delete cascade,
  service_name   text not null check (char_length(service_name) between 1 and 160),
  amount         numeric(14, 2) not null check (amount >= 0),
  currency       text not null default 'INR' check (currency ~ '^[A-Z]{3}$'),
  billing_cycle  text not null check (billing_cycle in ('weekly', 'monthly', 'quarterly', 'yearly')),
  next_renewal   date not null,
  billing_anchor date not null,
  auto_renewal   boolean not null default true,
  status         text not null default 'active' check (status in ('active', 'cancelled')),
  is_demo        boolean not null default false,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create index subscriptions_user_idx on public.subscriptions (user_id, status, next_renewal);

-- Reminders ------------------------------------------------------------------
-- due_date is the calendar day; due_at is the end of that day in the user's timezone.
create table public.reminders (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null default auth.uid() references auth.users (id) on delete cascade,
  purchase_id     uuid references public.purchases (id) on delete cascade,
  subscription_id uuid references public.subscriptions (id) on delete cascade,
  title           text not null check (char_length(title) between 1 and 300),
  description     text,
  reminder_type   text not null check (reminder_type in
    ('return_deadline', 'replacement_deadline', 'warranty_expiry', 'subscription_renewal', 'maintenance', 'custom')),
  due_date        date not null,
  due_at          timestamptz not null,
  status          text not null default 'pending' check (status in ('pending', 'completed', 'dismissed')),
  source          text not null default 'user' check (source in ('system', 'user')),
  dedupe_key      text not null default gen_random_uuid()::text,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  unique (user_id, dedupe_key)
);
create index reminders_user_due_idx     on public.reminders (user_id, status, due_at);
create index reminders_purchase_idx     on public.reminders (purchase_id);
create index reminders_subscription_idx on public.reminders (subscription_id);

-- Purchase events ------------------------------------------------------------
create table public.purchase_events (
  id          uuid primary key default gen_random_uuid(),
  purchase_id uuid not null references public.purchases (id) on delete cascade,
  event_type  text not null check (char_length(event_type) <= 60),
  description text,
  event_date  timestamptz not null default now(),
  metadata    jsonb not null default '{}'::jsonb
);
create index purchase_events_purchase_idx on public.purchase_events (purchase_id, event_date desc);

-- Agent runs -----------------------------------------------------------------
create table public.agent_runs (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null default auth.uid() references auth.users (id) on delete cascade,
  purchase_id   uuid references public.purchases (id) on delete set null,
  agent_name    text not null,
  status        text not null check (status in ('succeeded', 'fallback', 'failed')),
  input_summary text,
  output_data   jsonb,
  error_message text,
  created_at    timestamptz not null default now()
);
create index agent_runs_user_idx     on public.agent_runs (user_id, created_at desc);
create index agent_runs_purchase_idx on public.agent_runs (purchase_id);

-- updated_at -----------------------------------------------------------------
create function public.set_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end $$;

create trigger profiles_updated      before update on public.profiles      for each row execute function public.set_updated_at();
create trigger purchases_updated     before update on public.purchases     for each row execute function public.set_updated_at();
create trigger documents_updated     before update on public.documents     for each row execute function public.set_updated_at();
create trigger subscriptions_updated before update on public.subscriptions for each row execute function public.set_updated_at();
create trigger reminders_updated     before update on public.reminders     for each row execute function public.set_updated_at();
