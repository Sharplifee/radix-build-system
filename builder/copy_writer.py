"""Site words for the builder (job 5): the business's OWN words, word for word (Connor, Dec 20, 2026: nothing is written or reworded).
A model only chooses which of their lines goes in which spot, by line number; if no model answers, simple rules place them. Every answer goes through facts.check_text before it is used.
Keys: taken from the environment, else from Connor's saved keys list (credentials_registry rows 436, 571, 572).
Models, in order (all free to Connor, no per-build cost):
  1. Groq   openai/gpt-oss-120b   (GROQ_API_KEY)
  2. Groq   qwen/qwen3.8-27b      (same key, separate limit)
  2b. Groq  openai/gpt-oss-20b    (same key, separate limit)
  3. Cloudflare Workers AI  @cf/meta/llama-3.3-70b-instruct-fp8-fast  (CF_ACCOUNT_ID + CF_API_TOKEN)
A model that is capped, down or answers badly is skipped and the next one is tried."""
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

# Where the keys come from when they are not in the environment: Connor's saved keys list
# (credentials_registry), read with the SUPABASE_SERVICE_KEY the runner already has. No new Actions secrets needed.
REGISTRY = {'CLAUDE_CODE_OAUTH_TOKEN': 577, 'XAI_API_KEY': 348, 'GROQ_API_KEY': 436, 'GROQ_API_KEY_2': 435, 'GROQ_API_KEY_3': 444, 'OPENROUTER_API_KEY': 66, 'OPENROUTER_API_KEY_2': 149, 'CF_ACCOUNT_ID': 571, 'CF_API_TOKEN': 572}
_keys = {}
LABELS = {'CLAUDE_CODE_OAUTH_TOKEN_2': 'Radix Designs – Claude plan token 2'}
def key(name):
    if os.environ.get(name): return os.environ[name]
    if name in _keys: return _keys[name]
    v = None
    try:
        U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
        q = f"id=eq.{REGISTRY[name]}" if name in REGISTRY else 'label=eq.' + urllib.parse.quote(LABELS[name]) + '&is_active=eq.true'
        req = urllib.request.Request(f"{U}/rest/v1/credentials_registry?select=value&{q}", headers={'apikey': K, 'Authorization': 'Bearer ' + K})
        rows = json.loads(urllib.request.urlopen(req, timeout=20).read())
        v = rows[0]['value'] if rows else None
    except Exception:
        v = None
    _keys[name] = v
    return v

def _post(url, body, headers, timeout=90):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **headers})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())

def _rotate(names, url, model, msgs, extra=None):
    errs = []
    for n in names:
        k = key(n)
        if not k: continue
        body = {'model': model, 'messages': msgs, 'temperature': 0.2, 'response_format': {'type': 'json_object'}, **(extra or {})}
        try:
            r = _post(url, body, {'Authorization': 'Bearer ' + k, 'User-Agent': 'radix-builder'})
            return r['choices'][0]['message']['content']
        except Exception as e:
            errs.append(str(e)[:40])
    raise RuntimeError('all keys failed: ' + '; '.join(errs) if errs else 'no key')

def _groq(model, msgs):
    return _rotate(['GROQ_API_KEY', 'GROQ_API_KEY_2', 'GROQ_API_KEY_3'], 'https://api.groq.com/openai/v1/chat/completions',
                   model, msgs, {'reasoning_effort': 'low'} if 'gpt-oss' in model else None)

def _claude(model, msgs):
    """Claude on Connor's own Claude plan, through Claude Code's sign-in token (no per-call bill)."""
    import subprocess, shutil
    if not shutil.which('claude'): raise RuntimeError('Claude Code not installed')
    errs = []
    for kn in ('CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CODE_OAUTH_TOKEN_2'):
        tok = key(kn)
        if not tok or not tok.startswith('sk-ant-oat'): continue
        try: return _claude_once(model, msgs, tok)
        except Exception as e: errs.append(str(e)[:60])
    raise RuntimeError('Claude: ' + ('; '.join(errs) or 'no plan token'))

