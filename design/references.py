#!/usr/bin/env python3
"""Where every Radix page gets its look: the designs Connor has picked, read live, every time.

Connor, Dec 22 2026: https://taste-library-lemon.vercel.app/references.json is the only source. It is read fresh for every
build and never kept; a design he turns off stops being used at once. Nothing else in the Library is a reference. When
the list is empty, or nothing on it would suit a business, the build stops and says so. There is no fallback style anywhere in this repo.

  live()                      the picks right now (raises if the list can't be read; never uses an old copy)
  plan(facts)                 looks at one business and at every pick and decides which suit it, and how to adapt them
  choose(facts, version, ...) the style for version a or b
  still_picked(ref_id)        asked again by the checker and just before publishing

There is no table of "this trade gets that design" (Connor, Dec 22 2026: judge each business individually, no built-in bias).
How a design is built is remembered (radix_reference_studies, keyed to its screenshot); the list of picks never is.

  python3 design/references.py --study     study any pick not studied yet
  python3 design/references.py --decide    show the decisions for businesses already read. Builds nothing
"""
import io, json, os, random, re, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
LIST = 'https://taste-library-lemon.vercel.app/references.json'
STUDY_V = 1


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
    from reader.original import _open
    b = _open(lambda: r, 40)
    return json.loads(b) if b else None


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


LOCATE = '''These pictures are one website: {parts}. A studio studied it and recorded how each part of it is built:
{rec}
For each part, say where on the website you can best SEE it, so a person can be shown the exact spot. JSON shape: {{"top": {{"pic": 1, "from": 0, "to": 45, "what": "a few plain words about what is seen there"}}, ...}} with one entry for each of: {keys}.
"pic" is the picture number, "from" and "to" are how far down that picture it starts and ends, in percent. If a part was not truly on the page and had to be guessed, use null for it.'''


def locate(ref, rec):
    """Where on the reference each layer can be seen: {layer: {'top','bottom' (0-1 of the full screenshot), 'what'}}. Remembered next to the study."""
    from design import trace as TR
    shot = ref.get('full_screenshot') or ref.get('screenshot'); q = f"radix_reference_studies?ref_id=eq.{int(ref['id'])}&v=eq.{STUDY_V}&shot=eq.{urllib.parse.quote(shot, safe='')}"
    got = _db(q + '&select=seen')
    if got and got[0].get('seen'): return got[0]['seen']
    from PIL import Image
    from rolodex import ai
    Image.MAX_IMAGE_PIXELS = None
    full = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(shot, headers={'User-Agent': 'radix-builder/1.0'}), timeout=60).read())).convert('RGB')
    step = round(full.width * 1.3); cuts = [(y, min(full.height, y + step)) for y in range(0, min(full.height, step * 7), step) if min(full.height, y + step) - y > full.width * .2]; pics = []
    for a, b in cuts:
        im = full.crop((0, a, full.width, b)); im = im.resize((800, round(im.height * 800 / im.width))); o = io.BytesIO(); im.save(o, 'JPEG', quality=80); pics.append(o.getvalue())
    good = lambda e: e is None or (isinstance(e, dict) and e.get('pic') in range(1, len(cuts) + 1) and 0 <= float(e['from']) < float(e['to']) <= 100)
    a, _ = ai.ask_json(LOCATE.format(parts=f'picture 1 is the top, each next one carries on below it, {len(cuts)} in all', rec='\n'.join(f'{k}: {t}: {TR.say(k, rec)}' for k, (t, _) in TR.LAYERS.items()), keys=', '.join(TR.LAYERS)),
                       pics, valid=lambda d: all(k in d and good(d[k]) for k in TR.LAYERS), timeout=200)
    out = {}
    for k in TR.LAYERS:
        e = a[k]
        if e: y0, y1 = cuts[e['pic'] - 1]; f = lambda p: round((y0 + (y1 - y0) * float(p) / 100) / full.height, 4); out[k] = {'top': f(e['from']), 'bottom': f(e['to']), 'what': str(e.get('what') or '')[:160]}
    _db(q, 'PATCH', {'seen': out}, 'return=minimal'); return out


def notes():
    """What he has said about parts of his picks: {ref id: {layer: 'avoid' | 'love'}}. Read fresh every time."""
    out = {}
    for n in _db('radix_reference_notes?select=ref_id,layer,verdict') or []: out.setdefault(str(n['ref_id']), {})[n['layer']] = n['verdict']
    return out


