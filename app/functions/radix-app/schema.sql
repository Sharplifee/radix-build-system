-- Job 1 (App connection): the shared record the Radix app syncs to. Added Dec 20, 2026.
-- One row per lead the app has touched: where it sits (place), its queue day, and the app's deal record.
-- Last write wins per lead, judged by the device's own clock (at, ms). Only the radix-app function writes here.
create table if not exists public.radix_app_state (
  lead_id    text primary key,
  place      text not null check (place in ('lead','queued','inbuild','ready','sent','followup','offer','closed','lost')),
  day        date,
  deal       jsonb,
  at         bigint not null,
  device     text,
  updated_at timestamptz not null default now()
);
create index if not exists radix_app_state_updated on public.radix_app_state (updated_at);
alter table public.radix_app_state enable row level security;

-- Atomic last-write-wins upsert for a batch. Returns the rows that were taken.
create or replace function public.radix_app_put(rows jsonb) returns setof public.radix_app_state
language sql security definer set search_path = public as $$
  insert into public.radix_app_state as s (lead_id, place, day, deal, at, device, updated_at)
  select r->>'lead_id', r->>'place', nullif(r->>'day','')::date, r->'deal', (r->>'at')::bigint, r->>'device', now()
  from jsonb_array_elements(rows) r
  on conflict (lead_id) do update set place = excluded.place, day = excluded.day, deal = excluded.deal,
    at = excluded.at, device = excluded.device, updated_at = now()
  where excluded.at > s.at
  returning s.*;
$$;
revoke all on function public.radix_app_put(jsonb) from public, anon, authenticated;
