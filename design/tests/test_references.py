"""The rules that must never break: only live picks, judged per business, nothing cached, no fallback."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from design import references as R
real = R.live; refs = real(); n = 0
def check(name, ok):
    global n; n += not ok; print('ok  ' if ok else 'FAIL', name)
def raises(kind, f):
    try: f(); return False
    except kind as ex: print('     says:', ex); return True
F = {'lead': {'name': 'Sample Plumbing', 'niche': 'plumber', 'city': 'Orem'}, 'business': {'rating': 4.8, 'reviews': 90}, 'about_text': ['We are a family plumbing company fixing leaks, drains and water heaters since 1998.'], 'images': [], 'pages': []}
R.live = lambda: []; check('empty list stops the build', raises(R.NoPicks, lambda: R.plan(F))); R.live = lambda: refs
if refs:
    try:
        p = R.plan(F); print('     plumber:', [(x['id'], x['fit'], x['why']) for x in p]); check('chosen designs are all live picks', all(any(str(r['id']) == x['id'] for r in refs) for x in p))
        a, ra, _ = R.choose(F, 'a', ready=p); b, rb, _ = R.choose(F, 'b', ready=p); check(f"two different looks: {a['id']} / {b['id']}", a['id'] != b['id'])
        gone = p[0]['id']; R.live = lambda: [r for r in refs if str(r['id']) != gone]
        check('a design turned off is refused', not R.still_picked(gone))
        try: check('a plan holding a design turned off is thrown away', str(R.choose(F, 'a', ready=p)[1]['id']) != gone)
        except R.NoPicks as ex: print('     ', ex)
    except R.NoPicks as ex: print('     nothing suits:', ex)
R.live = lambda: refs; real_notes = R.notes
if refs:      # a part he blocked never reaches a page: every pick's photo layout and lettering is blocked except one
    keep = str(refs[0]['id']); R.notes = lambda: {str(r['id']): {'photos': 'avoid', 'headline': 'avoid'} for r in refs if str(r['id']) != keep}
    try:
        p = R.plan(F); good = True
        for v in 'ab':
            st, ref, x = R.choose(F, v, ready=p); src = R.study(next(r for r in refs if str(r['id']) == keep))
            good &= st['rec']['headline_font'] == src['headline_font'] and (str(ref['id']) == keep or set(x['borrow'].values()) == {keep}); print('     ', v, 'design', ref['id'], 'borrows', x['borrow'])
        check('blocked parts are taken from another pick instead', good)
    except R.NoPicks as ex: print('     nothing suits:', ex)
    R.notes = real_notes
R.live = real; R.LIST = 'https://taste-library-lemon.vercel.app/not-here.json'; R.time.sleep = lambda s: None
check('list unreachable: stops, no old copy used', raises(RuntimeError, R.live))
sys.exit(1 if n else 0)
