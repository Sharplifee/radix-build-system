#!/usr/bin/env python3
"""Runs the inspector on pages that are already published. Saves nothing. Usage: inspect_live.py <lead_id> [...]"""
import json, os, subprocess, sys, tempfile, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from reader.common import api
for lead in sys.argv[1:]:
    for r in api(f'/rest/v1/radix_sites?select=*&lead_id=eq.{lead}') or []:
        sid = r.get('site_id') or r.get('id') or r.get('slug'); v = str(sid)[-1]
        try: h = urllib.request.urlopen(urllib.request.Request(f'https://radix-sites.vercel.app/{sid}', headers={'User-Agent': 'Mozilla/5.0 HeadlessChrome radix-check'}), timeout=30).read()
        except Exception as ex: print('COULD NOT OPEN', sid, ex); continue
        f = os.path.join(tempfile.mkdtemp(), 'p.html'); open(f, 'wb').write(h)
        p = subprocess.run(['python3', 'checker/check.py', '--lead', lead, '--version', v, '--file', f, '--no-save', '--site-id', sid, '--keep', os.path.dirname(f)], cwd=ROOT, capture_output=True, text=True)
        rep = json.load(open(os.path.join(os.path.dirname(f), f'{sid}-report.json'))) if os.path.exists(os.path.join(os.path.dirname(f), f'{sid}-report.json')) else {}
        print('INSPECT', sid, (p.stdout.strip().splitlines() or [p.stderr[-300:]])[-1][:900]); print('   PURPOSE', json.dumps((rep.get('checks') or {}).get('purpose', {}).get('answers')))
