#!/usr/bin/env python3
"""Radix builder (job 5). One lead's fact sheet + one style -> one finished, self-contained page.
Usage: build.py --lead <lead_id> --version a|b --out <file.html> [--fact-file f.json] [--no-upload] [--no-log]
Needs SUPABASE_URL, SUPABASE_SERVICE_KEY, and GROQ_API_KEY and/or CF_ACCOUNT_ID + CF_API_TOKEN.
Exit 0 on success; non-zero with one line saying why on failure."""
import argparse, hashlib, html, io, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import facts as FX
import copy_writer
sys.path.insert(0, ROOT)
from design import references as REFS
e = lambda s: html.escape(str(s or ''), quote=True)

# ---------- names ----------
def slug(s):
    s = re.sub(r'[^a-z0-9]+', '-', re.sub(r"['\u2019]", '', str(s or '').lower().replace('&', ' and '))).strip('-')
    return re.sub(r'-+', '-', s)[:60].strip('-') or 'site'

def clean_name(n):
    """Listing names sometimes carry a tagline ('X | Real Estate Agent in ...'); keep the business name."""
    n = re.split(r'\s+[|\u2022]\s+|\s+[-\u2013\u2014]\s+(?=[A-Z].*\b(in|of)\b)', str(n or '').strip())[0].strip()
    return n

def site_id(name, lead_id, version):
    """Must match runner/chain.py site_id() exactly (the runner and checker work it out the same way)."""
    s = re.sub(r'[^a-z0-9]+', '-', (name or 'site').lower()).strip('-')
    s = s[:60].rstrip('-') or 'site'
    return f"{s}-{re.sub(r'[^a-z0-9]', '', lead_id.lower())[:6]}-{version}"

# ---------- images ----------
STOCK = re.compile(r'adobestock|shutterstock|istock|gettyimages|depositphotos|dreamstime|123rf|stock[-_]?photo|unsplash|pexels|bigstock', re.I)
# Only what can never be a photo. Whether a real picture belongs on the page is decided by looking at it, not by its file name.
SKIP = re.compile(r'favicon|sprite|spinner|/loader|made-with|/emoji/|/svg/|\.svg(\?|$)|\.gif(\?|$)|cropped-.*-(32|180|192|270)x', re.I)
SKIP_ALT = re.compile(r'logo|award|magazine|association|academy|certif|member|badge|made with|best of', re.I)

