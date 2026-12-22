#!/usr/bin/env python3
"""Radix builder (job 5). One lead's fact sheet + one style -> one finished, self-contained page.
Usage: build.py --lead <lead_id> --version a|b --out <file.html> [--fact-file f.json] [--no-upload] [--no-log]
Needs SUPABASE_URL, SUPABASE_SERVICE_KEY, and GROQ_API_KEY and/or CF_ACCOUNT_ID + CF_API_TOKEN.
Exit 0 on success; non-zero with one line saying why on failure."""
import argparse, colorsys, hashlib, html, io, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import facts as FX
import copy_writer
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

# ---------- styles (job 4's design/ when present, else stand-ins) ----------
def styles_dir():
    real = os.path.join(ROOT, 'design')
    if os.path.exists(os.path.join(real, 'pick.py')) and os.path.isdir(os.path.join(real, 'styles')):
        return real, False
    return os.path.join(HERE, 'standin_styles'), True

def pick_style(niche, version, seed=None):
    d, standin = styles_dir()
    picker = os.path.join(d, 'pick.py')
    cmd = [sys.executable, picker, niche or 'local business'] + (['--seed', seed] if seed and not standin else [])
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=ROOT)
    ids = re.findall(r'[A-Za-z0-9_-]+', out.stdout)
    if len(ids) < 2: raise RuntimeError('style picker gave fewer than two styles: ' + (out.stdout + out.stderr)[:120])
    sid = ids[0] if version == 'a' else ids[1]
    if os.environ.get('RX_OTHER_STYLE') and not standin:   # the usual style was turned down twice: try the next best fit, never the other version's style
        for n in range(1, 40):
            more = re.findall(r'[A-Za-z0-9_-]+', subprocess.run([sys.executable, picker, niche or 'local business', '--seed', f'{seed}-{version}{n}'], capture_output=True, text=True, timeout=60, cwd=ROOT).stdout)
            alt = next((x for x in more[:2] if x not in ids[:2]), None)
            if alt: sid = alt; break
    base = os.path.join(d, sid) if standin else os.path.join(d, 'styles', sid)
    st = json.load(open(os.path.join(base, 'style.json')))
    css_path = os.path.join(base, 'base.css')
    css = open(css_path).read() if os.path.exists(css_path) else ''
    st.setdefault('id', sid)
    return st, css, standin

def g(d, *keys, default=None):
    """Look up the first key path that exists, so small naming differences in job 4's files still work."""
    for k in keys:
        cur = d; ok = True
        for part in k.split('.'):
            if isinstance(cur, dict) and part in cur: cur = cur[part]
            else: ok = False; break
        if ok and cur not in (None, ''): return cur
    return default

# ---------- colour ----------
def parse_color(c):
    c = str(c or '').strip()
    m = re.match(r'#([0-9a-f]{6})$', c, re.I)
    if m: return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r'#([0-9a-f]{3})$', c, re.I)
    if m: return tuple(int(x * 2, 16) for x in m.group(1))
    m = re.match(r'rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)(?:[,\s/]+([\d.]+))?', c)
    if m:
        if m.group(4) is not None and float(m.group(4)) < .5: return None
        return tuple(int(m.group(i)) for i in (1, 2, 3))
    return None

def hexc(rgb): return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in rgb)
def lum(rgb):
    def ch(v):
        v /= 255; return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g_, b = rgb; return .2126 * ch(r) + .7152 * ch(g_) + .0722 * ch(b)
def contrast(a, b):
    la, lb = lum(a), lum(b); return (max(la, lb) + .05) / (min(la, lb) + .05)
def shade(rgb, toward_light, step=.04):
    h, l, s = colorsys.rgb_to_hls(*[v / 255 for v in rgb])
    l = min(.95, l + step) if toward_light else max(.05, l - step)
    return tuple(v * 255 for v in colorsys.hls_to_rgb(h, l, s))
def fit(rgb, bg, need):
    """Move a colour lighter or darker until it reads against bg."""
    light_bg = lum(bg) > .4; c = rgb
    for _ in range(30):
        if contrast(c, bg) >= need: break
        c = shade(c, not light_bg)
    return c

def brand_accent(F):
    """The business's own button colour, if it has a real one."""
    cnt = {}
    for b in (F.get('brand') or {}).get('buttons') or []:
        c = parse_color(b.get('bg'))
        if not c: continue
        h, l, s = colorsys.rgb_to_hls(*[v / 255 for v in c])
        if s < .25 or l < .12 or l > .88: continue
        cnt[c] = cnt.get(c, 0) + 1
    return max(cnt, key=cnt.get) if cnt else None

def theme_vars(st, F):
    out = {}
    ba = brand_accent(F)
    for mode in ('light', 'dark'):
        pal = g(st, f'colors.{mode}', default={}) or {}
        bg = parse_color(g(pal, 'bg', 'background')) or ((255, 255, 255) if mode == 'light' else (12, 14, 19))
        sf = parse_color(g(pal, 'surface', 'card', 'bg2', 'alt')) or shade(bg, mode == 'dark', .04)
        tx = parse_color(g(pal, 'text', 'fg', 'ink')) or ((18, 21, 28) if mode == 'light' else (238, 241, 246))
        mu = parse_color(g(pal, 'muted', 'text2', 'subtle')) or tx
        ln = parse_color(g(pal, 'line', 'border')) or shade(bg, mode == 'dark', .1)
        ac = ba or parse_color(g(pal, 'accent', 'primary', 'brand')) or (47, 107, 255)
        btn = fit(ac, bg, 3.0)                     # button fill, readable against page
        ink = fit(ac, bg, 4.5)                     # accent used as text
        on = (255, 255, 255) if contrast((255, 255, 255), btn) >= contrast((17, 17, 17), btn) else (17, 17, 17)
        if contrast(on, btn) < 4.5:
            btn = fit(btn, on, 4.5)
        mu = fit(mu, bg, 4.6); tx = fit(tx, bg, 7)
        out[mode] = {'--bg': hexc(bg), '--surface': hexc(sf), '--text': hexc(tx), '--muted': hexc(mu), '--line': hexc(ln),
                     '--accent': hexc(btn), '--accent-ink': hexc(ink), '--on-accent': hexc(on)}
    return out

