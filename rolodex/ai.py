"""The Rolodex: every AI question in the Radix chain goes through here, for words or pictures.
It tries one account and model after another until one gives a usable answer, and remembers inside a run which ones are used up.

Order (Connor, Dec 20-21 2026): Claude on his own Claude plan, then Grok, then the free accounts. No paid per-use Anthropic keys, no OpenAI account.
Row numbers are credentials_registry ids. Checked live Dec 21 2026 with rolodex/check.py. Dead that day and left out: 439, 559 (Grok), 66 (OpenRouter), Hugging Face.
Never here: 445 (reserved for Skipper).
"""
import base64, json, os, re, shutil, subprocess, threading, time, urllib.error, urllib.request

CLAUDE = [577, 578]; GROK = [348]; GROQ = [435, 436]; OPENROUTER = [149]; GEMINI = [482, 483, 484, 485, 479, 478]
FORBIDDEN = {445}
XAI, GQ, OR = 'https://api.x.ai/v1/chat/completions', 'https://api.groq.com/openai/v1/chat/completions', 'https://openrouter.ai/api/v1/chat/completions'
PICTURES = ([('claude', i, 'claude-sonnet-5-6') for i in CLAUDE]
            + [('grok', i, m) for m in ('grok-4.7', 'grok-4.20-0309-non-reasoning') for i in GROK]
            + [('gemini', i, m) for m in ('gemini-flash-lite-latest', 'gemini-3.5-flash-lite') for i in GEMINI]
            + [('groq', i, 'qwen/qwen3.8-27b') for i in GROQ]
            + [('openrouter', i, m) for m in ('google/gemma-4-31b-it:free', 'google/gemma-4-26b-a4b-it:free', 'nvidia/nemotron-3.5-super-vl:free') for i in OPENROUTER])
WORDS = ([('claude', i, 'claude-sonnet-5-6') for i in CLAUDE]
         + [('grok', i, m) for m in ('grok-4.20-0309-non-reasoning', 'grok-4.7') for i in GROK]
         + [('groq', i, m) for m in ('openai/gpt-oss-120b', 'qwen/qwen3.8-27b', 'openai/gpt-oss-20b') for i in GROQ]
         + [('gemini', i, m) for m in ('gemini-flash-lite-latest', 'gemini-3.5-flash-lite') for i in GEMINI]
         + [('openrouter', i, m) for m in ('z-ai/glm-5.3:free', 'prime-intellect/intellect-4:free', 'recursive/flint-v1.1:free') for i in OPENROUTER]
         + [('cloudflare', 572, '@cf/meta/llama-3.3-70b-instruct-fp8-fast')])

_keys = None; _rest = {}; _lock = threading.Lock()

def _load():
    global _keys
    with _lock:
        if _keys is None:
            ids = ','.join(str(i) for i in sorted({*CLAUDE, *GROK, *GROQ, *OPENROUTER, *GEMINI, 571, 572} - FORBIDDEN))
            U, K = os.environ['SUPABASE_URL'].rstrip('/'), os.environ['SUPABASE_SERVICE_KEY']
            r = urllib.request.Request(f'{U}/rest/v1/credentials_registry?select=id,value&id=in.({ids})', headers={'apikey': K, 'Authorization': 'Bearer ' + K})
            _keys = {x['id']: x['value'].strip() for x in json.loads(urllib.request.urlopen(r, timeout=30).read()) if x.get('value')}
    return _keys

def _post(url, body, headers, timeout):
    r = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'radix-rolodex/1.0', **headers})
    return json.loads(urllib.request.urlopen(r, timeout=timeout).read())

