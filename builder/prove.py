#!/usr/bin/env python3
"""Proof run for the builder: builds version a and b for each lead, times each page, then opens every page
at PC and phone size in light and dark (test_pages.py). Writes a summary JSON.
Usage: prove.py <work_dir> <lead_id> [<lead_id> ...]   (work_dir is outside the repo)"""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
work = sys.argv[1]; leads = sys.argv[2:]
os.makedirs(os.path.join(work, 'pages'), exist_ok=True)
rows = []; files = []
for lead in leads:
    for v in 'ab':
        out = os.path.join(work, 'pages', f'{lead}-{v}.html'); t = time.time()
        r = subprocess.run([sys.executable, os.path.join(HERE, 'build.py'), '--lead', lead, '--version', v, '--out', out], capture_output=True, text=True)
        row = {'lead': lead, 'version': v, 'ok': r.returncode == 0, 'seconds': round(time.time() - t, 1), 'say': (r.stdout or r.stderr).strip()[-300:]}
        rows.append(row); print(json.dumps(row), flush=True)
        if r.returncode == 0: files.append(out)
t = subprocess.run([sys.executable, os.path.join(HERE, 'test_pages.py'), os.path.join(work, 'shots')] + files, capture_output=True, text=True)
tests = [json.loads(l) for l in t.stdout.splitlines() if l.startswith('{')]
secs = [r['seconds'] for r in rows if r['ok']]
summary = {'built': len(files), 'failed': len(rows) - len(files), 'tests_passed': sum(x['pass'] for x in tests), 'tests': len(tests),
           'seconds_avg': round(sum(secs) / len(secs), 1) if secs else None, 'seconds_max': max(secs) if secs else None, 'builds': rows, 'page_tests': tests}
json.dump(summary, open(os.path.join(work, 'summary.json'), 'w'), indent=1)
print(json.dumps({k: v for k, v in summary.items() if k not in ('builds', 'page_tests')}))
for x in tests:
    if not x['pass']: print('PROBLEMS', x['file'], x['problems'][:6])
