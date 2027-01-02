#!/usr/bin/env python3
"""Rebuild the stored Radix lead list. The desk reads this file and does not rebuild on open.
Needs SUPABASE_URL and SUPABASE_SERVICE_KEY. Writes lead-engine/radix-app/leads-cache.json."""
import json, os, re, time, urllib.parse, urllib.request

U = os.environ['SUPABASE_URL'].rstrip('/')
K = os.environ['SUPABASE_SERVICE_KEY']
H = {'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json'}
HARD = re.compile(r'Website broken|Site disabled|Parked|Not built for phones|Old site builder|Not secure|Stale|Social page only|Booking page only|free web address', re.I)

def api(path):
    """One read. The database is shared and has busy spells, so a slow or refused read waits and tries again."""
    for n in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(U + path, headers=H), timeout=90) as r: return json.loads(r.read())
        except Exception as ex:
            if n == 5 or getattr(ex, 'code', 500) in (400, 401, 403, 404): raise
            print('busy, trying again:', str(ex)[:80], flush=True); time.sleep(10 * (n + 1))

def california(addr):
    return bool(addr and re.search(r'(,\s*CA\b(\s+\d{5})?|California)', addr))

def modern(r):
    v = (r.get('vision') or {})
    return r.get('site_kind') == 'ok' and (v.get('v') == 'skip' or v.get('size') == 'large')

def target(r):
    pr = r.get('profile') or {}
    res = ((pr.get('verified') or {}).get('result') or '')
    if re.search(r'Nothing found - not on Google Maps', res, re.I): return False
    if r.get('alive') == 'dormant': return False
    if california(r.get('address')): return False
    if pr.get('chain') or pr.get('skip') or pr.get('closed'): return False
    if r.get('site_kind') in ('none', 'dead', 'social', 'down', 'starter'): return True
    if r.get('site_kind') != 'ok' or modern(r): return False
    v = (r.get('vision') or {}).get('v')
    if v in ('redesign', 'maybe'): return True
    sig = r.get('signals') or []
    return any(HARD.search(x[0] if isinstance(x, list) else str(x)) for x in sig)

def pick(v):
    if not v: return None
    if isinstance(v, str): return v
    if isinstance(v, dict): return v.get('u') or v.get('url') or v.get('f')
    return None

def app_lead(r):
    pr, so = r.get('profile') or {}, r.get('social') or {}
    sig = r.get('signals') or []
    lk = {}
    for k, v in so.items():
        u = pick(v)
        if u and str(u).startswith('http'): lk[k] = u
    emails = pr.get('emails') or ((pr.get('card') or {}).get('emails') or [])
    o = {'id': r['id'], 'name': r.get('name'), 'niche': r.get('niche') or '', 'city': r.get('city') or '',
         'phone': r.get('phone') or None, 'web': r.get('website') or None,
         'rating': float(r['rating']) if r.get('rating') is not None else None, 'rev': r.get('reviews') or 0,
         'tier': r.get('tier') or 'C', 'score': r.get('score') or 0, 'sk': r.get('site_kind') or 'none',
         'pres': r.get('presence') or None, 'alive': r.get('alive') or None, 'angle': r.get('angle') or '',
         'found': pr.get('found') or '',
         'why': '; '.join((x[0] if isinstance(x, list) else str(x)) for x in sig if x) or None,
         'choke': '; '.join(r.get('choke_points') or []) or None, 'press': '; '.join(r.get('pressure') or []) or None,
         'ab': pr.get('about')[:220] if isinstance(pr.get('about'), str) else None,
         'upd': r.get('updated_at'), 'inpipe': False, 'live': 1}
    if r.get('site_kind') == 'ok' and (r.get('vision') or {}).get('v'): o['vd'] = r['vision']['v']
    if lk: o['lk'] = lk
    if emails: o['email'] = emails[0]; o['emails'] = emails[:5]
    if isinstance(pr.get('owner'), str) and pr['owner']: o['owner'] = pr['owner']
    return {k: v for k, v in o.items() if v is not None}

def main():
    rows, drop, last, seen = [], [], '', 0
    cols = 'id,name,niche,city,address,phone,website,rating,reviews,tier,score,site_kind,presence,alive,angle,signals,choke_points,pressure,social,profile,vision,updated_at'
    while seen < 50000:      # each page carries on from the last id, so no page has to count past the ones before it
        page = api(f'/rest/v1/lead_engine_leads?select={cols}&order=id&limit=200' + ('&id=gt.' + urllib.parse.quote(last, safe='') if last else ''))
        rows.extend(app_lead(x) for x in page if target(x))
        drop.extend(x['id'] for x in page if modern(x) or (x.get('profile') or {}).get('closed'))
        if not page: break
        seen += len(page); last = page[-1]['id']
    if len(rows) < 2500: raise SystemExit(f'only {len(rows)} leads came back, so the stored list was left as it was')
    cache = {'at': int(time.time() * 1000), 'rows': rows, 'drop': drop}
    body = json.dumps(cache).encode()
    req = urllib.request.Request(U + '/storage/v1/object/lead-engine/radix-app/leads-cache.json', data=body, method='POST',
                                 headers={**H, 'Content-Type': 'application/json', 'x-upsert': 'true'})
    for n in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r: print('stored', r.status, 'leads', len(rows), 'drop', len(drop)); return
        except Exception as ex:
            if n == 4: raise
            print('busy, saving again:', str(ex)[:80], flush=True); time.sleep(10 * (n + 1))

if __name__ == '__main__':
    main()
