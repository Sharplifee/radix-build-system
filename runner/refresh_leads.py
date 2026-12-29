#!/usr/bin/env python3
"""Rebuild the stored Radix lead list. The desk reads this file and does not rebuild on open.
Needs SUPABASE_URL and SUPABASE_SERVICE_KEY. Writes lead-engine/radix-app/leads-cache.json."""
import json, os, re, time, urllib.request

U = os.environ['SUPABASE_URL'].rstrip('/')
K = os.environ['SUPABASE_SERVICE_KEY']
H = {'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json'}
HARD = re.compile(r'Website broken|Site disabled|Parked|Not built for phones|Old site builder|Not secure|Stale|Social page only|Booking page only|free web address', re.I)

def api(path):
    req = urllib.request.Request(U + path, headers=H)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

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
    return {k: v for k, v in o.items() if v is not None}

def main():
    rows, drop, off = [], [], 0
    cols = 'id,name,niche,city,address,phone,website,rating,reviews,tier,score,site_kind,presence,alive,angle,signals,choke_points,pressure,social,profile,vision,updated_at'
    while off < 50000:
        page = api(f'/rest/v1/lead_engine_leads?select={cols}&order=id&limit=500&offset={off}')
        rows.extend(app_lead(x) for x in page if target(x))
        drop.extend(x['id'] for x in page if modern(x) or (x.get('profile') or {}).get('closed'))
        if len(page) < 500: break
        off += 500
    cache = {'at': int(time.time() * 1000), 'rows': rows, 'drop': drop}
    body = json.dumps(cache).encode()
    req = urllib.request.Request(U + '/storage/v1/object/lead-engine/radix-app/leads-cache.json', data=body, method='POST',
                                 headers={**H, 'Content-Type': 'application/json', 'x-upsert': 'true'})
    with urllib.request.urlopen(req, timeout=120) as r:
        print('stored', r.status, 'leads', len(rows), 'drop', len(drop))

if __name__ == '__main__':
    main()
