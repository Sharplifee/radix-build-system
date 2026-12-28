#!/usr/bin/env python3
"""The business's real identity, ready to be designed with (Connor, Dec 28 2026: logos and icons were boxed out instead of being part of the design).
Finds the actual logo among everything the business shows (header, icon, Facebook picture, cover, signs in its pictures), cuts it cleanly off its background, and makes the
versions a designer needs: as it is, for dark grounds, plain white, plain dark, and the symbol on its own. Also reads their colors, lettering and recurring motifs.
  get(lead_id, F, orig) -> {'logo': {...}|None, 'files': {name: png bytes}, 'read': {...}, 'sheet': jpeg}"""
import io, json, os, re, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
from reader.original import _st, UA
from rolodex import ai
V = 4
FIND = '''Below are numbered pictures that all come from one small business: {name}{city}. {top}Find its real logo, the mark it uses for itself on its sign, header, trucks, packaging or profile picture. Photos of people, places or products are not logos; an award, a review badge, a city seal or the logo of a website builder is not theirs.
Prefer the picture that shows the whole logo largest and cleanest. If the logo is only a part of a picture (a badge inside a banner, a sign on a building shot straight on), give the box around just the logo, in percent of that picture.
JSON shape: {{"logo": number or null, "box": [left, top, right, bottom] in percent (0,0,100,100 for the whole picture), "spells": "the words in the logo exactly as drawn", "kind": "symbol and name | name only | symbol only | badge",
"ground": "clear" (already has no background) | "plain" (sits on one flat color) | "busy" (sits on a photo or texture), "ground_color": "#rrggbb" or null, "ink": "darker" | "lighter" | "mixed" (is the logo darker or lighter than what is right behind it), "ground_is_part": true only if the filled shape behind it is itself the badge shape of the logo (then the shape's own color still goes in ground_color),
"symbol": [left, top, right, bottom] in percent of the logo box, the part that is the symbol without the words, or null, "why": "a few words"}}'''
READ = '''You are a brand designer about to redesign the online home of {name}{city}. The pictures show {what}.
Read the brand the way its owner would want it understood and carried into a new design. Answer as JSON:
{{"colors": [{{"hex": "#rrggbb", "role": "where they use it"}}] (their real brand colors, sampled from logo, header, buttons, signs, packaging; most important first, up to 6; not random photo colors),
"lettering": "the character of the type in their logo and headlines, plainly",
"motifs": ["recurring shapes, textures, cuts, patterns, illustrations or picture styles that are theirs and worth carrying into the new design, each in one line with where it is seen"],
"voice": "how they talk, one line", "visitors_do": ["everything a visitor can actually do on their current site or page: book, log in, shop, watch, read articles, call, text, fill in, find a location ... with the wording they use"],
"keep": ["what an owner would be upset to lose: photos, lines, awards, products, books, people, sections"], "weak": ["what is dated, cheap or confusing about how it looks now, so the redesign fixes it"], "avoid": ["what would feel wrong for this business"]}}'''


def _img(b):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    if b[:300].lstrip().lower().startswith((b'<svg', b'<?xml')) or b'<svg' in b[:600]:
        import cairosvg
        b = cairosvg.svg2png(bytestring=b, output_width=1400)
    i = Image.open(io.BytesIO(b)); i.load(); return i.convert('RGBA')


def _get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'image/*,*/*'}), timeout=25).read(12_000_000)


def candidates(F, orig):
    """[(what, bytes)] every picture that could hold the logo."""
    out, seen = [], set()
    def add(what, u=None, b=None):
        if u in seen or len(out) >= 24: return
        if u: seen.add(u)
        try:
            b = b or _get(u); i = _img(b)
            if min(i.size) < 28 or max(i.size) < 60: return
            out.append((what, b, i, u))
        except Exception: pass
    if F.get('logo'): add('marked as their logo', F['logo'])
    for p in (orig.get('pages') or [])[:2]:
        for b in p['blocks']:
            if b['k'] == 'svg': add('drawn in their header', b=b['html'].replace('currentColor', '#111').encode())
            elif b['k'] == 'img' and (b.get('in') in ('header', 'footer') or re.search(r'(?i)logo|brand', b['src'] + b.get('alt', ''))): add('in their ' + (b.get('in') or 'page'), b['big'])
    fb = (F.get('social') or {}).get('facebook') or (F.get('social_page') or {}).get('url') or ''
    m = re.search(r'facebook\.com/(?:people/[^/]+/|profile\.php\?id=)?([\w.-]+)', fb)
    if m: add('Facebook profile picture', f'https://graph.facebook.com/{m.group(1)}/picture?width=1000&height=1000')
    if F.get('icon'): add('browser icon', re.sub(r'-\d+x\d+(?=\.\w+$)', '', F['icon'])); add('browser icon', F['icon'])
    for i in (F.get('images') or [])[:60]:
        if i.get('inHeader') or i.get('hero') or re.search(r'(?i)logo|cover|profi|sign', str(i.get('alt')) + str(i.get('src'))):
            if i.get('stored'):
                try: add('their picture', b=_st(i['stored']))
                except Exception: pass
            else: add('their picture', i['src'])
    return out


