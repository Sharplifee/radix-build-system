#!/usr/bin/env python3
"""Calls every saved AI account once with a words question and once with a picture question and says which answer.
Prints row numbers and model names only, never a key."""
import base64, io, json, os, re, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
def get(u, h=None, body=None, t=60):
    r = urllib.request.Request(u, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json', 'User-Agent': 'radix-rolodex/1.0', **(h or {})})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())
rows = {r['id']: r['value'].strip() for r in get(U + '/rest/v1/credentials_registry?select=id,value&is_active=eq.true', {'apikey': K, 'Authorization': 'Bearer ' + K}) if r.get('value')}
from PIL import Image, ImageDraw
im = Image.new('RGB', (320, 120), 'white'); d = ImageDraw.Draw(im); d.rectangle((20, 20, 120, 100), fill='red'); d.ellipse((180, 20, 260, 100), fill='blue')
b = io.BytesIO(); im.save(b, 'JPEG'); IMG = base64.b64encode(b.getvalue()).decode()
T, V = 'Reply with JSON only: {"answer": 7+5}. Work out the sum.', 'What two shapes are in the picture and what color is each? Reply with JSON only: {"left":"color shape","right":"color shape"}'
ok_t = lambda s: '12' in s
ok_v = lambda s: 'red' in s.lower() and 'blue' in s.lower()
def oai(url, key, model, pic, extra=None):
    c = [{'type': 'text', 'text': V}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + IMG}}] if pic else T
    j = get(url, {'Authorization': 'Bearer ' + key, **(extra or {})}, {'model': model, 'messages': [{'role': 'user', 'content': c}], 'max_tokens': 900})
    return j['choices'][0]['message'].get('content') or ''
def gem(key, model, pic):
    p = [{'text': V if pic else T}] + ([{'inline_data': {'mime_type': 'image/jpeg', 'data': IMG}}] if pic else [])
    return get(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', {'x-goog-api-key': key}, {'contents': [{'parts': p}]})['candidates'][0]['content']['parts'][0]['text']
jobs = []
for i in (478, 479, 482, 483, 484, 485):
    for m in ('gemini-flash-lite-latest', 'gemini-3.5-flash-lite', 'gemini-flash-latest', 'gemini-3.5-flash'):
        jobs.append((f'gemini {i} {m}', True, lambda i=i, m=m: gem(rows[i], m, True)))
for i in (348, 439, 559):
    for m in ('grok-4.20-0309-non-reasoning', 'grok-4.7'):
        for pic in (False, True): jobs.append((f'grok {i} {m}', pic, lambda i=i, m=m, pic=pic: oai('https://api.x.ai/v1/chat/completions', rows[i], m, pic)))
for i in (435, 436):
    try: ms = [x['id'] for x in get('https://api.groq.com/openai/v1/models', {'Authorization': 'Bearer ' + rows[i]})['data'] if not re.search('whisper|tts|guard|orpheus|safeguard', x['id'])]
    except Exception as e: print('groq', i, 'list failed', str(e)[:80]); ms = []
    print('groq', i, 'models', ms)
    for m in ms:
        jobs.append((f'groq {i} {m}', False, lambda i=i, m=m: oai('https://api.groq.com/openai/v1/chat/completions', rows[i], m, False)))
        if re.search('llama-4|vl|vision|qwen3', m): jobs.append((f'groq {i} {m}', True, lambda i=i, m=m: oai('https://api.groq.com/openai/v1/chat/completions', rows[i], m, True)))
free = get('https://openrouter.ai/api/v1/models')['data']
free = [x for x in free if x['id'].endswith(':free')]
fv = [x['id'] for x in free if 'image' in ((x.get('architecture') or {}).get('input_modalities') or [])]; ft = [x['id'] for x in free if x['id'] not in fv]
print('openrouter free: pictures', fv, '| words', ft)
for i in (66, 149):
    for m in fv: jobs.append((f'openrouter {i} {m}', True, lambda i=i, m=m: oai('https://openrouter.ai/api/v1/chat/completions', rows[i], m, True)))
    for m in ft[:8]: jobs.append((f'openrouter {i} {m}', False, lambda i=i, m=m: oai('https://openrouter.ai/api/v1/chat/completions', rows[i], m, False)))
for i in (253, 330, 254):
    if i in rows and rows[i].startswith('hf_'):
        for m in ('Qwen/Qwen2.5-VL-72B-Instruct', 'google/gemma-3-27b-it'): jobs.append((f'huggingface {i} {m}', True, lambda i=i, m=m: oai('https://router.huggingface.co/v1/chat/completions', rows[i], m, True)))
def run(j):
    n, pic, f = j; t = time.time()
    try: s = f(); good = (ok_v if pic else ok_t)(s); return n, pic, good, '' if good else 'wrong: ' + s[:60].replace('\n', ' '), time.time() - t
    except urllib.error.HTTPError as e: return n, pic, False, f'{e.code} ' + re.sub(r'\s+', ' ', e.read().decode('utf-8', 'replace'))[:110], time.time() - t
    except Exception as e: return n, pic, False, type(e).__name__ + ' ' + str(e)[:60], time.time() - t
with ThreadPoolExecutor(8) as ex: res = list(ex.map(run, jobs))
for n, pic, good, why, s in sorted(res, key=lambda r: (r[1], not r[2], r[0])): print('PIC ' if pic else 'WORD', 'LIVE' if good else 'dead', f'{s:4.1f}s', n, why)
print('LIVE words', sum(r[2] and not r[1] for r in res), 'pictures', sum(r[2] and r[1] for r in res))

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rolodex import ai
for m in ('claude-sonnet-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6'):
    for i in ai.CLAUDE:
        t = time.time()
        try: print('CLAUDE', m, i, ai._call('claude', ai._load()[i], m, V, [b.getvalue()], 90)[:80].replace('\n', ' '), f'{time.time() - t:.0f}s')
        except Exception as e: print('CLAUDE', m, i, 'FAILED', str(e)[:160])
# Drill: take the first choices away one by one and make sure the work still gets done by the next account.
order = ['claude', 'grok', 'groq', 'gemini', 'openrouter']
for pic, ok in ((False, lambda d: str(d.get('answer')) == '12'), (True, lambda d: ok_v(json.dumps(d)))):
    for n in range(len(order)):
        out = tuple(order[:n])
        try: a, i = ai.ask_json(V if pic else T, [b.getvalue()] if pic else [], valid=ok, skip=out); print('DRILL', 'pictures' if pic else 'words', 'without', out or 'nothing', '->', i['model'], i['account'], f"{i['seconds']}s", 'passed over', i['tried'])
        except Exception as e: print('DRILL', 'pictures' if pic else 'words', 'without', out, '-> NOBODY', str(e)[:200])
