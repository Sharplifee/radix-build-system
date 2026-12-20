#!/usr/bin/env python3
"""Put the current tracker/tracker.js into every published site (or the ones named), so changes to the tracker
reach sites that were built before them. Usage: refresh_tracker.py [site_id ...]"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(__file__))
import common as C
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRK = open(os.path.join(ROOT, 'tracker', 'tracker.js'), encoding='utf-8').read().replace('</', '<\\/')
ids = sys.argv[1:] or [r['site_id'] for r in C.select('radix_sites', 'select=site_id&order=site_id')]
SCRIPT = re.compile(r'(<script\b[^>]*\bdata-site="[^"]*"[^>]*>)(.*?)(</script>)', re.S)
done = skipped = 0
for sid in ids:
    try:
        html = C.download('radix-sites', sid + '.html', public=True).decode('utf-8')
    except Exception as e:
        print(sid, 'not found', str(e)[:80]); skipped += 1; continue
    m = [x for x in SCRIPT.finditer(html) if '__rxTrack' in x.group(2)]
    if not m: print(sid, 'no tracker in page'); skipped += 1; continue
    x = m[0]
    if x.group(2).strip() == TRK.strip(): print(sid, 'already current'); continue
    new = html[:x.start(2)] + TRK + html[x.end(2):]
    C.upload('radix-sites', sid + '.html', new.encode('utf-8'), 'text/html; charset=utf-8')
    C.log('refresh_tracker', None, True, {'site': sid}); done += 1; print(sid, 'updated')
print(json.dumps({'updated': done, 'skipped': skipped, 'total': len(ids)}))
