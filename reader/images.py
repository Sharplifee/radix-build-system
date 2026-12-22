"""Picture sorting: size, what it probably is, drop icons and trackers, flag the best one for the top of the page.
A first sort only: names and sizes are clues. The builder's photo step looks at the pictures themselves and decides."""
import re

STOCK = r'istockphoto|shutterstock|gettyimages|adobestock|stock\.adobe|dreamstime|depositphotos|123rf|alamy|unsplash|pexels|pixabay|bigstock'
TRACKER = r'facebook\.com/tr|google-analytics|doubleclick|pixel|/tracking|analytics|bat\.bing|googleadservices|adsrvr|spacer|blank\.gif|1x1|gravatar\.com|/emoji/|s\.w\.org'
ICON = r'icon|sprite|badge|arrow|chevron|bullet|star-?rating|social|facebook|instagram|twitter|linkedin|youtube|tiktok|yelp|pinterest|payment|visa|mastercard|amex|discover-card|paypal|bbb|award-badge|seal|widget|loader|spinner|placeholder'
KINDS = [
    ('logo', r'logo|brandmark|wordmark'),
    ('team', r'team|staff|owner|founder|doctor|dr[-_ .]|dds|headshot|portrait|about-?me|our-?crew|employee|stylist|therapist|agent'),
    ('storefront', r'storefront|store-?front|exterior|building|office|shop-?front|location|outside|facade|front-?door|our-?shop|clinic'),
    ('product', r'product|menu|item|dish|food|plate|cake|cookie|pizza|burger|coffee|drink|shirt|ring|jewel|flower|bouquet|cart|shop/|collection|sku'),
    ('work', r'project|before|after|gallery|portfolio|job|install|lawn|landscap|roof|kitchen|bath|remodel|repair|car|truck|detail|hair|nail|lash|brow|tattoo|smile|teeth|patio|fence|pool|paint|floor'),
    ('decoration', r'pattern|texture|divider|shape|wave|overlay|gradient|bg[-_]|background|separator|border|ornament|swoosh|shadow'),
]


def classify(img, home_url=''):
    src = img.get('src') or ''
    text = ' '.join([src.lower(), (img.get('alt') or '').lower(), (img.get('cls') or '').lower()])
    w, h = img.get('w') or 0, img.get('h') or 0
    if re.search(TRACKER, src, re.I):
        return 'tracker'
    if (w and w < 120) or (h and h < 60):
        return 'icon'
    if re.search(ICON, text) and not re.search(r'logo', text) and ((w and w < 300) or (h and h < 200)):
        return 'icon'
    if re.search(r'\.svg(\?|$)', src, re.I) and not re.search('logo', text):
        return 'icon'
    for kind, rx in KINDS:
        if re.search(rx, text):
            if kind == 'logo' or (kind == 'decoration' and w and h and w / max(h, 1) > 3):
                return kind
            if kind != 'decoration':
                return kind
    if img.get('inHeader') and w < 500 and h < 250:
        return 'logo'
    if w and h and (w / h > 4.5 or h / w > 4.5):
        return 'decoration'
    if w and h and 0.65 <= w / h <= 0.85 and w <= 700:
        return 'team'
    return 'photo'


def sort_images(imgs, og_image=None, bg_images=None, logo=None):
    """imgs: list of {src,alt,w,h,cls,inHeader}. Returns (kept list with kind/size/hero, best, dropped count)."""
    kept, dropped, seen = [], 0, set()
    for i in imgs or []:
        src = i.get('src')
        if not src or src in seen:
            continue
        seen.add(src)
        kind = 'logo' if logo and src == logo else classify(i)
        stock = bool(re.search(STOCK, src, re.I))
        if kind in ('tracker', 'icon'):
            dropped += 1
            continue
        w, h = i.get('w') or 0, i.get('h') or 0
        kept.append({**i, 'kind': kind, 'size': f'{w}x{h}' if w and h else 'unknown',
                     'orientation': ('wide' if w > h * 1.15 else 'tall' if h > w * 1.15 else 'square') if w and h else 'unknown',
                     'stock': stock, 'hero': False})

    def hero_score(x):
        w, h = x.get('w') or 0, x.get('h') or 0
        if x['kind'] in ('logo', 'decoration', 'team') or x.get('stock'):
            return -1
        s = min(w, 2400) * min(h, 1600) / 1e4
        if w and h and 1.2 <= w / h <= 3.2:
            s *= 1.6
        elif w and h and h > w:
            s *= 0.5
        if w < 700:
            s *= 0.4
        if re.search(r'\.gif(\?|$)', x['src'], re.I):
            s *= 0.3
        if x['kind'] in ('storefront', 'work', 'photo'):
            s *= 1.2
        return s

    best = None
    if kept:
        top = max(kept, key=hero_score)
        if hero_score(top) > 0:
            top['hero'] = True
            best = {'src': top['src'], 'kind': top['kind'], 'size': top['size'], 'from': 'page image'}
    if not best and og_image and not re.search('logo', og_image, re.I):
        best = {'src': og_image, 'kind': 'photo', 'size': 'unknown', 'from': 'share image'}
    if not best:
        for b in bg_images or []:
            if not re.search(r'pattern|texture|overlay|icon|logo', b, re.I):
                best = {'src': b, 'kind': 'photo', 'size': 'unknown', 'from': 'background image'}
                break
    kept.sort(key=lambda x: (not x['hero'], -((x.get('w') or 0) * (x.get('h') or 0))))
    counts = {}
    for x in kept:
        counts[x['kind']] = counts.get(x['kind'], 0) + 1
    return kept[:80], best, dropped, counts
