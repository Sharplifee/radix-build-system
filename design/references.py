#!/usr/bin/env python3
"""Where every Radix page gets its look: the designs Connor has picked, read live, every time.

Connor, Dec 22 2026: https://taste-library-lemon.vercel.app/references.json is the only source. It is read fresh for every
build and never kept; a design he turns off stops being used at once. Nothing else in the Library is a reference. When there
is no pick for a kind of business the build stops and says so. There is no fallback style anywhere in this repo.

  live()                      the picks right now (raises if the list can't be read; never uses an old copy)
  choose(btype, version, seed, other) -> (style, reference)   raises NoPicks when that kind of business has none
  still_picked(ref_id)        asked again by the checker and just before publishing

Two things are remembered, and neither is the list: how a design is built (radix_reference_studies, keyed to its screenshot)
and which Library label a kind of business belongs under (radix_reference_matches).

  python3 design/references.py --study      study any pick not studied yet
  python3 design/references.py --coverage   which kinds of business have picks and which still need them
"""
import collections, hashlib, io, json, os, random, re, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
LIST = 'https://taste-library-lemon.vercel.app/references.json'
STUDY_V = 1
SITE_ONLY_SKIP = {'Web apps'}          # app-screen references are for app screens, never for a business's website


class NoPicks(RuntimeError): pass


def live():
    last = None
    for n in range(4):
        try:
            r = urllib.request.Request(f'{LIST}?t={time.time_ns()}', headers={'Cache-Control': 'no-cache', 'User-Agent': 'radix-builder/1.0'})
            d = json.loads(urllib.request.urlopen(r, timeout=25).read())
            refs = d['references']
            if not isinstance(refs, list) or d.get('count') != len(refs): raise ValueError('the list looks incomplete')
            return refs
        except Exception as ex: last = ex; time.sleep(2 + 3 * n)
    raise RuntimeError(f'could not read the live list of picked designs, so nothing was built: {str(last)[:120]}')


def still_picked(ref_id): return any(str(r['id']) == str(ref_id) for r in live())


def _db(path, method='GET', body=None, prefer=None):
    U, K = os.environ['SUPABASE_URL'].rstrip('/'), os.environ['SUPABASE_SERVICE_KEY']
    h = {'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json'}
    if prefer: h['Prefer'] = prefer
    r = urllib.request.Request(U + '/rest/v1/' + path, method=method, headers=h, data=json.dumps(body).encode() if body is not None else None)
    b = urllib.request.urlopen(r, timeout=40).read()
    return json.loads(b) if b else None


# ---------- which picks suit this kind of business ----------
def norm(t): return re.sub(r'\s+', ' ', str(t or '').lower()).strip()[:120]


