#!/usr/bin/env python3
"""STAND-IN BUILDER (job 2). Replaced automatically when builder/build.py exists. See README.md here.
Usage: build.py --lead <lead_id> --version a|b --out <file.html>   (site id comes from RX_SITE_ID, set by the runner)"""
import os, sys, re, json, argparse, subprocess, tempfile, urllib.request, urllib.parse
p = argparse.ArgumentParser(); p.add_argument('--lead', required=True); p.add_argument('--version', choices=['a', 'b'], required=True); p.add_argument('--out', required=True)
A = p.parse_args()
U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
def get(path):
    return json.loads(urllib.request.urlopen(urllib.request.Request(U + path, headers={'apikey': K, 'Authorization': 'Bearer ' + K}), timeout=60).read())
rows = get('/rest/v1/radix_fact_sheets?select=status,facts&lead_id=eq.' + urllib.parse.quote(A.lead, safe=''))
if not rows: print('no fact sheet for this lead', file=sys.stderr); sys.exit(3)
F = rows[0]['facts'] or {}; L = F.get('lead') or {}
name = F.get('site_name') or L.get('name')
if not name: print('fact sheet has no business name', file=sys.stderr); sys.exit(3)
def fmt_phone(d):
    d = re.sub(r'\D', '', d or '')[-10:]
    return f'({d[:3]}) {d[3:6]}-{d[6:]}' if len(d) == 10 else None
phone = fmt_phone((F.get('phones') or [None])[0]) or fmt_phone(L.get('phone'))
def hexcol(c):
    m = re.match(r'rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?', c or '')
    if not m or (m.group(4) and float(m.group(4)) < .5): return None
    r, g, b = map(int, m.groups()[:3])
    if max(r, g, b) - min(r, g, b) < 30: return None         # skip greys, white, black
    return '#%02x%02x%02x' % (r, g, b)
brand = F.get('brand') or {}
accents = [c for c in [hexcol(x.get('bg')) for x in brand.get('buttons') or []] + [hexcol(brand.get('linkColor'))] if c]
acc = (accents[0] if accents else '#2f6bff') if A.version == 'a' else (accents[1] if len(accents) > 1 else '#0f766e')
what = ' '.join(x for x in [(L.get('niche') or '').strip().capitalize(), ('in ' + L['city']) if L.get('city') else ''] if x)
links = {k: v for k, v in (F.get('social') or {}).items() if isinstance(v, str) and v.startswith('http')}
if (L.get('website') or '').startswith('http') and F.get('status') != 'failed': links.setdefault('current site', L['website'])
sheet = {'site_id': os.environ.get('RX_SITE_ID') or f'standin-{A.version}', 'name': name, 'headline': name,
         'tagline': (F.get('description') or what or '')[:220], 'about': F.get('description') or '',
         'phone': phone, 'email': (F.get('emails') or [None])[0], 'address': L.get('address'),
         'hours': [[h, ''] for h in (F.get('hours_found') or [])[:7]], 'links': links,
         'cta_label': 'Call now' if phone else 'Get in touch', 'brand': {'accent': acc}, 'services': []}
tmp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(sheet, tmp); tmp.close()
r = subprocess.run(['python3', os.path.join(os.path.dirname(__file__), '..', '..', 'template', 'make_site.py'), tmp.name, A.out], capture_output=True, text=True)
if r.returncode: print('template failed: ' + (r.stderr.strip().splitlines() or ['?'])[-1], file=sys.stderr); sys.exit(4)
# The template always writes phone/email links; drop any that came out empty (missing fact = leave it out).
h = open(A.out, encoding='utf-8').read()
h = re.sub(r'<a data-track="(?:phone|email)" href="(?:tel|mailto):">\s*</a>(?:<br>)?', '', h)
h = re.sub(r'<p>(?:<br>)+', '<p>', h)
open(A.out, 'w', encoding='utf-8').write(h)
print(r.stdout.strip())
