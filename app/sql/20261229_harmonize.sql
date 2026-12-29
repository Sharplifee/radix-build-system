-- Radix harmonization, 29 Dec 2026.
-- No rows are deleted. Builds stay paused. The 94 existing alerts are marked historical and are not pushed.

alter table public.radix_alerts add column if not exists historical boolean not null default false;

-- Only the backlog that existed before the push path was proven. Later alerts stay current.
update public.radix_alerts
set historical = true
where historical = false
  and id <= 164;

alter table public.radix_alerts enable trigger radix_alert_push;

create or replace function public.radix_alert_push()
returns trigger
language plpgsql
security definer
set search_path to 'public', 'extensions'
as $function$
declare sec text;
begin
  if coalesce(new.historical, false) then
    return new;
  end if;
  select v into sec from radix_push_config where k = 'send_secret';
  perform net.http_post(
    url := 'https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/radix-push',
    headers := jsonb_build_object('content-type','application/json','x-radix-push', sec),
    body := jsonb_build_object('action','send','alert_id', new.id),
    timeout_milliseconds := 30000);
  return new;
exception when others then return new;
end
$function$;

insert into public.radix_settings(key, value, updated_at)
values (
  'app_standard',
  jsonb_build_object(
    'value', jsonb_build_object(
      'std', jsonb_build_object('sites', 30, 'contact', 50, 'close', 30, 'price', 450, 'cost', 40, 'days', 5, 'comm', 30, 'ref', 200),
      'goal', jsonb_build_object('amt', 50000, 'type', 'revenue', 'date', '2027-02-01'),
      'plan', jsonb_build_object('amts', jsonb_build_array(10000, 25000, 50000), 'by', null, 'months', 4, 'bys', jsonb_build_array(null, null, null), 'syn', null, 'sig', '[[10000,25000,50000],[],[null,null,null]]')
    ),
    'at', (extract(epoch from now()) * 1000)::bigint,
    'device', 'seed',
    'changeable', true,
    'note', 'Existing desk values. Changeable from Settings.'
  ),
  now()
)
on conflict (key) do nothing;

create or replace function public.radix_kick_build_queue()
returns bigint
language plpgsql
security definer
set search_path to 'public', 'extensions', 'net'
as $function$
declare tok text; rid bigint; waiting int; paused jsonb;
begin
  select value into paused from radix_settings where key = 'builds_paused';
  -- Fail closed: a missing flag, or anything other than an explicit off, leaves builds stopped.
  if paused is null or not (paused = 'false'::jsonb or (paused->>'paused') = 'false') then
    return null;
  end if;
  perform public.radix_requeue_stuck(30);
  select count(*) into waiting from radix_build_jobs where status = 'queued';
  if waiting = 0 then return null; end if;
  select value into tok from credentials_registry where id = 137;
  if tok is null then return null; end if;
  select net.http_post(
    url := 'https://api.github.com/repos/Sharplifee/radix-build-system/actions/workflows/build-queue.yml/dispatches',
    body := jsonb_build_object('ref','main'),
    headers := jsonb_build_object('Authorization','Bearer '||tok,'Accept','application/vnd.github+json','User-Agent','radix-db-timer','Content-Type','application/json')
  ) into rid;
  insert into radix_build_log(job, step, ok, detail) values ('runner','db_timer_kick', true, jsonb_build_object('queued', waiting, 'request', rid));
  return rid;
end
$function$;

-- The desk pipeline in radix_app_state is the source of truth. Leave the older radix_pipeline rows in place.
create or replace function public.radix_fill_schedule()
returns jsonb
language plpgsql
as $function$
begin
  insert into radix_events(user_id, kind, detail)
  values (null, 'schedule', jsonb_build_object('skipped', 'desk_pipeline', 'note', 'radix_app_state is the pipeline; older queued rows were left in place'));
  return jsonb_build_object('skipped', 'desk_pipeline', 'added', 0, 'filled', 0);
end
$function$;
