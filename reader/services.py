"""What the business sells: a clean list of services or products, with a price only where the source shows one."""
import re

SERVICE_PAGE = r'service|menu|pricing|price|treatment|product|shop|what-we-do|offer|package|procedure|class|lesson|rates|specials'
GENERIC = r'^(home|about|about us|contact|contact us|services|our services|menu|our menu|pricing|prices|gallery|reviews?|testimonials?|faq|faqs|blog|news|hours|location|locations|hours & location|follow us|get in touch|book now|book online|call now|schedule|learn more|read more|why choose us|welcome|meet the team|our team|our story|sign up|subscribe|shop|cart|search|menu items|request a quote|free estimate|quick links|connect with us|privacy policy|terms|copyright|newsletter|what our clients say|what we do|how it works|our work|careers|specials|thank you)\b'
PRICE = r'\$\s?\d[\d,]*(?:\.\d{2})?(?:\s?(?:-|–|to)\s?\$?\s?\d[\d,]*(?:\.\d{2})?)?(?:\s?(?:/|per)\s?\w+|\+)?'


def clean(t):
    t = re.sub(r'\s+', ' ', t or '').strip(' -–:|•·*')
    return t


def good_name(t):
    t = clean(t)
    if not (3 <= len(t) <= 60):
        return False
    words = t.split()
    if len(words) > 8 or re.search(GENERIC, t.lower()):
        return False
    if re.search(r'[.!?]$', t) or re.search(r'\b(we|our|you|your|us|i)\b', t.lower()) and len(words) > 3:
        return False
    if re.search(r'@|https?:|\d{3}[\s.-]\d{3}[\s.-]\d{4}|copyright|©', t.lower()):
        return False
    if not re.search(r'[A-Za-z]{3}', t):
        return False
    if re.search(r'privacy|cookie|policy|terms of|accessib|all rights|choices', t.lower()):
        return False
    if t.isupper() and len(words) >= 3:
        return False
    if re.match(r'(benefits? of|what|how|why|when|where|who|estimated|rate based|off|save|discount|starting|price range|special offer|coupon)\b', t.lower()):
        return False
    if re.match(r'(please|submit|call|click|request|contact|email|visit|see|view|get|book|learn|order|sign|join|follow|enter|use|save|buy|shop now)\b', t.lower()):
        return False
    if re.search(r'\b(of|for|to|the|a|an|and|with|or|in|on|at|from|by|is|are)$', t.lower()):
        return False
    return True


def from_priced(lines, url):
    """lines: short texts that contain a price, e.g. 'Men's Cut ........ $30'."""
    out = []
    for raw in lines or []:
        t = clean(raw)
        if len(t) > 140:
            continue
        m = re.search(PRICE, t)
        if not m:
            continue
        name = clean(t[:m.start()]) or clean(t[m.end():])
        name = re.sub(r'\.{2,}|…', ' ', name).strip()
        lead = re.search(r'(?i)\b(starting at|starts at|starting from|from|as low as)\W*$', t[:m.start()])      # "Starting at $200" is not "$200"
        name = clean(re.sub(r'\s*\b(starting at|starts at|starting from|from|as low as|only)\W*$', '', name, flags=re.I))
        name = re.sub(r'^(?:Add|Quick view|Buy)\s+(?=[A-Z0-9])', '', name)      # the button beside the product, not its name
        name = re.sub(r'^(.{3,60}?)\s+\1$', r'\1', name)
        if re.search(r'(?i)\b(free )?shipping\b', name): continue
        if good_name(name):
            out.append({'name': name, 'price': (lead.group(1) + ' ' if lead else '') + clean(m.group(0)), 'source': url})
    return out


def extract(pages, ld_items=None):
    items = []
    for pg in pages or []:
        url = pg.get('url') or ''
        items += from_priced(pg.get('priced'), url)
        if re.search(SERVICE_PAGE, (url + ' ' + (pg.get('title') or '')).lower()):
            for h in pg.get('heads') or []:
                if h.get('l') in ('h2', 'h3') and good_name(h.get('t')):
                    items.append({'name': clean(h['t']), 'price': None, 'source': url})
            for li in pg.get('lis') or []:
                if good_name(li):
                    items.append({'name': clean(li), 'price': None, 'source': url})
    for o in ld_items or []:
        cat = o.get('hasOfferCatalog') or {}
        for it in (cat.get('itemListElement') or []) if isinstance(cat, dict) else []:
            off = it.get('itemOffered', it) if isinstance(it, dict) else {}
            nm = off.get('name') if isinstance(off, dict) else None
            pr = it.get('price') if isinstance(it, dict) else None
            if nm and good_name(nm):
                items.append({'name': clean(nm), 'price': f'${pr}' if pr else None, 'source': 'structured data'})
    best = {}
    for it in items:
        k = it['name'].lower()
        if k not in best or (it['price'] and not best[k]['price']):
            best[k] = it
    res = list(best.values())
    res.sort(key=lambda x: x['price'] is None)
    return res[:60]
