#!/usr/bin/env python3
"""Website grader (Dec 21 2026): looks at a business's current site on a phone and says whether it needs a redesign.
Same judge and scoring rules as the garage lead-engine grader (judge_gem.py, score2.py), but it reads and writes the
shared lead table directly and runs on GitHub, so nothing depends on one computer.

  grade_sites.py --shard 0 --of 5 --max 900     grade sites that have no verdict yet
  grade_sites.py --check 40                     re-judge already graded sites and report agreement; writes nothing

Never works around a site that blocks automated visitors: it is recorded as "unseen" and stays out of the app list.
Never OpenAI, never Gemini key 445. Key 478 is left for the build checker."""
import shutil, subprocess
import argparse, asyncio, base64, collections, hashlib, io, json, os, re, sys, time, urllib.error, urllib.request, socket
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from playwright.async_api import async_playwright
from PIL import Image
from reader.common import api, U, H
from reader.judge import chain_check
from reader.understand import independent
from grader.profiles import P
import threading

import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
from rolodex import ai as rolodex
KEY_IDS = [479, 482, 483, 484, 485]
MODELS = ['gemini-flash-lite-latest', 'gemini-3.5-flash-lite']
OLDB = {'GoDaddy builder': r'img1\.wsimg\.com|godaddy\.com/websites|Starfield Technologies', 'Weebly': r'weebly\.com|editmysite', 'Homestead': r'homestead\.com', 'Webs.com': r'webs\.com|freewebs', 'Jimdo': r'jimdo', 'Google Sites': r'sites\.google\.com', 'Yola': r'yola'}
BLOCK = r'just a moment|attention required|access denied|are you a robot|verify you are human|you have been blocked|cf-browser-verification|pardon our interruption|request blocked'
PARK = r'domain (is )?for sale|buy this domain|this domain (may be|is) for sale|parked free|account suspended|hugedomains|website expired'
ERRPAGE = r'error 1\d{3}|dns resolution error|page (can ?not|cannot|can.t) be (displayed|found)|404 (not found|error)|error 404|site (is )?not found|this site can.t be reached|service unavailable|internal server error|no longer available|존재하지 않는|store (is )?(currently )?unavailable'
PROMPT = """You are screening local small-business websites for a web designer who rebuilds outdated sites. Most customers will see these sites on a phone, so judge the MOBILE experience first.
This is NAME, a BUSINESS. The image is the top two screens of its homepage on an iPhone. Judge it the way an experienced designer would in 2-3 seconds, weighing: overall design and how current it looks; UI (readability, spacing, hierarchy, tap-friendly buttons, a clear mobile menu); features (an obvious way to call, book, order or get a quote near the top); and function (does it fit the phone, or is it a shrunk desktop page, cut off, overlapping or broken).
Automated hints (can be wrong; trust what you see in the image): MEASURED
Also judge brand fit: think about who this particular business's customers are and what would make them choose it or pass it over, then say how well the site does that job. Go by what you see this business is, not by a rule for its type.
Reply with JSON only: {"verdict":"redesign"|"maybe"|"skip"|"unseen","dated":1-10,"brand":1-10,"reason":"under 16 words, plain English, specific to what you see on the phone","brandnote":"under 12 words on brand fit for this kind of business","size":"local"|"large"|"unsure","flags":[...]}
dated: 1 = modern and polished on mobile, 10 = clearly 2000s-2010s era or unusable on a phone.
verdict, from a typical customer's point of view:
"redesign" = it looks old, cheap, amateur or broken on a phone: early-2010s styling, a shrunk desktop page, cramped tiny text, clashing colors, clip-art or low-res images, cut-off or overlapping layout, or a disabled, parked or under-construction page.
"maybe" = it works and isn't embarrassing, but it's plain, generic or noticeably behind its competitors.
"skip" = a professionally built, current-looking site (judge what you see, not which platform it is on), even if the call or booking button is further down the page. Chat bubbles, cookie notices, pop-ups and accessibility buttons are normal add-ons: ignore them completely, judge the page behind them, and never give one as the reason. A plain or text-heavy page that still looks current is "maybe", not "redesign".
Rate "dated" honestly across the full range: a clean modern site is 1-3, plain but fine is 4-6, clearly old or broken is 7-10.
Use "unseen" (dated 0) only when you cannot see the business's own site: a blank or single-color screen, a network or proxy error, a bot or security check, or a cookie or popup wall covering nearly everything.
size: "large" only when the name or page clearly shows a national or regional chain, a franchise, a big company, a government office, a school or a church; "local" for an independent local business; otherwise "unsure".
flags: any of ["not built for phones","dated design","cluttered","hard to read","tiny buttons","no clear call or booking","broken layout","generic template","site disabled","low-quality images","modern"]"""
STRONG = ['gemini-flash-latest', 'gemini-3.5-flash']
CONFIRM = """A first reviewer says the website of NAME (a BUSINESS) looks outdated on a phone and should be rebuilt. You are the second reviewer, and you are skeptical: we are about to tell the owner their site looks old, and saying that about a decent site is embarrassing and costs us the sale.
The image is the top two screens of their homepage on an iPhone. Ignore cookie notices, chat bubbles, pop-ups and blank areas where pictures had not loaded yet.
A site is NOT outdated if it fits the phone, has readable modern type, a normal mobile menu, reasonable spacing and clear buttons, even when it is plain, generic, templated, text-heavy or a bit boring.
It IS outdated only if you can point to concrete, visible things an ordinary customer would notice: desktop page shrunk onto a phone, tiny or cramped text, text overlapping or cut off or unreadable over a photo, clip-art or stretched blurry pictures, clashing colors, default browser styling, unstyled or broken layout, or a look clearly from before about 2015.
Reply with JSON only: {"defects":["each concrete visible defect, short"],"outdated":true|false,"score":1-10,"reason":"under 16 words, the most visible problem, plain English"}
score: 1 = current and polished, 5 = plain but fine, 7 = a customer would notice it is old, 10 = embarrassing."""
HIDE = '''()=>{const rx=/cookie|consent|gdpr|usercentrics|onetrust|chat|widget|popup|modal|intercom|tawk|podium|birdeye|accessib|userway/i;let n=0;
 for(const e of document.querySelectorAll('body *')){const s=getComputedStyle(e);if(s.position!=='fixed'&&s.position!=='sticky')continue;
  const id=(e.id+' '+(e.className&&e.className.baseVal===undefined?e.className:'')+' '+(e.src||'')),r=e.getBoundingClientRect();
  if(rx.test(id)||e.tagName==='IFRAME'||(/cookie|privacy settings|consent/i.test((e.innerText||'').slice(0,600))&&r.height>60&&r.top>40)||(r.top>innerHeight*.45&&r.height<260)){e.style.setProperty('display','none','important');n++}}
 for(const e of document.querySelectorAll('[class*=cookie i],[id*=cookie i],[id*=usercentrics],[class*=chat-widget i]')){if(!/^(BODY|HTML|MAIN)$/.test(e.tagName)){e.style.setProperty('display','none','important')}}
 return n}'''