# ---------- images ----------
STOCK = re.compile(r'adobestock|shutterstock|istock|gettyimages|depositphotos|dreamstime|123rf|stock[-_]?photo|unsplash|pexels|bigstock', re.I)
SKIP = re.compile(r'logo|icon|favicon|badge|award|flag|sprite|placeholder|spinner|loader|footer|made-with|pixel|blank|avatar|emoji|/svg/|\.svg(\?|$)|\.gif(\?|$)|cropped-.*-(32|180|192|270)x', re.I)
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
        if STOCK.search(src) or SKIP.search(src) or SKIP_ALT.search(alt or ''): return
        seen.add(k); out.append((prio, src, alt or ''))
    add(F.get('og_image'), '', 3)
    imgs = sorted(F.get('images') or [], key=lambda i: -(i.get('w') or 0) * (i.get('h') or 0))
    for i in imgs:
        if (i.get('w') or 0) >= 480 and (i.get('h') or 0) >= 300: add('stored:' + i['stored'] if i.get('stored') else i.get('src'), '' if i.get('stored') else i.get('alt'), 2)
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
    im = im.convert('RGB')
    if w > max_w: im = im.resize((max_w, int(h * max_w / w))); w, h = im.size
    o = io.BytesIO(); im.save(o, 'WEBP', quality=80, method=4)
    return o.getvalue(), w, h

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

def gather_images(F, sid, do_upload, maxn=12):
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
            if text_heavy(words_in_photo(data)): notes.append('skipped photo with words in it ' + src[-40:]); continue
            if any(x['hash'] == hsh or bin(x['ahash'] ^ ah).count('1') <= 8 for x in got): notes.append('skipped near-duplicate ' + src[-40:]); continue
            url = upload(f'{sid}/img-{hsh}.webp', data, 'image/webp') if do_upload else src
            orig = next((i.get('src') for i in F.get('images') or [] if src == 'stored:' + str(i.get('stored'))), src) if src.startswith('stored:') else src
            if not do_upload and src.startswith('stored:'): url = orig
            got.append({'url': url, 'w': w, 'h': h, 'alt': alt, 'hash': hsh, 'ahash': ah, 'src': orig, 'kind': kind, 'data': data})
        except Exception as ex:
            notes.append(f'image failed {src[-40:]}: {str(ex)[:40]}')
    return got, notes