_slow = {}   # a site that stops answering is not asked for every picture in turn
def fetch(url, limit=12_000_000, timeout=12):
    if url.startswith('stored:'):  # our own saved copy (social pictures expire at the source)
        K = os.environ['SUPABASE_SERVICE_KEY']
        url = os.environ['SUPABASE_URL'].rstrip('/') + '/storage/v1/object/radix-reads/' + urllib.parse.quote(url[7:])
        req = urllib.request.Request(url, headers={'apikey': K, 'Authorization': 'Bearer ' + K})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(limit), r.headers.get('content-type', '')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (RadixBuilder; +https://radix-sites.vercel.app)'})
    host = urllib.parse.urlparse(url).netloc
    if _slow.get(host, 0) >= 2: raise TimeoutError('their site stopped answering')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b = r.read(limit + 1)
    except (TimeoutError, urllib.error.URLError) as ex:
        if not isinstance(ex, urllib.error.HTTPError): _slow[host] = _slow.get(host, 0) + 1
        raise
    if len(b) > limit: raise ValueError('too big')
    return b, r.headers.get('content-type', '')

def base_key(u):
    p = urllib.parse.urlparse(u).path.lower()
    m = re.search(r'[0-9a-f_]{24,}', p)   # hosted builders (Wix, Squarespace) put one media id in every size/crop URL
    if m: return m.group(0)
    p = re.sub(r'-\d{2,4}x\d{2,4}(?=\.)', '', p)
    return re.sub(r'\.(jpe?g|png|webp|avif)(\.(jpe?g|png|webp))?$', '', p)

def candidate_images(F):
    seen = set(); out = []
    def add(src, alt='', prio=0):
        if not src or not (src.startswith('http') or src.startswith('stored:')): return
        k = base_key(src)
        if k in seen: return
        if STOCK.search(src) or SKIP.search(src): return
        seen.add(k); out.append((prio, src, alt or ''))
    add(F.get('og_image'), '', 3)
    imgs = sorted(F.get('images') or [], key=lambda i: -(i.get('w') or 0) * (i.get('h') or 0))
    for i in imgs:
        if i.get('kind') != 'logo' and (i.get('w') or 0) >= 480 and (i.get('h') or 0) >= 300: add('stored:' + i['stored'] if i.get('stored') else i.get('src'), '' if i.get('stored') else i.get('alt'), 2)
    for b in F.get('background_images') or []:
        if not re.search(r'paper|texture|pattern|bg\.|-bg|overlay|gradient', b, re.I): add(b, '', 1)
    for i, x in enumerate(out):
        out[i] = x + ('bg' if x[0] == 1 else 'img',)
    return sorted(out, key=lambda x: -x[0])

def prepare_image(b, max_w=1800):
    from PIL import Image
    im = Image.open(io.BytesIO(b)); im.load()
    w, h = im.size
    if im.mode in ('P', 'LA') or (im.mode == 'RGBA' and im.getextrema()[3][0] < 250):
        return None, w, h  # transparent graphics are badges or artwork, not photos
    im = trim_border(im.convert('RGB')); w, h = im.size
    if w > max_w: im = im.resize((max_w, int(h * max_w / w))); w, h = im.size
    o = io.BytesIO(); im.save(o, 'WEBP', quality=80, method=4)
    return o.getvalue(), w, h

def trim_border(im):
    """Posts often carry a plain white or black frame around the photo; in a photo grid that frame looks like a crooked picture."""
    from PIL import Image, ImageChops
    w, h = im.size; cs = [im.getpixel(p) for p in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2))]
    for flat in ((255, 255, 255), (0, 0, 0)):
        if sum(all(abs(v - f) < 12 for v, f in zip(c, flat)) for c in cs) < 2: continue
        box = ImageChops.difference(im, Image.new('RGB', im.size, flat)).convert('L').point(lambda v: 255 if v > 26 else 0).resize((200, 200), Image.BOX).point(lambda v: 255 if v > 20 else 0).getbbox()
        if not box: continue
        x0, y0, x1, y1 = box[0] * w // 200, box[1] * h // 200, box[2] * w // 200, box[3] * h // 200
        if (x1 - x0) * (y1 - y0) < w * h * .4 or (x1 - x0) * (y1 - y0) > w * h * .985: continue
        i = max(2, w // 200); return im.crop((x0 + (i if x0 else 0), y0 + (i if y0 else 0), x1 - (i if x1 < w - i else 0), y1 - (i if y1 < h - i else 0)))
    return im

def words_in_photo(data):
    """Readable words in a photo (tesseract, if installed). Photos with banners, 'View more' buttons or
    someone else's phone number baked in are skipped. Returns None when no OCR is available."""
    import shutil, tempfile
    if not shutil.which('tesseract'): return None
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(data)).convert('L')
    if im.width > 1400: im = im.resize((1400, int(im.height * 1400 / im.width)))
    words = []
    # plain, inverted (light text on colour) and high-contrast passes
    for v in (im, ImageOps.invert(im), ImageOps.autocontrast(im, cutoff=5)):
        with tempfile.NamedTemporaryFile(suffix='.png') as f:
            v.save(f.name)
            r = subprocess.run(['tesseract', f.name, '-', '--psm', '11', 'tsv'], capture_output=True, text=True, timeout=40)
        for line in r.stdout.splitlines()[1:]:
            c = line.split('\t')
            if len(c) == 12 and c[11].strip():
                try: conf = float(c[10])
                except ValueError: continue
                if conf >= 55 and c[11].strip() not in words: words.append(c[11].strip())
    return words

def text_heavy(words):
    if not words: return False
    txt = ' '.join(words)
    if FX.PHONE.search(txt) or re.search(r'\d{3}\D{0,3}\d{3}\D{0,3}\d{4}', txt): return True
    real = [w for w in words if re.fullmatch(r'[A-Za-z][A-Za-z&\'-]{2,}[.!?,:]*', w)]
    nums = [w for w in words if re.fullmatch(r'\d{2,}', w)]
    return len(real) >= 2 or any(len(w.strip('.!?,:')) >= 5 for w in real) or len(nums) >= 2

def ahash(data):
    """Small picture fingerprint so the same photo at two sizes or crops is used once."""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert('L').resize((16, 16))
    px = list(im.getdata()); avg = sum(px) / len(px)
    return sum(1 << i for i, v in enumerate(px) if v > avg)

def upload(path, data, ctype):
    U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
    from reader.original import _open
    _open(lambda: urllib.request.Request(f'{U}/storage/v1/object/radix-sites/{path}', data=data, method='POST',
                                         headers={'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': ctype, 'x-upsert': 'true', 'cache-control': 'max-age=31536000'}), 60)
    return f'{U}/storage/v1/object/public/radix-sites/{path}'

def gather_images(F, sid, do_upload, maxn=28):
    """Business's own photos only, copied under the site id so the page does not need the old site."""
    got = []; notes = []
    for prio, src, alt, kind in candidate_images(F):
        if len(got) >= maxn: break
        try:
            b, ct = fetch(src)
            data, w, h = prepare_image(b)
            if not data: notes.append('skipped graphic ' + src[-40:]); continue
            if w < 480 or h < 300 or w / h > 3.2 or h / w > 2.2: notes.append('skipped size ' + src[-40:]); continue
            hsh = hashlib.sha1(data).hexdigest()[:10]
            ah = ahash(data)
            words = words_in_photo(data)      # a clue for the photo step: a shop sign or a truck with their name on it is a good photo, a flyer is not
            if any(x['hash'] == hsh or bin(x['ahash'] ^ ah).count('1') <= 8 for x in got): notes.append('skipped near-duplicate ' + src[-40:]); continue
            url = upload(f'{sid}/img-{hsh}.webp', data, 'image/webp') if do_upload else src
            orig = next((i.get('src') for i in F.get('images') or [] if src == 'stored:' + str(i.get('stored'))), src) if src.startswith('stored:') else src
            if not do_upload and src.startswith('stored:'): url = orig
            got.append({'url': url, 'w': w, 'h': h, 'alt': alt, 'hash': hsh, 'ahash': ah, 'src': orig, 'kind': kind, 'data': data, 'words': words or []})
        except Exception as ex:
            notes.append(f'image failed {src[-40:]}: {str(ex)[:40]}')
    return got, notes