def _sheet(ims, w=420, cols=4, ground=(150, 150, 150)):
    from PIL import Image, ImageDraw, ImageFont
    rows = []; o = Image.new('RGB', (cols * w, ((len(ims) + cols - 1) // cols) * 330), '#444'); d = ImageDraw.Draw(o)
    for n, i in enumerate(ims):
        j = i.copy(); j.thumbnail((w - 12, 290)); x, y = n % cols * w + 6, n // cols * 330 + 28; bg = Image.new('RGBA', j.size, ground + (255,)); bg.alpha_composite(j); o.paste(bg.convert('RGB'), (x, y)); d.text((x, y - 24), f'{n + 1}', fill='white', font=ImageFont.load_default(20))
    b = io.BytesIO(); o.save(b, 'JPEG', quality=88); return b.getvalue()


def cut(i, a):
    """The logo alone on nothing. Works from the color behind it, so counters and gaps between letters open up too."""
    import numpy as np
    from PIL import Image
    w, h = i.size; x0, y0, x1, y1 = [max(0, min(100, float(v))) for v in a.get('box') or (0, 0, 100, 100)]; i = i.crop((round(w * x0 / 100), round(h * y0 / 100), round(w * x1 / 100), round(h * y1 / 100)))
    k = max(1, min(4, 1600 / max(i.size))); i = i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS); p = np.asarray(i).astype(np.float32); al = p[..., 3] / 255
    if a.get('ground') == 'clear' or (al < .05).mean() > .12: return _trim(i)
    rgb = p[..., :3]
    edge = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
    g = np.median(edge, 0)
    if a.get('ground_is_part') and re.match(r'#[0-9a-fA-F]{6}$', str(a.get('ground_color'))): g = np.array([int(a['ground_color'][n:n + 2], 16) for n in (1, 3, 5)], np.float32)
    if a.get('ground') == 'busy' or a.get('ground_is_part'):      # only one tone of ink against whatever is behind it
        L = rgb @ np.array([.3, .59, .11], np.float32); v = -L if a.get('ink') == 'darker' else L; lo, hi = np.percentile(v, 50 if a.get('ground') == 'busy' else 20), np.percentile(v, 97); al2 = np.clip((v - (lo + (hi - lo) * .45)) / max(1, (hi - lo) * .3), 0, 1)
        core = rgb[al2 > .97]; ink = np.median(core, 0) if len(core) else np.array([20, 20, 20]); out = np.dstack([np.broadcast_to(ink, rgb.shape), al2 * 255])
    else:
        d = np.sqrt(((rgb - g) ** 2).sum(-1)); far = np.percentile(d, 99); al2 = np.clip((d - far * .05) / max(8, far * .42), 0, 1); q = np.where(al2[..., None] > .02, (rgb - (1 - al2[..., None]) * g) / np.maximum(al2[..., None], .02), rgb); out = np.dstack([np.clip(q, 0, 255), al2 * 255])
    return _trim(Image.fromarray(out.clip(0, 255).astype('uint8'), 'RGBA'))


def _trim(i):
    bb = i.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox(); return i.crop(bb) if bb else i


def versions(i):
    """Color as it is, the same logo made for dark grounds and for light grounds (only the parts that would vanish are changed), and one-tone versions."""
    import numpy as np, colorsys
    from PIL import Image
    p = np.asarray(i).astype(np.float32) / 255; rgb, al = p[..., :3], p[..., 3:]; L = rgb @ np.array([.2126, .7152, .0722], np.float32); sat = rgb.max(-1) - rgb.min(-1)
    save = lambda c: Image.fromarray((np.concatenate([np.clip(c, 0, 1), al], -1) * 255).astype('uint8'), 'RGBA')
    gray = sat < .16
    dark = rgb.copy(); m = gray & (L < .72); dark[m] = 1 - rgb[m] * .06; m = ~gray & (L < .34); f = np.clip(.46 / np.maximum(L, .02), 1, 9)[..., None]; lift = 1 - (1 - rgb) * (1 - np.clip((.46 - L) / .75, 0, .75))[..., None]; dark = np.where(m[..., None], np.maximum(np.minimum(rgb * np.minimum(f, 1.6), 1), lift), dark)
    light = rgb.copy(); m = gray & (L > .55); light[m] = .09; m = ~gray & (L > .6); light = np.where(m[..., None], rgb * (.42 / np.maximum(L, .1))[..., None], light)
    return {'logo': i, 'logo-on-dark': save(dark), 'logo-on-light': save(light), 'logo-white': save(np.ones_like(rgb)), 'logo-ink': save(np.full_like(rgb, .07))}


def png(i, most=1400):
    if max(i.size) > most: i = i.copy(); i.thumbnail((most, most))
    b = io.BytesIO(); i.save(b, 'PNG', optimize=True); return b.getvalue()


def get(lead_id, F, orig, fresh=False):
    at = f'{lead_id}/brand'
    if not fresh:
        try:
            o = json.loads(_st(at + '.json'))
            if o.get('v') == V: o['files'] = {n: _st(f'{at}-{n}.png') for n in o['names']}; o['sheet'] = _st(at + '-sheet.jpg') if o['names'] else None; return o
        except Exception: pass
    L = F.get('lead') or {}; name = L.get('name') or F.get('site_name') or ''; city = f", {F.get('brief', {}).get('label') or L.get('niche') or ''} in {L.get('city') or ''}"
    c = candidates(F, orig); files = {}; logo = None; sheet = None; tries = []
    if c:
        pics = [_sheet([x[2] for x in c])] + ([orig['top']] if orig.get('top') else [])
        note = ''
        for n in range(3):
            a, _ = ai.ask_json(FIND.format(name=name, city=city, top='The second picture is the top of their current website. ' if orig.get('top') else '') + '\nWhere each came from: ' + '; '.join(f'{k + 1}: {x[0]}' for k, x in enumerate(c)) + note, pics, valid=lambda d: d.get('logo') is None or (isinstance(d['logo'], int) and 1 <= d['logo'] <= len(c)), timeout=200, best=True)
            if a['logo'] is None: break
            i = cut(c[a['logo'] - 1][2], a); vs = versions(i)
            if a.get('symbol') and a.get('kind') != 'symbol only':
                w, h = i.size; x0, y0, x1, y1 = [float(v) / 100 for v in a['symbol']]; sy = _trim(i.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))); vs.update({k.replace('logo', 'symbol'): v for k, v in versions(sy).items() if k in ('logo', 'logo-on-dark', 'logo-on-light', 'logo-white')})
            on = lambda im, g: (lambda bg: (bg.alpha_composite(im), bg)[1])(__import__('PIL.Image').Image.new('RGBA', im.size, g))
            names = list(vs); shown = [on(vs[k], (18, 22, 28, 255) if k.endswith(('dark', 'white')) else (247, 246, 243, 255)) for k in names]; sheet = _sheet(shown)
            v, _ = ai.ask_json(f'Picture 1 shows the logo of {name} cut out and prepared: ' + ', '.join(f'{k + 1} = {x}' for k, x in enumerate(names)) + '. Picture 2 shows where it came from (number ' + str(a['logo']) + '''). Judge like a careful brand designer. Is it their real logo, whole (nothing cut off, no letters missing or filled in), clean (no leftover background, box, haze or dirt), and readable on its ground?
JSON shape: {"good": true|false, "usable": [numbers of the versions that are clean and readable], "fault": "what is wrong and what to choose or box differently, or empty"}''', [sheet, pics[0]], valid=lambda d: isinstance(d.get('good'), bool) and isinstance(d.get('usable'), list), timeout=200, best=True)
            tries.append((len(v['usable']) + 20 * v['good'], a, {k: vs[k] for j, k in enumerate(names) if j + 1 in v['usable']}, sheet))
            if v['good']: break
            note = f"\nYour last answer was {json.dumps(a)[:500]}. The cut-out was not good enough: {v['fault']}. Choose better: another picture, another box, or another reading of ground and ink."
        if tries:
            _, a, vs, sheet = max(tries, key=lambda t: t[0]); files = {k: png(v) for k, v in vs.items()}
            if files: logo = {k: a.get(k) for k in ('spells', 'kind', 'why')}; logo['src'] = c[a['logo'] - 1][3]; logo['sizes'] = {k: _img(b).size for k, b in files.items()}
    pics = ([sheet] if files else []) + orig['shots'][:2]
    if len(pics) < 2 and c: pics.append(_sheet([x[2] for x in c]))
    what = ('their logo in several versions, then ' if files else '') + ('their current website: the home page, then other pages' if orig['shots'] else 'the pictures they show the world')
    read, _ = ai.ask_json(READ.format(name=name, city=city, what=what), pics, valid=lambda d: isinstance(d.get('colors'), list) and isinstance(d.get('visitors_do'), list), timeout=240, best=True)
    o = {'v': V, 'logo': logo, 'names': list(files), 'read': read}
    for n, b in files.items(): _st(f'{at}-{n}.png', b, 'image/png')
    if files: _st(at + '-sheet.jpg', sheet)
    _st(at + '.json', json.dumps(o).encode(), 'application/json'); o['files'] = files; o['sheet'] = sheet if files else None; return o


if __name__ == '__main__':
    from reader import original
    F = json.load(open(f'/tmp/lo/F-{sys.argv[1]}.json')); o = get(sys.argv[1], F, original.get(sys.argv[1], F), '--fresh' in sys.argv)
    if o['sheet']: open(f'/tmp/orig/brand-{sys.argv[1]}.jpg', 'wb').write(o['sheet'])
    print(sys.argv[1], json.dumps(o['logo']), o['names'], json.dumps(o['read'])[:700])