def choose_photos(imgs, name, kind, keep=7):
    """Someone looks at the photos before they go on the page: best one first, unsuitable ones left out."""
    if len(imgs) < 2: return imgs[:keep], None
    from PIL import Image, ImageDraw
    try:
        W = 240; rows = (len(imgs) + 3) // 4; sheet = Image.new('RGB', (4 * W, rows * W), 'white'); d = ImageDraw.Draw(sheet)
        for n, i in enumerate(imgs):
            im = Image.open(io.BytesIO(i['data'])).convert('RGB'); im.thumbnail((W - 8, W - 8)); x, y = (n % 4) * W + 4, (n // 4) * W + 4
            sheet.paste(im, (x, y)); d.rectangle((x, y, x + 34, y + 24), fill='black'); d.text((x + 9, y + 6), str(n + 1), fill='white')
        o = io.BytesIO(); sheet.save(o, 'JPEG', quality=85)
        ok = lambda a: isinstance(a.get('leave_out'), list) and (a.get('best') is None or isinstance(a.get('best'), int))
        a, info = copy_writer.rolodex.ask_json(
            f'These numbered photos were posted by a small business: {name} ({kind}). They are candidates for its new website. '
            'leave_out = the numbers of photos that do not belong on a professional site for this business: accidents or injuries, flyers, ads, memes, screenshots, words or stickers laid over the picture, '
            'strips cut off another picture, blurry or dark photos, or subjects that have nothing to do with this business. Photos of its work, products, place, team or customers belong. '
            'best = the number of the single best photo for the top of the page, or null. JSON shape: {"best": 3, "leave_out": [1, 5]}', [o.getvalue()], valid=ok)
        out = {int(x) for x in a['leave_out'] if str(x).isdigit()}
        good = [i for n, i in enumerate(imgs, 1) if n not in out]
        b = a.get('best')
        if b and 1 <= b <= len(imgs) and b not in out: good.sort(key=lambda i: i is not imgs[b - 1])
        return good[:keep], {'model': info['model'], 'shown': len(imgs), 'left_out': len(imgs) - len(good), 'best': b}
    except Exception as ex:
        return imgs[:keep], {'error': str(ex)[:150]}

def gather_logo(F, sid, do_upload):
    lead = F.get('lead') or {}
    cands = []
    alt_of = {i.get('src'): i.get('alt') or '' for i in F.get('images') or []}
    if F.get('logo') and not SKIP_ALT.search(re.sub(r'(?i)logo', '', alt_of.get(F.get('logo'), ''))): cands.append(F['logo'])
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

# ---------- page ----------
def google_listing(F):
    """Directions link: only the business's own Google listing from the fact sheet, never a made-up search link."""
    v = (F.get('social') or {}).get('google listing')
    return v if isinstance(v, str) and v.startswith('http') else None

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
    for h in F.get('hours_found') or []:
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

def render(F, st, css, c, imgs, logo, sid, logo_orig=None):
    lead = F.get('lead') or {}
    name = clean_name(lead.get('name') or F.get('site_name') or F.get('title'))
    phone_txt, phone_d = fmt_phone(lead.get('phone') or next(iter(F.get('phones') or []), ''))
    if phone_d and phone_d not in FX.phone_set(F): phone_txt = phone_d = None
    email = (F.get('emails') or [None])[0]
    addr = lead.get('address')
    if phone_d: cta_href, cta_label, cta_track = f'tel:+1{phone_d}', 'Call ' + phone_txt, 'cta-call'
    elif email: cta_href, cta_label, cta_track = f'mailto:{email}', 'Email us', 'cta-email'
    else: cta_href, cta_label, cta_track = '#visit', 'Visit us', 'cta-visit'
    maps = google_listing(F)
    social = [(SOC_NAMES.get(k, k.title()), v) for k, v in (F.get('social') or {}).items() if isinstance(v, str) and v.startswith('http')]
    hours = hours_rows(F)
    sec = st.get('sections') or {}
    landscape = [i for i in imgs if i['w'] >= i['h']]
    hero_img = (landscape or imgs or [None])[0]
    rest = [i for i in imgs if i is not hero_img and i.get('kind') == 'img']
    about_img = rest[0] if (rest and len(rest) >= 1 and g(sec, 'about') in ('split',)) else None
    gallery = [i for i in rest if i is not about_img]
    gallery = gallery[:6] if len(gallery) >= 6 else gallery[:3] if len(gallery) >= 3 else []
    have = {'services': bool(c['services']), 'about': bool(c['about']), 'gallery': bool(gallery),
            'proof': bool(c['reviews']), 'visit': bool(addr or hours or phone_d or email)}
    nav = [(k, lbl) for k, lbl in [('services', 'Services'), ('about', 'About'), ('gallery', 'Photos'), ('proof', 'Reviews'), ('visit', 'Visit')] if have[k]]

    # css variables
    tv = theme_vars(st, F)
    fh = g(st, 'fonts.head', 'fonts.heading', 'fonts.display', default="system-ui,-apple-system,'Segoe UI',Roboto,sans-serif")
    fb = g(st, 'fonts.body', 'fonts.text', default="system-ui,-apple-system,'Segoe UI',Roboto,sans-serif")
    goog = g(st, 'fonts.google', 'fonts.google_url', default='')
    radius = g(st, 'radius', 'corner_radius', 'corners', default=12)
    radius = f'{radius}px' if isinstance(radius, (int, float)) else str(radius)
    shadow = g(st, 'shadow', 'shadows.card', default='none')
    if isinstance(shadow, dict): shadow = shadow.get('card') or shadow.get('md') or 'none'
    secpad = g(st, 'spacing.section', default=96); secpad_p = g(st, 'spacing.section_phone', default=64)
    maxw = g(st, 'spacing.max_width', 'max_width', default=1120)
    vl = ';'.join(f'{k}:{v}' for k, v in tv['light'].items()); vd = ';'.join(f'{k}:{v}' for k, v in tv['dark'].items())
    font_link = ''
    if goog:
        href = goog if str(goog).startswith('http') else 'https://fonts.googleapis.com/css2?' + goog + '&display=swap'
        font_link = f'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{e(href)}">'

    hero_kind = g(sec, 'hero', default='split') if hero_img else 'centered'
    if hero_kind not in ('split', 'overlay', 'centered'): hero_kind = 'split'
    svc_kind = g(sec, 'services', default='cards'); svc_kind = svc_kind if svc_kind in ('cards', 'list') else 'cards'
    gal_kind = g(sec, 'gallery', default='grid'); gal_kind = gal_kind if gal_kind in ('grid', 'mosaic') else 'grid'

    def img_tag(i, cls, eager=False, sizes='100vw'):
        return (f'<img class="{cls}" src="{e(i["url"])}" data-orig="{e(i["src"])}" width="{i["w"]}" height="{i["h"]}" alt="{e(i.get("alt") or name)}" '
                f'{"fetchpriority=high" if eager else "loading=lazy"} decoding="async">')

    cta_btn = lambda track, extra='': f'<a class="rx-btn {extra}" data-track="{track}" href="{e(cta_href)}">{e(cta_label)}</a>'
    dir_btn = f'<a class="rx-btn rx-ghost" data-track="directions" href="{e(maps)}" target="_blank" rel="noopener">Get directions</a>' if maps else ''

    brand_html = (f'<img class="rx-logo" src="{e(logo)}" data-orig="{e(logo_orig or logo)}" alt="{e(name)}" height="40">' if logo else f'<span class="rx-name">{e(name)}</span>')
    head_nav = ''.join(f'<a data-track="nav-{k}" href="#{k}">{lbl}</a>' for k, lbl in nav)
    header = f'''<header class="rx-head" data-sec="header"><div class="rx-w rx-bar">
<a class="rx-brand" data-track="brand" href="#top">{brand_html}</a>
<nav class="rx-nav" aria-label="Sections">{head_nav}</nav>
<button class="rx-theme" id="rxTheme" type="button" data-track="theme-switch" aria-label="Switch light or dark"><span class="rx-sun" aria-hidden="true"></span></button>
<a class="rx-btn rx-sm" data-track="cta-top" href="{e(cta_href)}">{'Call' if phone_d else e(cta_label)}</a>
</div></header>'''

    city = lead.get('city')
    eyebrow = f'<p class="rx-eyebrow">{e(lead.get("niche","").title()) + (" in " + e(city) if city else "")}</p>' if lead.get('niche') else ''
    hero_text = f'''{eyebrow}<h1>{e(c["headline"])}</h1>{f'<p class="rx-sub">{e(c["subhead"])}</p>' if c["subhead"] else ''}
<div class="rx-actions">{cta_btn("cta-hero")}{dir_btn}</div>'''
    if hero_kind == 'overlay':
        hero = f'<section class="rx-hero rx-hero-overlay" id="top" data-sec="hero">{img_tag(hero_img, "rx-hero-bg", True)}<div class="rx-scrim"></div><div class="rx-w rx-hero-in">{hero_text}</div></section>'
    elif hero_kind == 'split':
        hero = f'<section class="rx-hero rx-hero-split" id="top" data-sec="hero"><div class="rx-w rx-split"><div class="rx-hero-copy">{hero_text}</div><div class="rx-hero-media">{img_tag(hero_img, "rx-cover", True)}</div></div></section>'
    else:
        hero = f'<section class="rx-hero rx-hero-center" id="top" data-sec="hero"><div class="rx-w rx-narrow">{hero_text}</div></section>'

    desc_p = lambda s: f'<p>{e(s["desc"])}</p>' if s.get('desc') else ''
    cite = lambda r: f'<cite>{e(r["who"])}</cite>' if r.get('who') else ''
    parts = [hero]
    if have['services']:
        if svc_kind == 'cards':
            items = ''.join(f'<article class="rx-card"><h3>{e(s["name"])}</h3>{desc_p(s)}</article>' for s in c['services'])
            body = f'<div class="rx-grid">{items}</div>'
        else:
            items = ''.join(f'<li><h3>{e(s["name"])}</h3>{desc_p(s)}</li>' for s in c['services'])
            body = f'<ul class="rx-list">{items}</ul>'
        parts.append(f'<section class="rx-sec" id="services" data-sec="services"><div class="rx-w"><h2>What we offer</h2>{body}</div></section>')
    if have['about']:
        hl = ''.join(f'<li>{e(h)}</li>' for h in c['highlights'])
        hl = f'<ul class="rx-ticks">{hl}</ul>' if hl else ''
        if about_img:
            parts.append(f'<section class="rx-sec rx-alt" id="about" data-sec="about"><div class="rx-w rx-split rx-split-rev"><div><h2>About {e(name)}</h2><p class="rx-lead">{e(c["about"])}</p>{hl}</div><div>{img_tag(about_img, "rx-cover")}</div></div></section>')
        else:
            parts.append(f'<section class="rx-sec rx-alt" id="about" data-sec="about"><div class="rx-w rx-narrow"><h2>About {e(name)}</h2><p class="rx-lead">{e(c["about"])}</p>{hl}</div></section>')
    if have['gallery']:
        parts.append(f'<section class="rx-sec" id="gallery" data-sec="gallery"><div class="rx-w"><h2>Take a look</h2><div class="rx-gal rx-gal-{gal_kind}">' +
                     ''.join(f'<figure>{img_tag(i, "rx-cover")}</figure>' for i in gallery) + '</div></div></section>')
    if have['proof']:
        q = ''.join(f'<blockquote class="rx-quote"><p>&ldquo;{e(r["quote"])}&rdquo;</p>{cite(r)}</blockquote>' for r in c['reviews'])
        parts.append(f'<section class="rx-sec rx-alt" id="proof" data-sec="proof"><div class="rx-w"><h2>What people say</h2><div class="rx-quotes">{q}</div></div></section>')
    if have['visit']:
        hrs = ''.join(f'<tr><th>{e(d)}</th><td>{e(t)}</td></tr>' for d, t in hours)
        hrs = f'<div><h3>Hours</h3><table class="rx-hours">{hrs}</table></div>' if hrs else ''
        lines = []
        if addr: lines.append(f'<p><a data-track="address" href="{e(maps)}" target="_blank" rel="noopener">{e(addr)}</a></p>' if maps else f'<p>{e(addr)}</p>')
        if phone_d: lines.append(f'<p><a data-track="phone" href="tel:+1{phone_d}">{e(phone_txt)}</a></p>')
        if email: lines.append(f'<p><a data-track="email" href="mailto:{e(email)}">{e(email)}</a></p>')
        soc = ''.join(f'<a data-track="social-{slug(n)}" href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a>' for n, u in social)
        if soc: lines.append(f'<p class="rx-social">{soc}</p>')
        parts.append(f'''<section class="rx-sec rx-visit" id="visit" data-sec="contact"><div class="rx-w"><h2>Come see us</h2><div class="rx-two">
<div><h3>Find us</h3>{''.join(lines)}<div class="rx-actions">{cta_btn("cta-visit")}{dir_btn.replace('data-track="directions"', 'data-track="directions-visit"')}</div></div>{hrs}</div></div></section>''')

    footer = f'''<footer class="rx-foot" data-sec="footer"><div class="rx-w"><p class="rx-foot-name">{e(name)}</p>
{f'<p>{e(addr)}</p>' if addr else ''}<p class="rx-credit">Site preview by Williams &amp; Co&trade;</p></div></footer>'''
    phone_bar = f'<a class="rx-callbar" data-track="cta-callbar" href="{e(cta_href)}">{e(cta_label)}</a>'

    layout_css = LAYOUT.replace('__MAXW__', str(maxw)).replace('__SEC__', str(secpad)).replace('__SECP__', str(secpad_p))
    tracker = open(os.path.join(ROOT, 'tracker', 'tracker.js')).read().replace('</', '<\\/')
    desc = c['subhead'] or F.get('description') or ''
    og = f'<meta property="og:image" content="{e(hero_img["url"])}">' if hero_img else ''
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(name)}{(' | ' + e(lead.get('niche','').title()) + ' in ' + e(city)) if city and lead.get('niche') else ''}</title>
<meta name="description" content="{e(desc)}"><meta name="robots" content="noindex"><meta property="og:title" content="{e(name)}">{og}
<meta name="color-scheme" content="light dark"><meta name="rx-style" content="{e(st.get('id'))}">
<script>(function(){{try{{var t=localStorage.getItem('rx_theme');if(t==='light'||t==='dark')document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}}})()</script>
{font_link}
<style>
:root{{{vl};--font-head:{fh};--font-body:{fb};--radius:{radius};--shadow:{shadow}}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{vd}}}}}
:root[data-theme=dark]{{{vd}}}
{layout_css}
{css}
</style></head><body>
{header}
<main>
{''.join(parts)}
</main>
{footer}
{phone_bar}
<script>document.getElementById('rxTheme').addEventListener('click',function(){{var d=document.documentElement,c=d.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'),n=c==='dark'?'light':'dark';d.setAttribute('data-theme',n);try{{localStorage.setItem('rx_theme',n)}}catch(e){{}}}});</script>
<script data-site="{e(sid)}">{tracker}</script>
</body></html>'''

# ---------- render to job 4's markup (design/MARKUP.md) ----------
B5_CSS = """
/* builder extras (prefix b5- so a style update never fights them) */
.b5-ticks{list-style:none;padding:0;margin:20px 0 0;display:grid;gap:8px}
.b5-ticks li{position:relative;padding-left:28px}
.b5-ticks li::before{content:"";position:absolute;left:4px;top:.55em;width:11px;height:6px;border-left:2.5px solid var(--rx-accent-ink,currentColor);border-bottom:2.5px solid var(--rx-accent-ink,currentColor);transform:rotate(-45deg)}
.b5-gal{display:grid;gap:12px;grid-template-columns:repeat(3,1fr)}
.b5-gal figure{margin:0}.b5-gal img{width:100%;height:100%;aspect-ratio:1/1;object-fit:cover;object-position:50% 25%;display:block;border-radius:var(--rx-r-lg,8px)}
.b5-callbar{display:none}
.b5-plain .rx-svc{min-height:0;padding-top:16px;padding-bottom:16px;display:flex;align-items:center}.b5-plain .rx-svc h3{margin:0}
img{max-width:100%}
.b5-name{min-width:0}
body{overflow-wrap:break-word}
@media (max-width:760px){
 .b5-gal{grid-template-columns:repeat(2,1fr)}.b5-gal figure:last-child:nth-child(odd){grid-column:1/-1}.b5-gal figure:last-child:nth-child(odd) img{aspect-ratio:16/9}
 body.rx .rx-footer{padding-bottom:100px}
 .b5-name{white-space:normal!important;overflow:visible!important;text-overflow:clip!important;line-height:1.15;font-size:clamp(15px,4.4vw,19px)}
 .rx-header .rx-btn{display:none}
 .b5-callbar{display:flex;position:fixed;left:12px;right:12px;bottom:12px;z-index:50;justify-content:center;align-items:center;min-height:52px;border-radius:999px;background:var(--rx-accent);color:var(--rx-on-accent);font-weight:700;text-decoration:none;box-shadow:0 8px 24px rgba(0,0,0,.25)}
}
"""

HERO_MIN_W, ABOUT_MIN_W, GAL_MIN_W, HALF_HERO_MIN_W = 1240, 760, 520, 540

def render_design(F, st, css, c, imgs, logo, sid, logo_orig=None):
    sys.path.insert(0, os.path.join(ROOT, 'design'))
    import brand as DB
    try:
        from preview import THEME_ICON, THEME_JS, SWITCH_JS
    except Exception:
        THEME_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>'
        THEME_JS = "(function(){try{var t=localStorage.getItem('rx_theme');if(t==='dark'||t==='light')document.documentElement.setAttribute('data-theme',t)}catch(e){}})()"
        SWITCH_JS = "document.getElementById('rxTheme').addEventListener('click',function(){var d=document.documentElement,c=d.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'),n=c==='dark'?'light':'dark';d.setAttribute('data-theme',n);try{localStorage.setItem('rx_theme',n)}catch(e){}});"
    lead = F.get('lead') or {}
    name = clean_name(lead.get('name') or F.get('site_name') or F.get('title'))
    phone_txt, phone_d = fmt_phone(lead.get('phone') or next(iter(F.get('phones') or []), ''))
    if phone_d and phone_d not in FX.phone_set(F): phone_txt = phone_d = None
    email = (F.get('emails') or [None])[0]
    addr = lead.get('address'); city = lead.get('city')
    if phone_d: cta, cta_label, cta_short = f'tel:+1{phone_d}', 'Call ' + phone_txt, 'Call us'
    elif email: cta, cta_label, cta_short = f'mailto:{email}', 'Email us', 'Email us'
    else: cta, cta_label, cta_short = '#contact', 'Visit us', 'Visit us'
    maps = google_listing(F)
    hours = hours_rows(F)
    social = [(SOC_NAMES.get(k, k.title()), k, v) for k, v in (F.get('social') or {}).items() if isinstance(v, str) and v.startswith('http')]
    # sharp enough for where it is shown (checker: 0.9x on PC, 1.4x on phone)
    hero_img = next((i for i in imgs if i['w'] >= i['h'] and i['w'] >= HERO_MIN_W), None)
    if not hero_img and '.rx-hero.rx-has-media .rx-hero-in{grid-template-columns' in css:   # half-width top picture: Facebook-size photos are sharp enough
        hero_img = next((i for i in imgs if i.get('kind') == 'img' and i['w'] >= HALF_HERO_MIN_W and i['w'] >= i['h'] * .55), None)
    rest = [i for i in imgs if i is not hero_img and i.get('kind') == 'img' and i['w'] >= GAL_MIN_W]
    about_img = next((i for i in rest if i['w'] >= ABOUT_MIN_W), None)
    gallery = [i for i in rest if i is not about_img]
    gallery = gallery[:6] if len(gallery) >= 6 else gallery[:3] if len(gallery) >= 3 else []
    bh = DB.brand_color(F)
    css_all = css + (DB.brand_css(st, bh) if bh else '') + B5_CSS
    def img(i, eager=False):
        return f'<img src="{e(i["url"])}" data-orig="{e(i["src"])}" width="{i["w"]}" height="{i["h"]}" alt="{e(i.get("alt") or name)}" {"fetchpriority=high" if eager else "loading=lazy"} decoding="async">'
    nav = []; parts = []
    eyebrow = ' · '.join(x for x in [(lead.get('niche') or '').title(), city] if x)
    parts.append(f'<section class="rx-hero{" rx-has-media" if hero_img else ""}" id="top" data-sec="hero"><div class="rx-wrap rx-hero-in"><div class="rx-hero-text">'
                 + (f'<p class="rx-eyebrow">{e(eyebrow)}</p>' if eyebrow else '') + f'<h1>{e(c["headline"])}</h1>'
                 + (f'<p class="rx-lead">{e(c["subhead"])}</p>' if c['subhead'] else '')
                 + f'<div class="rx-actions"><a class="rx-btn rx-btn-primary" data-track="cta-hero" href="{e(cta)}">{e(cta_label)}</a>'
                 + (f'<a class="rx-btn rx-btn-ghost" data-track="directions" href="{e(maps)}" target="_blank" rel="noopener">Get directions</a>' if maps else '')
                 + '</div></div>' + (f'<figure class="rx-hero-media">{img(hero_img, True)}</figure>' if hero_img else '') + '</div></section>')
    if c['services']:
        nav.append(('services', 'Services'))
        plain = sum(bool(x.get('desc')) for x in c['services']) * 2 < len(c['services'])   # mostly names: small boxes, not big empty ones
        cards = ''.join(f'<article class="rx-svc"><h3>{e(x["name"])}</h3>' + (f'<p>{e(x["desc"])}</p>' if x.get('desc') and not plain else '') + '</article>' for x in c['services'])
        parts.append(f'<section class="rx-services" id="services" data-sec="services"><div class="rx-wrap"><div class="rx-head"><p class="rx-eyebrow">What we do</p><h2>Services</h2></div><div class="rx-svc-grid{" b5-plain" if plain else ""}">{cards}</div></div></section>')
    if c['about']:
        nav.append(('about', 'About'))
        ticks = ('<ul class="b5-ticks">' + ''.join(f'<li>{e(h)}</li>' for h in c['highlights']) + '</ul>') if c['highlights'] else ''
        parts.append(f'<section class="rx-about{" rx-has-media" if about_img else ""}" id="about" data-sec="about"><div class="rx-wrap rx-about-in"><div class="rx-about-text">'
                     f'<p class="rx-eyebrow">About</p><h2>About {e(name)}</h2><p>{e(c["about"])}</p>{ticks}</div>'
                     + (f'<figure class="rx-about-media">{img(about_img)}</figure>' if about_img else '') + '</div></section>')
    if gallery:
        nav.append(('gallery', 'Photos'))
        parts.append(f'<section class="rx-services" id="gallery" data-sec="gallery"><div class="rx-wrap"><div class="rx-head"><p class="rx-eyebrow">Take a look</p><h2>Photos</h2></div>'
                     f'<div class="b5-gal">' + ''.join(f'<figure>{img(i)}</figure>' for i in gallery) + '</div></div></section>')
    rating = lead.get('rating'); nrev = lead.get('reviews')
    if c['reviews'] or (rating and nrev):
        rt = ''
        if rating and nrev:
            r = float(rating); stars = '\u2605' * int(round(r)) + '\u2606' * (5 - int(round(r)))
            rt = f'<div class="rx-rating"><span class="rx-rating-num">{r:.1f}</span><span class="rx-stars" aria-label="{r:.1f} out of 5 stars">{stars}</span><span class="rx-rating-note">from {int(nrev):,} Google reviews</span></div>'
        q = ''.join(f'<blockquote class="rx-quote">\u201c{e(x["quote"])}\u201d' + (f'<cite>{e(x["who"])}</cite>' if x.get('who') else '') + '</blockquote>' for x in c['reviews'])
        parts.append(f'<section class="rx-proof" id="reviews" data-sec="proof"><div class="rx-wrap rx-proof-in">{rt}' + (f'<div class="rx-quotes">{q}</div>' if q else '') + '</div></section>')
    if phone_d or addr or hours or email:
        nav.append(('contact', 'Contact'))
        tbl = ''.join(f'<tr><th>{e(d)}</th><td>{e(t)}</td></tr>' for d, t in hours)
        parts.append('<section class="rx-contact" id="contact" data-sec="contact"><div class="rx-wrap rx-contact-in"><div class="rx-contact-main">'
                     + '<p class="rx-eyebrow">Visit or call</p><h2>Get in touch</h2>'
                     + (f'<a class="rx-phone" data-track="phone" href="tel:+1{phone_d}">{e(phone_txt)}</a>' if phone_d else '')
                     + ((f'<p class="rx-contact-line"><a data-track="address" href="{e(maps)}" target="_blank" rel="noopener">{e(addr)}</a></p>' if maps else f'<p class="rx-contact-line">{e(addr)}</p>') if addr else '')
                     + (f'<p class="rx-contact-line"><a data-track="email" href="mailto:{e(email)}">{e(email)}</a></p>' if email else '')
                     + f'<div class="rx-actions"><a class="rx-btn rx-btn-primary" data-track="cta-contact" href="{e(cta)}">{e(cta_label)}</a>'
                     + (f'<a class="rx-btn rx-btn-ghost" data-track="directions-contact" href="{e(maps)}" target="_blank" rel="noopener">Get directions</a>' if maps else '')
                     + '</div></div>' + (f'<div class="rx-hours"><h3>Hours</h3><table>{tbl}</table></div>' if tbl else '') + '</div></section>')
    soc = ''.join(f'<a data-track="link-{slug(k)}" href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a>' for n, k, u in social)
    navhtml = ''.join(f'<a data-track="nav-{k}" href="#{k}">{v}</a>' for k, v in nav)
    logo_html = f'<img class="rx-logo" src="{e(logo)}" data-orig="{e(logo_orig or logo)}" alt="">' if logo else ''
    gcss = g(st, 'fonts.google_css', 'fonts.google', default='')
    tracker = open(os.path.join(ROOT, 'tracker', 'tracker.js')).read().replace('</', '<\\/')
    desc = c['subhead'] or F.get('description') or ''
    og = f'<meta property="og:image" content="{e(hero_img["url"])}">' if hero_img else ''
    title = name + ((' | ' + (lead.get('niche') or '').title() + ' in ' + city) if city and lead.get('niche') else '')
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(title)}</title><meta name="description" content="{e(desc)}"><meta name="robots" content="noindex">'
            f'<meta property="og:title" content="{e(name)}">{og}<meta name="rx-style" content="{e(st.get("id"))}">'
            f'<script>{THEME_JS}</script>'
            + (f'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{e(gcss)}">' if gcss else '')
            + f'<style>\n{css_all}</style></head><body class="rx">'
            f'<header class="rx-header" data-sec="header"><div class="rx-wrap rx-bar"><a class="rx-brand" href="#top" data-track="brand">{logo_html}<span class="b5-name">{e(name)}</span></a>'
            f'<nav class="rx-nav">{navhtml}</nav><button class="rx-theme" id="rxTheme" type="button" data-track="theme-switch" aria-label="Switch light and dark">{THEME_ICON}</button>'
            f'<a class="rx-btn rx-btn-primary" data-track="cta-top" href="{e(cta)}">{e(cta_short)}</a></div></header><main>'
            + ''.join(parts) +
            f'</main><footer class="rx-footer" data-sec="footer"><div class="rx-wrap rx-footer-in"><div class="rx-footer-name">{e(name)}</div>'
            f'<nav class="rx-social">{soc}</nav><p class="rx-credit">Site preview by Williams &amp; Co\u2122</p></div></footer>'
            f'<a class="b5-callbar" data-track="cta-callbar" href="{e(cta)}">{e(cta_label)}</a>'
            f'<script>{SWITCH_JS}</script><script data-site="{e(sid)}">{tracker}</script></body></html>')

LAYOUT = r'''*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:17px/1.65 var(--font-body);overflow-wrap:anywhere;-webkit-font-smoothing:antialiased}
img{max-width:100%;height:auto;display:block}
a{color:inherit}
h1,h2,h3{font-family:var(--font-head);line-height:1.12;margin:0 0 .5em;overflow-wrap:break-word;word-break:normal;hyphens:manual;text-wrap:balance}
h1{font-size:clamp(36px,5.6vw,64px)}h2{font-size:clamp(28px,3.4vw,40px);margin-bottom:28px}h3{font-size:19px}
p{margin:0 0 1em}
.rx-w{width:100%;max-width:__MAXW__px;margin:0 auto;padding:0 24px}
.rx-narrow{max-width:760px}
.rx-head{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:saturate(1.4) blur(10px);-webkit-backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
.rx-bar{display:flex;align-items:center;gap:16px;height:68px}
.rx-brand{display:flex;align-items:center;text-decoration:none;margin-right:auto;min-width:0}
.rx-logo{height:40px;width:auto;max-width:200px;object-fit:contain;border-radius:6px}
:root[data-theme=dark] .rx-logo{background:#fff;padding:3px 8px}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .rx-logo{background:#fff;padding:3px 8px}}
.rx-name{font-family:var(--font-head);font-weight:700;font-size:20px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rx-nav{display:flex;gap:22px}.rx-nav a{text-decoration:none;color:var(--muted);font-size:15px;font-weight:500}.rx-nav a:hover{color:var(--text)}
.rx-theme{flex:none;width:40px;height:40px;border-radius:50%;border:1px solid var(--line);background:var(--surface);color:var(--text);cursor:pointer;display:grid;place-items:center;padding:0}
.rx-sun{width:16px;height:16px;border-radius:50%;background:currentColor;box-shadow:inset -5px -3px 0 0 var(--surface)}
.rx-btn{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:12px 24px;background:var(--accent);color:var(--on-accent);text-decoration:none;font-weight:600;font-size:16px;border-radius:var(--radius);border:2px solid var(--accent);white-space:nowrap;transition:transform .15s ease,filter .15s ease}
.rx-btn:hover{filter:brightness(1.07);transform:translateY(-1px)}
.rx-btn:focus-visible,.rx-theme:focus-visible,a:focus-visible{outline:3px solid var(--accent-ink);outline-offset:3px}
.rx-ghost{background:transparent;color:var(--text);border-color:var(--line)}
.rx-sm{min-height:40px;padding:8px 18px;font-size:15px}
.rx-actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:28px}
.rx-eyebrow{margin:0 0 14px;color:var(--accent-ink)}
.rx-sub{font-size:clamp(18px,1.6vw,21px);color:var(--muted);max-width:560px}
.rx-hero{position:relative}
.rx-hero-split{padding:72px 0 88px}
.rx-split{display:grid;grid-template-columns:1.05fr 1fr;gap:56px;align-items:center}
.rx-split-rev>div:first-child{order:2}
.rx-cover{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:var(--radius);box-shadow:var(--shadow)}
.rx-hero-media .rx-cover{aspect-ratio:5/4}
.rx-hero-overlay{min-height:min(84vh,760px);display:flex;align-items:flex-end;padding:120px 0 80px;color:#fff;overflow:hidden}
.rx-hero-bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.rx-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.15) 0%,rgba(0,0,0,.35) 40%,rgba(0,0,0,.78) 100%)}
.rx-hero-in{position:relative}.rx-hero-overlay .rx-sub{color:rgba(255,255,255,.88)}.rx-hero-overlay .rx-eyebrow{color:#fff;opacity:.9}
.rx-hero-overlay .rx-ghost{color:#fff;border-color:rgba(255,255,255,.6)}
.rx-hero-overlay h1{max-width:780px;color:#fff}
.rx-hero-center{padding:96px 0 88px;text-align:center}.rx-hero-center .rx-sub{margin-left:auto;margin-right:auto}.rx-hero-center .rx-actions{justify-content:center}
.rx-sec{padding:__SEC__px 0}
.rx-alt{background:var(--surface)}
.rx-lead{font-size:19px;color:var(--text);max-width:680px}
.rx-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:20px}
.rx-card{background:var(--bg);border:1px solid var(--line);border-radius:var(--radius);padding:28px}
.rx-alt .rx-card{background:var(--surface)}
.rx-card p,.rx-list p{color:var(--muted);margin:0}
.rx-list{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));column-gap:48px}
.rx-list li{padding:22px 0}
.rx-ticks{list-style:none;padding:0;margin:24px 0 0;display:grid;gap:10px}
.rx-ticks li{position:relative;padding-left:30px}.rx-ticks li::before{content:"";position:absolute;left:4px;top:.55em;width:12px;height:7px;border-left:2.5px solid var(--accent-ink);border-bottom:2.5px solid var(--accent-ink);transform:rotate(-45deg)}
.rx-gal{display:grid;gap:14px;grid-template-columns:repeat(3,1fr)}
.rx-gal figure{margin:0}.rx-gal .rx-cover{aspect-ratio:1/1}
.rx-gal-mosaic figure:first-child{grid-column:span 2;grid-row:span 2}.rx-gal-mosaic figure:first-child .rx-cover{height:100%}
.rx-quotes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px}
.rx-quote{margin:0;padding:28px;background:var(--bg);border-radius:var(--radius);border:1px solid var(--line)}
.rx-quote p{font-size:18px}.rx-quote cite{font-style:normal;color:var(--muted);font-weight:600}
.rx-two{display:grid;grid-template-columns:1fr 1fr;gap:48px}
.rx-visit a{color:var(--text);text-underline-offset:3px}
.rx-social{display:flex;flex-wrap:wrap;gap:8px 18px}
.rx-hours{border-collapse:collapse;width:100%;max-width:420px}
.rx-hours th,.rx-hours td{text-align:left;padding:10px 0;border-bottom:1px solid var(--line);font-weight:400;vertical-align:top}
.rx-hours th{color:var(--muted);padding-right:20px;white-space:nowrap}
.rx-foot{padding:48px 0 56px;border-top:1px solid var(--line);color:var(--muted);font-size:15px}
.rx-foot p{margin:0 0 6px}.rx-foot-name{font-family:var(--font-head);color:var(--text);font-size:18px;font-weight:600}
.rx-credit{margin-top:18px!important;font-size:13px}
.rx-callbar{display:none}
@media (max-width:860px){
 .rx-nav{display:none}
 .rx-split,.rx-two{grid-template-columns:1fr;gap:32px}
 .rx-split-rev>div:first-child{order:0}
 .rx-hero-split{padding:40px 0 56px}
 .rx-hero-split .rx-hero-media{order:-1}
 .rx-sec{padding:__SECP__px 0}
 .rx-gal{grid-template-columns:repeat(2,1fr)}
 .rx-gal-mosaic figure:first-child{grid-column:span 2;grid-row:auto}
 .rx-hero-overlay{min-height:78vh;padding:96px 0 48px}
 .rx-hero-center{padding:64px 0 56px}
 body{padding-bottom:76px}
 .rx-callbar{display:flex;position:fixed;left:12px;right:12px;bottom:12px;z-index:30;justify-content:center;align-items:center;min-height:52px;border-radius:999px;background:var(--accent);color:var(--on-accent);font-weight:700;text-decoration:none;box-shadow:0 8px 24px rgba(0,0,0,.25)}
 .rx-head .rx-sm{display:none}
}
@media (max-width:420px){.rx-w{padding:0 18px}.rx-actions .rx-btn{width:100%}.rx-btn{white-space:normal;text-align:center}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}.rx-btn{transition:none}}
'''

MIN_WORDS_CHARS = 300
REQUIRED = ['id="rxTheme"', 'data-sec="', 'data-track="']
NOTICE = re.compile(r'data-rx-notice|this site (uses|records|tracks)|we (track|record|measure)|cookie|consent|being (tracked|recorded|measured)|privacy notice', re.I)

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
        if row.get('status') != 'ok' and (row.get('facts') or {}).get('builder_ready') is False: raise RuntimeError('fact sheet not builder-ready: ' + str((row.get('facts') or {}).get('not_ready_reason')))
        F = row['facts']; lead = F.get('lead') or {}
        name = clean_name(lead.get('name') or F.get('site_name'))
        if not name: raise RuntimeError('fact sheet has no business name')
        if re.search(r',\s*CA\s+9\d{4}|,\s*California\b', lead.get('address') or ''): raise RuntimeError('California business, skipped')
        own = sum(len(x) for p in F.get('pages') or [] for x in (p.get('text') or []) + [h.get('t') or '' for h in p.get('headings') or []]) + sum(len(x) for x in F.get('about_text') or [])
        if own < MIN_WORDS_CHARS: raise RuntimeError(f'fact sheet too thin to build a real page: only {own} characters of the business\'s own words')
        if re.search(r'/404(\.html?)?$|not[-_ ]found', F.get('final_url') or '', re.I): raise RuntimeError('the business site read was a not-found page')
        sid = site_id(lead.get('name') or F.get('site_name'), a.lead, a.version); detail['site_id'] = sid
        _tr = ((F.get('business') or {}).get('type_read') or '').strip()
        if _tr: lead['niche'] = _tr
        st, css, standin = pick_style(lead.get('niche') or '', a.version, a.lead); detail['style'] = st.get('id'); detail['standin_style'] = standin
        C = FX.corpus(F)
        t1 = time.time(); c, info = copy_writer.write(F, a.version, C); detail['copy'] = info; detail['copy_seconds'] = round(time.time() - t1, 1)
        t1 = time.time(); imgs, notes = gather_images(F, sid, not a.no_upload); imgs, detail['photo_pick'] = choose_photos(imgs, name, (F.get('business') or {}).get('type_read') or lead.get('niche') or ''); logo, logo_orig = gather_logo(F, sid, not a.no_upload)
        detail['images'] = len(imgs); detail['logo'] = bool(logo); detail['image_seconds'] = round(time.time() - t1, 1)
        page = (render if standin else render_design)(F, st, css, c, imgs, logo, sid, logo_orig)
        probs = final_check(page, F, sid, C)
        if probs: raise RuntimeError('facts check failed: ' + '; '.join(probs[:5]))
        detail['sections'] = re.findall(r'data-sec="([^"]+)"', page)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, 'w', encoding='utf-8').write(page)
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
