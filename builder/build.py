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
    req = urllib.request.Request(f'{U}/storage/v1/object/radix-sites/{path}', data=data, method='POST',
                                 headers={'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': ctype, 'x-upsert': 'true', 'cache-control': 'max-age=31536000'})
    urllib.request.urlopen(req, timeout=60).read()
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

HERO_MIN_W, ABOUT_MIN_W, GAL_MIN_W, HALF_HERO_MIN_W = 1240, 760, 520, 540

def render_design(F, st, c, imgs, logo, sid, logo_orig=None):
    brief = F.get('brief') or {}; names = brief.get('names') or {'offer': 'Services', 'photos': 'Photos', 'about': 'About'}
    rec, tones = st['rec'], st['tones']
    lead = F.get('lead') or {}
    name = clean_name(lead.get('name') or F.get('site_name') or F.get('title'))
    phone_txt, phone_d = fmt_phone(lead.get('phone') or next(iter(F.get('phones') or []), ''))
    if phone_d and phone_d not in FX.phone_set(F): phone_txt = phone_d = None
    email = brief.get('email') if brief else (F.get('emails') or [None])[0]
    addr = lead.get('address') or (F.get('business') or {}).get('address'); city = lead.get('city')
    maps = google_listing(F); acts = actions(F, phone_txt, phone_d, email, maps); one = acts[0]; two = acts[1] if len(acts) > 1 else None
    def btn(a, track, cls='primary'):
        out = ' target="_blank" rel="noopener"' if a['href'].startswith('http') else ''
        return f'<a class="rx-btn rx-btn-{cls}" data-track="{track}" href="{e(a["href"])}"{out}>{e(a["label"])}</a>'
    hours = hours_rows(F)
    social = [(SOC_NAMES.get(k, k.title()), k, v) for k, v in (F.get('social') or {}).items() if isinstance(v, str) and v.startswith('http')]
    # sharp enough for where it is shown (checker: 0.9x on PC, 1.4x on phone)
    hero = rec['hero']; big = lambda i: i['w'] >= i['h'] and i['w'] >= HERO_MIN_W; half = lambda i: i['w'] >= HALF_HERO_MIN_W and i['w'] >= i['h'] * .55
    tops = sorted((i for i in imgs if i.get('top')), key=lambda i: i['top'])      # the ones judged strong enough to come first
    hero_img = next((i for i in tops if big(i)), None)
    if not hero_img or (hero in ('split', 'offset') and half(tops[0])):     # the best one can stand beside the words even when it is too small to fill the screen
        small = next((i for i in tops if half(i)), None)
        if small and (not hero_img or hero in ('split', 'offset')): hero_img = small
        if hero_img and not big(hero_img) and hero not in ('split', 'offset'): hero = 'split'
    if hero == 'cover' and hero_img and not hero_img.get('calm'):      # words never sit on faces or signs
        calm = next((i for i in tops if big(i) and i.get('calm')), None)
        if calm: hero_img = calm
        else: hero = 'split'
    rest = [i for i in imgs if i is not hero_img and i['w'] >= GAL_MIN_W]
    about_img = next((i for i in rest if i['w'] >= ABOUT_MIN_W), None)
    gallery = [i for i in rest if i is not about_img]
    if len(gallery) < 6 or rec['gallery'] in ('wide', 'collage'): gallery = [i for i in gallery if i['w'] >= 700]      # two across needs a sharper photo than three across
    gallery = gallery[:next((n for n in (12, 9, 6, 4, 3, 2) if len(gallery) >= n), 0)]
    if rec['gallery'] in ('wide', 'mosaic'):      # the big places go to wide, sharp photos
        gallery.sort(key=lambda i: not (i['w'] >= 1150 and i['w'] >= i['h'] * 1.2))
    gal_style = rec['gallery'] if len(gallery) in (3, 6, 9, 12) and not (rec['gallery'] == 'wide' and len(gallery) > 6) else 'grid'
    need_big = {'wide': 2 if len(gallery) > 3 else 1, 'mosaic': 1, 'collage': 0}.get(gal_style, 0)
    if any(i['w'] < 1150 or i['w'] < i['h'] * 1.05 for i in gallery[:need_big]): gal_style = 'grid'
    if gal_style == 'wide' and len(gallery) > 3: gallery.insert(3, gallery.pop(1))
    about_look = rec['about']
    if about_look in ('centered', 'columns') and about_img and not (about_img['w'] >= 1150 and about_img['w'] >= about_img['h'] * 1.2):
        about_look = 'media-right'
    k = 1 if len(c['headline']) <= 20 else .88 if len(c['headline']) <= 32 else .7 if len(c['headline']) <= 50 else .52
    t = lambda b: 't-' + tones[b]
    def img(i, eager=False):
        return f'<img src="{e(i["url"])}" data-orig="{e(i["src"])}" width="{i["w"]}" height="{i["h"]}" alt="{e(i.get("alt") or name)}" {"fetchpriority=high" if eager else "loading=lazy"} decoding="async"{fit_style(i)}>'
    nav_l = {}; blocks = {}; top = ''; end = ''
    if c.get('people') and re.search(r'(?i)meet|team|people|staff|attorneys', names['about']): names = {**names, 'about': 'About'}      # the team has its own part
    label = brief.get('label') or (lead.get('niche') or '').title()
    eyebrow = ' · '.join(x for x in [label, city] if x)
    biz = F.get('business') or {}; rating = biz.get('rating') or lead.get('rating'); nrev = biz.get('reviews') or lead.get('reviews')
    if c.get('show_rating') is False: rating = None      # the editor judged the owner would not want it shown
    rt = ''
    if rating and nrev:
        r = float(rating)      # stars drawn as one picture, filled exactly as far as the rating goes
        star = 'M10 1.6l2.5 5.3 5.8.8-4.2 4 1 5.7L10 14.7l-5.1 2.7 1-5.7-4.2-4 5.8-.8z'
        five = ''.join(f'<path transform="translate({n * 22})" d="{star}"/>' for n in range(5))
        rt = (f'<div class="rx-rating"><span class="rx-rating-num">{r:.1f}</span><svg class="rx-stars" viewBox="0 0 108 20" role="img" aria-label="{r:.1f} out of 5 stars">'
              f'<g class="off">{five}</g><g class="on" clip-path="url(#rxsc)">{five}</g><clipPath id="rxsc"><rect width="{(int(r) + (r % 1)) * 22 - (2 if r == int(r) else 0):.1f}" height="20"/></clipPath></svg><span class="rx-rating-note">from {int(nrev):,} Google reviews</span></div>')
    top = (f'<section class="rx-hero h-{hero} f-{rec["hero_frame"]} p-{rec["hero_text"]} {rec["hero_height"]} {t("hero")}{" rx-has-media" if hero_img else ""}" id="top" data-sec="hero"><div class="rx-wrap rx-hero-in"><div class="rx-hero-text">'
                 + (f'<p class="rx-eyebrow">{e(eyebrow)}</p>' if eyebrow else '') + f'<h1 style="--k:{k}">{e(c["headline"])}</h1>'
                 + (f'<p class="rx-lead">{e(c["subhead"])}</p>' if c['subhead'] else '')
                 + '<div class="rx-actions">' + btn(one, 'cta-hero') + (btn(two, 'cta-second', 'ghost') if two else '')
                 + '</div>' + rt + '</div>' + (f'<figure class="rx-hero-media">{img(hero_img, True)}</figure>' if hero_img else '') + '</div></section>')
    def offers(rows, sec, title, eyebrow, look, tone):
        plain = sum(bool(x.get('desc')) for x in rows) * 2 < len(rows)      # mostly names: small boxes, not big empty ones
        if len(rows) > 9 and look in ('cards', 'tiles'): look = 'lines'     # a real menu or price list reads as a list
        shown = any(x.get('img') for x in rows)
        if shown: rows = [{**x, 'desc': x['desc'] if len(x.get('desc') or '') <= 90 else ''} for x in rows]      # the long story is on the product's own page
        if shown: rows, look, plain = sorted(rows, key=lambda x: not x.get('img')), 'shop', False
        price = lambda x: f'<span class="rx-price">{e(x["price"])}</span>' if x.get('price') else ''
        cards = ''.join('<article class="rx-svc">' + (f'<figure class="rx-prod">{img(x["img"])}</figure>' if x.get('img') else '') + f'<h3{" class=has-price" if x.get("price") else ""}><span>' + (f'<a data-track="product" href="{e(x["href"])}" target="_blank" rel="noopener">' if x.get("href") else "") + f'{e(x["name"]).replace("/", "/<wbr>")}' + ("</a>" if x.get("href") else "") + f'</span>{price(x)}</h3>' + (f'<p>{e(x["desc"])}</p>' if x.get('desc') else '') + '</article>' for x in rows)
        return (f'<section class="rx-services s-{look} t-{tone}" id="{sec}" data-sec="{sec}"><div class="rx-wrap"><div class="rx-head">' + (f'<p class="rx-eyebrow">{e(eyebrow)}</p>' if eyebrow else '') + f'<h2>{e(title)}</h2></div><div class="rx-svc-grid{" b5-plain" if plain else ""}">{cards}</div></div></section>')
    if c['services']:
        nav_l['services'] = names['offer']
        blocks['services'] = offers(c['services'], 'services', names['offer'], 'What we do' if names['offer'] == 'Services' else '', rec['services'], tones['services'])
    ticks = ('<ul class="b5-ticks">' + ''.join(f'<li>{e(h)}</li>' for h in c['highlights']) + '</ul>') if c['highlights'] else ''
    if c['about'] or ticks:
        nav_l['about'] = names['about']
        blocks['about'] = (f'<section class="rx-about a-{about_look} {t("about")}{" rx-has-media" if about_img else ""}" id="about" data-sec="about"><div class="rx-wrap rx-about-in"><div class="rx-about-text">'
                     f'<p class="rx-eyebrow">{e(name)}</p><h2>{e(names["about"] if names["about"] != "About" else "About " + name)}</h2><div class="b5-txt">' + ''.join(f'<p>{e(x)}</p>' for x in c['about']) + f'{ticks}</div></div>'
                     + (f'<figure class="rx-about-media">{img(about_img)}</figure>' if about_img else '') + '</div></section>')
    if c.get('more'):
        nav_l['more'] = c['more']['title']
        blocks['more'] = offers(c['more']['items'], 'more', c['more']['title'], '', 'lines' if rec['services'] != 'lines' else 'columns', 'base')
    if c.get('people'):
        if any(p.get('img') for p in c['people'][1:]): c['people'].sort(key=lambda p: not p.get('img'))
        nav_l['people'] = 'Meet the team' if len(c['people']) > 1 else 'Meet ' + c['people'][0]['name'].split()[0]
        faces = any(p.get('img') for p in c['people'])
        cards = ''.join('<article class="rx-person">' + (f'<figure>{img(p["img"])}</figure>' if p.get('img') else f'<figure class="rx-mono" aria-hidden="true"><svg viewBox="0 0 100 115"><text x="50" y="60" text-anchor="middle" dominant-baseline="central">{e(initials(p["name"]))}</text></svg></figure>' if faces else '') + f'<h3>{e(p["name"])}</h3>' + (f'<p class="rx-role">{e(p["role"])}</p>' if p['role'] else '') + (f'<p>{e(p["desc"])}</p>' if p['desc'] else '') + '</article>' for p in c['people'])
        blocks['people'] = f'<section class="rx-people t-base" id="people" data-sec="people"><div class="rx-wrap"><div class="rx-head"><h2>{e(nav_l["people"])}</h2></div><div class="rx-ppl{" told" if any(p["desc"] for p in c["people"]) else ""}" style="--n:{len(c["people"]) if len(c["people"]) in (2, 3, 4, 5) else 1 if len(c["people"]) == 1 else 3 if len(c["people"]) in (6, 9) else 4}">{cards}</div></div></section>'
        if re.search(r'(?i)team|people|staff|attorney|meet', names['photos']): names = {**names, 'photos': 'Photos'}
    if gallery:
        nav_l['gallery'] = names['photos']
        blocks['gallery'] = (f'<section class="rx-gallery g-{gal_style} {t("gallery")}" id="gallery" data-sec="gallery"><div class="rx-wrap"><div class="rx-head"><h2>{e(names["photos"])}</h2></div>'
                     f'<div class="b5-gal n{len(gallery)}">' + ''.join(f'<figure>{img(i)}</figure>' for i in gallery) + '</div></div></section>')
    if c['reviews']:      # the Google rating stands at the top of the page, never over quotes that came from somewhere else
        q = ''.join(f'<blockquote class="rx-quote{" short" if len(x["quote"]) < 170 else ""}">\u201c{e(x["quote"])}\u201d' + (f'<cite>{e(x["who"])}</cite>' if x.get('who') else '') + '</blockquote>' for x in c['reviews'])
        blocks['proof'] = (f'<section class="rx-proof q-{rec["quotes"]} {t("proof")}" id="reviews" data-sec="proof"><div class="rx-wrap rx-proof-in"><div class="rx-head"><h2>What people say</h2></div>' + (f'<div class="rx-quotes">{q}</div>' if q else '') + '</div></section>')
    if phone_d or addr or hours or email:
        nav_l['contact'] = 'Contact'
        tbl = ''.join(f'<tr><th>{e(d)}</th><td>{e(t)}</td></tr>' for d, t in hours)
        end = (f'<section class="rx-contact {t("contact")}" id="contact" data-sec="contact"><div class="rx-wrap rx-contact-in"><div class="rx-contact-main"><div>'
                     + '<h2>Get in touch</h2>'
                     + (f'<a class="rx-phone" data-track="phone" href="tel:+1{phone_d}">{e(phone_txt)}</a>' if phone_d else '') + '</div><div>'
                     + ((f'<p class="rx-contact-line"><a data-track="address" href="{e(maps)}" target="_blank" rel="noopener">{e(addr)}</a></p>' if maps else f'<p class="rx-contact-line">{e(addr)}</p>') if addr else '')
                     + (f'<p class="rx-contact-line"><a data-track="email" href="mailto:{e(email)}">{e(email)}</a></p>' if email else '')
                     + '<div class="rx-actions">' + btn(one, 'cta-contact') + (btn(two, 'cta-contact-second', 'ghost') if two else '')
                     + '</div></div></div>' + (f'<div class="rx-hours"><h3>Hours</h3><table>{tbl}</table></div>' if tbl else '') + '</div></section>')
    soc = ''.join(f'<a data-track="link-{slug(k)}" href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a>' for n, k, u in social)
    order = [b for b in st['order'] if b in blocks]
    if 'more' in blocks and 'more' not in order: order.append('more')
    if 'people' in blocks: order.insert(order.index('about') + 1 if 'about' in order else len(order), 'people')
    parts = [top] + [blocks[b] for b in order] + [end]
    navhtml = ''.join(f'<a data-track="nav-{n}" href="#{n}">{e(nav_l[n])}</a>' for n in [*order, 'contact'] if n in nav_l)
    wide = bool(logo) and logo_ratio(logo) >= 1.55      # a wide logo already spells the name out
    logo_html = f'<img class="rx-logo{" wide" if wide else ""}" src="{e(logo)}" data-orig="{e(logo_orig or logo)}" alt="{e(name) if wide else ""}">' if logo else ''
    gcss = st['google']
    tracker = open(os.path.join(ROOT, 'tracker', 'tracker.js')).read().replace('</', '<\\/')
    desc = c['subhead'] or F.get('description') or ''
    og = f'<meta property="og:image" content="{e(hero_img["url"])}">' if hero_img else ''
    title = name + (f' | {label} in {city}' if city and label else '')
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(title)}</title><meta name="description" content="{e(desc)}"><meta name="robots" content="noindex">'
            f'<meta property="og:title" content="{e(name)}">{og}<meta name="rx-style" content="{e(st["id"])}"><meta name="rx-ref" content="{e(st["ref"])}">'
            f'<script>{THEME_JS % st["native"]}</script>'
            + (f'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{e(gcss)}">' if gcss else '')
            + f'<style>\n{st["css"]}</style></head><body class="{st["body"]}">'
            f'<header class="rx-header {t("hero")}" data-sec="header"><div class="rx-wrap rx-bar"><a class="rx-brand" href="#top" data-track="brand">{logo_html}{'' if wide else f'<span class="b5-name">{e(name)}</span>'}</a>'
            f'<nav class="rx-nav">{navhtml}</nav><button class="rx-theme" id="rxTheme" type="button" data-track="theme-switch" aria-label="Switch light and dark">{THEME_ICON}</button>'
            + btn({**one, 'label': one['short']}, 'cta-top') + '</div></header><main>'
            + ''.join(parts) +
            f'</main><footer class="rx-footer {t("footer")}" data-sec="footer"><div class="rx-wrap rx-footer-in"><div class="rx-footer-name">{e(name)}</div>'
            f'<nav class="rx-social">{soc}</nav><p class="rx-credit">Site preview by Williams &amp; Co\u2122</p></div>' + (f'<div class="rx-wrap rx-legal">' + ''.join(f'<p>{e(x)}</p>' for x in c['legal']) + '</div>' if c.get('legal') else '') + '</footer>'
            + btn(one, 'cta-callbar').replace('class="rx-btn rx-btn-primary"', 'class="b5-callbar"') +
            f'<script>{SWITCH_JS}</script><script data-site="{e(sid)}">{tracker}</script></body></html>')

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
        st, ref, why = REFS.choose(F, a.version, bool(os.environ.get('RX_OTHER_STYLE')), json.loads(os.environ.get('RX_PLAN') or 'null'), problems)   # Connor's picks, read live
        detail['style'] = st['id']; detail['reference'] = {'id': ref['id'], 'url': ref['url'], 'found_under': ref['search_label'], 'fit': why['fit'], 'why': why['why'], 'adapt': why['adapt']}
        C = FX.corpus(F)
        t1 = time.time(); imgs, notes = gather_images(F, sid, not a.no_upload); imgs, detail['photo_pick'] = choose_photos(imgs, name, F['brief'], problems=problems); logo, logo_orig = gather_logo(F, sid, not a.no_upload)
        detail['images'] = len(imgs); detail['logo'] = bool(logo); detail['image_seconds'] = round(time.time() - t1, 1)
        t1 = time.time(); c, info = copy_writer.write(F, a.version, C, seen(os.environ.get('RX_FIRST') or ''), problems, len(imgs)); detail['copy'] = info; detail['copy_seconds'] = round(time.time() - t1, 1)
        if sum(bool(x.get('price')) for x in c['services']) >= 3 and (F.get('store') or F['brief']['action']['do'] == 'shop'): detail['products'] = labeled_photos(F, c['services'], sid, not a.no_upload, 'product', 3)
        if c.get('people'):
            detail['people_photos'] = labeled_photos(F, c['people'], sid, not a.no_upload, 'person', 1); faces = [p['img']['ahash'] for p in c['people'] if p.get('img')]
            left = [i for i in imgs if base_key(i['src']) not in F.get('_shown', ()) and not any(bin(i['ahash'] ^ x).count('1') <= 20 for x in faces)]      # a portrait shown with its name is not shown again among the photos
            if any(i.get('top') for i in left) or not any(i.get('top') for i in imgs): imgs = left
        page = render_design(F, st, c, imgs, logo, sid, logo_orig)
        probs = final_check(page, F, sid, C)
        if probs: raise RuntimeError('facts check failed: ' + '; '.join(probs[:5]))
        detail['sections'] = re.findall(r'data-sec="([^"]+)"', page)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, 'w', encoding='utf-8').write(page)
        from design import trace as TR
        b = F['brief']; acts = [x['do'] for x in actions(F, *fmt_phone(lead.get('phone') or next(iter(F.get('phones') or []), '')), b.get('email'), google_listing(F))[:2]]
        own = [{'title': 'Words', 'now': f"All of it is the business's own writing, picked from {info['lines']} lines it published. The headline is from: {info.get('headline_from') or 'their page'}"},
               {'title': 'Photos', 'now': f"{len(imgs)} of the {(detail['photo_pick'] or {}).get('shown') or 0} photos the business published. {(detail['photo_pick'] or {}).get('why') or ''}".strip()},
               {'title': 'Main button', 'now': f"{', then '.join(acts)}. {b.get('customers') or ''}"}, {'title': 'Section names', 'now': ', '.join(b['names'].values())}, {'title': 'The feel it aimed for', 'now': b.get('feel') or ''}]
        refs_ = {**why['_refs'], str(ref['id']): ref}
        tr = TR.build(ref, why['_base'], why, st, refs_, {i: REFS.locate(r, why['_recs'].get(i) or why['_base']) for i, r in refs_.items()}, {'own': own, 'recs': why['_recs']})
        json.dump({'headline': c['headline'], 'subhead': c['subhead'], 'trace': tr}, open(state, 'w'))
        detail['seconds'] = round(time.time() - t0, 1); detail['bytes'] = len(page)
        if not a.no_log: log(a.lead, True, detail)
        print(f"built {sid} -> {a.out} ({len(page)//1024} KB, style {st.get('id')}, {len(imgs)} images, {detail['seconds']}s, copy by {info['model']})")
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