# ---------- which picked designs suit THIS business ----------
MIN_FIT = 6      # out of 10. Under this a design would look wrong on the business
PLAN = '''You are the art director at a studio that rebuilds websites for small local businesses. The studio owner has hand-picked the designs below, and each new page is written from scratch to follow one of them closely: its composition, scale, type, movement and the things people can do on it. Decide which of them this one business should follow.

THE BUSINESS
{biz}

THE PICKED DESIGNS (picture 1 shows the top of each one with its number{more})
{refs}

Look at the business first and picture the site its own customers would trust, enjoy and remember: its mood, how formal or friendly it is, its price level, what its photos can and cannot carry, how much it has to say or list, who walks in the door. Then look for the design whose way of presenting things gets there. The label a design was filed under is only where it was found, never a rule about who it is for. Do not favor a design because it is first, plain, safe, or from the same trade: bold designs are here because the owner wants bold sites. Its pictures, illustrations, products, logo and words do not carry over, so judge whether the design still works with this business's own photos and words. Name to yourself what each design lives on (cut-out product shots, big sharp portraits, films, one iconic object, a huge short name, a rich catalog) and look whether this business has exactly that, in that quality. A design whose main move needs material they do not have scores 4 or less, however nice it is: a substitute always looks cheap.
Give every design a fit from 0 to 10 for this business (6 or more means you would be happy to show the owner that site).
Then list every design with a fit of 6 or more, best first, up to six. If none suits, list none.
For each: "why": one plain sentence about this business. "carry": the two or three things about that design that will do most for this business, and with which of its material. "accent": the color for this business's buttons and small highlights, as "#rrggbb": the business's own color when it has one (logo, sign, trucks, uniforms, storefront, the look of its products), otherwise one that suits its trade and mood and sits well with the design; null only when the design's own color truly belongs to this business. "accent_why": a few words. "deep": the color for large dark or strongly colored areas, as "#rrggbb", dark enough for white words, in this business's own shade; null only when the design's is black, white or gray and that suits them.{said}
JSON shape: {{"fit": {{"724": 4}}, "chosen": [{{"id": 724, "why": "...", "carry": "...", "accent": "#b3412e", "accent_why": "the red of their sign", "deep": "#2a1512"}}]}}'''


