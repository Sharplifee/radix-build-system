"""Fact sheet loading and the facts-match check for the builder (job 5).
Nothing on a built page may say something that is not in the fact sheet."""
import json, os, re, unicodedata, urllib.request

def _api(path):
    U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
    req = urllib.request.Request(U + path, headers={'apikey': K, 'Authorization': 'Bearer ' + K})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())

def load(lead_id, fact_file=None):
    """Returns the fact sheet row as {'status':..,'facts':{..}}. Raises with a plain reason."""
    if fact_file:
        d = json.load(open(fact_file))
        return d if 'facts' in d else {'status': 'ok', 'facts': d}
    from urllib.parse import quote
    rows = _api('/rest/v1/radix_fact_sheets?select=status,facts&lead_id=eq.' + quote(lead_id))
    if not rows:
        raise SystemExit('no fact sheet for this lead yet')
    return rows[0]

def norm(s):
    s = unicodedata.normalize('NFKC', str(s or ''))
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    s = s.replace('\u2013', '-').replace('\u2014', '-').replace('\u00a0', ' ')
    return re.sub(r'\s+', ' ', s).strip().lower()

def corpus(F):
    """All words the business itself published, normalized, as one string."""
    parts = [F.get('title'), F.get('description'), F.get('site_name')]
    lead = F.get('lead') or {}
    parts += [lead.get('name'), lead.get('city'), lead.get('address'), lead.get('phone'), lead.get('niche')]
    for p in F.get('pages') or []:
        parts.append(p.get('title'))
        parts += [h.get('t') for h in p.get('headings') or []]
        parts += (p.get('text') or []) + (p.get('short') or [])
    parts += [f"{x.get('name')} {x.get('price') or ''}" for x in F.get('services') or []]
    parts += F.get('hours_found') or []
    parts += (F.get('original') or {}).get('text') or []
    parts += F.get('about_text') or []
    parts += F.get('emails') or []
    parts += F.get('phones') or []
    parts += F.get('nav') or []
    parts += [i.get('alt') for i in F.get('images') or []]
    # their Google rating and review count, written the way the page shows them (a real fact, not an invented number)
    biz = F.get('business') or {}; rating = biz.get('rating') or lead.get('rating'); nrev = biz.get('reviews') or lead.get('reviews')
    try:
        if rating and nrev: parts.append(f'{float(rating):.1f} from {int(nrev):,} google reviews stars {int(nrev)}')
    except (TypeError, ValueError):
        pass
    try:
        parts.append(json.dumps(F.get('structured_data') or [], ensure_ascii=False))
    except Exception:
        pass
    return norm(' \n '.join(str(x) for x in parts if x))

def digits(s):
    return re.sub(r'\D', '', str(s or ''))

def phone_set(F):
    out = set()
    lead = F.get('lead') or {}
    for p in [lead.get('phone')] + list(F.get('phones') or []):
        d = digits(p)
        if len(d) == 11 and d[0] == '1': d = d[1:]
        if len(d) == 10: out.add(d)
    # numbers written in the business's own text count too
    for m in re.finditer(r'\(?\b\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}\b', corpus(F)):
        out.add(digits(m.group(0))[-10:])
    return out

def email_set(F):
    s = set(e.lower() for e in F.get('emails') or [])
    s |= set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.]+', corpus(F)))
    return s

PHONE = re.compile(r'\(?\b\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}\b')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[a-z]{2,}', re.I)
PRICE = re.compile(r'\$\s?\d[\d,]*(?:\.\d{2})?')
TIME = re.compile(r'\b\d{1,2}(?::\d{2})?\s?(?:am|pm|a\.m\.|p\.m\.)', re.I)
NUM = re.compile(r'\d[\d,./:%]*\d|\d')
SMALL = set('a an and or the of for to in on at by with from your you our we us is are be it its this that these those as all any more most new same day each every one two'.split())

def visible_text(html):
    h = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', html)
    h = re.sub(r'(?is)<head\b.*?</head>', ' ', h)
    h = re.sub(r'(?s)<[^>]+>', ' ', h)
    import html as H
    return re.sub(r'\s+', ' ', H.unescape(h)).strip()

def check_text(text, F, C=None, P=None, E=None, names=True):
    """Return a list of problems: things in `text` that the fact sheet does not back up."""
    C = C or corpus(F); P = P if P is not None else phone_set(F); E = E if E is not None else email_set(F)
    Cd = re.sub(r'\s+', '', C)
    probs = []
    for m in PHONE.finditer(text):
        if digits(m.group(0))[-10:] not in P: probs.append('phone not in fact sheet: ' + m.group(0))
    for m in EMAIL.finditer(text):
        if m.group(0).lower() not in E: probs.append('email not in fact sheet: ' + m.group(0))
    for m in PRICE.finditer(text):
        if re.sub(r'\s', '', m.group(0)).lower() not in Cd: probs.append('price not in fact sheet: ' + m.group(0))
    for m in TIME.finditer(text):
        t = re.sub(r'[\s.]', '', m.group(0)).lower()
        alt = t.replace(':00', '')
        if t not in Cd.replace('.', '') and alt not in Cd.replace('.', '').replace(':00', ''):
            probs.append('time not in fact sheet: ' + m.group(0))
    for m in NUM.finditer(text):
        tok = m.group(0)
        if PHONE.fullmatch(tok): continue
        if tok.lower() not in Cd and digits(tok) not in digits(C):
            probs.append('number not in fact sheet: ' + tok)
    if names:
        # Invented names are the risk. A capitalised word the business never used is flagged when it
        # follows a title (Dr., Mr. ...), sits next to another unknown capitalised word (First Last),
        # or is a rare word (a likely proper name). Ordinary Title Case words like "Appliances" pass.
        words = set(re.findall(r"[a-z0-9']+", C))
        try:
            from wordfreq import zipf_frequency as zf
        except Exception:
            zf = lambda w, l: 0.0
        def unknown(w):
            parts = [x for x in re.split(r"[-'\u2019]", w.lower()) if len(x) > 2]
            return any(x not in words and x not in SMALL for x in parts)
        text_n = re.sub(r'\b(Dr|Mr|Mrs|Ms|St)\.\s', r'\1 ', text)
        for sent in re.split(r'(?<=[.!?])\s+|\n', text_n):
            toks = re.findall(r"[A-Za-z][A-Za-z'\u2019\-]*\.?", sent)
            for i, w in enumerate(toks):
                bare = w.rstrip('.')
                if not bare[:1].isupper() or len(bare) < 2 or not unknown(bare): continue
                prev = toks[i - 1].rstrip('.').lower() if i else ''
                nxt = toks[i + 1].rstrip('.') if i + 1 < len(toks) else ''
                if prev in ('dr', 'mr', 'mrs', 'ms', 'miss', 'sir'):
                    probs.append('name not in fact sheet: ' + bare); continue
                if nxt[:1].isupper() and unknown(nxt):
                    probs.append('name not in fact sheet: ' + bare + ' ' + nxt); continue
                if i > 0 and zf(bare.lower(), 'en') < 3.0:
                    probs.append('name or word not in fact sheet: ' + bare)
    # de-duplicate, keep order
    seen = set(); out = []
    for p in probs:
        if p not in seen: seen.add(p); out.append(p)
    return out
