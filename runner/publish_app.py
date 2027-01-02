#!/usr/bin/env python3
"""Publish the Radix app. Usage: publish_app.py [projects...]   Source: app/main (put together by build_app.py).
The iPhone app shows radix-mockup.
Saves the live page first, deploys the page with the stored lead list beside it, then checks that the live pages match.
Needs VERCEL_TOKEN, SUPABASE_URL, SUPABASE_SERVICE_KEY."""
import base64, hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_app import build
# Connor put the previous app back on mockup, review and desk (Jan 1 2027, 10:17 PM). This page goes to radix-v3 only until he says otherwise.
TARGETS = sys.argv[1:] or ['radix-v3']
T = 'teamId=team_q46WuBLlBmUi7goBwmqTPZpI'
VH = {'Authorization': 'Bearer ' + os.environ['VERCEL_TOKEN'], 'Content-Type': 'application/json'}
U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
md5 = lambda b: hashlib.md5(b).hexdigest()

def get(url, data=None, headers=None, timeout=90):
    for n in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(url, data=data, headers={'User-Agent': 'Mozilla/5.0 (radix-publisher)', **(headers or {})}), timeout=timeout).read()
        except Exception as e:
            if n == 4: raise
            print('trying again:', url.split('?')[0], str(e)[:100], flush=True); time.sleep(5 * (n + 1))

def live(name): return get(f'https://{name}.vercel.app/?x={time.time()}', headers={'Cache-Control': 'no-cache'})

def vercel(path, body=None, method=None):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com' + path, method=method or ('POST' if body else 'GET'), data=json.dumps(body).encode() if body is not None else None, headers=VH), timeout=240).read() or b'{}')
    except urllib.error.HTTPError as e: return {'_err': e.code, '_body': e.read().decode()[:300]}

def main():
    page = build().encode()
    js = re.findall(r'<script>(.*?)</script>', page.decode(), re.S); open('/tmp/app.js', 'w', encoding='utf-8').write('\n;\n'.join(js))
    subprocess.run(['node', '--check', '/tmp/app.js'], check=True)
    if re.search(rb'service_role|sb_secret_|eyJhbGciOi', page): sys.exit('a key is in the page; nothing was published')
    leads = get(U + '/functions/v1/radix-app', json.dumps({'action': 'leads'}).encode(), {'content-type': 'application/json'})
    n = len(json.loads(leads).get('leads') or [])
    if n < 2500: sys.exit(f'only {n} leads came back; nothing was published')
    print('page', len(page), md5(page), '| leads', n)
    stamp = time.strftime('%Y%m%d-%H%M', time.gmtime())
    for name in TARGETS:
        was = live(name)
        if md5(was) == md5(page): print(name, 'already has this page'); continue
        r = urllib.request.urlopen(urllib.request.Request(f'{U}/storage/v1/object/lead-engine/deploy/{name}-live.backup-{stamp}utc.html', data=was, method='POST', headers={'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'text/html', 'x-upsert': 'true'}), timeout=240)
        print(name, 'old page saved', r.status, len(was))
    b64 = lambda b: base64.b64encode(b).decode(); ids = []
    for name in TARGETS:
        d = vercel(f'/v13/deployments?{T}&skipAutoDetectionConfirmation=1', {'name': name, 'target': 'production', 'projectSettings': {'framework': None}, 'files': [{'file': 'index.html', 'data': b64(page), 'encoding': 'base64'}, {'file': 'leads.json', 'data': b64(leads), 'encoding': 'base64'}]})
        if d.get('_err'): sys.exit(f'{name} was not published: {d}')
        ids.append((name, d['id']))
    for name, did in ids:
        for _ in range(60):
            s = vercel(f'/v13/deployments/{did}?{T}').get('readyState')
            if s in ('READY', 'ERROR', 'CANCELED'): break
            time.sleep(4)
        if s != 'READY': sys.exit(f'{name} did not go live: {s}')
    # A link that was once rolled back keeps showing the old page until the new one is put forward by name.
    time.sleep(5)
    for name, did in ids:
        if md5(live(name)) == md5(page): continue
        pid = vercel(f'/v9/projects/{name}?{T}').get('id')
        print(name, 'was held on an older page; putting the new one forward', vercel(f'/v10/projects/{pid}/promote/{did}?{T}', {}, 'POST'))
    left = list(TARGETS)
    for wait in (4, 8, 15, 20, 30):
        time.sleep(wait); left = [x for x in left if md5(live(x)) != md5(page)]
        if not left: break
    for name in TARGETS: print(name, 'NOT showing the new page' if name in left else 'live and matches')
    sys.exit(1 if left else 0)

if __name__ == '__main__': main()
