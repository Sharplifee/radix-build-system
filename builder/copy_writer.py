"""Site words for the builder (job 5): the business's OWN words, word for word (Connor, Dec 20, 2026: nothing is written or reworded).
A model only chooses which of their lines goes in which spot, by line number; if no model answers, simple rules place them. Every answer goes through facts.check_text before it is used.
The model is picked by the shared Rolodex (rolodex/ai.py): Claude first, then every other saved account in turn."""
import json, os, re, time, urllib.request, urllib.error, urllib.parse
from facts import check_text, norm

SYSTEM = """You arrange a small local business's OWN words onto its new one-page website.
You never write, reword, shorten or add words. You only choose numbered lines from SOURCE LINES by their number.
Answer with JSON only, exactly this shape (numbers are line numbers from SOURCE LINES):
{"headline": n,            // a short line that says what they do (their tagline or main heading), not just the business name
 "subhead": n or null,     // one or two sentences under it
 "about": [n, ...],        // their own paragraphs about the business, in reading order, at most 4
 "services": [{"name": n, "desc": n or null}],  // things they clearly offer, at most 8; name lines should be short
 "highlights": [n, ...],   // short reasons to choose them, at most 4
 "reviews": [{"quote": n, "who": n or null}]}   // real customer testimonials only, at most 3
Never pick navigation, prices-in-a-shop-grid, cookie text, legal text, addresses, phone numbers, emails or opening hours.
The headline must be short: 12 words or fewer whenever any fitting line is that short. Never use a long paragraph as the headline.
Start "about" with a line that makes sense on its own, never one that points back to something else ("While there, he...", "This also...").
When there are several reviews, prefer the ones that are short in full; any one line of a review may be picked, and the page then shows the whole review. Include reviews whenever real ones exist. Never use a customer's words as a highlight, headline or about line.
Use null or [] when nothing fits. A line may be used only once."""

VOICE = {'a': 'Pick the most direct headline.', 'b': 'If they have a second good headline or tagline, pick that one instead.'}

def source_text(F, limit=9000):
    """The business's own words, most useful pages first, trimmed to fit free model limits."""
    lead = F.get('lead') or {}
    head = [f"Business name: {lead.get('name') or F.get('site_name')}",
            f"Type: {lead.get('niche') or ''}", f"City: {lead.get('city') or ''}",
            f"Site title: {F.get('title') or ''}", f"Site description: {F.get('description') or ''}"]
    pages = list(F.get('pages') or [])
    first = pages[0] if pages else None
    def rank(p):
        u = (p.get('url') or '').lower()
        for i, k in enumerate(['', 'about', 'service', 'menu', 'pricing', 'review', 'testimonial', 'team']):
            if k and k in u: return i
        return 0 if p is first else 9
    pages.sort(key=rank)
    out = '\n'.join(head); seen = set()
    for p in pages:
        block = ['\n## Page: ' + (p.get('title') or p.get('url') or '')]
        block += ['# ' + h['t'] for h in p.get('headings') or [] if h.get('t')]
        for t in p.get('text') or []:
            k = norm(t)
            if k in seen: continue
            seen.add(k); block.append(t)
        chunk = '\n'.join(block)
        if len(out) + len(chunk) > limit:
            out += chunk[: max(0, limit - len(out))]; break
        out += chunk
    return out

import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
from rolodex import ai as rolodex