PROBE = '''()=>{const vw=innerWidth,de=document.documentElement;
 const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.top<innerHeight*2};
 const imgs=[...document.images];
 return {overflow:de.scrollWidth>vw+8,viewport:!!document.querySelector('meta[name=viewport]'),
  tel:[...document.querySelectorAll('a[href^="tel:"]')].some(vis),https:location.protocol==='https:',final:location.href,
  form:!!document.querySelector('form'),imgs:imgs.length,noalt:imgs.filter(i=>!(i.getAttribute('alt')||'').trim()).length,
  title:document.title.slice(0,120),text:(document.body?document.body.innerText:'').slice(0,60000),html:document.documentElement.outerHTML.slice(0,400000)}}'''


def claude_look(prompt, jpg, tokens, model='claude-sonnet-5-5'):
    """Second judge: Claude on Connor's own plan (tokens labeled 'Radix Designs – Claude plan token 1/2')."""
    msg = {'type': 'user', 'message': {'role': 'user', 'content': [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': base64.b64encode(jpg).decode()}}, {'type': 'text', 'text': prompt}]}}
    err = 'no token'
    for tok in tokens:
        try:
            r = subprocess.run(['claude', '-p', '--model', model, '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--max-turns', '1'],
                               input=json.dumps(msg) + '\n', capture_output=True, text=True, timeout=150, env={**os.environ, 'CLAUDE_CODE_OAUTH_TOKEN': tok, 'ANTHROPIC_API_KEY': ''})
            res = next((json.loads(x) for x in reversed(r.stdout.splitlines()) if '"type":"result"' in x), None)
            if not res or res.get('is_error') or not res.get('result'): raise RuntimeError(str((res or {}).get('result') or r.stderr or r.stdout)[:120])
            t = res['result']; v = json.loads(t[t.index('{'):t.rindex('}') + 1])
            if not isinstance(v.get('outdated'), bool): raise ValueError('odd answer')
            v['by'] = model; return v
        except Exception as e: err = str(e)[:120]
    raise RuntimeError(err)


class Judge:
    def __init__(self, keys):
        self.lanes = [{'m': m, 'k': k, 'id': i, 'next': 0.0} for m in MODELS for i, k in keys]
        self.strong = [{'m': m, 'k': k, 'id': i, 'next': 0.0} for m in STRONG for i, k in keys]
        self.lock = threading.Lock(); self.used = collections.Counter(); self.errs = collections.Counter(); self.tokens = []; self.claude_fails = 0

    def lane(self, strong=False):
        while True:
            with self.lock:
                now = time.time()
                lanes = self.strong if strong else self.lanes
                if all(L['next'] == float('inf') for L in lanes): return None
                for L in lanes:
                    if L['next'] <= now:
                        L['next'] = now + (60 / 8 if strong else 60 / 14); return L
                wait = min(L['next'] for L in lanes) - now
            time.sleep(max(.2, min(wait, 30)))

    def ask(self, lead, m, jpg):
        """One quick judge; when it says redesign, a stronger, skeptical judge has to confirm with concrete defects."""
        meas = f"sideways scrolling: {'yes' if m['overflow'] else 'no'}; tap-to-call link near top: {'yes' if m['tel'] else 'not found'}"
        fill = lambda t: t.replace('MEASURED', meas).replace('BUSINESS', lead.get('niche') or 'local business').replace('NAME', lead['name'])
        v = self.once(fill(PROMPT), jpg)
        if not v or not v.get('by') or v.get('verdict') != 'redesign': return v
        w = None
        if self.tokens and shutil.which('claude') and self.claude_fails < 4:
            try: w = claude_look(fill(CONFIRM), jpg, self.tokens); self.claude_fails = 0; self.used['claude'] += 1
            except Exception as e: self.claude_fails += 1; self.errs['claude: ' + str(e)[:80]] += 1
        w = w or self.once(fill(CONFIRM), jpg, True)
        if w is None or not w.get('by'): return w
        v['second'] = {'outdated': w.get('outdated'), 'd': w.get('score'), 'defects': (w.get('defects') or [])[:5], 'by': w['by']}
        if w.get('outdated') is True and (w.get('score') or 0) >= 7 and w.get('defects'):
            v['reason'] = w.get('reason') or v.get('reason'); v['dated'] = w['score']
        else:
            v['verdict'] = 'maybe' if (w.get('score') or 0) >= 4 else 'skip'; v['reason'] = w.get('reason') or v.get('reason'); v['dated'] = min(v.get('dated') or 5, w.get('score') or 5)
        return v

    def once(self, prompt, jpg, strong=False):
        body = json.dumps({'contents': [{'parts': [{'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(jpg).decode()}}, {'text': prompt}]}],
                           'generationConfig': {'temperature': 0, 'responseMimeType': 'application/json'}}).encode()
        for _ in range(14):
            L = self.lane(strong)
            if L is None: return self.other(prompt, jpg, strong)
            try:
                r = urllib.request.urlopen(urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{L['m']}:generateContent", data=body, headers={'x-goog-api-key': L['k'], 'Content-Type': 'application/json'}), timeout=120 if strong else 60)
                t = json.load(r)['candidates'][0]['content']['parts'][0]['text']
                v = json.loads(t[t.index('{'):t.rindex('}') + 1])
                if (not isinstance(v.get('outdated'), bool)) if strong else (v.get('verdict') not in ('redesign', 'maybe', 'skip', 'unseen')): raise ValueError('odd verdict')
                v['by'] = L['m']; self.used[f"{L['m']}/{L['id']}"] += 1
                return v
            except urllib.error.HTTPError as e:
                txt = e.read().decode('utf-8', 'replace'); self.errs[f"{L['m']}/{L['id']} {e.code}"] += 1
                with self.lock:
                    if e.code in (400, 401, 403, 404) or 'PerDay' in txt: L['next'] = float('inf')
                    else:
                        d = re.search(r'"retryDelay": "(\d+)', txt); L['next'] = time.time() + max(10, int(d.group(1)) if d else 10)
            except Exception as e:
                self.errs[type(e).__name__] += 1; time.sleep(1)
        return self.other(prompt, jpg, strong) or {'verdict': None}

    def other(self, prompt, jpg, strong):
        """The free Gemini accounts are used up or busy: ask the rest of the Rolodex."""
        ok = (lambda d: isinstance(d.get('outdated'), bool)) if strong else (lambda d: d.get('verdict') in ('redesign', 'maybe', 'skip', 'unseen'))
        try: v, info = rolodex.ask_json(prompt, [jpg], valid=ok, skip=('gemini',) + (('claude',) if strong else ()))
        except Exception as e: self.errs['rolodex: ' + str(e)[:80]] += 1; return None
        v['by'] = info['model']; self.used[f"{info['model']}/{info['account']}"] += 1
        return v


def no_such_host(u):
    h = urlparse(u if '://' in u else 'http://' + u).hostname or ''
    for x in {h, h[4:] if h.startswith('www.') else 'www.' + h}:
        try:
            socket.getaddrinfo(x, 80); return False
        except socket.gaierror as e:
            if e.errno not in (socket.EAI_NONAME, getattr(socket, 'EAI_NODATA', -5)): return False
    return True


def score(lead, m, v):
    """Same rules as score2.py for a working site."""
    prof = P.get((lead.get('niche') or '').lower(), dict(repeat='varies', web=6, look=5, appt=0, ticket='med', why=''))
    need, sig, low = 0, [], m['html'].lower()
    if re.search(PARK, m['text'][:3000], re.I): need += 45; sig.append(['Parked or placeholder', 'The address shows a parked, expired or for-sale page.'])
    if not m['https']: need += 10; sig.append(['Not secure', "No HTTPS; phones show 'Not secure'."])
    if not m['viewport'] or m['overflow']: need += 12; sig.append(['Not built for phones', "It's a desktop page squeezed onto a phone."])
    ys = [int(y) for y in re.findall(r'(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?((?:19|20)\d{2})', low)]
    if ys and max(ys) <= 2019: need += 8; sig.append(['Stale', f'Copyright still says {max(ys)}.'])
    ob = next((k for k, p in OLDB.items() if re.search(p, m['html'], re.I)), None)
    if ob: need += 6; sig.append(['Old site builder', f'Built on {ob}.'])
    if m['imgs'] >= 4 and m['noalt'] / m['imgs'] >= .5: need += 4; sig.append(['Accessibility risk', f"{m['noalt']} of {m['imgs']} images lack alt text (ADA exposure)."])
    vd, dated, brand, flags = v['verdict'], v.get('dated') or 0, v.get('brand'), v.get('flags') or []
    if vd == 'redesign':
        need += 25 + (5 if dated >= 8 else 0); sig.insert(0, ['Site disabled' if 'site disabled' in flags else 'Looks outdated on phones', v.get('reason', '')])
    elif vd == 'maybe': need += 5; sig.insert(0, ['Looks so-so on phones', v.get('reason', '')])
    elif vd == 'skip': need = max(0, need - 15); sig.append(['Looks modern on phones', v.get('reason', '')])
    weak = round(min(60, need) * 40 / 60)
    bg = min(10, max(0, round((prof['look'] - brand) * 1.4))) if brand else 0
    if bg >= 5 and vd != 'skip': sig.append(['Brand falls short', v.get('brandnote') or 'Customers expect a better-looking presence.'])
    choke, cp = [], 0
    if vd != 'skip' and 'no clear call or booking' in flags:
        if prof.get('appt'): cp += 6; choke.append('No clear way to book from the phone')
        elif prof['ticket'] == 'high' and not m['form']: cp += 3; choke.append('No quote or contact form found')
    if prof.get('urgent') and not m['tel'] and vd != 'skip': cp += 5; choke.append('No tap-to-call for customers searching in a hurry')
    rc, rt = lead.get('reviews') or 0, float(lead.get('rating') or 0)
    fit = round(prof['web'] * 1.2) + (4 if any(w in prof['repeat'] for w in ('week', 'every', 'monthly', 'daily', 'for years')) else 2) + {'high': 4, 'med': 2, 'low': 1}[prof['ticket']] + (2 if rc >= 50 else 1 if rc >= 15 else 0)
    fit = min(20, fit); prs = (2 if rc < 10 else 0) + (2 if rt and rt < 4 and rc >= 10 else 0)
    healthy = 2 if rt >= 4.5 and rc >= 30 else 1 if rt >= 4.2 else 0
    lift = min(10, max(0, round((dated - 3) * .8 + prof['look'] * .3 + healthy)))
    total = weak + bg + cp + fit + prs + lift
    proven = vd == 'redesign'; hb = rc >= 10 and rt >= 4
    tier = 'A' if proven and hb and fit >= 14 and total >= 55 else 'B' if proven or (vd == 'maybe' and hb and cp >= 6 and fit >= 14) else 'C'
    return dict(signals=sig, choke_points=choke, tier=tier, score=total, layers=dict(weak=weak, bg=bg, choke=cp, fit=fit, prs=prs, prox=lift))


def put_shot(path, jpg):
    req = urllib.request.Request(f'{U}/storage/v1/object/lead-engine/{path}', data=jpg, method='POST', headers={**H, 'Content-Type': 'image/jpeg', 'x-upsert': 'true'})
    urllib.request.urlopen(req, timeout=40).read()


def save(lead, patch):
    api('/rest/v1/lead_engine_leads?id=eq.' + urllib.request.quote(lead['id']), 'PATCH', {**patch, 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, {'Prefer': 'return=minimal'})


async def look(br, dev, url):
    cx = await br.new_context(**dev, ignore_https_errors=True)
    try:
        p = await cx.new_page()
        r = await p.goto(url if '://' in url else 'http://' + url, timeout=30000, wait_until='domcontentloaded')
        await p.wait_for_timeout(4500)
        m = await p.evaluate(PROBE); m['status'] = r.status if r else 0
        try: await p.evaluate(HIDE)
        except Exception: pass
        png = await p.screenshot(type='jpeg', quality=65, clip={'x': 0, 'y': 0, 'width': 390, 'height': 1688}, full_page=True, timeout=20000)
        return m, png
    finally:
        await cx.close()


async def main(a):
    rows = []
    cols = 'id,name,niche,website,rating,reviews,tier,score,vision,source,signals'
    filt = 'site_kind=eq.ok&website=not.is.null&' + ('vision->>v=eq.maybe&vision->>by=not.is.null' if a.scope == 'recheck' else 'vision->>v=in.(redesign,maybe,skip)' if a.check else 'or=(vision.is.null,vision->>v.is.null)')
    for off in range(0, 50000, 1000):
        r = api(f'/rest/v1/lead_engine_leads?select={cols}&{filt}&order=id&limit=1000&offset={off}') or []
        rows += r
        if len(r) < 1000: break
    if a.check:
        rows.sort(key=lambda r: hashlib.md5(r['id'].encode()).hexdigest()); rows = rows[:a.check]
    else:
        listed = lambda r: bool(r.get('signals'))   # an ungraded site with findings on it was already in the app before grading
        rows = [r for r in rows if a.scope in ('all', 'recheck') or listed(r) == (a.scope == 'app')]
        rows = [r for r in rows if int(hashlib.md5(r['id'].encode()).hexdigest(), 16) % a.of == a.shard and (r.get('vision') or {}).get('tries', 0) < 3][:a.max]
    ids = KEY_IDS[a.shard % len(KEY_IDS):] + KEY_IDS[:a.shard % len(KEY_IDS)]   # own key first, the others when it is busy or used up
    kv = {r['id']: r['value'] for r in api(f"/rest/v1/credentials_registry?select=id,value&is_active=eq.true&id=in.({','.join(map(str, ids))})")}
    J = Judge([(i, kv[i].strip()) for i in ids if i in kv]); pool = ThreadPoolExecutor(8)
    toks = api('/rest/v1/credentials_registry?select=label,value&is_active=eq.true&label=in.(' + urllib.request.quote('"Radix Designs – Claude plan token 1","Radix Designs – Claude plan token 2"') + ')') or []
    J.tokens = [t['value'].strip() for t in sorted(toks, key=lambda t: t['label'], reverse=bool(a.shard % 2))]
    loop = asyncio.get_running_loop()
    run = lambda f, *x: loop.run_in_executor(pool, f, *x)
    print('to grade', len(rows), 'keys', sorted(kv), flush=True)
    q = asyncio.Queue(); [q.put_nowait(r) for r in rows]
    out, stop, agree, t0 = collections.Counter(), [False], [], time.time()

    async def one(br, dev, l):
        tries = (l.get('vision') or {}).get('tries', 0) + 1; at = time.strftime('%Y-%m-%d')
        async def unseen(why, final=False):
            out['unseen: ' + why.split(':')[0]] += 1
            if not a.check: await run(save, l, {'vision': {'v': 'unseen' if final or tries >= 3 else None, 'r': why, 'tries': tries, 'at': at}})
        try: m, jpg = await look(br, dev, l['website'])
        except Exception as e:
            s = str(e)
            if 'ERR_NAME_NOT_RESOLVED' in s and await run(no_such_host, l['website']):
                out['dead address'] += 1
                if not a.check: await run(save, l, {'site_kind': 'dead', 'vision': {'v': 'dead', 'tries': tries, 'at': at}, 'signals': [['Old website is dead or for sale', 'The web address no longer exists.']], 'tier': 'B' if (l.get('reviews') or 0) >= 3 else 'C'})
                return
            return await unseen('did not load: ' + (re.search(r'(ERR_\w+|Timeout)', s) or [s[:40]])[0])
        if re.search(BLOCK, m['title'] + ' ' + m['text'][:600], re.I) or m['status'] in (401, 403, 429): return await unseen('refuses automated visitors', True)
        body_len = len(re.sub(r'\s+', '', m['text']))
        if m['status'] in (404, 410, 530) or (body_len < 1500 and re.search(ERRPAGE, m['title'] + ' ' + m['text'][:1500], re.I)):
            out['shows an error page'] += 1
            if not a.check: await run(save, l, {'site_kind': 'down', 'vision': {'v': 'down', 'tries': tries, 'at': at}, 'signals': [['Website broken', 'Their web address opens to an error page instead of a website.']], 'tier': 'B' if (l.get('reviews') or 0) >= 3 else 'C'})
            return
        if m['status'] >= 500: return await unseen(f"server error: {m['status']}")
        v = await run(J.ask, l, m, jpg)
        if v is None: stop[0] = True; return
        if not v.get('verdict'): out['judge failed'] += 1; return
        out[v['verdict']] += 1
        if a.check:
            agree.append((l['vision']['v'], v['verdict'], l['name'], v.get('size'), v.get('dated'), json.dumps(v.get('second')), v.get('reason'), l['id']))
            await run(put_shot, 'gradecheck/' + hashlib.md5(l['id'].encode()).hexdigest()[:12] + '.jpg', jpg); return
        if v['verdict'] == 'unseen': return await unseen('page came up blank or covered')
        hint = (await run(chain_check, l))['reasons']; size = v.get('size')
        if hint or size == 'large':      # a name or a look is only a clue: weigh everything before hiding a lead
            alone = await run(independent, l, hint + ([f"the page looked like a bigger organization: {v.get('reason')}"] if size == 'large' else []))
            size = 'local' if alone else 'large' if alone is False else 'unsure'
        out['size ' + str(size)] += 1
        path = 'mshots/' + hashlib.md5(l['id'].encode()).hexdigest()[:12] + '.jpg'
        await run(put_shot, path, jpg)
        s = score(l, m, v)
        await run(save, l, {**s, 'screenshot_path': path, 'vision': {'v': v['verdict'], 'd': v.get('dated'), 'b': v.get('brand'), 'r': v.get('reason'), 'bn': v.get('brandnote'), 'size': size, 'flags': v.get('flags'), 'second': v.get('second'), 'by': v['by'], 'at': at}})

    async with async_playwright() as pw:
        dev = dict(pw.devices['iPhone 13']); dev.pop('default_browser_type', None); dev['device_scale_factor'] = 1
        br = await pw.chromium.launch()
        async def worker():
            while not q.empty() and not stop[0] and time.time() - t0 < a.minutes * 60:
                l = q.get_nowait()
                try: await asyncio.wait_for(one(br, dev, l), 600)
                except Exception as e: out['error ' + type(e).__name__] += 1; print('ERR', l['id'], str(e)[:160], flush=True)
                n = len(rows) - q.qsize()
                if n % 50 == 0: print(n, dict(out), round(time.time() - t0), 's', flush=True)
        await asyncio.gather(*[worker() for _ in range(8)])
        await br.close()
    print('RESULT', json.dumps(out), 'left', q.qsize(), 'daily limit hit' if stop[0] else '', 'secs', round(time.time() - t0)); print('USED', dict(J.used), 'ERRS', dict(J.errs))
    if a.check:
        for x in agree: print(*x, sep=' | ')
        n = sum(x[0] == x[1] for x in agree); flips = sum({x[0], x[1]} == {'redesign', 'skip'} for x in agree)
        print(f'AGREE {n}/{len(agree)}  opposite {flips}')
    else:
        try: api('/rest/v1/radix_build_log', 'POST', {'lead_id': None, 'job': 'read', 'step': 'grade_sites', 'ok': True, 'detail': {**out, 'shard': a.shard, 'left': q.qsize(), 'daily_limit': stop[0], 'secs': round(time.time() - t0)}}, {'Prefer': 'return=minimal'})
        except Exception as e: print('log failed', e)

ap = argparse.ArgumentParser()
ap.add_argument('--shard', type=int, default=0); ap.add_argument('--of', type=int, default=1); ap.add_argument('--max', type=int, default=10); ap.add_argument('--scope', default='new', choices=['new', 'app', 'all', 'recheck'])
ap.add_argument('--minutes', type=int, default=150); ap.add_argument('--check', type=int, default=0)
asyncio.run(main(ap.parse_args()))