def _sheet(pics, w=420, h=300, cols=4):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (cols * w, ((len(pics) + cols - 1) // cols) * h), 'white'); d = ImageDraw.Draw(im)
    for n, (lab, p) in enumerate(pics):
        x, y = n % cols * w, n // cols * h; p = p.copy(); p.thumbnail((w - 10, h - 34)); im.paste(p, (x + 4, y + 28))
        try: fnt = ImageFont.load_default(20)
        except TypeError: fnt = None
        d.text((x + 6, y + 3), str(lab), fill='black', font=fnt)
    o = io.BytesIO(); im.save(o, 'JPEG', quality=84); return o.getvalue()


def _describe(F):
    L = F.get('lead') or {}; biz = F.get('business') or {}; words = []
    for p in F.get('pages') or []: words += [h.get('t') or '' for h in p.get('headings') or []][:20] + (p.get('text') or [])[:30]
    words = (F.get('about_text') or [])[:8] + words; txt = '' 
    for x in dict.fromkeys(re.sub(r'\s+', ' ', str(x)).strip() for x in words):
        if len(txt) > 6000: break
        if len(x) > 12: txt += '- ' + x[:260] + '\n'
    photos = [i for i in F.get('images') or [] if (i.get('w') or 0) >= 480]
    big = sum((i.get('w') or 0) >= 1240 and (i.get('w') or 0) >= (i.get('h') or 0) for i in photos)
    out = [f"Name: {L.get('name') or F.get('site_name')}", f"What it is: {biz.get('type_read') or L.get('niche') or 'not known'}", f"Town: {L.get('city') or ''}"]
    if biz.get('rating'): out.append(f"Google rating: {biz['rating']} from {biz.get('reviews')} reviews")
    if F.get('brief'):
        from reader.understand import for_prompt
        out.append(for_prompt(F['brief']))
    n = len(F.get('services') or [])
    if n: out.append(f"Services or products listed: {n}, {sum(bool(x.get('price')) for x in F['services'])} with prices")
    out.append(f'Usable photos: {len(photos)}, of which large enough to fill the screen: {big}'); out.append('Its own words:\n' + (txt or '(very little found)'))
    return '\n'.join(out), photos


def plan(F):
    """Looks at one business and at every design picked right now, and decides which suit it and how to adapt them.
    -> [{'id','why','opens','order','adapt'}], best first (up to three). Raises NoPicks when the list is empty or nothing suits."""
    from rolodex import ai
    from PIL import Image
    refs = live()
    if not refs: raise NoPicks('no designs are picked right now. Pick some in the Radix reference library first')
    from design import blueprint as BP
    bps = {}
    for r in refs:      # one pick whose pictures can't be read right now never stops the others; it is tried again on the next build
        try: bps[str(r['id'])] = BP.get(r)
        except Exception as ex: sys.stderr.write(f"pick {r['id']} could not be studied just now: {str(ex)[:200]}\n")
    refs = [r for r in refs if str(r['id']) in bps]
    if not refs: raise RuntimeError('none of the picked designs could be read just now, so nothing was built')
    def load(u): return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'radix-builder/1.0'}), timeout=40).read())).convert('RGB')
    from design import trace as TR
    said = {k: v for k, v in notes().items() if k in bps}; used = {}; me = str((F.get('lead') or {}).get('id') or '')
    for r in _db('radix_design_picks?select=lead_id,ref_ids&order=picked_at.desc&limit=9') or []:
        if r['lead_id'] != me:
            for x in r['ref_ids']: used[str(x)] = used.get(str(x), 0) + 1
    biz, photos = _describe(F); order = refs[:]
    random.Random(biz).shuffle(order)          # no design gets an edge from always being listed first
    pics = [_sheet([(r['id'], load(r.get('screenshot') or r['full_screenshot'])) for r in order])]
    mine = []
    try:
        sys.path.insert(0, os.path.join(ROOT, 'builder')); import build as B
        for i in photos[:20]:
            if len(mine) == 12: break
            try: mine.append((len(mine) + 1, Image.open(io.BytesIO(B.fetch('stored:' + i['stored'] if i.get('stored') else i['src'])[0])).convert('RGB')))
            except Exception: pass
    except ImportError: pass
    if mine: pics.append(_sheet(mine, 300, 240))
    seen = []      # the real thing: their current site as it looks, their logo and what their brand is made of
    try:
        from reader import original
        from design import brand as BRAND
        o = original.get(me, F); b = BRAND.get(me, F, o)
        if o['shots']: pics.append(o['shots'][0]); seen.append(f'picture {len(pics)} is their current home page')
        if b.get('sheet'): pics.append(b['sheet']); seen.append(f'picture {len(pics)} their logo')
        biz += '\nTheir brand: ' + json.dumps({k: b['read'].get(k) for k in ('colors', 'lettering', 'motifs', 'voice', 'avoid')}, ensure_ascii=False)[:2600]
    except Exception as ex: sys.stderr.write('plan without the original site: ' + str(ex)[:160] + '\n')
    lines = []
    for r in order:
        k = str(r['id']); sig = re.findall(r'(?m)^\W*\d\W+(.{8,140}?)\**\s*$', bps[k]['text'][bps[k]['text'].find('SIGNATURE'):][:9000])[:8]
        lines.append(f"{k} : {str(r.get('description') or '')[:380]}\n   what makes it itself: " + '; '.join(x.strip(' *') for x in sig)
                     + ''.join(f"\n   the studio owner {'LOVES' if w == 'love' else 'does NOT want'} its {TR.LAYERS[l][0].lower()}" for l, w in (said.get(k) or {}).items() if l in TR.LAYERS))
    ids = set(bps)
    def ok(d):
        ch = d.get('chosen')
        return isinstance(ch, list) and isinstance(d.get('fit'), dict) and set(map(str, d['fit'])) >= ids and len(ch) <= 6 and len({str(x.get('id')) for x in ch}) == len(ch) and all(
            str(x.get('id')) in ids and all(x.get(k) is None or SE.HEX.match(str(x[k])) for k in ('accent', 'deep')) for x in ch)
    a, info = ai.ask_json(PLAN.format(said=' Parts the owner does not want from a design are left out of the page that follows it.' if said else '', biz=biz, refs='\n'.join(lines), more=('; picture 2 shows photos this business already has' if mine else '') + ''.join('; ' + x for x in seen)), pics, valid=ok, timeout=300, best='top')
    fit = {k: float(v) for k, v in ((str(k), v) for k, v in a['fit'].items()) if k in ids}
    got = [{'id': str(x['id']), 'fit': fit[str(x['id'])], 'why': (str(x.get('why') or '') + ' ' + str(x.get('carry') or '')).strip()[:900], 'accent': x.get('accent'), 'deep': x.get('deep'),
            'adapt_why': {'colors': 'Buttons and highlights: ' + str(x.get('accent_why') or 'fitted to this business')[:120]} if x.get('accent') else {},
            'leave_out': [TR.LAYERS[l][0] for l, w in (said.get(str(x['id'])) or {}).items() if w == 'avoid' and l in TR.LAYERS]} for x in a['chosen'] if fit[str(x['id'])] >= MIN_FIT]
    # two sites from this studio must not look like siblings: every design that suits this business is on the list by now, so the best fit wins, and between near equals the one recent sites used least
    used = {}      # counted again at the last moment: other sites are being decided at the same time
    for r in _db('radix_design_picks?select=lead_id,ref_ids&order=picked_at.desc&limit=12') or []:
        if r['lead_id'] != me:
            for x in r['ref_ids']: used[str(x)] = used.get(str(x), 0) + 1
    got.sort(key=lambda x: used.get(x['id'], 0) * 1.1 - x['fit']); got = got[:3]
    if got and me: _db('radix_design_picks?on_conflict=lead_id', 'POST', {'lead_id': me, 'ref_ids': [x['id'] for x in got[:2]], 'picked_at': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()}, 'resolution=merge-duplicates,return=minimal')
    if not got:
        L = F.get('lead') or {}
        raise NoPicks(f"none of the {len(refs)} picked designs suits {L.get('name') or 'this business'} ({(F.get('business') or {}).get('type_read') or L.get('niche') or 'type not known'}). It needs a design pick closer to it")
    for g in got: g['model'] = info['model']
    return got


