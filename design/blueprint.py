#!/usr/bin/env python3
"""Turns a recorded design into a working blueprint: how it is laid out, how it moves, what it lets people do, and how to build each of those.
Remembered per design and screenshot (radix_reference_studies, v=2) with its frames kept in private storage, so a site build does not visit it again.
  python3 design/blueprint.py            make any that are missing
  blueprint.get(ref) -> {'text', 'signature': [...], 'frames': [jpeg bytes, ...]}"""
import io, json, os, re, sys, tempfile, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
from design import record as REC
V = 2

ASK = '''You are a senior web designer and front-end developer. A colleague has to rebuild the DESIGN of the website in these pictures for a completely different small business, without ever seeing the site. Write the working blueprint they will build from.
{pics}
What was measured on the live page while scrolling it (px at 1440 wide; "moved" lists elements whose position, scale, opacity or clipping changed with the scroll, and between which scroll positions; "sideways" are areas wider than the screen; "sticky" are pinned parts and how long their track is):
{facts}

Describe the design itself, never its words, brand, logo, products or photos. Be exact: sizes as a share of screen width or in px, columns, offsets, overlaps, what is full-bleed, what is tiny, how much emptiness, how things line up. Many sites share a header, a big heading, three cards and a footer; what matters here is everything this one does DIFFERENTLY from that.
Write these parts in plain text:
SIGNATURE: the 5 to 8 moves that make this design unmistakable, most important first. For each: what it is, exactly how it looks, exactly how it behaves, and how to build it with plain HTML, CSS and a little JavaScript (sticky track heights, transform ranges, clip-path, scroll-snap, easing and timing).
OPENING SCREEN: composition on a computer, element by element with positions and sizes, and what happens on load and on the first scroll.
SECTION BY SECTION: every section in order: its height, grid, alignment, type sizes, picture shapes and sizes, background, how it hands over to the next one, its movement and what can be clicked, dragged, hovered or opened.
HEADER AND MENU: placement, size, what changes on scroll, how the menu opens.
TYPE: each typeface role, the nearest Google Font (name a real one that truly resembles it), weight, size, line height, letter spacing, case.
COLOR AND LIGHT: the palette by role, and the rhythm of light, dark and color down the page.
DETAILS: rules, numbering, captions, labels, badges, corners, borders, cursor and hover behavior, picture treatment, decoration.
PHONE: how each of the above changes on a phone, seen in the phone pictures.
NEVER: 4 to 6 things that would make a page stop looking like this design (for instance: centered card grids, rounded boxes, small headline).'''


def _st(path, method='GET', data=None, ct='application/json'):
    U, K = os.environ['SUPABASE_URL'].rstrip('/'), os.environ['SUPABASE_SERVICE_KEY']
    h = {'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': ct}
    if method == 'POST': h['x-upsert'] = 'true'
    from reader.original import _open
    return _open(lambda: urllib.request.Request(U + '/storage/v1/object/radix-reads/' + path, method=method, headers=h, data=data), 60)


def saved_pictures(ref):
    """The screenshots he actually picked from: the top, then the long page in slices."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None; out = []
    load = lambda u: Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'radix-builder/1.0'}), timeout=60).read())).convert('RGB')
    def j(im, w):
        im = im.resize((w, max(1, round(im.height * w / im.width)))); o = io.BytesIO(); im.save(o, 'JPEG', quality=82); out.append(o.getvalue())
    if ref.get('screenshot'): j(load(ref['screenshot']), 1200)
    if ref.get('full_screenshot'):
        full = load(ref['full_screenshot']); step = round(full.width * 2)
        for y in range(0, min(full.height, step * 4), step):
            if full.height - y > full.width * .25: j(full.crop((0, y, full.width, min(full.height, y + step))), 760)
    return out


def get(ref):
    from design import references as R
    shot = ref.get('full_screenshot') or ref.get('screenshot'); q = f"radix_reference_studies?ref_id=eq.{int(ref['id'])}&v=eq.{V}&shot=eq.{urllib.parse.quote(shot, safe='')}"
    got = R._db(q + '&select=recipe')
    if got:
        r = got[0]['recipe']; return {**r, 'frames': [_st(p) for p in r['kept']]}
    return make(ref, shot)


def make(ref, shot):
    from design import references as R
    from rolodex import ai
    tmp = tempfile.mkdtemp(prefix='ref-')
    try: rec = REC.record(ref['url'], tmp)
    except Exception as e: rec = {'frames': [], 'phone': [], 'menu': None, 'facts': {}, 'refused': str(e)[:120]}
    pics, names = [], []; saved = saved_pictures(ref); live = rec['frames'] if not rec['refused'] else []
    pics += saved; names.append(f"Pictures 1 to {len(saved)}: the design as the studio owner picked it (the top, then the long page in slices; blank areas there had simply not loaded).")
    if live:
        a = len(pics) + 1; pics.append(open(live[0]['file'], 'rb').read())
        for k in range(1, len(live), 6): pics.append(REC.sheet(live[k:k + 6], 3, 640))
        names.append(f'Pictures {a} to {len(pics)}: the living site today on a computer, first the opening screen, then sheets of what was on screen while scrolling down, in order. Compare neighbors to see what is pinned, sliding, growing or fading. If the site has since been redone and no longer matches the picked pictures, describe the picked pictures.')
    if rec.get('phone'): pics.append(REC.sheet(rec['phone'], 5, 300)); names.append(f'Picture {len(pics)}: the phone version, scrolling down.')
    if rec.get('menu'): pics.append(open(rec['menu'], 'rb').read()); names.append(f'Picture {len(pics)}: after its menu button was pressed.')
    facts = {k: v for k, v in (rec.get('facts') or {}).items()}
    text, info = ai.ask_text(ASK.format(pics='\n'.join(names), facts=json.dumps(facts)[:16000]), pics, valid=lambda t: None if 'SIGNATURE' in t and 'PHONE' in t and len(t) > 4000 else 'the blueprint is incomplete')
    kept = []
    for n, b in enumerate(pics): path = f"references/{ref['id']}/v{V}-{re.sub(r'[^a-z0-9]', '', shot.lower())[-20:]}-{n:02d}.jpg"; _st(path, 'POST', b, 'image/jpeg'); kept.append(path)
    row = {'text': text, 'kept': kept, 'names': names, 'live': bool(live), 'refused': rec.get('refused')}
    R._db('radix_reference_studies?on_conflict=ref_id,shot,v', 'POST', [{'ref_id': ref['id'], 'shot': shot, 'v': V, 'recipe': row, 'model': info['model']}], 'resolution=merge-duplicates,return=minimal')
    return {**row, 'frames': pics}


if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    from design import references as R
    refs = [r for r in R.live() if not sys.argv[1:] or str(r['id']) in sys.argv[1:]]
    def one(r):
        try: b = get(r); return f"{r['id']} {r['url']}: {len(b['text'])} characters, {len(b['frames'])} pictures, live {b['live']}"
        except Exception as e: return f"{r['id']} FAILED {str(e)[:300]}"
    with ThreadPoolExecutor(3) as ex:
        for x in ex.map(one, refs): print(x, flush=True)