def _parse(txt):
    txt = re.sub(r'(?s)<think>.*?</think>', '', txt or '').strip()
    m = re.search(r'\{.*\}', txt, re.S)
    if not m: raise ValueError('no JSON in answer')
    d = json.loads(m.group(0))
    def s(x, n):
        if isinstance(x, (list, tuple)): x = ' '.join(str(i) for i in x if i)
        if isinstance(x, dict): x = ' '.join(str(v) for v in x.values() if isinstance(v, str))
        return re.sub(r'\s+', ' ', str(x or '')).strip().strip('[]').strip().strip('\'"').strip()[:n]
    out = {'headline': s(d.get('headline'), 90), 'subhead': s(d.get('subhead'), 260), 'about': s(d.get('about'), 700),
           'services': [], 'highlights': [], 'reviews': []}
    for x in (d.get('services') or [])[:8]:
        if isinstance(x, dict) and x.get('name'): out['services'].append({'name': s(x['name'], 60), 'desc': s(x.get('desc'), 220)})
    out['highlights'] = [s(x, 90) for x in (d.get('highlights') or [])[:4] if isinstance(x, str) and x.strip()]
    for x in (d.get('reviews') or [])[:4]:
        if isinstance(x, dict) and x.get('quote'): out['reviews'].append({'quote': s(x['quote'], 500), 'who': s(x.get('who'), 60)})
    if not out['headline']: raise ValueError('no headline')
    return out

def copy_text(c):
    parts = [c['headline'], c['subhead'], c['about']] + c['highlights']
    for x in c['services']: parts += [x['name'], x['desc']]
    for r in c['reviews']: parts += [r['quote'], r['who']]
    return '\n'.join(p for p in parts if p)

def trim_quote(q, n=320):
    """Keep a quote whole, or cut it at a sentence end. Never leave it stopping mid-sentence."""
    q = q.strip().strip('"\u201c\u201d').strip()
    if len(q) > n:
        keep = ''
        for s in sentences(q):
            if len(keep) + len(s) + 1 > n: break
            keep = (keep + ' ' + s).strip()
        if len(keep) < 40: return None
        q = keep
    if re.search(r'\b(?:Dr|Mr|Mrs|Ms|St)\.$', q): return None
    elif not re.search(r'[.!?\u2026)]$', q):
        return None
    return q

def clean(c, F, C):
    """Drop anything that cannot be backed up rather than shipping it: reviews must be word for word."""
    keep = []
    for r in c['reviews']:
        if norm(r['quote']).strip('"') not in C or (r['who'] and norm(r['who']) not in C): continue
        q = trim_quote(r['quote'])
        if q: keep.append({'quote': q, 'who': r['who']})
    c['reviews'] = keep[:3]
    h = c['headline']
    if h and h[0].islower(): c['headline'] = h[0].upper() + h[1:]
    return c

_JUNK = re.compile(r'(?i)^(home|menu|shop|cart|search|log ?in|sign ?in|skip to|close|quick links|country/region|regular price|sale price|sold out|usd|copyright|©|all rights|privacy|terms|powered by|cookie|subscribe|follow us)\b')

def sentences(t):
    """Split at sentence ends, but never after Dr. / Mr. / St. or an initial."""
    return re.split(r'(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bSt\.)(?<!\bJr\.)(?<!\b[A-Z]\.)(?<=[.!?])\s+', t)

def short_headline(t, n=80):
    """Their own words, cut at a natural stop when the line is too long for a headline. Returns (headline, was_cut)."""
    if len(t) <= n: return t, False
    first = sentences(t)[0]
    if len(first) <= n: return first, True
    cut = max(first.rfind(x, 0, n) for x in (', ', '; ', ' \u2013 ', ' \u2014 ', ' - ', ': '))
    return (first[:cut], True) if cut >= 18 else (first, first != t)

_EMOJI = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]+')
def no_emoji(t):
    """Their words stay as they are; only the decoration pictures between them go."""
    return re.sub(r'\s+([.,!?])', r'\1', re.sub(r'\s+', ' ', _EMOJI.sub(' ', t or ''))).strip()

# Facebook's own counters, not the business's words
_FB = re.compile(r'(?i)\b[\d,.]+[KM]?\s+(?:followers?|following|likes?|talking about this|were here|check-?ins?)\b\s*[\u00b7\u2022|.,]?\s*')