def siblings(ref_id, lead_id):
    """How other sites that follow this design already look, so the next one is not their twin."""
    out = []
    for t in _db(f'radix_design_traces?select=lead_id,trace&ref_ids=cs.{{{ref_id}}}&lead_id=neq.{lead_id}&order=built_at.desc&limit=3') or []:
        out.append(' '.join(f"{l['title']}: {l['now']}" for l in (t['trace'] or {}).get('layers', []) if l.get('key') in ('top', 'headline', 'body', 'offers', 'about', 'motion', 'order'))[:900])
    return out


def choose(F, version, other=False, ready=None):
    """The picked design version a or b follows, from a plan already made for this lead (ready) or a new one."""
    refs = {str(r['id']): r for r in live()}
    p = ready if ready and all(x['id'] in refs for x in ready) else plan(F)        # one was turned off since: decide again
    n = 2 if other else 0 if version == 'a' else 1; x = p[n] if n < len(p) else {**p[n % len(p)], 'again': True}
    return refs[x['id']], x


if __name__ == '__main__':
    if '--study' in sys.argv:
        bad = 0
        for r in live():
            try: locate(r, study(r)); print('studied', r['id'], r['search_label'])
            except Exception as ex: bad += 1; print('FAILED', r['id'], str(ex)[:300])
        sys.exit(1 if bad else 0)
    if '--decide' in sys.argv:          # decisions only, for businesses already read. Builds nothing
        rows = _db('radix_fact_sheets?select=lead_id,facts&order=lead_id&limit=200') or []; seen = set(); n = 0
        for r in rows:
            F = r['facts'] or {}; t = str((F.get('business') or {}).get('type_read') or (F.get('lead') or {}).get('niche') or '')
            if F.get('builder_ready') is False or t in seen or not t: continue
            seen.add(t); n += 1
            if n > 40: break
            try: print('DECIDE', (F.get('lead') or {}).get('name'), '|', t, '|', json.dumps([{k: x[k] for k in ('id', 'fit', 'why')} for x in plan(F)[:2]]))
            except NoPicks as ex: print('DECIDE', (F.get('lead') or {}).get('name'), '|', t, '| STOP', ex)
            except Exception as ex: print('DECIDE', (F.get('lead') or {}).get('name'), '|', t, '| ERROR', str(ex)[:200])
        sys.exit(0)
    print(__doc__)