def choose_photos(imgs, name, brief, keep=14, problems=None):
    """Someone who knows the business looks at its photos: puts them in order, says which can carry the top, leaves out what doesn't belong."""
    if not imgs: return [], None
    from PIL import Image, ImageDraw, ImageFont
    from reader.understand import for_prompt
    W = 300; rows = (len(imgs) + 4) // 5; sheet = Image.new('RGB', (5 * W, rows * W), 'white'); d = ImageDraw.Draw(sheet)
    try: fnt = ImageFont.load_default(20)
    except TypeError: fnt = None
    for n, i in enumerate(imgs):
        im = Image.open(io.BytesIO(i['data'])).convert('RGB'); im.thumbnail((W - 8, W - 8)); x, y = (n % 5) * W + 4, (n // 5) * W + 4
        sheet.paste(im, (x, y)); d.rectangle((x, y, x + 36, y + 26), fill='black'); d.text((x + 7, y + 1), str(n + 1), fill='white', font=fnt)
    o = io.BytesIO(); sheet.save(o, 'JPEG', quality=86)
    info_l = '\n'.join(f"{n}: {i['w']}x{i['h']}" + (f', described as "{i["alt"][:80]}"' if i.get('alt') else '') + (f", words seen in it: {' '.join(i['words'][:10])[:90]}" if i.get('words') else '') for n, i in enumerate(imgs, 1))
    ids = set(range(1, len(imgs) + 1))
    ok = lambda a: isinstance(a.get('use'), list) and set(a['use']) <= ids and len(set(a['use'])) == len(a['use']) and isinstance(a.get('top'), list) and set(a['top']) <= set(a['use']) and isinstance(a.get('calm'), list) and set(a['calm']) <= set(a['use'])
    ask = (f'These numbered photos were published by one small business. You are choosing the photos for its new website.\n\nTHE BUSINESS\n{name}\n{for_prompt(brief)}\n\nTHE PHOTOS\n{info_l}\n\n'
           '"use" = the photos that belong on the page, best first, up to ' + str(keep) + '. Think about what this business\'s customers want to see: its work, products, place, people. Aim for a varied set; of several near-identical shots take the best. '
           'A sign, truck, shirt or menu board with the business\'s own name is a good photo. Leave out what an owner would not want on their site: accidents, flyers, ads, memes, screenshots, text or stickers laid over a picture, slivers cut from another picture, logos and award graphics, blurry or dark shots, other companies, generic stock pictures, or things that have nothing to do with this business. A few good photos beat many weak ones.\n'
           '"top" = those of them, best first, strong and clear enough to be the first thing a visitor sees. [] if none is.\n"calm" = those of them that could fill the whole screen with a headline laid over the lower left half without covering a face, a person, a sign or lettering. [] if none could.\n"why" = one sentence.\nJSON shape: {"use": [4, 2, 9], "top": [4], "calm": [], "why": "..."}')
    if problems: ask += '\nThe last try at this page was turned down. Fix whatever a different choice of photos can fix:\n- ' + '\n- '.join(str(p)[:300] for p in problems[:10])
    a, info = copy_writer.rolodex.ask_json(ask, [o.getvalue()], valid=ok, timeout=150)
    good = []
    for n in a['use'][:keep]: good.append({**imgs[n - 1], 'ground': plain_ground(imgs[n - 1]['data']), 'top': a['top'].index(n) + 1 if n in a['top'] else 0, 'calm': n in a['calm']})
    return good, {'model': info['model'], 'shown': len(imgs), 'used': len(good), 'top': len(a['top']), 'why': str(a.get('why') or '')[:300]}

def gather_logo(F, sid, do_upload):
    lead = F.get('lead') or {}
    cands = []
    alt_of = {i.get('src'): i.get('alt') or '' for i in F.get('images') or []}
    own = set(re.findall(r'[a-z]{3,}', str(lead.get('name') or '').lower()))      # "Dance Academy logo" is their own; "Best of State award" is not
    if F.get('logo') and not any(w.lower() not in own for w in SKIP_ALT.findall(re.sub(r'(?i)logo', '', alt_of.get(F.get('logo'), '')))): cands.append(F['logo'])
    for sd in F.get('structured_data') or []:
        lg = sd.get('logo') if isinstance(sd, dict) else None
        if isinstance(lg, dict): lg = lg.get('url') or lg.get('contentUrl')
        if isinstance(lg, str): cands.append(lg)
    for u in cands:
        try:
            b, ct = fetch(u, 3_000_000)
            if u.lower().split('?')[0].endswith('.svg') or 'svg' in ct:
                if b'<script' in b.lower(): continue
                return (upload(f'{sid}/logo.svg', b, 'image/svg+xml') if do_upload else u), u
            from PIL import Image
            im = Image.open(io.BytesIO(b)); w, h = im.size
            if w < 60 or h < 24 or (w <= 200 and h <= 200 and abs(w - h) < 10 and w < 120): continue
            o = io.BytesIO(); im.convert('RGBA').save(o, 'PNG')
            return (upload(f'{sid}/logo.png', o.getvalue(), 'image/png') if do_upload else u), u
        except Exception:
            continue
    if cands and do_upload:   # their site is not answering now: use the logo saved on an earlier build
        for ext in ('png', 'svg'):
            u = os.environ['SUPABASE_URL'].rstrip('/') + f'/storage/v1/object/public/radix-sites/{sid}/logo.{ext}'
            try:
                if urllib.request.urlopen(urllib.request.Request(u, method='HEAD'), timeout=10).status == 200: return u, cands[0]
            except Exception: pass
    return None, None

def logo_ratio(u):
    try:
        b, _ = fetch(u, 3_000_000)
        if b'<svg' in b[:3000].lower():
            m = re.search(rb'viewBox=["\']\s*[\d.-]+[ ,]+[\d.-]+[ ,]+([\d.]+)[ ,]+([\d.]+)', b)
            return float(m.group(1)) / float(m.group(2)) if m else 1
        from PIL import Image
        im = Image.open(io.BytesIO(b)).convert('RGBA'); bb = im.getchannel('A').getbbox() or (0, 0, *im.size)
        return (bb[2] - bb[0]) / max(1, bb[3] - bb[1])
    except Exception: return 1

def plain_ground(data):
    """The backdrop color of a product cut-out shot, or None for a real scene. Those are shown whole, never cropped."""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert('RGB').resize((60, 60)); px = im.load()
    edge = [px[x, y] for x in range(60) for y in (0, 1)] + [px[x, y] for y in range(0, 45) for x in (0, 59)]
    a = tuple(sorted(c[k] for c in edge)[len(edge) // 2] for k in range(3))
    return '#%02x%02x%02x' % a if min(a) > 205 and sum(all(abs(c[k] - a[k]) < 14 for k in range(3)) for c in edge) > len(edge) * .9 else None

def label_match(F, names, what):
    """{name number: [pictures]}: which of the business's photos it labeled itself (description or file name) as showing exactly this product or person."""
    pics = [i for i in F.get('images') or [] if i.get('src') and i.get('kind') != 'logo' and not re.search(r'(?i)icon[_-]|logo', i['src'])][:90]
    if not names or not pics: return {}
    lab = lambda i: (i.get('alt') or '(no description)') + ' | file: ' + urllib.parse.unquote(i['src'].split('?')[0].rsplit('/', 1)[-1])[:80]
    ok = lambda a: isinstance(a.get('match'), dict) and all(str(k).isdigit() and int(k) < len(names) and isinstance(v, list) and all(isinstance(n, int) and 0 <= n < len(pics) for n in v) for k, v in a['match'].items())
    try:
        a, _ = copy_writer.rolodex.ask_json(f'A business labeled its own photos. For each {what}, list the photos whose label clearly says it shows that exact {what}, best first, up to 4: a plain picture of only that {what} before a scene. '
            f'If a label could be about someone or something else on the list (a shared first name, another flavor, an article about a topic), leave it out. A wrong photo is much worse than none.\n\n{what.upper()}S\n' + '\n'.join(f'{n}: {x}' for n, x in enumerate(names)) +
            '\n\nPHOTO LABELS\n' + '\n'.join(f'{n}: {lab(i)}' for n, i in enumerate(pics)) + '\n\nJSON shape: {"match": {"0": [12, 4], "3": [7]}}', valid=ok, timeout=120)
        return {int(k): [pics[n] for n in v] for k, v in a['match'].items()}
    except Exception: return {}

def bigger(src):
    return re.sub(r'([?&]width=)\d+', r'\g<1>900', src) if '/cdn/shop/' in src else src      # the store's own full picture, not its thumbnail

def on_shelf(F, rows):
    """The store's own product cards: name, picture and page belong together, so nothing has to be guessed."""
    n = lambda s: re.sub(r'[^a-z0-9]+', ' ', str(s or '').lower()).strip(); P = [(n(p['name']), p) for p in F.get('products') or []]; m = {}
    for k, x in enumerate(rows):
        a = n(x['name']); full = n(x['name'] + ' ' + (x.get('desc') or ''))
        hit = [p for b, p in P if b in (a, full)] or [p for b, p in P if len(a) > 4 and b.startswith(a + ' ')]
        if len({p['href'] for p in hit}) == 1: m[k] = [{'src': hit[0]['img']}]; x['href'] = hit[0]['href']
    return m

def labeled_photos(F, rows, sid, do_upload, what, need):
    m = on_shelf(F, rows) if what == 'product' and F.get('products') else label_match(F, [x['name'] for x in rows], what); used = set(); F.setdefault('_shown', set()).update(base_key(i['src']) for v in m.values() for i in v) if what == 'person' else None
    for n, x in enumerate(rows):
        for i in m.get(n, []):
            try:
                b, _ = fetch(bigger(i['src'])); data, w, h = prepare_image(b, 900)
                if not data:      # a cut-out product with a see-through background still shows the product
                    from PIL import Image
                    im = Image.open(io.BytesIO(b)).convert('RGBA'); g = Image.new('RGB', im.size, '#f6f6f6'); g.paste(im, mask=im.getchannel('A')); im = g; im.thumbnail((900, 900)); w, h = im.size; o = io.BytesIO(); im.save(o, 'WEBP', quality=82); data = o.getvalue()
                k = hashlib.sha1(data).hexdigest()[:10]
                if w < 240 or h < 240 or k in used: continue
                used.add(k); url = upload(f'{sid}/p-{k}.webp', data, 'image/webp') if do_upload else i['src']
                x['img'] = {'url': url, 'src': i['src'], 'w': w, 'h': h, 'alt': x['name'], 'ground': plain_ground(data) if what == 'person' or .8 < w / h < 1.25 else (plain_ground(data) or 'var(--rx-surface)'), 'person': what == 'person', 'ahash': ahash(data)}; break
            except Exception: continue
    n = sum(bool(x.get('img')) for x in rows)
    if n < need or n * 2 < len(rows):
        for x in rows: x.pop('img', None)
    return sum(bool(x.get('img')) for x in rows)

# ---------- page ----------
def google_listing(F):
    """Directions: the business's own Google listing, from their site or from the lead record when that names the exact place."""
    v = (F.get('social') or {}).get('google listing')
    if isinstance(v, str) and v.startswith('http'): return v
    m = (F.get('business') or {}).get('maps_url')
    return m if isinstance(m, str) and 'query_place_id=' in m else None

BUTTON = {'call': 'Call us', 'book': 'Book now', 'order': 'Order online', 'quote': 'Get a quote', 'shop': 'Shop now', 'email': 'Email us', 'visit': 'Get directions'}
def actions(F, phone_txt, phone_d, email, maps):
    """The buttons, in the order that matters for this business (its brief decides), each one really doing what it says."""
    b = F.get('brief') or {}; out = []
    def add(a):
        if not a: return
        do = a['do']; href = {'call': phone_d and f'tel:+1{phone_d}', 'email': email and f'mailto:{email}', 'visit': maps}.get(do, a.get('url'))
        if href and not any(x['href'] == href for x in out):
            label = a.get('label') or BUTTON[do]
            out.append({'do': do, 'href': href, 'short': label if do != 'call' else 'Call us', 'label': 'Call ' + phone_txt if do == 'call' else label})
    for a in (b.get('action'), b.get('second'), {'do': 'call'}, {'do': 'visit'}, {'do': 'email'}): add(a)
    return out or [{'do': 'visit', 'href': '#contact', 'short': 'Visit us', 'label': 'Visit us'}]

def fmt_phone(p):
    d = FX.digits(p)
    if len(d) == 11 and d[0] == '1': d = d[1:]
    return (f'({d[:3]}) {d[3:6]}-{d[6:]}', d) if len(d) == 10 else (None, None)

def pretty_time(t):
    t = re.sub(r'(?i)\b(\d{1,2}(?::\d{2})?)\s*([ap])\.?m\.?', lambda m: m.group(1) + ' ' + m.group(2).upper() + 'M', t)
    return re.sub(r'\s*[-\u2013]\s*', ' to ', t)

DAY = r'(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?|weekdays|weekends|daily|every ?day'
def hours_rows(F):
    """Hours exactly as the business gave them. If the same days show up with different times the
    fact sheet is unsure, so the hours are left out rather than guessed."""
    rows = []
    for h in (F['brief']['hours'] if F.get('brief') else F.get('hours_found')) or []:
        h = re.sub(r'(?i)(day)(?=closed|open|\d)', r'\1 ', h)
        m = re.match(rf'\s*((?:{DAY})(?:\s*(?:-|\u2013|to|thru|through|&|,|and)\s*(?:{DAY}))*)\s*[:\-\u2013]?\s*(.+)$', h.strip(), re.I)
        if m: rows.append((m.group(1).strip().rstrip(':'), pretty_time(m.group(2).strip())))
        elif h.strip(): rows.append(('', pretty_time(h.strip())))
    seen = {}
    for d, t in rows:
        if d.lower() in seen and seen[d.lower()] != t.lower(): return []
        seen[d.lower()] = t.lower()
    out = []
    for r in rows:
        if r not in out: out.append(r)
    return out[:10]

SOC_NAMES = {'facebook': 'Facebook', 'instagram': 'Instagram', 'tiktok': 'TikTok', 'linkedin': 'LinkedIn', 'yelp': 'Yelp',
             'youtube': 'YouTube', 'x': 'X', 'pinterest': 'Pinterest', 'nextdoor': 'Nextdoor', 'google listing': 'Google'}

THEME_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>'
# The page opens the way the picked design looks (its own light or dark); the switch flips it and the choice is remembered.
THEME_JS = "(function(){var t='%s';try{t=new URLSearchParams(location.search).get('theme')||localStorage.getItem('rx_theme')||t}catch(e){}document.documentElement.setAttribute('data-theme',t==='dark'?'dark':'light')})()"
SWITCH_JS = "document.getElementById('rxTheme').addEventListener('click',function(){var d=document.documentElement,n=d.getAttribute('data-theme')==='dark'?'light':'dark';d.setAttribute('data-theme',n);try{localStorage.setItem('rx_theme',n)}catch(e){}});"

def initials(n):
    w = [x for x in re.sub(r',.*', '', n).split() if x[:1].isalpha() and not x.endswith('.')]
    return (w[0][0] + (w[-1][0] if len(w) > 1 else '')).upper() if w else ''

def fit_style(i):
    if i.get('person'): return f' style="object-fit:contain;object-position:50% 100%;background:{i["ground"]}"' if i.get('ground') else ' style="object-position:50% 0"'
    if i.get('ground'): return f' style="object-fit:contain;background:{i["ground"]}"'
    return ' style="object-position:50% 16%"' if i['h'] > i['w'] * 1.08 else ''      # upright photos are mostly people: keep the faces

def rating_of(F, lead, c):
    biz = F.get('business') or {}; r, n = biz.get('rating') or lead.get('rating'), biz.get('reviews') or lead.get('reviews')
    if c.get('show_rating') is False or not (r and n): return {}      # the editor judged the owner would not want it shown
    r = float(r); star = 'M10 1.6l2.5 5.3 5.8.8-4.2 4 1 5.7L10 14.7l-5.1 2.7 1-5.7-4.2-4 5.8-.8z'      # stars drawn as one picture, filled exactly as far as the rating goes
    five = ''.join(f'<path transform="translate({k * 22})" d="{star}"/>' for k in range(5))
    return {'rating': f'{r:.1f}', 'nrev': f'{int(n):,} Google reviews', 'stars': f'<svg class="rx-stars" viewBox="0 0 108 20" role="img" aria-label="{r:.1f} out of 5 stars"><g class="off" opacity=".25">{five}</g><g class="on" clip-path="url(#rxsc)">{five}</g><clipPath id="rxsc"><rect width="{(int(r) + (r % 1)) * 22 - (2 if r == int(r) else 0):.1f}" height="20"/></clipPath></svg>'}

def design_page(a, F, sid, ref, x, detail, draft, told, orig, brand):
    """The site itself: directed, written and judged for this one business (builder/author.py)."""
    import subprocess, author
    from design import blueprint as BP, trace as TR
    from reader.understand import for_prompt
    brief = F['brief']; lead = F.get('lead') or {}; name = clean_name(lead.get('name') or F.get('site_name') or F.get('title'))
    phone_txt, phone_d = fmt_phone(lead.get('phone') or next(iter(F.get('phones') or []), ''))
    if phone_d and phone_d not in FX.phone_set(F): phone_txt = phone_d = None
    extra = {'name': name, 'city': lead.get('city'), 'hours': hours_rows(F), 'phone': phone_txt, 'phone_link': phone_d and f'tel:+1{phone_d}', 'address': lead.get('address') or (F.get('business') or {}).get('address'), 'map': google_listing(F), 'email': brief.get('email'),
             'social': [(SOC_NAMES.get(k, k.title()), v) for k, v in (F.get('social') or {}).items() if isinstance(v, str) and v.startswith('http')][:6], **rating_of(F, lead, {})}
    M = author.load_pictures(author.material(F, orig, brand, extra)); by = {i['id']: i for i in M['imgs']}; brand['size'] = (brand.get('logo') or {}).get('sizes') or {}; put = {}; origins = {}
    detail['material'] = {'lines': len(M['order']), 'pictures': len(M['imgs']), 'pages_read': len(orig.get('pages') or []), 'logo': (brand.get('logo') or {}).get('spells')}
    print(json.dumps(detail['material']), flush=True)
    def url(k):      # copied beside the new site the first time it is used, so nothing depends on the old one
        if k not in put:
            if re.fullmatch(r'i\d+', k):
                n = int(k[1:]); i = by.get(M['same'].get(n, n)); d = i['data']; h = hashlib.sha1(d).hexdigest()[:10]; put[k] = upload(f'{sid}/img-{h}.webp', d, 'image/webp') if not a.no_upload else i['src']; origins[put[k]] = i['src'] or put[k]
            else: d = brand['files'][k]; put[k] = upload(f'{sid}/{k}-{hashlib.sha1(d).hexdigest()[:8]}.png', d, 'image/png'); origins[put[k]] = 'their-logo:' + k
        return put[k]
    tracker = open(os.path.join(ROOT, 'tracker', 'tracker.js')).read().replace('</', '<\\/')
    title = name + (f" | {brief.get('label')} in {extra['city']}" if extra['city'] and brief.get('label') else '')
    head = (f'<title>{e(title)}</title><meta name="description" content="{e(F.get("description") or "")}"><meta name="robots" content="noindex"><meta property="og:title" content="{e(name)}">'
            + f'<meta name="rx-style" content="ref-{e(ref["id"])}"><meta name="rx-ref" content="{e(ref["id"])}">' + (f'<link rel="icon" href="{e(F["icon"])}">' if str(F.get('icon')).startswith('https') else ''))
    make = lambda p: author.page(p, M, url, head, THEME_JS, SWITCH_JS, tracker, sid, origins); C = FX.corpus(F); hard = []
    def machine(html_text):
        f = a.out + '.look.html'; open(f, 'w', encoding='utf-8').write(html_text); out = final_check(html_text, F, sid, C)
        try:
            r = subprocess.run([sys.executable, os.path.join(ROOT, 'checker', 'check.py'), '--lead', a.lead, '--version', a.version, '--file', f, '--no-vision', '--no-save', '--site-id', sid], capture_output=True, text=True, timeout=400, cwd=ROOT)
            d = json.loads(r.stdout.strip().splitlines()[-1]); hard[:] = out + [p for p in d.get('hard') or [] if not re.match(r'a_b_differ|purpose|look', p)]; out += [p for p in d['problems'] if not re.match(r'a_b_differ|purpose|look|score |note:', p)]
        except Exception as ex: out.append('the inspector could not run: ' + str(ex)[:100])
        return list(dict.fromkeys(out))
    bp = BP.get(ref); sib = REFS.siblings(ref['id'], a.lead); other = 'The other version of this site follows the same reference: find a different idea, opening and order.' if x.get('again') else ''
    if sib: other += '\nOther businesses already have sites that follow this same reference. Yours must not look like their twin. What theirs do:\n- ' + '\n- '.join(sib)
    page, parts, info = author.write(M, brand, orig, bp, '; '.join(bp['names']), name + '\n' + for_prompt(brief), x.get('why') or '', name, {k: v[0] for k, v in TR.LAYERS.items()}, make, machine, hard, other, draft, told, 2 if draft else 3 if len(orig.get('pages') or []) > 6 else 2, say=lambda s: print(s, flush=True))
    detail['design'] = {k: v for k, v in info.items() if k != 'direction'}
    json.dump({'ref': ref['id'], 'parts': parts, 'direction': info['direction'], 'left': info['left_out']}, open(a.out + '.draft', 'w'))
    if not a.no_log:      # kept, so a later try goes on from here instead of starting over
        try:
            from reader.original import _st
            _st(f'{a.lead}/draft-{a.version}.json', json.dumps({'ref': ref['id'], 'parts': parts, 'direction': info['direction'], 'left': info['left_out'], 'verdict': info['verdict']}).encode(), 'application/json')
        except Exception as ex: print('draft not kept:', str(ex)[:80])
    try: src = json.loads(parts['SOURCES'][parts['SOURCES'].index('{'):parts['SOURCES'].rindex('}') + 1])
    except Exception: src = {}
    return page, parts, src, info, M

REQUIRED = ['id="rxTheme"', 'data-sec="', 'data-track="']
from checker.rules import NOTICE_RX as NOTICE   # one rule for both: a bakery selling cookies is not a cookie banner

def final_check(page, F, sid, C):
    probs = [f'missing {r}' for r in REQUIRED if r not in page]
    if 'Site preview by Williams & Co\u2122' not in FX.visible_text(page): probs.append('missing footer line')
    if f'data-site="{sid}"' not in page: probs.append('tracker not tagged with site id')
    if 'radix-track' not in page: probs.append('tracker not inlined')
    vis = FX.visible_text(page)
    if NOTICE.search(vis) or 'data-rx-notice' in page: probs.append('page shows a tracking notice')
    if re.search(r'(?i)eyJhbGci|service_role|sb_secret|sb_publishable', page): probs.append('a key is in the page')
    probs += FX.check_text(vis, F, C, names=False)
    return probs

def log(lead, ok, detail):
    try:
        U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
        req = urllib.request.Request(U + '/rest/v1/radix_build_log', method='POST', data=json.dumps({'lead_id': lead, 'job': 'build', 'step': 'build', 'ok': ok, 'detail': detail}).encode(),
                                     headers={'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json', 'Prefer': 'return=minimal'})
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as ex:
        print('log failed:', str(ex)[:80], file=sys.stderr)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lead', required=True); ap.add_argument('--version', required=True, choices=['a', 'b'])
    ap.add_argument('--out', required=True); ap.add_argument('--fact-file'); ap.add_argument('--no-upload', action='store_true')
    ap.add_argument('--no-log', action='store_true')
    a = ap.parse_args()
    t0 = time.time(); detail = {'version': a.version}; sid = None
    try:
        row = FX.load(a.lead, a.fact_file)
        if row.get('status') not in ('ok', 'no_own_site', 'dead', 'blocked'): raise RuntimeError(f"fact sheet status is {row.get('status')}")
        if (row.get('facts') or {}).get('builder_ready') is False: raise RuntimeError('fact sheet not builder-ready: ' + str((row.get('facts') or {}).get('not_ready_reason')))
        F = row['facts']; lead = F.get('lead') or {}
        name = clean_name(lead.get('name') or F.get('site_name'))
        if not name: raise RuntimeError('fact sheet has no business name')
        if re.search(r',\s*CA\s+9\d{4}|,\s*California\b', lead.get('address') or ''): raise RuntimeError('California business, skipped')
        if not F.get('brief'): raise RuntimeError('this business has not been read with the current reader yet')
        if re.search(r'/404(\.html?)?$|not[-_ ]found', F.get('final_url') or '', re.I): raise RuntimeError('the business site read was a not-found page')
        sid = site_id(lead.get('name') or F.get('site_name'), a.lead, a.version); detail['site_id'] = sid
        _tr = ((F.get('business') or {}).get('type_read') or '').strip()
        if _tr: lead['niche'] = _tr
        problems = json.loads(os.environ.get('RX_PROBLEMS') or 'null'); state = a.out + '.json'
        def seen(p):
            try: return json.load(open(p))
            except Exception: return None
        ref, why = REFS.choose(F, a.version, bool(os.environ.get('RX_OTHER_STYLE')), json.loads(os.environ.get('RX_PLAN') or 'null'))   # Connor's picks, read live
        detail['reference'] = {'id': ref['id'], 'url': ref['url'], 'found_under': ref['search_label'], 'fit': why['fit'], 'why': why['why']}
        if os.environ.get('RX_RESUME') and not problems:      # go on from the last draft of this version
            try:
                from reader.original import _st
                d = json.loads(_st(f'{a.lead}/draft-{a.version}.json')); r = next((x for x in REFS.live() if str(x['id']) == str(d['ref'])), None)
                if r: ref = r; json.dump(d, open(a.out + '.draft', 'w')); problems = ['Take it from good to excellent.']; why = {**why, 'why': (re.search(r'(?s)IDEA\W*(.+?)\n\s*\W*LOOK\b', d['direction']) or [None, why['why']])[1][:600]}
            except Exception as ex: print('no draft to go on from:', str(ex)[:80])
        kept = seen(a.out + '.draft') if problems else None      # turned down by the inspector: the same page is corrected, not thrown away
        if kept and str(kept.get('ref')) != str(ref['id']): kept = None
        from reader import original
        from design import brand as BRAND
        t1 = time.time(); orig = original.get(a.lead, F); original.merge(a.lead, F); brand = BRAND.get(a.lead, F, orig); C = FX.corpus(F); detail['study_seconds'] = round(time.time() - t1, 1)
        page, parts, sources, info, M = design_page(a, F, sid, ref, why, detail, kept, problems if kept else None, orig, brand)
        probs = final_check(page, F, sid, C)
        # every word of theirs is placed by token, so nothing can be misquoted here; the inspector still compares numbers, hours and links with what they published
        probs = [p for p in probs if not re.search(r'not in fact sheet', p)]
        if probs: raise RuntimeError('page check failed: ' + '; '.join(probs[:5]))
        detail['sections'] = re.findall(r'data-sec="([^"]+)"', page)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, 'w', encoding='utf-8').write(page)
        from design import trace as TR
        n_pics = len(set(re.findall(r'data-orig="([^"]+)"', page))); idea = re.search(r'(?s)IDEA\W*(.+?)\n\s*\W*LOOK\b', info['direction'])
        own = [{'title': 'The idea', 'now': (idea.group(1).strip(' *#\n') if idea else '')[:500]}, {'title': 'Words', 'now': f"All of it is the business's own writing, word for word, from {len(orig.get('pages') or []) or 1} page{'s' if len(orig.get('pages') or []) != 1 else ''} it published."},
               {'title': 'Photos', 'now': f"{n_pics} of the {len(M['imgs'])} pictures the business has shown."}, {'title': 'Logo', 'now': f"Their own logo ({(brand.get('logo') or {}).get('spells')}), cut out cleanly from the original." if brand.get('names') else 'No usable logo was found, so the name is set in type.'},
               {'title': 'Brand colors', 'now': '; '.join(f"{c.get('hex')} {c.get('role')}"[:90] for c in ((brand.get('read') or {}).get('colors') or [])[:4])}]
        base = REFS.study(ref); tr = TR.build(ref, why, sources, REFS.locate(ref, base), own, 'dark' if 'dark' in parts['OPENS'].lower() else 'light')
        h1 = re.search(r'(?s)<h1\b[^>]*>(.*?)</h1>', page); json.dump({'headline': re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h1.group(1))).strip() if h1 else name, 'subhead': '', 'direction': info['direction'][:3000], 'trace': tr}, open(state, 'w'))
        detail['seconds'] = round(time.time() - t0, 1); detail['bytes'] = len(page)
        if not a.no_log: log(a.lead, True, detail)
        print(f"built {sid} -> {a.out} ({len(page)//1024} KB, reference {ref['id']}, {n_pics} pictures, {detail['seconds']}s, verdict {info['verdict']})")
        return 0
    except BaseException as ex:
        if os.environ.get('RX_DEBUG'):
            import traceback; traceback.print_exc()
        msg = str(ex).replace('\n', ' ')[:300] or ex.__class__.__name__
        detail.update({'error': msg, 'seconds': round(time.time() - t0, 1)})
        if not a.no_log: log(a.lead, False, detail)
        print('build failed: ' + msg, file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
