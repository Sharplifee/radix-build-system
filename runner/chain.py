#!/usr/bin/env python3
"""Runner (job 2): takes a queued lead all the way through read -> build a/b -> check -> publish -> record.
Calls the other jobs only through their contract commands. Every step writes a line to radix_build_log.

Usage:
  chain.py --job <id>             run one job end to end (claims it atomically; does nothing if someone else has it)
  chain.py --lead <lead_id>       queue the lead if it has no open job, then run that job
  chain.py --plan <n>             recover stuck jobs, then print a JSON list of up to n queued job ids, oldest first
  chain.py --summary [YYYY-MM-DD] write the daily summary row for that Mountain-time day (default: yesterday)
Needs SUPABASE_URL and SUPABASE_SERVICE_KEY."""
import concurrent.futures, threading, os, sys, re, json, time, shutil, subprocess, tempfile, urllib.request, urllib.parse, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
H = {'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json'}
RUN_URL = (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
           if os.environ.get('GITHUB_RUN_ID') else None)
FACT_MAX_AGE_DAYS = 30
STEP_TIMEOUT = 85 * 60          # writing a whole page and correcting it takes a while
q = lambda s: urllib.parse.quote(str(s), safe='')

class Final(Exception):
    """A failure that retrying will not fix: the job ends as failed with this reason."""

def api(path, method='GET', body=None, prefer=None):
    h = dict(H)
    if prefer: h['Prefer'] = prefer
    d = json.dumps(body).encode() if body is not None else None
    for i in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(U + path, data=d, method=method, headers=h), timeout=60)
            t = r.read(); return json.loads(t) if t and t[:1] in b'[{' else None
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == 3: raise RuntimeError(f'{method} {path.split("?")[0]} -> {e.code} {e.read()[:200]!r}')
        except Exception:
            if i == 3: raise
        time.sleep(2 * (i + 1))

def log(lead, step, ok, detail=None, job_id=None):
    try: api('/rest/v1/radix_build_log', 'POST', {'lead_id': lead, 'job': 'runner', 'step': step, 'ok': ok,
             'detail': {**(detail or {}), **({'job_id': job_id} if job_id else {}), **({'run': RUN_URL} if RUN_URL else {})}}, 'return=minimal')
    except Exception as e: print('log failed', e)

def set_job(job_id, **f):
    f['step_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    api(f'/rest/v1/radix_build_jobs?id=eq.{job_id}', 'PATCH', f, 'return=minimal')

def slug(s):
    s = re.sub(r'[^a-z0-9]+', '-', (s or 'site').lower()).strip('-')
    return (s[:60].rstrip('-') or 'site')

def site_id(lead, version):
    return f"{slug(lead.get('name'))}-{re.sub(r'[^a-z0-9]', '', lead['id'].lower())[:6]}-{version}"

def cmd(argv, timeout=STEP_TIMEOUT, env=None):
    t = time.time()
    p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})})
    out = (p.stdout or '').strip(); err = (p.stderr or '').strip()
    return p.returncode, out, err, round(time.time() - t, 1)

def last_line(s): return (s.strip().splitlines() or [''])[-1][:400]

def builder():
    real = os.path.join(ROOT, 'builder', 'build.py')
    return real, False       # no stand-in: a page is only ever built from a picked design
def checker():
    real = os.path.join(ROOT, 'checker', 'check.py')
    return (real, False) if os.path.exists(real) else (os.path.join(ROOT, 'runner', 'standins', 'check.py'), True)

def is_california(lead):
    a = ' ' + (lead.get('address') or '') + ' ' + (lead.get('city') or '')
    return bool(re.search(r',\s*CA\s+9\d{4}|,\s*CA\s*$|,\s*California\b', a, re.I))