def lines(F):
    """Every distinct thing the business published, as numbered lines: their own words only."""
    out, seen = [], set()
    def add(t):
        t = re.sub(r'\s+', ' ', str(t or '')).strip()
        if _FB.search(t):
            t = _FB.sub('', t).strip(' .\u00b7')
            if t.endswith('\u2026') or t.endswith('...') or len(t) < 25: return
        if re.match(r'#\w', t) or len(re.findall(r'#\w+', t)) > 2: return     # hashtag strings are not sentences
        k = norm(t)
        if len(t) < 3 or k in seen or _JUNK.match(t) or len(t) > 700: return
        seen.add(k); out.append(t)
    add(F.get('description'))
    for t in F.get('about_text') or []:
        add(t)
        parts = [x.strip(' .-') for x in re.split(r'\s*[•·|✦✧✩✪✫✬✭✮✯✰❀❁❃✽✿❋❖◆◇■□▪▫►▶→]+\s*', t) if x.strip(' .-')]
        if len(parts) >= 2:
            for x in parts: add(x)
    pages = list(F.get('pages') or [])
    for p in pages:
        for h in p.get('headings') or []: add(h.get('t'))
        for t in p.get('text') or []:
            add(t)
            parts = [x.strip(' .-') for x in re.split(r'\s*[•·|✦✧✩✪✫✬✭✮✯✰❀❁❃✽✿❋❖◆◇■□▪▫►▶→]+\s*', t) if x.strip(' .-')]
            if len(parts) >= 2:
                for x in parts: add(x)
            if len(t) > 220:
                for sent in sentences(t): add(sent)
    return out[:260]

def _review_split(t):
    """'Brenda "Great shop!"' -> ('Great shop!', 'Brenda'); a bare quoted line -> (text, '')."""
    m = re.match(r'^\s*([A-Z][\w.\' -]{1,40}?)\s*["\u201c](.+)["\u201d]\s*$', t, re.S)
    if m: return m.group(2).strip(), m.group(1).strip()
    m = re.match(r'^\s*["\u201c](.+)["\u201d]\s*$', t, re.S)
    return (m.group(1).strip(), '') if m else (t, '')

_WRITES = re.compile(r"^([A-Z][\w.' &-]{1,40}?)\s+(?:writes|says|said|wrote)\s*:?$")
def who_said(q, who, L):
    """The name for a review, only when the page itself ties that name to it; otherwise no name at all."""
    try: q = int(q)
    except Exception: return ''
    if any(_WRITES.match(t) for t in L):          # "Letitia writes:" sits right above each review
        m = _WRITES.match(L[q - 1]) if q >= 1 else None
        return m.group(1) if m and not (q >= 2 and _WRITES.match(L[q - 2])) else ''   # names listed in a row belong to nobody in particular
    try: w = int(who)
    except Exception: return ''
    return L[w].strip(' -\u2013\u2014') if 0 <= w < len(L) and abs(w - q) <= 2 and len(L[w]) <= 40 else ''

def customer_words(t, L):
    """True when a line is a customer talking (or a piece of a longer customer review), so it can't be used as the business's own claim."""
    me = re.compile(r"\b(?:I|I've|I\u2019ve|I'm|I\u2019m|my|me)\b")
    return bool(me.search(t)) or any(len(x) > len(t) + 40 and t in x and me.search(x) for x in L)

