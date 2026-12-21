"""One way for any Radix step to ask the strongest model it can reach (Connor, Dec 20-21 2026).

Order: Claude on Connor's Claude plan (Claude Code sign-in tokens, rows labeled "Radix Designs – Claude plan token 1/2"),
then Grok (key row 348). Returns the model's text and which model answered.
"""
import json, os, shutil, subprocess, urllib.request
from .common import api

_keys = {}
def _key(q):
    if q not in _keys:
        try:
            rows = api('/rest/v1/credentials_registry?select=value&' + q)
            _keys[q] = rows[0]['value'] if rows else ''
        except Exception:
            _keys[q] = ''
    return _keys[q]

def _claude(prompt, model='claude-sonnet-5-5', timeout=120):
    if not shutil.which('claude'): raise RuntimeError('Claude Code not installed')
    errs = []
    for q in ('label=eq.' + urllib.request.quote('Radix Designs – Claude plan token 1') + '&is_active=eq.true',
              'label=eq.' + urllib.request.quote('Radix Designs – Claude plan token 2') + '&is_active=eq.true'):
        tok = _key(q)
        if not tok: continue
        env = {**os.environ, 'CLAUDE_CODE_OAUTH_TOKEN': tok, 'ANTHROPIC_API_KEY': ''}
        try:
            r = subprocess.run(['claude', '-p', '--model', model, '--output-format', 'json', '--max-turns', '1'],
                               input=prompt, capture_output=True, text=True, timeout=timeout, env=env)
            d = json.loads(r.stdout or '{}')
            if d.get('is_error') or not d.get('result'): raise RuntimeError(str(d.get('result') or r.stderr)[:80])
            return d['result'], model
        except Exception as e:
            errs.append(str(e)[:60])
    raise RuntimeError('Claude: ' + ('; '.join(errs) or 'no plan token'))

def _grok(prompt, model='grok-4.20-0309-non-reasoning', timeout=90):
    k = _key('id=eq.348')
    if not k: raise RuntimeError('no Grok key')
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.1}
    req = urllib.request.Request('https://api.x.ai/v1/chat/completions', data=json.dumps(body).encode(),
                                 headers={'Authorization': 'Bearer ' + k, 'Content-Type': 'application/json', 'User-Agent': 'radix-reader'})
    d = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return d['choices'][0]['message']['content'], model

def ask(prompt):
    errs = []
    for fn in (_claude, _grok):
        try:
            return fn(prompt)
        except Exception as e:
            errs.append(str(e)[:80])
    raise RuntimeError(' | '.join(errs))

def ask_json(prompt):
    import re
    text, model = ask(prompt + '\n\nAnswer with JSON only.')
    m = re.search(r'\{.*\}', text, re.S)
    return json.loads(m.group(0)), model