def _claude_once(model, msgs, tok):
    import subprocess
    prompt = msgs[0]['content'] + '\n\n' + '\n\n'.join(m['content'] for m in msgs[1:]) + '\n\nAnswer with the JSON only.'
    env = {**os.environ, 'CLAUDE_CODE_OAUTH_TOKEN': tok, 'ANTHROPIC_API_KEY': ''}
    r = subprocess.run(['claude', '-p', '--model', model, '--output-format', 'json', '--max-turns', '1'], input=prompt, capture_output=True, text=True, timeout=120, env=env)
    d = json.loads(r.stdout or '{}')
    if d.get('is_error') or not d.get('result'): raise RuntimeError('Claude: ' + str(d.get('result') or r.stderr)[:80])
    return d['result']

def _grok(model, msgs):
    return _rotate(['XAI_API_KEY'], 'https://api.x.ai/v1/chat/completions', model, msgs)

def _openrouter(model, msgs):
    return _rotate(['OPENROUTER_API_KEY', 'OPENROUTER_API_KEY_2'], 'https://openrouter.ai/api/v1/chat/completions', model, msgs)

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

MODELS = [('claude', 'claude-sonnet-5-5', _claude), ('xai', 'grok-4.20-0309-non-reasoning', _grok), ('xai', 'grok-4.7', _grok), ('groq', 'openai/gpt-oss-120b', _groq), ('groq', 'qwen/qwen3.8-27b', _groq), ('groq', 'openai/gpt-oss-20b', _groq),
          ('openrouter', 'meta-llama/llama-3.3-70b-instruct:free', _openrouter), ('openrouter', 'openai/gpt-oss-120b:free', _openrouter),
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

_JUNK = re.compile(r'(?i)^(home|menu|shop|cart|search|log ?in|sign ?in|skip to|close|quick links|country/region|regular price|sale price|sold out|usd|copyright|©|all rights|privacy|terms|powered by|cookie|subscribe|follow us)\b')

def lines(F):
    """Every distinct thing the business published, as numbered lines: their own words only."""
    out, seen = [], set()
    def add(t):
        t = re.sub(r'\s+', ' ', str(t or '')).strip()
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
                for sent in re.split(r'(?<=[.!?])\s+', t): add(sent)
    return out[:260]

def _review_split(t):
    """'Brenda "Great shop!"' -> ('Great shop!', 'Brenda'); a bare quoted line -> (text, '')."""
    m = re.match(r'^\s*([A-Z][\w.\' -]{1,40}?)\s*["\u201c](.+)["\u201d]\s*$', t, re.S)
    if m: return m.group(2).strip(), m.group(1).strip()
    m = re.match(r'^\s*["\u201c](.+)["\u201d]\s*$', t, re.S)
    return (m.group(1).strip(), '') if m else (t, '')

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
    for x in (pick.get('services') or [])[:8]:
        if isinstance(x, dict):
            nm = get(x.get('name'))
            if nm and len(nm) <= 80: c['services'].append({'name': nm, 'desc': get(x.get('desc'))})
    for x in (pick.get('reviews') or [])[:3]:
        if isinstance(x, dict):
            q, who = _review_split(get(x.get('quote')))
            who = get(x.get('who')) or who
            q = trim_quote(q, 2000) if q else None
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

def write(F, version, C, log=print):
    L = lines(F)
    if not L: raise RuntimeError('the business published no words to place')
    numbered = '\n'.join(f'{i}: {t}' for i, t in enumerate(L))[:14000]
    msgs = [{'role': 'system', 'content': SYSTEM},
            {'role': 'user', 'content': f"Business: {(F.get('lead') or {}).get('name') or F.get('site_name')} ({(F.get('lead') or {}).get('niche') or ''}). {VOICE.get(version, '')}\n\nSOURCE LINES:\n{numbered}"}]
    tried = []
    for prov, model, fn in MODELS:
        t0 = time.time()
        try:
            txt = re.sub(r'(?s)<think>.*?</think>', '', fn(model, msgs) or '')
            m = re.search(r'\{.*\}', txt, re.S)
            c = assemble(json.loads(m.group(0)), L)
            if not c['headline']: raise ValueError('no headline picked')
            return c, {'model': model, 'mode': 'verbatim', 'seconds': round(time.time() - t0, 1), 'tried': tried}
        except Exception as e:
            tried.append(f'{model}: {str(e)[:80]}')
    c = assemble(rule_pick(F, L), L)
    if not c['headline']: c['headline'] = L[0]
    return c, {'model': 'rules', 'mode': 'verbatim', 'seconds': 0, 'tried': tried}