def fits(btypes, labels):
    """{btype: set(labels it belongs under)}. Answers are remembered per (type, label); new labels are asked about once."""
    from rolodex import ai
    btypes = [b for b in dict.fromkeys(map(norm, btypes)) if b]; labels = sorted(set(labels)); known = {}
    for i in range(0, len(btypes), 60):
        inn = ','.join('"' + b.replace('\\', '').replace('"', '') + '"' for b in btypes[i:i + 60])
        for r in _db('radix_reference_matches?select=btype,label,fits&limit=10000&btype=in.(' + urllib.parse.quote(inn) + ')') or []: known[(r['btype'], r['label'])] = r['fits']
    todo = [b for b in btypes if any((b, l) not in known for l in labels)]
    def ask(part):
        p = ('A web design studio keeps website designs filed under these labels:\n' + '\n'.join('- ' + l for l in labels) +
             '\n\nFor each kind of business listed below, name the labels it belongs under, copied exactly. A business belongs under a label only when the label names that kind of business or a group that plainly includes it '
             '(a barber shop belongs under Barbershops; a plumber under home services; a dentist or chiropractor under dental and health clinics; a sushi bar under restaurants; a real estate agent under real estate agent labels). '
             'A similar or neighbouring trade does not belong (a hair salon is not a barbershop; a car wash is not a car dealer; a gym is not a health clinic). '
             'Labels that name a type of website, not a type of business (e-commerce, portfolio, lead generation, showcase, web app), fit only a business that is itself exactly that, such as an online-only shop. '
             'When unsure, or when the text is not really a kind of business, give an empty list. Think about each one separately. '
             'JSON shape, with every business below as a key: {"plumber": ["Lawn care & home services"], "gas station": []}\n\n' + '\n'.join('- ' + b for b in part))
        a, info = ai.ask_json(p, valid=lambda d: all(isinstance(d.get(b), list) and all(x in labels for x in d[b]) for b in part), timeout=150)
        return a, info['model']
    for i in range(0, len(todo), 25):
        part = todo[i:i + 25]; a, model = ask(part)
        none = [b for b in part if not a[b]]
        if none:                       # nothing fitted: ask once more before settling on "no picks for this"
            a2, _ = ask(none); a.update({b: a2[b] for b in none})
        rows = [{'btype': b, 'label': l, 'fits': l in a[b], 'model': model} for b in part for l in labels if (b, l) not in known]
        for r in rows: known[(r['btype'], r['label'])] = r['fits']
        if rows: _db('radix_reference_matches?on_conflict=btype,label', 'POST', rows, 'resolution=ignore-duplicates,return=minimal')
    return {b: {l for l in labels if known.get((b, l))} for b in btypes}


def picks_for(btype, refs=None):
    refs = [r for r in (live() if refs is None else refs) if r.get('category') not in SITE_ONLY_SKIP]
    if not refs: raise NoPicks('no designs are picked right now. Pick some in the Radix reference library first')
    b = norm(btype)
    if not b: raise NoPicks('the kind of business is not known, so no picked design can be matched')
    want = fits([b], [r['search_label'] for r in refs])[b]
    got = [r for r in refs if r['search_label'] in want]
    if not got: raise NoPicks(f'needs a design pick for: {b}. Nothing picked in the reference library fits this kind of business yet')
    return got


# ---------- how a picked design is built ----------
from design import style_engine as SE

STUDY = '''These pictures show one website, top of the page first, then the full page cut into pieces from top to bottom. Grey or empty blocks are pictures that had not loaded, not part of the design.
Study how the page is BUILT so another page can be laid out the same way for a different small business. Describe the design only; ignore its words, logo, brand name and products.
What a design reviewer wrote about it: {desc}
Colors measured on it: {pal} (#0000EE is a browser default, ignore it).
Answer every field, choosing exactly one of the listed values:
{fields}
"colors": hex values as seen on the page: "bg" (main page background), "alt" (second background used for some sections, or the same as bg), "text" (main text on bg), "accent" (the color of the main buttons or highlights; black or white is a valid answer), "inverse" (background of the sections that flip dark or light, or the opposite of bg), "band" (a strong colored band if there is one, else null).
"order": how these four blocks would follow each other under the top picture in the spirit of this page: a list with "services", "about", "gallery", "proof", each once. An image-led page puts gallery early.
"tones": for each of "services","about","gallery","proof","contact","footer","hero" one of "base" (page background), "alt", "inverse", "band". Follow the page's own rhythm of light and dark; use band at most once.
"feel": one short sentence.
JSON only.'''