def _call(kind, key, model, prompt, pics, timeout):
    b64 = [base64.b64encode(p).decode() for p in pics]
    if kind == 'claude':
        if not shutil.which('claude'): raise RuntimeError('Claude Code not installed')
        content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': b}} for b in b64] + [{'type': 'text', 'text': prompt}]
        r = subprocess.run(['claude', '-p', '--model', model, '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--max-turns', '1', '--tools', ''] + (['--effort', 'medium'] if 'fable' in model else []),
                           input=json.dumps({'type': 'user', 'message': {'role': 'user', 'content': content}}) + '\n', capture_output=True, text=True, timeout=max(150, timeout),
                           env={**os.environ, 'CLAUDE_CODE_OAUTH_TOKEN': key, 'ANTHROPIC_API_KEY': '', 'CLAUDE_CODE_MAX_OUTPUT_TOKENS': '64000'})
        res = next((json.loads(x) for x in reversed(r.stdout.splitlines()) if '"type":"result"' in x), None)
        if not res or res.get('is_error') or not res.get('result'): raise RuntimeError(str((res or {}).get('result') or r.stderr or r.stdout)[:120])
        return res['result']
    if kind == 'gemini':
        d = _post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                  {'contents': [{'parts': [{'text': prompt}] + [{'inline_data': {'mime_type': 'image/jpeg', 'data': b}} for b in b64]}], 'generationConfig': {'temperature': 0, 'responseMimeType': 'application/json'}},
                  {'x-goog-api-key': key}, timeout)
        return d['candidates'][0]['content']['parts'][0]['text']
    if kind == 'cloudflare':
        d = _post(f'https://api.cloudflare.com/client/v4/accounts/{_load()[571]}/ai/run/{model}', {'messages': [{'role': 'user', 'content': prompt}], 'max_tokens': 1800}, {'Authorization': 'Bearer ' + key}, timeout)['result']
        t = d.get('response') or d['choices'][0]['message']['content']
        return t if isinstance(t, str) else json.dumps(t)
    c = [{'type': 'text', 'text': prompt}] + [{'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b}} for b in b64] if b64 else prompt
    body = {'model': model, 'messages': [{'role': 'user', 'content': c}], 'temperature': 0.1}
    if 'gpt-oss' in model: body['reasoning_effort'] = 'low'
    return _post({'grok': XAI, 'groq': GQ, 'openrouter': OR}[kind], body, {'Authorization': 'Bearer ' + key}, timeout)['choices'][0]['message']['content']

def parse(text):
    t = re.sub(r'(?s)<think>.*?</think>', '', text or '')
    return json.JSONDecoder().raw_decode(t[t.index('{'):])[0]     # the first complete answer, whatever is written after it

def ask_json(prompt, pics=(), valid=None, skip=(), timeout=90, best=False):
    """Returns (answer, info). valid(answer) must be true, otherwise the next one is asked. skip: kinds to leave out. best: the few judgments everything else rests on go to Claude's strongest model first."""
    keys, tried = _load(), []
    for kind, i, model in ([('claude', i, m) for m in (('claude-fable-5-2', 'claude-opus-5-6') if best == 'top' else ('claude-opus-5-6',)) for i in CLAUDE] if best else []) + (PICTURES if pics else WORDS):
        k = (i, model)
        if kind in skip or i in FORBIDDEN or not keys.get(i) or _rest.get(k, 0) > time.time() or _rest.get(i, 0) > time.time(): continue
        t0 = time.time()
        try:
            a = parse(_call(kind, keys[i], model, prompt + '\n\nAnswer with JSON only.', list(pics), timeout))
            if valid and not valid(a): raise ValueError('answer was missing something')
            return a, {'model': model, 'account': i, 'seconds': round(time.time() - t0, 1), 'tried': tried}
        except urllib.error.HTTPError as e:
            tried.append(f'{model}/{i}: {e.code}')
            if e.code in (401, 402, 403): _rest[i] = time.time() + 86400       # account refused: leave it for this run
            elif e.code in (404, 429): _rest[k] = time.time() + (90 if e.code == 429 else 86400)
        except Exception as e:
            tried.append(f'{model}/{i}: {str(e)[:70]}')
            if kind == 'claude' and re.search(r'limit|auth|401|403|token', str(e), re.I): _rest[k if best and 'limit' in str(e).lower() else i] = time.time() + 900      # the strongest model can run out before the rest of the plan does
    raise RuntimeError('every account was busy or refused: ' + '; '.join(tried[-6:]))

def ask_text(prompt, pics=(), valid=None, timeout=900):
    """Long written work (a whole page). Claude's strongest model first, then the rest of his Claude plan, then Grok. The small free models are not asked: a page they write is not good enough to show."""
    keys, tried = _load(), []
    for kind, i, model in [('claude', i, m) for m in ('claude-fable-5-2', 'claude-opus-5-6', 'claude-sonnet-5-6') for i in CLAUDE] + [('grok', i, 'grok-4.7') for i in GROK]:
        if not keys.get(i) or _rest.get((i, model), 0) > time.time() or _rest.get(i, 0) > time.time(): continue
        t0 = time.time()
        try:
            a = _call(kind, keys[i], model, prompt, list(pics), timeout); why = valid(a) if valid else None
            if why: raise ValueError(why)
            return a, {'model': model, 'account': i, 'seconds': round(time.time() - t0, 1), 'tried': tried}
        except Exception as e:
            tried.append(f'{model}/{i}: {str(e)[:160]}')
            if re.search(r'limit|auth|401|403|token', str(e), re.I): _rest[(i, model)] = time.time() + 900
    raise RuntimeError('nobody could write it: ' + '; '.join(tried[-5:]))
