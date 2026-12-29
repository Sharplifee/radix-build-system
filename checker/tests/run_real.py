#!/usr/bin/env python3
"""Job 6 proof run on real leads: build version a and b for each lead, check both, print a table.
Uses builder/build.py when it exists, otherwise the runner's marked stand-in (runner/standins/build.py).
Usage: python3 checker/tests/run_real.py <lead_id> [<lead_id> ...] [--no-save] [--out DIR]
Needs SUPABASE_URL and SUPABASE_SERVICE_KEY."""
import json, os, subprocess, sys, time, urllib.parse, urllib.request
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'checker'))
from check import Supa, site_id_for  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith('--')]
save = '--no-save' not in sys.argv
out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else '/tmp/rx-check'
if '--out' in sys.argv: args.remove(out)
os.makedirs(out, exist_ok=True)
builder = os.path.join(ROOT, 'builder', 'build.py')
standin = not os.path.exists(builder)
S = Supa(); rows = []
paused = (S.get('/rest/v1/radix_settings?select=value&key=eq.builds_paused') or [{}])[0].get('value')
if not (paused is False or (isinstance(paused, dict) and paused.get('paused') is False)):
    sys.exit('builds paused; checker proof run builds nothing')
for lead_id in args:
    L = (S.get('/rest/v1/lead_engine_leads?select=id,name&id=eq.' + urllib.parse.quote(lead_id, safe='')) or [None])[0]
    if not L: print(lead_id, 'not found'); continue
    for v in ('a', 'b'):
        sid = site_id_for(L, v); f = os.path.join(out, sid + '.html')
        t = time.time(); b = subprocess.run(['python3', builder, '--lead', lead_id, '--version', v, '--out', f], cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'RX_SITE_ID': sid})
        bs = round(time.time() - t, 1)
        if b.returncode:
            rows.append({'lead': lead_id, 'name': L['name'], 'v': v, 'built': False, 'why': (b.stderr or b.stdout).strip().splitlines()[-1:]}); continue
        cmd = ['python3', 'checker/check.py', '--lead', lead_id, '--version', v, '--file', f, '--keep', out] + ([] if save else ['--no-save'])
        t = time.time(); c = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'RX_SITE_ID': sid})
        try: verdict = json.loads(c.stdout.strip().splitlines()[-1])
        except Exception: verdict = {'pass': None, 'problems': [(c.stderr or c.stdout)[-300:]]}
        rows.append({'lead': lead_id, 'name': L['name'], 'v': v, 'site_id': sid, 'exit': c.returncode, 'pass': verdict.get('pass'), 'score': verdict.get('score'),
                     'seconds': round(time.time() - t, 1), 'build_seconds': bs, 'problems': verdict.get('problems', [])})
        r = rows[-1]; print(f"{r['name'][:34]:34} {v} pass={r['pass']} score={r['score']} exit={r['exit']} {r['seconds']}s  {'; '.join(r['problems'][:3])[:220]}", flush=True)
json.dump({'builder': 'stand-in' if standin else 'builder/build.py', 'rows': rows}, open(os.path.join(out, 'summary.json'), 'w'), indent=1)
print('builder used:', 'runner stand-in' if standin else 'builder/build.py', '| summary at', os.path.join(out, 'summary.json'))