def study(ref):
    shot = ref.get('full_screenshot') or ref.get('screenshot')
    if not shot: raise RuntimeError(f"picked design {ref['id']} has no screenshot to study")
    got = _db(f"radix_reference_studies?select=recipe&ref_id=eq.{int(ref['id'])}&v=eq.{STUDY_V}&shot=eq.{urllib.parse.quote(shot, safe='')}")
    if got: return got[0]['recipe']
    from PIL import Image
    from rolodex import ai
    Image.MAX_IMAGE_PIXELS = None
    def load(u): return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'radix-builder/1.0'}), timeout=60).read())).convert('RGB')
    pics = []
    def add(im, w):
        im = im.resize((w, max(1, round(im.height * w / im.width)))); o = io.BytesIO(); im.save(o, 'JPEG', quality=82); pics.append(o.getvalue())
    if ref.get('screenshot'): add(load(ref['screenshot']), 1000)
    full = load(shot); step = round(full.width * 1.9)
    for y in range(0, min(full.height, step * 4), step):
        if full.height - y > full.width * .25: add(full.crop((0, y, full.width, min(full.height, y + step))), 760)
    fields = '\n'.join(f'"{k}": ' + ' | '.join(f'{v}' + (f' ({why})' if why else '') for v, why in opts) for k, opts in SE.FIELDS.items())
    a, info = ai.ask_json(STUDY.format(desc=ref.get('description') or '', pal=json.dumps(ref.get('palette') or {}), fields=fields), pics, valid=SE.valid, timeout=150)
    rec = SE.clean(a)
    _db('radix_reference_studies?on_conflict=ref_id,shot,v', 'POST', [{'ref_id': ref['id'], 'shot': shot, 'v': STUDY_V, 'recipe': rec, 'model': info['model']}], 'resolution=merge-duplicates,return=minimal')
    return rec


def choose(btype, version, seed='', other=False):
    """The style for version a or b. Two picks: one each. One pick: b is the same design arranged the other way round."""
    got = picks_for(btype)
    rnd = random.Random(int(hashlib.sha256(str(seed).encode()).hexdigest(), 16)); got.sort(key=lambda r: r['id']); rnd.shuffle(got)
    recs = [(r, study(r)) for r in got[:6]]
    a = recs[0]
    rest = sorted(recs[1:], key=lambda x: -SE.difference(a[1], x[1]))
    order = [a] + rest
    n = (0 if version == 'a' else 1) + (2 if other else 0)
    if n < len(order): ref, rec, flip = *order[n], False
    else: ref, rec, flip = *order[n % len(order)], True          # fewer picks than looks needed
    if len(order) == 1: flip = (version == 'b') != bool(other)
    return SE.make(ref, rec, flip), ref


def coverage():
    refs = [r for r in live() if r.get('category') not in SITE_ONLY_SKIP]
    lib = _db('taste_searches?select=category,label') or []
    labels = {s['label'] for s in lib if s['category'] not in SITE_ONLY_SKIP} | {r['search_label'] for r in refs}
    cnt = collections.Counter(); off = 0
    while True:
        rows = _db(f'lead_engine_leads?select=niche&niche=not.is.null&order=id&limit=1000&offset={off}') or []
        for r in rows: cnt[norm(r['niche'])] += 1
        off += 1000
        if len(rows) < 1000: break
    types = [t for t, _ in cnt.most_common()]
    m = fits(types, labels); npick = collections.Counter(r['search_label'] for r in refs)
    ready, waiting, nolabel = collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()
    for t in types:
        if any(npick[l] for l in m.get(t, ())): ready[t] = cnt[t]
        elif m.get(t): waiting[sorted(m[t])[0]][t] = cnt[t]
        else: nolabel[t] = cnt[t]
    return {'leads': sum(cnt.values()), 'picks': len(refs), 'picks_by_label': dict(npick), 'ready_leads': sum(ready.values()), 'ready': ready.most_common(20),
            'needs_picks': {l: {'leads': sum(c.values()), 'types': [t for t, _ in c.most_common(8)]} for l, c in sorted(waiting.items(), key=lambda x: -sum(x[1].values()))},
            'no_search_yet_leads': sum(nolabel.values()), 'no_search_yet': nolabel.most_common(45)}


if __name__ == '__main__':
    if '--study' in sys.argv:
        bad = 0
        for r in live():
            try: rec = study(r); print('studied', r['id'], r['search_label'], '|', json.dumps(rec))
            except Exception as ex: bad += 1; print('FAILED', r['id'], str(ex)[:300])
        sys.exit(1 if bad else 0)
    if '--coverage' in sys.argv: print('COVERAGE ' + json.dumps(coverage())); sys.exit(0)
    print(__doc__)
