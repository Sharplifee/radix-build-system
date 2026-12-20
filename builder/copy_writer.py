"""Site copy for the builder (job 5): a model rewords and organises the fact sheet's own text.
It may not add anything. Every answer goes through facts.check_text before it is used.
Keys: taken from the environment, else from Connor's saved keys list (credentials_registry rows 436, 571, 572).
Models, in order (all free to Connor, no per-build cost):
  1. Groq   openai/gpt-oss-120b   (GROQ_API_KEY)
  2. Groq   qwen/qwen3.8-27b      (same key, separate limit)
  2b. Groq  openai/gpt-oss-20b    (same key, separate limit)
  3. Cloudflare Workers AI  @cf/meta/llama-3.3-70b-instruct-fp8-fast  (CF_ACCOUNT_ID + CF_API_TOKEN)
A model that is capped, down or answers badly is skipped and the next one is tried."""
import json, os, re, time, urllib.request, urllib.error
from facts import check_text, norm

SYSTEM = """You write the words for a small local business's one-page website.
Hard rules:
- Use ONLY facts found in the SOURCE text. Never add a fact, number, price, name, place, award, year, guarantee or claim that is not in SOURCE.
- Do not write any phone number, email, street address or opening hours. Those are added separately.
- No people's names unless they appear in SOURCE exactly.
- Plain, warm, confident American English. Short sentences. No hype words like "premier", "world-class", "best-in-class", "unparalleled".
- Reword freely, but keep meaning true to SOURCE.
Answer with JSON only, in exactly this shape:
{"headline": "max 8 words, about what the customer gets; do not just repeat the business name or city",
 "subhead": "one or two short sentences, max 30 words",
 "services": [{"name": "max 5 words", "desc": "one sentence, max 22 words"}],
 "about": "two to four sentences about the business, max 75 words",
 "highlights": ["short reason to choose them, max 10 words"],
 "reviews": [{"quote": "copied word for word from SOURCE", "who": "name exactly as in SOURCE or empty"}]}
services: only things the business clearly offers in SOURCE, at most 8, in their order of importance. Use [] if none are clear.
highlights: 0 to 4 items, only from SOURCE.
reviews: only real customer testimonials that appear word for word in SOURCE. Use [] if there are none. Never write one."""

VOICE = {'a': 'Tone: plain and direct, lead with what they do.',
         'b': 'Tone: a little warmer, lead with how the customer feels or what they get. Use a different headline from the obvious one.'}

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

# Where the keys come from when they are not in the environment: Connor's saved keys list
# (credentials_registry), read with the SUPABASE_SERVICE_KEY the runner already has. No new Actions secrets needed.
REGISTRY = {'GROQ_API_KEY': 436, 'CF_ACCOUNT_ID': 571, 'CF_API_TOKEN': 572}
_keys = {}
def key(name):
    if os.environ.get(name): return os.environ[name]
    if name in _keys: return _keys[name]
    v = None
    try:
        U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
        req = urllib.request.Request(f"{U}/rest/v1/credentials_registry?select=value&id=eq.{REGISTRY[name]}", headers={'apikey': K, 'Authorization': 'Bearer ' + K})
        rows = json.loads(urllib.request.urlopen(req, timeout=20).read())
        v = rows[0]['value'] if rows else None
    except Exception:
        v = None
    _keys[name] = v
    return v

def _post(url, body, headers, timeout=90):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **headers})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())

def _groq(model, msgs):
    k = key('GROQ_API_KEY')
    if not k: raise RuntimeError('no GROQ_API_KEY')
    body = {'model': model, 'messages': msgs, 'temperature': 0.4, 'response_format': {'type': 'json_object'}}
    if 'gpt-oss' in model: body['reasoning_effort'] = 'low'
    r = _post('https://api.groq.com/openai/v1/chat/completions', body, {'Authorization': 'Bearer ' + k, 'User-Agent': 'radix-builder'})
    return r['choices'][0]['message']['content']

def _cloudflare(model, msgs):
    a, t = key('CF_ACCOUNT_ID'), key('CF_API_TOKEN')
    if not (a and t): raise RuntimeError('no Cloudflare keys')
    r = _post(f'https://api.cloudflare.com/client/v4/accounts/{a}/ai/run/{model}',
              {'messages': msgs, 'temperature': 0.4, 'max_tokens': 1800, 'response_format': {'type': 'json_object'}},
              {'Authorization': 'Bearer ' + t})
    res = r.get('result') or {}
    if isinstance(res.get('response'), (dict, list)): return json.dumps(res['response'])
    if res.get('response'): return res['response']
    return res['choices'][0]['message']['content']

MODELS = [('groq', 'openai/gpt-oss-120b', _groq), ('groq', 'qwen/qwen3.8-27b', _groq), ('groq', 'openai/gpt-oss-20b', _groq),
          ('cloudflare', '@cf/meta/llama-3.3-70b-instruct-fp8-fast', _cloudflare)]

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
        cut = max(q.rfind(x, 0, n) for x in '.!?')
        if cut < 80: return None
        q = q[:cut + 1] + ' \u2026'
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

def write(F, version, C, log=print):
    src = source_text(F)
    msgs = [{'role': 'system', 'content': SYSTEM},
            {'role': 'user', 'content': VOICE.get(version, '') + '\n\nSOURCE:\n' + src}]
    tried = []
    for prov, model, fn in MODELS:
        for attempt in range(2):
            t0 = time.time()
            try:
                c = clean(_parse(fn(model, msgs)), F, C)
            except urllib.error.HTTPError as e:
                tried.append(f'{model}: HTTP {e.code}')
                if e.code == 429 and attempt == 0:
                    try: wait = float(e.headers.get('retry-after') or 8)
                    except Exception: wait = 8
                    if wait <= 25: time.sleep(wait + 0.5); continue
                break
            except Exception as e:
                tried.append(f'{model}: {str(e)[:80]}'); break
            probs = check_text(copy_text(c), F, C)
            if not probs:
                return c, {'model': model, 'seconds': round(time.time() - t0, 1), 'tried': tried}
            tried.append(f'{model}: facts check {probs[:3]}')
            msgs = msgs[:2] + [{'role': 'assistant', 'content': json.dumps(c)},
                               {'role': 'user', 'content': 'These parts are not in SOURCE, remove or fix them and answer again with the full JSON: ' + '; '.join(probs[:8])}]
    raise RuntimeError('no model gave copy that matches the facts: ' + ' | '.join(tried)[:400])