# ---------------- one job ----------------
def run_job(job_id):
    if builds_paused():
        print('builds paused; job', job_id, 'left untouched'); return 0
    rows = api(f'/rest/v1/radix_build_jobs?id=eq.{job_id}&select=*')
    if not rows: print('no such job', job_id); return 2
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    # Atomic claim: only one runner can move a job off "queued".
    claimed = api(f'/rest/v1/radix_build_jobs?id=eq.{job_id}&status=eq.queued', 'PATCH',
                  {'status': 'reading', 'started_at': now, 'step_at': now, 'attempts': rows[0]['attempts'] + 1,
                   'error': None, 'run_url': RUN_URL}, 'return=representation')
    if not claimed: print('job', job_id, 'not queued (status', rows[0]['status'] + '); skipped'); return 0
    J = claimed[0]; lead_id = J['lead_id']; t0 = time.time(); times = {}
    log(lead_id, 'claimed', True, {'attempt': J['attempts']}, job_id)
    # Sign of life every 3 minutes: a long build is left alone, and one whose machine died is picked up again within half an hour.
    done = threading.Event()
    def beat():
        while not done.wait(180):
            try: api(f'/rest/v1/radix_build_jobs?id=eq.{job_id}&status=in.(reading,building,checking)', 'PATCH', {'step_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}, 'return=minimal')
            except Exception: pass
    threading.Thread(target=beat, daemon=True).start()
    try:
        result = chain(J, times)
        ok_any = bool(result.get('published'))
        fin = {'status': 'published' if ok_any else 'failed', 'finished_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'error': result.get('error'), 'result': {**result, 'seconds': round(time.time() - t0, 1), 'times': times}}
        for v in ('a', 'b'):
            if v in result.get('published', {}): fin['site_' + v] = result['published'][v]['site_id']; fin['link_' + v] = result['published'][v]['url']
        set_job(job_id, **fin)
        log(lead_id, 'finished', ok_any, {'status': fin['status'], 'seconds': round(time.time() - t0, 1), 'error': fin['error']}, job_id)
        print(json.dumps({'job': job_id, 'lead': lead_id, 'status': fin['status'], 'seconds': round(time.time() - t0, 1), 'error': fin['error'],
                          'links': [fin.get('link_a'), fin.get('link_b')]}))
        return 0 if ok_any else 1
    except Final as e:
        set_job(job_id, status='failed', finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat(), error=str(e)[:500],
                result={'seconds': round(time.time() - t0, 1), 'times': times})
        log(lead_id, 'finished', False, {'status': 'failed', 'error': str(e)[:500], 'seconds': round(time.time() - t0, 1)}, job_id)
        print(json.dumps({'job': job_id, 'lead': lead_id, 'status': 'failed', 'error': str(e)[:300]})); return 1
    except Exception as e:
        # Unexpected trouble (network, timeout, crash): try again later, up to 3 attempts in all.
        again = J['attempts'] < 3
        set_job(job_id, status='queued' if again else 'failed', error=f'attempt {J["attempts"]}: {type(e).__name__}: {str(e)[:400]}',
                finished_at=None if again else datetime.datetime.now(datetime.timezone.utc).isoformat())
        log(lead_id, 'crash', False, {'error': f'{type(e).__name__}: {str(e)[:400]}', 'requeued': again}, job_id)
        print(json.dumps({'job': job_id, 'lead': lead_id, 'status': 'queued' if again else 'failed', 'error': str(e)[:300]})); return 1
    finally: done.set()

def chain(J, times):
    job_id, lead_id = J['id'], J['lead_id']
    rows = api('/rest/v1/lead_engine_leads?select=id,name,niche,city,address,phone,website,source&id=eq.' + q(lead_id))
    if not rows: log(lead_id, 'lookup', False, {'error': 'lead not found'}, job_id); raise Final(f'lead {lead_id} not found in lead_engine_leads')
    L = rows[0]
    if is_california(L) and L.get('source') != 'client roster': log(lead_id, 'skip', False, {'error': 'California address'}, job_id); raise Final('skipped: California business (Utah first, California is out)')

    # 1. Fact sheet: read if missing or older than 30 days.
    t = time.time()
    fs = api('/rest/v1/radix_fact_sheets?select=status,read_at,reader_version,facts&lead_id=eq.' + q(lead_id))
    fresh = fs and fs[0]['read_at'] and datetime.datetime.fromisoformat(fs[0]['read_at'].replace('Z', '+00:00')) > \
        datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=FACT_MAX_AGE_DAYS)
    # a sheet from an older reader is read again (the reader gains new sources, like the Dec 20 social dig)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from reader.common import READER_VERSION
    fresh = fresh and (fs[0].get('reader_version') or '') >= READER_VERSION
    # a sheet nothing could be built from is never reused: queueing the lead again looks at the business again
    was = (fs[0].get('facts') or {}) if fs else {}
    fresh = fresh and fs[0]['status'] != 'blocked' and was.get('builder_ready') is not False and (was.get('brief') or (was.get('skip') or {}).get('skip'))
    if fresh and fs[0]['status'] in ('ok', 'no_own_site', 'dead'):
        log(lead_id, 'read', True, {'skipped': 'fact sheet is fresh', 'status': fs[0]['status']}, job_id)
    else:
        rc, out, err, sec = cmd(['python3', 'runner/read_site.py', lead_id])
        fs = api('/rest/v1/radix_fact_sheets?select=status,read_at,facts&lead_id=eq.' + q(lead_id))
        st = fs[0]['status'] if fs else None
        log(lead_id, 'read', st in ('ok', 'no_own_site'), {'rc': rc, 'status': st, 'seconds': sec, 'out': last_line(out or err)}, job_id)
        if not fs: raise Final(f'reader made no fact sheet: {last_line(err or out)}')
        if st == 'failed':
            # Site refused or broke the reader. Job 3's no-site path (fact sheet from the lead record) exists in read_site.py,
            # and the reader saves the lead-record facts on a failed read too, so the build carries on from those.
            reason = (fs[0].get('facts') or {}).get('error', '')[:160]
            log(lead_id, 'read_fallback', True, {'note': 'site read failed; building from the lead record only', 'reason': reason}, job_id)
    times['read'] = round(time.time() - t, 1)
    ff = fs[0].get('facts') or {}
    if not ff.get('brief') and not (ff.get('skip') or {}).get('skip'): raise RuntimeError('nobody could judge this business just now, so nothing was guessed')      # tried again later
    if str(ff.get('not_ready_reason') or '').startswith('they say'):   # closed, or not taking customers: not a lead, so it leaves the Leads list
        try:
            p = (api('/rest/v1/lead_engine_leads?select=profile&id=eq.' + q(lead_id)) or [{}])[0].get('profile') or {}
            api('/rest/v1/lead_engine_leads?id=eq.' + q(lead_id), 'PATCH', {'profile': {**p, 'closed': ff['not_ready_reason']}}, 'return=minimal')
        except Exception as e: log(lead_id, 'not_a_lead', False, {'error': str(e)[:160]}, job_id)
    if (ff.get('skip') or {}).get('skip'): raise Final(f"Not a Radix lead: {ff['skip'].get('reason')}. {(ff.get('chain') or {}).get('why') or ''}".strip())
    if ff.get('builder_ready') is False: raise Final('Not built: ' + str(ff.get('not_ready_reason') or 'nothing usable was found online'))

    # The look comes only from the designs Connor has picked. Decide once for this business which of them suit it.
    from design import references as REFS
    F = {**ff, 'lead': {**L, **{k: v for k, v in (ff.get('lead') or {}).items() if v}}}; t = time.time()
    try: design = REFS.plan(F)
    except REFS.NoPicks as e: log(lead_id, 'references', False, {'error': str(e)}, job_id); raise Final(str(e)[0].upper() + str(e)[1:])
    only = os.environ.get('RX_ONLY')
    if only in ('a', 'b') and not os.environ.get('RX_RESUME'):      # redoing one version: the other one keeps its page, so this one has to follow another design
        o = api(f"/rest/v1/radix_design_traces?select=ref_ids&lead_id=eq.{q(lead_id)}&version=eq.{'b' if only == 'a' else 'a'}") or []; o = str(o[0]['ref_ids'][0]) if o else ''
        m = api(f"/rest/v1/radix_design_traces?select=ref_ids&lead_id=eq.{q(lead_id)}&version=eq.{only}") or []; m = str(m[0]['ref_ids'][0]) if m else ''      # a redo is meant to look different from what it replaces
        rest = [x for x in design if x['id'] not in (o, m)] or [x for x in design if x['id'] != o]; pick, spare = rest[0], (rest[1:] or rest)[0]; design = [pick, pick, spare]
        try: api('/rest/v1/radix_design_picks?lead_id=eq.' + q(lead_id), 'PATCH', {'ref_ids': [o, pick['id']] if o else [pick['id']]}, 'return=minimal')
        except Exception as e: log(lead_id, 'references', False, {'error': str(e)[:160]}, job_id)
    times['design'] = round(time.time() - t, 1)
    log(lead_id, 'references', True, {'chosen': design}, job_id)

    # 2-3. Build a and b; check each; one rebuild with the problems passed along on a fail.
    bpath, b_stand = builder(); cpath, c_stand = checker()
    if b_stand or c_stand: log(lead_id, 'standins', True, {'builder': 'stand-in' if b_stand else 'real', 'checker': 'stand-in' if c_stand else 'real'}, job_id)
    work = tempfile.mkdtemp(prefix=f'rx{job_id}-'); passed = {}; problems_by_v = {}
    def version(v):      # RX_ONLY: redo just one of the two versions
        sid = site_id(L, v); f = os.path.join(work, sid + '.html'); problems = []; kept = None
        for attempt in (1, 2):      # the builder already judges and corrects its own work several times; a second try starts from what the inspector said
            set_job(job_id, status='building'); t = time.time()
            env = {'RX_SITE_ID': sid, 'RX_PLAN': json.dumps(design)}
            if problems: env['RX_PROBLEMS'] = json.dumps(problems)
            rc, out, err, sec = cmd(['python3', bpath, '--lead', lead_id, '--version', v, '--out', f], env=env)
            times[f'build_{v}{attempt}'] = sec
            if rc != 0 and kept: break
            if rc != 0 or not os.path.exists(f):
                problems = [f'builder failed: {last_line(err or out) or "exit " + str(rc)}']
                log(lead_id, f'build_{v}', False, {'attempt': attempt, 'rc': rc, 'seconds': sec, 'error': problems[0]}, job_id); continue
            log(lead_id, f'build_{v}', True, {'attempt': attempt, 'seconds': sec, 'bytes': os.path.getsize(f), 'site_id': sid}, job_id)
            set_job(job_id, status='checking')
            rc, out, err, sec = cmd(['python3', cpath, '--lead', lead_id, '--version', v, '--file', f], env={'RX_SITE_ID': sid, 'RX_ATTEMPT': str(attempt)})
            times[f'check_{v}{attempt}'] = sec
            try: verdict = json.loads((out.strip().splitlines() or ['{}'])[-1])
            except Exception: verdict = {'pass': False, 'score': 0, 'problems': [f'checker gave no JSON: {last_line(err or out)}']}
            ok = rc == 0 and verdict.get('pass') is True
            log(lead_id, f'check_{v}', ok, {'attempt': attempt, 'seconds': sec, 'score': verdict.get('score'), 'problems': verdict.get('problems', [])[:12]}, job_id)
            if ok:
                # Good enough to publish. If the inspector still sees something worth improving, one more try; the better page is kept.
                keep = f + f'.{attempt}'; shutil.copy(f, keep); shutil.copy(f + '.json', keep + '.json'); kept = (sid, keep, verdict.get('score') or 0)
                rid = re.search(r'<meta name="rx-ref" content="([^"]+)"', open(keep, encoding='utf-8').read())
                if rid and REFS.still_picked(rid.group(1)):      # live the moment it passes; it does not wait for its partner (step 4 below records it)
                    rc, out, err, sec = cmd(['python3', 'runner/publish.py', sid, keep, lead_id, v], timeout=300)
                    log(lead_id, f'live_{v}', rc == 0, {'seconds': sec, 'out': last_line(out or err)}, job_id)
                break
            if kept: break
            problems = verdict.get('problems') or ['checker failed with no reason']
        if kept:
            passed[v] = kept
        else: problems_by_v[v] = problems

    with concurrent.futures.ThreadPoolExecutor(2) as ex:      # both versions side by side, each from its own reference
        for v, x in [(v, ex.submit(version, v)) for v in (os.environ.get('RX_ONLY') or 'ab')]:
            try: x.result()
            except Exception as e:      # one version running out of time or breaking never takes the other one down
                problems_by_v[v] = [f'{type(e).__name__}: {str(e)[-200:]}']; log(lead_id, f'build_{v}', False, {'error': problems_by_v[v][0]}, job_id)

    # 4. Publish what passed; record links on the job and the lead's pipeline row.
    published = {}
    for v, (sid, f, score) in passed.items():
        rid = re.search(r'<meta name="rx-ref" content="([^"]+)"', open(f, encoding='utf-8').read())
        if not rid or not REFS.still_picked(rid.group(1)):      # turned off while this was building
            problems_by_v[v] = ['the design it was built from is no longer picked']; log(lead_id, f'publish_{v}', False, {'error': problems_by_v[v][0], 'reference': rid and rid.group(1)}, job_id); continue
        rc, out, err, sec = cmd(['python3', 'runner/publish.py', sid, f, lead_id, v], timeout=300)
        times[f'publish_{v}'] = sec
        url = 'https://radix-sites.vercel.app/' + sid
        log(lead_id, f'publish_{v}', rc == 0, {'seconds': sec, 'url': url, 'out': last_line(out or err)}, job_id)
        if rc == 0:
            published[v] = {'site_id': sid, 'url': url, 'score': score}
            try:      # the report behind this redesign: where every part of it came from
                tr = json.load(open(f + '.json'))['trace']
                api('/rest/v1/radix_design_traces?on_conflict=site_id', 'POST', {'site_id': sid, 'lead_id': lead_id, 'version': v, 'ref_ids': sorted({x['from']['id'] for x in tr['layers']}), 'trace': tr, 'built_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}, 'resolution=merge-duplicates,return=minimal')
                log(lead_id, f'trace_{v}', True, {'layers': len(tr['layers']), 'reference': tr['reference']['name']}, job_id)
            except Exception as e: log(lead_id, f'trace_{v}', False, {'error': str(e)[:300]}, job_id)
        else: problems_by_v[v] = [f'publish failed: {last_line(err or out)}']
    if published:
        for v in 'ab':      # a version that was not redone (or did not pass) keeps the page it already has live
            if v in published: continue
            old = api(f'/rest/v1/radix_build_jobs?select=site_{v},link_{v}&lead_id=eq.{q(lead_id)}&link_{v}=not.is.null&order=finished_at.desc&limit=1')
            if old: published[v] = {'site_id': old[0][f'site_{v}'], 'url': old[0][f'link_{v}'], 'score': None, 'kept': True}
        pipe = {'new_site_url': (published.get('a') or published.get('b'))['url'], 'built_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
        try:
            r = api('/rest/v1/radix_pipeline?lead_id=eq.' + q(lead_id), 'PATCH', pipe, 'return=representation')
            log(lead_id, 'pipeline', True, {'updated_rows': len(r or []), **({'note': 'lead has no pipeline row; links are on the job row'} if not r else {})}, job_id)
        except Exception as e: log(lead_id, 'pipeline', False, {'error': str(e)[:300]}, job_id)
        try:
            mark_desk_ready(lead_id, published, job_id)
        except Exception as e: log(lead_id, 'desk_ready', False, {'error': str(e)[:300]}, job_id)
    err = None
    if problems_by_v:
        err = '; '.join(f'version {v} failed: ' + ' | '.join(map(str, p))[:220] for v, p in problems_by_v.items())
    return {'published': published, 'error': err, 'standins': {'builder': b_stand, 'checker': c_stand}}

# ---------------- queue helpers ----------------
def queue_lead(lead_id):
    if builds_paused():
        print('builds paused; not queueing', lead_id); return None
    open_ = api(f'/rest/v1/radix_build_jobs?select=id,status&lead_id=eq.{q(lead_id)}&status=in.(queued,reading,building,checking)')
    if open_: return open_[0]['id']
    try: return api('/rest/v1/radix_build_jobs', 'POST', {'lead_id': lead_id}, 'return=representation')[0]['id']
    except RuntimeError: return api(f'/rest/v1/radix_build_jobs?select=id&lead_id=eq.{q(lead_id)}&status=in.(queued,reading,building,checking)')[0]['id']

def mark_desk_ready(lead_id, published, job_id):
    """A finished build moves the desk record to Ready. Older radix_pipeline rows stay as they are."""
    rows = api('/rest/v1/radix_app_state?select=lead_id,place,day,deal,at&lead_id=eq.' + q(lead_id)) or []
    if not rows or rows[0].get('place') not in ('queued', 'inbuild'):
        log(lead_id, 'desk_ready', True, {'skipped': 'not in build', 'place': rows[0].get('place') if rows else None}, job_id)
        return
    row = rows[0]
    deal = dict(row.get('deal') or {})
    deal['stage'] = 'build'
    deal['step'] = 'ready'
    deal['builtAt'] = int(time.time() * 1000)
    for key, style in (('a', 'slate'), ('b', 'warm')):
        got = published.get(key)
        if got: deal['v' + key.upper()] = {'style': style, 'url': got['url'], 'site': got['site_id'], 'real': True}
    at = max(int(row.get('at') or 0) + 1, int(time.time() * 1000))
    taken = api('/rest/v1/rpc/radix_app_put', 'POST', {'rows': [{'lead_id': lead_id, 'place': 'ready', 'day': row.get('day'), 'deal': deal, 'at': at, 'device': 'runner'}]})
    log(lead_id, 'desk_ready', True, {'taken': len(taken or []), 'place': 'ready'}, job_id)

def builds_paused():
    rows = api('/rest/v1/radix_settings?select=value&key=eq.builds_paused') or []
    if not rows: return True
    v = rows[0].get('value')
    return not (v is False or (isinstance(v, dict) and v.get('paused') is False))

def plan(n):
    if builds_paused():
        print('[]'); sys.stderr.write('builds paused; no jobs taken\n'); return
    rec = api('/rest/v1/rpc/radix_requeue_stuck', 'POST', {'stale_minutes': 30}) or []
    for r in rec: log(r['lead_id'], 'stuck_recovered', r['new_status'] == 'queued', {'new_status': r['new_status']}, r['job_id'])
    ids = [r['id'] for r in api(f'/rest/v1/radix_build_jobs?select=id&status=eq.queued&order=requested_at.asc&limit={int(n)}') or []]
    print(json.dumps(ids)); sys.stderr.write(f'recovered {len(rec)} stuck, {len(ids)} queued picked\n')

def summary(day=None):
    MT = datetime.timezone(datetime.timedelta(hours=-7))   # Mountain Standard Time; summaries run in winter-safe UTC-7 days
    d = datetime.date.fromisoformat(day) if day else (datetime.datetime.now(MT) - datetime.timedelta(days=1)).date()
    a = datetime.datetime.combine(d, datetime.time(), MT).astimezone(datetime.timezone.utc); b = a + datetime.timedelta(days=1)
    rng = f'&requested_at=gte.{q(a.isoformat())}&requested_at=lt.{q(b.isoformat())}'
    rows = api('/rest/v1/radix_build_jobs?select=status,started_at,finished_at' + rng) or []
    fin = [r for r in rows if r['status'] in ('published', 'failed')]
    secs = [(datetime.datetime.fromisoformat(r['finished_at']) - datetime.datetime.fromisoformat(r['started_at'])).total_seconds()
            for r in fin if r['finished_at'] and r['started_at']]
    still = api('/rest/v1/radix_build_jobs?select=id&status=eq.queued') or []
    s = {'day': d.isoformat(), 'requested': len(rows), 'published': sum(r['status'] == 'published' for r in rows),
         'failed': sum(r['status'] == 'failed' for r in rows), 'still_open': sum(r['status'] not in ('published', 'failed') for r in rows),
         'queued_now': len(still), 'avg_seconds': round(sum(secs) / len(secs), 1) if secs else None}
    api('/rest/v1/radix_build_log', 'POST', {'lead_id': None, 'job': 'runner', 'step': 'daily_summary', 'ok': True, 'detail': s}, 'return=minimal')
    print(json.dumps(s))

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--job']: sys.exit(run_job(int(a[1])))
    if a[:1] == ['--lead']:
        job = queue_lead(a[1])
        sys.exit(0 if job is None else run_job(job))
    if a[:1] == ['--plan']: plan(a[1] if len(a) > 1 else 20); sys.exit(0)
    if a[:1] == ['--summary']: summary(a[1] if len(a) > 1 else None); sys.exit(0)
    print(__doc__); sys.exit(2)