def assemble(pick, L):
    used = set()
    def get(n):
        try: n = int(n)
        except Exception: return ''
        if n < 0 or n >= len(L) or n in used: return ''
        used.add(n); return L[n]
    c = {'headline': get(pick.get('headline')), 'subhead': get(pick.get('subhead')),
         'about': ' '.join(x for x in (get(n) for n in (pick.get('about') or [])[:4]) if x),
         'services': [], 'highlights': [x for x in (get(n) for n in (pick.get('highlights') or [])[:4]) if x], 'reviews': []}
    full = c['headline']; c['headline'], was_cut = short_headline(full)
    if was_cut and not c['subhead'] and len(full) <= 320: c['subhead'] = full
    for x in (pick.get('services') or [])[:8]:
        if isinstance(x, dict):
            nm = get(x.get('name'))
            if nm and len(nm) <= 80 and not nm.rstrip().endswith('?'): c['services'].append({'name': nm, 'desc': get(x.get('desc'))})
    if len(c['services']) < 2: c['services'] = []
    for k in ('headline', 'subhead', 'about'): c[k] = no_emoji(c[k])
    c['highlights'] = [x for x in map(no_emoji, [h for h in c['highlights'] if not customer_words(h, L)]) if x]
    c['services'] = [{'name': no_emoji(x['name']), 'desc': no_emoji(x['desc'])} for x in c['services'] if no_emoji(x['name'])]
    for x in (pick.get('reviews') or [])[:3]:
        if isinstance(x, dict):
            q, who = _review_split(get(x.get('quote')))
            who = who_said(x.get('quote'), x.get('who'), L) or who
            q = trim_quote(q, 2000) if q else None   # reviews stay whole (Connor, Dec 20)
            if q and len(who) <= 40: c['reviews'].append({'quote': q, 'who': who})
    return c

def rule_pick(F, L):
    """No model available: place their words by simple rules. Still word for word."""
    idx = {norm(t): i for i, t in enumerate(L)}
    def find(t): return idx.get(norm(t))
    head = None
    for p in (F.get('pages') or [])[:1]:
        for h in p.get('headings') or []:
            i = find(h.get('t'))
            if i is not None and 3 <= len(L[i].split()) <= 14 and h.get('l') in ('h1', 'h2'): head = i; break
    desc = find(F.get('description') or '')
    if head is None: head, desc = desc, None
    about = [i for i in (find(t) for t in F.get('about_text') or []) if i is not None and i not in (head, desc)][:4]
    reviews = [{'quote': i} for i, t in enumerate(L) if re.search(r'["\u201c].{40,}["\u201d]\s*$', t)][:3]
    return {'headline': head, 'subhead': desc, 'about': about, 'services': [], 'highlights': [], 'reviews': reviews}

def whole_reviews(c, F):
    """Reviews stay whole (Connor, Dec 20): a sentence picked out of a longer review becomes the full review again."""
    T = [re.sub(r'\s+', ' ', str(t or '')).strip() for p in F.get('pages') or [] for t in p.get('text') or []]
    out, seen = [], set()
    for r in c['reviews']:
        full = max((t for t in T if r['quote'] in t and len(t) <= 2000), key=len, default=None)
        q = _review_split(full)[0].strip().strip('"\u201c\u201d').strip() if full and len(full) > len(r['quote']) + 3 else r['quote']
        if norm(q) in seen: continue
        seen.add(norm(q)); out.append({**r, 'quote': q})
    c['reviews'] = out
    return c

def write(F, version, C, log=print):
    L = lines(F)
    if not L: raise RuntimeError('the business published no words to place')
    numbered = '\n'.join(f'{i}: {t}' for i, t in enumerate(L))[:14000]
    msgs = [{'role': 'system', 'content': SYSTEM},
            {'role': 'user', 'content': f"Business: {(F.get('lead') or {}).get('name') or F.get('site_name')} ({(F.get('lead') or {}).get('niche') or ''}). {VOICE.get(version, '')}\n\nSOURCE LINES:\n{numbered}"}]
    good = lambda d: bool(assemble(d, L)['headline'])
    try:
        d, info = rolodex.ask_json(msgs[0]['content'] + '\n\n' + msgs[1]['content'], valid=good)
        return whole_reviews(assemble(d, L), F), {'model': info['model'], 'account': info['account'], 'mode': 'verbatim', 'seconds': info['seconds'], 'tried': info['tried']}
    except Exception as e:
        tried = [str(e)[:300]]
    c = assemble(rule_pick(F, L), L)
    if not c['headline']: c['headline'] = L[0]
    c = whole_reviews(c, F)
    return c, {'model': 'rules', 'mode': 'verbatim', 'seconds': 0, 'tried': tried}
