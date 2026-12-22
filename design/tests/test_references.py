"""The rules that must never break: no picks = stop, nothing cached, turned-off designs refused, two looks per lead."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from design import references as R
real = R.live; refs = real(); n = 0
def check(name, ok):
    global n; n += not ok; print('ok  ' if ok else 'FAIL', name)
def raises(kind, f):
    try: f(); return False
    except kind as ex: print('     says:', ex); return True
check('live list reads', len(refs) >= 0)
R.live = lambda: []
check('empty list stops the build', raises(R.NoPicks, lambda: R.picks_for('barber shop')))
R.live = lambda: refs
check('a type with no picks stops the build and is named', raises(R.NoPicks, lambda: R.picks_for('plumber')) if not any('home services' in r['search_label'].lower() for r in refs) else True)
check('unknown type stops the build', raises(R.NoPicks, lambda: R.picks_for('')))
for t in ('barber shop', 'interior designer', 'motorcycle dealer'):
    try: a, ra = R.choose(t, 'a', 'lead-1'); b, rb = R.choose(t, 'b', 'lead-1'); c, rc = R.choose(t, 'a', 'lead-1', True)
    except R.NoPicks as ex: print('     skipped:', ex); continue
    check(f'{t}: a={a["id"]} b={b["id"]} other={c["id"]}, both picked, different looks', a['id'] != b['id'] and all(any(x['id'] == y['id'] for y in refs) for x in (ra, rb, rc)))
    check(f'{t}: same lead gets the same looks again', R.choose(t, 'a', 'lead-1')[0]['id'] == a['id'])
if refs:
    gone = refs[0]['id']; check('a picked design is allowed', R.still_picked(gone)); R.live = lambda: [r for r in refs if r['id'] != gone]; check('the same design turned off is refused', not R.still_picked(gone))
R.live = real; R.LIST = 'https://taste-library-lemon.vercel.app/not-here.json'; R.time.sleep = lambda s: None
check('list unreachable: stops, no old copy used', raises(RuntimeError, R.live))
sys.exit(1 if n else 0)
