#!/usr/bin/env python3
"""Puts a built page on the phone app, review and desk together. Usage: publish.py page.html   (needs VERCEL_TOKEN)
Saves what is live first, moves a held link forward by name, and checks that all three serve exactly this page."""
import base64, hashlib, json, os, sys, time, urllib.error, urllib.request
T = 'teamId=team_q46WuBLlBmUi7goBwmqTPZpI'; H = {'Authorization': 'Bearer ' + os.environ['VERCEL_TOKEN'], 'Content-Type': 'application/json'}
P = {'radix-mockup': 'prj_f3F4RDbyOAnoPnusNoSHftP9Myqv', 'radix-review': 'prj_6PanrrQyzZPsB9PTUm9HHijT4N0P', 'radix-desk': 'prj_6AKfSmK1I0O5tDo2mtp93WWXBdLF'}
def v(p, m='GET', b=None):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com' + p, method=m, headers=H, data=json.dumps(b).encode() if b is not None else None), timeout=240).read() or b'{}')
    except urllib.error.HTTPError as e: return {'_err': e.code, 'b': e.read().decode()[:200]}
live = lambda n: urllib.request.urlopen(urllib.request.Request(f'https://{n}.vercel.app/?x={time.time()}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
pg = open(sys.argv[1], 'rb').read(); want = hashlib.md5(pg).hexdigest()
assert len(pg) > 1_500_000 and b'#/app/' in pg and b'__RX_BUILD' in pg and b'/*rxline*/' in pg, 'not a finished app page'
was = live('radix-mockup'); bk = f"/tmp/radix-live-{time.strftime('%Y%m%d-%H%M')}.html"; open(bk, 'wb').write(was); print('live page saved', bk, hashlib.md5(was).hexdigest())
ids = {}
for n in P:
    d = v(f'/v13/deployments?{T}&skipAutoDetectionConfirmation=1', 'POST', {'name': n, 'target': 'production', 'projectSettings': {'framework': None}, 'files': [{'file': 'index.html', 'data': base64.b64encode(pg).decode(), 'encoding': 'base64'}]})
    if d.get('_err'): sys.exit(f'{n}: {d}')
    ids[n] = d['id']
for n, i in ids.items():
    for _ in range(60):
        s = v(f'/v13/deployments/{i}?{T}').get('readyState')
        if s in ('READY', 'ERROR', 'CANCELED'): break
        time.sleep(3)
    if s != 'READY': sys.exit(f'{n} {s}')
    v(f'/v10/projects/{P[n]}/promote/{i}?{T}', 'POST', {})
for _ in range(15):
    time.sleep(5); r = {n: hashlib.md5(live(n)).hexdigest() == want for n in P}
    if all(r.values()): break
print(r, ids); sys.exit(0 if all(r.values()) else 1)
