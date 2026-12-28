#!/usr/bin/env python3
"""Radix checker (job 6). The inspector at the end of the line: nothing is published unless it passes.

Usage:  python3 checker/check.py --lead <lead_id> --version a|b --file <file.html>
Prints one JSON line {"pass": true|false, "score": 0-100, "problems": [...]} (plus site_id and seconds).
Exit 0 on pass, 1 on fail, 2 on bad usage.

Needs SUPABASE_URL and SUPABASE_SERVICE_KEY. Reads the lead's fact sheet (radix_fact_sheets) and lead row,
opens the page in a real browser at PC (1366x900) and phone (390x844) size, runs 11 named checks, writes one row
to radix_site_checks, a line per check to radix_build_log, and the screenshots to private bucket
radix-reads/<lead_id>/built-<version>-pc.jpg and -phone.jpg.

Extra flags (for tests): --site-id <id> (otherwise RX_SITE_ID, otherwise worked out the runner's way),
--no-save (write nothing), --no-vision (skip the look check), --keep <dir> (keep screenshots and the full report there).
Weights, word lists and chain names live in rules.py."""
import tempfile, argparse, base64, concurrent.futures, datetime, hashlib, json, os, re, sys, time, traceback
import urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rules as R  # noqa: E402
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
from rolodex import ai as rolodex

PROBE = open(os.path.join(HERE, 'probe.js'), encoding='utf-8').read()
ORIGIN = 'https://radix-check.invalid'
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
MAX_SHOT_H = 6000


# ---------- small helpers ----------
class Supa:
    def __init__(self):
        self.u = os.environ['SUPABASE_URL'].rstrip('/'); k = os.environ['SUPABASE_SERVICE_KEY']
        self.h = {'apikey': k, 'Authorization': 'Bearer ' + k}

    def req(self, path, method='GET', body=None, raw=None, headers=None, timeout=40):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        r = urllib.request.urlopen(urllib.request.Request(self.u + path, data=data, method=method,
                                   headers={**self.h, 'Content-Type': 'application/json', **(headers or {})}), timeout=timeout)
        t = r.read()
        return json.loads(t) if t and t[:1] in b'[{' else t

    def get(self, path):
        return self.req(path)


def q(s): return urllib.parse.quote(str(s), safe='')
def digits(s): return re.sub(r'\D', '', str(s or ''))
def last10(s): d = digits(s); return d[-10:] if len(d) >= 10 else None


def norm(s):
    s = str(s or '').lower().replace('&amp;', '&').replace('&', ' and ').replace('’', "'")
    s = re.sub(r"'", '', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def norm_url(u):
    u = (u or '').strip().lower()
    u = re.sub(r'^https?://', '', u); u = re.sub(r'^www\.', '', u)
    u = u.split('#')[0]
    return u.rstrip('/')


def strip_q(u): return norm_url(u).split('?')[0]


def slug(s):  # same as runner/chain.py
    s = re.sub(r'[^a-z0-9]+', '-', (s or 'site').lower()).strip('-')
    return s[:60].rstrip('-') or 'site'


def site_id_for(lead, version):  # same as runner/chain.py
    return f"{slug(lead.get('name'))}-{re.sub(r'[^a-z0-9]', '', lead['id'].lower())[:6]}-{version}"


def result(ok, frac=None, problems=None, **detail):
    return {'ok': ok, 'frac': (1.0 if ok else 0.0) if frac is None else max(0.0, min(1.0, frac)), 'problems': problems or [], **detail}


# ---------- facts: what the page is allowed to say ----------
DAY = r'(mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?|mo|tu|we|th|fr|sa|su)'
DAYS7 = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
TIME = r'(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?|am|pm|a|p)?\b'


def day_key(t):
    t = t.lower()
    for d in DAYS7:
        if t.startswith(d[:2]): return d
    return None


DAY_LONG = r'(mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)'


def spaced(s):
    """Businesses type hours any way they like ("Monday8:00 am", "5pmTuesday"). Read them the way a person would."""
    s = str(s or '')
    s = re.sub(r'(?i)(day|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(\d)', r'\1 \2', s)
    s = re.sub(r'(?i)(\d|[ap]\.?m\.?)(mon|tue|wed|thu|fri|sat|sun)', r'\1 \2', s)
    return s


def parse_days(s):
    s = spaced(s)
    schema = re.match(r'\s*(Mo|Tu|We|Th|Fr|Sa|Su)\b', s)  # schema.org style "Mo-Fr 08:00-17:00"
    s = s.lower()
    if re.search(r'\b(daily|every\s*day|7\s*days)\b', s): return set(DAYS7)
    out = set()
    if re.search(r'\bweekdays?\b', s): out |= set(DAYS7[:5])
    if re.search(r'\bweekends?\b', s): out |= {'sat', 'sun'}
    toks = [(m.start(), m.end(), day_key(m.group(1))) for m in re.finditer(r'\b' + (DAY if schema else DAY_LONG) + r'\b', s)]
    i = 0
    while i < len(toks):
        a = toks[i]
        if i + 1 < len(toks) and re.fullmatch(r'\s*(-|–|—|to|through|thru)\s*', s[a[1]:toks[i + 1][0]]):
            x, y = DAYS7.index(a[2]), DAYS7.index(toks[i + 1][2])
            out |= {DAYS7[(x + k) % 7] for k in range(((y - x) % 7) + 1)}; i += 2
        else:
            out.add(a[2]); i += 1
    return out


def parse_times(s):
    s2 = spaced(s).lower()
    if re.search(r'\bclosed\b', s2): return 'closed'
    if re.search(r'\b(24\s*hours|open\s*24)\b', s2): return (0, 1440)
    if re.search(r'by\s+appointment', s2): return 'appt'
    s2 = re.sub(r'\b' + DAY + r'\b', ' ', s2)
    ms = list(re.finditer(TIME, s2))
    if len(ms) < 2: return None
    a, b = ms[0], ms[1]
    ha, hb = int(a.group(1)), int(b.group(1))
    apa, apb = (a.group(3) or '').replace('.', '')[:1], (b.group(3) or '').replace('.', '')[:1]
    if not apa and not apb:
        if ha > 12 or hb > 12 or (a.group(2) and b.group(2) and len(a.group(1)) == 2 and len(b.group(1)) == 2 and a.group(1).startswith('0')):
            return (ha * 60 + int(a.group(2) or 0), hb * 60 + int(b.group(2) or 0))   # 24-hour clock
        apa, apb = 'a', 'p'
    if not apa: apa = 'p' if apb == 'p' and (ha == 12 or ha < hb % 12) else ('a' if apb == 'p' else apb)
    if not apb: apb = 'p' if apa == 'a' and hb <= ha else apa

    def mins(h, m, ap): return (h % 12 + (12 if ap == 'p' else 0)) * 60 + int(m or 0)
    return (mins(ha, a.group(2), apa), mins(hb, b.group(2), apb))


def walk(o, fn):
    if isinstance(o, dict):
        fn(o)
        for v in o.values(): walk(v, fn)
    elif isinstance(o, list):
        for v in o: walk(v, fn)


class Facts:
    def __init__(self, sheet, lead):
        self.sheet = sheet; self.lead = lead or {}
        F = (sheet or {}).get('facts') or {}
        if (lead or {}).get('id'):
            from reader import original
            original.merge(lead['id'], F)
        self.F = F
        L = {**(F.get('lead') or {}), **{k: v for k, v in self.lead.items() if v}}
        self.L = L
        self.raw = (json.dumps(F, ensure_ascii=False) + ' ' + json.dumps(L, ensure_ascii=False)).lower()
        self.raw = self.raw.replace('\\u2019', "'").replace('\\/', '/')
        self.normtext = norm(self.raw)
        phones = set(filter(None, [last10(p) for p in (F.get('phones') or [])] + [last10(L.get('phone'))]))
        ld_hours = []

        def grab(o):
            if o.get('telephone'): phones.add(last10(o['telephone']))
            oh = o.get('openingHours')
            if isinstance(oh, str): ld_hours.append(oh)
            elif isinstance(oh, list): ld_hours.extend(x for x in oh if isinstance(x, str))
            for sp in (o.get('openingHoursSpecification') or []) if isinstance(o.get('openingHoursSpecification'), list) else []:
                if isinstance(sp, dict):
                    dw = sp.get('dayOfWeek'); dw = dw if isinstance(dw, list) else [dw]
                    for d in dw:
                        if d: ld_hours.append(f"{str(d).split('/')[-1]} {sp.get('opens', '')}-{sp.get('closes', '')}")
        walk(F.get('structured_data') or [], grab)
        self.phones = {p for p in phones if p}
        self.emails = {e.lower().strip() for e in (F.get('emails') or []) if e}
        self.emails |= set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', self.raw))
        self.urls = {norm_url(u) for u in re.findall(r'https?://[^\s"\'<>\\]+', self.raw)}
        if L.get('website'): self.urls.add(norm_url(L['website']))
        self.hours_lines = [h for h in (F.get('hours_found') or []) if isinstance(h, str)] + ld_hours
        self.hours = {}  # day -> set of values
        self.any_hours = set()
        for h in self.hours_lines:
            ds, v = parse_days(h), parse_times(h)
            if v is None: continue
            self.any_hours.add(v)
            for d in ds: self.hours.setdefault(d, set()).add(v)
        nm = L.get('name') or ''
        cands = [nm, F.get('site_name'), re.split(r'\s[|–-]\s', nm)[0], re.split(r'\s[|–-]\s', F.get('title') or '')[0]]
        cands += [re.sub(r',?\s*\b(llc|inc|ltd|pllc|corp|co)\b\.?$', '', c or '', flags=re.I) for c in list(cands)]
        self.names = sorted({norm(c) for c in cands if c and len(norm(c)) >= 3}, key=len, reverse=True)
        self.images = {}
        for i in F.get('images') or []:
            if isinstance(i, dict) and i.get('src'): self.images[strip_q(i['src'])] = (i.get('w'), i.get('h'))
        for k in ('logo', 'icon', 'og_image'):
            if F.get(k): self.images.setdefault(strip_q(F[k]), (None, None))
        for b in F.get('background_images') or []: self.images.setdefault(strip_q(b), (None, None))
        for u in (F.get('original') or {}).get('images') or []: self.images.setdefault(strip_q(u), (None, None))
        self.logo = strip_q(F.get('logo') or '') or None

    def has_number(self, n):
        n = n.replace(',', '')
        return bool(re.search(r'(?<![\d.])' + re.escape(n) + r'(?![\d])', self.raw.replace(',', '')))


# ---------- the browser part ----------
SCROLL_JS = """async () => { document.documentElement.style.scrollBehavior = 'auto'; document.querySelectorAll('img[loading=lazy]').forEach(i => { i.loading = 'eager'; }); const h = document.documentElement.scrollHeight; for (let y = 0; y < h; y += 700) { scrollTo(0, y); await new Promise(r => setTimeout(r, 50)); }
  scrollTo(0, 0); await Promise.race([Promise.all([...document.images].filter(i => !i.complete).map(i => new Promise(r => { i.onload = i.onerror = r; }))), new Promise(r => setTimeout(r, 9000))]);
  await Promise.race([Promise.all([...document.images].map(i => i.decode().catch(() => 0))), new Promise(r => setTimeout(r, 8000))]);   // a photo still being unpacked is not an empty box
  await new Promise(r => setTimeout(r, 400)); }"""

DIFF_JS = """async ([a, b]) => {
  const load = s => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = s; });
  const [A, B] = await Promise.all([load(a), load(b)]);
  const W = 64, H = 42;
  const px = im => { const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d');
    x.drawImage(im, 0, 0, im.width, Math.min(im.height, im.width * 900 / 1366), 0, 0, W, H); return x.getImageData(0, 0, W, H).data; };
  const p = px(A), r = px(B); let d = 0; const ha = new Array(24).fill(0), hb = new Array(24).fill(0);
  for (let i = 0; i < p.length; i += 4) { d += Math.abs(p[i] - r[i]) + Math.abs(p[i + 1] - r[i + 1]) + Math.abs(p[i + 2] - r[i + 2]);
    ha[(p[i] >> 6) * 6 + (p[i + 1] >> 6) + (p[i + 2] >> 7)] = (ha[(p[i] >> 6) * 6 + (p[i + 1] >> 6) + (p[i + 2] >> 7)] || 0) + 1;
    hb[(r[i] >> 6) * 6 + (r[i + 1] >> 6) + (r[i + 2] >> 7)] = (hb[(r[i] >> 6) * 6 + (r[i + 1] >> 6) + (r[i + 2] >> 7)] || 0) + 1; }
  let hd = 0; for (let k = 0; k < 24; k++) hd += Math.abs((ha[k] || 0) - (hb[k] || 0));
  return { pixel: Math.round(d / (W * H * 3) * 10) / 10, colors: Math.round(hd / (W * H) * 100) / 100 }; }"""


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        for exe in (os.environ.get('CHROME_PATH'), '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'):
            if exe and os.path.exists(exe): return p.chromium.launch(executable_path=exe)
        raise


def hook(page, d, html):
    page.on('pageerror', lambda e: d['errors'].append(str(e)[:200]))
    page.on('console', lambda m: d['console'].append(m.text[:200]) if m.type == 'error' else None)
    page.on('requestfailed', lambda r: d['failed'].append({'url': r.url[:200], 'why': (r.failure or '')[:80], 'type': r.resource_type}))

    def beacon(route):  # the tracker runs, but nothing it sends reaches Connor's real numbers
        d['beacons'] += 1; route.fulfill(status=204, body='')

    def serve(route):
        route.fulfill(status=200, content_type='text/html; charset=utf-8', body=html)
    page.route('**/functions/v1/radix-track**', beacon)
    page.route(ORIGIN + '/**', serve)


def browse(html, site_id, other_pc_jpg):
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        b = launch(p)
        try:
            for kind, opts in (('pc', dict(viewport={'width': 1366, 'height': 900}, device_scale_factor=1, user_agent=UA)),
                               ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=IPHONE))):
                t = time.time(); d = {'errors': [], 'console': [], 'failed': [], 'beacons': 0}
                ctx = b.new_context(color_scheme='light', **opts); page = ctx.new_page(); page.set_default_timeout(20000)
                hook(page, d, html)
                try:
                    page.goto(f'{ORIGIN}/{site_id}', wait_until='load', timeout=30000)
                except Exception as e:
                    d['errors'].append('page did not load: ' + str(e).splitlines()[0][:160])
                try: page.wait_for_load_state('networkidle', timeout=5000)
                except Exception: pass
                try: page.evaluate(SCROLL_JS)
                except Exception as e: d['errors'].append('scroll failed: ' + str(e)[:120])
                page.wait_for_timeout(1200)  # anything that pops up late (banners, notices) has time to show
                d['content'] = page.evaluate(PROBE, 'content')
                # Radix's own disclosure bar: record it, then press OK so layout, contrast and screenshots show the site itself
                try:
                    if d['content'].get('disclosure', {}).get('hasOk'):
                        page.locator('[data-rx-disclosure] [data-rx-ok]').first.click(timeout=4000); page.wait_for_timeout(300)
                        d['disclosure_dismissed'] = page.evaluate("() => !document.querySelector('[data-rx-disclosure]')")
                except Exception as e:
                    d['errors'].append('disclosure OK button did not work: ' + str(e).splitlines()[0][:120])
                d['layout'] = page.evaluate(PROBE, 'layout')
                d['contrast'] = [page.evaluate(PROBE, 'contrast')]
                d['sig'] = page.evaluate(PROBE, 'sig')
                d['theme'] = {'has': d['content']['hasTheme']}
                if d['content']['hasTheme']:
                    th = "() => [document.documentElement.getAttribute('data-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), getComputedStyle(document.body).backgroundColor, [...document.querySelectorAll('header,section,footer,[data-sec]')].map(e => { let n = e, c = ''; while (n && n.nodeType === 1) { c = getComputedStyle(n).backgroundColor; if (c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') break; n = n.parentElement } return [c + '|' + getComputedStyle(e).color, e.offsetHeight] })]"
                    s0 = page.evaluate(th)
                    try:
                        page.locator('#rxTheme').first.click(timeout=5000); page.wait_for_timeout(450)
                        s1 = page.evaluate(th); d['contrast'].append(page.evaluate(PROBE, 'contrast'))
                        d['layout_flipped'] = page.evaluate(PROBE, 'layout')
                        page.locator('#rxTheme').first.click(timeout=5000); page.wait_for_timeout(450)
                        s2 = page.evaluate(th)
                        d['theme'].update(start=s0, flipped=s1, back=s2)
                    except Exception as e:
                        d['theme'].update(start=s0, error=str(e).splitlines()[0][:160])
                h = min(d['layout']['docH'], MAX_SHOT_H)
                # on a real phone the call button floats at the bottom of the screen; in one long picture it would land on top of the page
                try: page.add_style_tag(content='.b5-callbar,.rx-callbar{display:none!important}')
                except Exception: pass
                try:
                    d['shot'] = page.screenshot(full_page=True, type='jpeg', quality=62, clip={'x': 0, 'y': 0, 'width': opts['viewport']['width'], 'height': h})
                except Exception as e:
                    d['errors'].append('screenshot failed: ' + str(e)[:120]); d['shot'] = None
                if kind == 'pc' and other_pc_jpg and d['shot']:
                    try:
                        d['diff'] = page.evaluate(DIFF_JS, ['data:image/jpeg;base64,' + base64.b64encode(d['shot']).decode(),
                                                            'data:image/jpeg;base64,' + base64.b64encode(other_pc_jpg).decode()])
                    except Exception as e:
                        d['diff_error'] = str(e)[:160]
                d['seconds'] = round(time.time() - t, 1)
                ctx.close(); out[kind] = d
        finally:
            b.close()
    return out


# ---------- link probe (links that go nowhere) ----------
def probe_link(u):
    host = urllib.parse.urlparse(u).netloc.lower().split(':')[0]
    if R.BOT_WALL_HOSTS.search(host): return None
    try:  # GET only: some servers answer HEAD with 404 while the page is fine (seen on mountainbloom.com)
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'text/html,*/*'}), timeout=8)
        return None if r.status < 400 else f'answers {r.status}'
    except urllib.error.HTTPError as e:
        return f'answers {e.code}' if e.code in (404, 410) else None   # 403/429/5xx: the server is there, maybe just refusing robots
    except Exception as e:
        msg = str(getattr(e, 'reason', e))
        return 'does not resolve' if re.search(r'Name or service|nodename|getaddrinfo|No address|Temporary failure in name', msg) else None


# ---------- the eleven checks ----------
def chk_loads(B):
    probs = []
    for k, d in B.items():
        for e in d['errors']: probs.append(f'{k}: page error: {e}')
        for c in d['console']:
            if not re.search(r'Failed to load resource|favicon', c, re.I): probs.append(f'{k}: console error: {c}')
    return result(not probs, problems=probs[:8])


def chk_layout(B):
    probs = []
    for k, d in B.items():
        for tag, L in (('', d['layout']), (' (dark)', d.get('layout_flipped'))):
            if not L: continue
            if L['sideways'] > 1: probs.append(f'{k}{tag}: sideways scroll of {L["sideways"]}px')
            for w in L['wide'][:3]: probs.append(f'{k}{tag}: wider than the screen: {w["el"]} (left {w["left"]}, right {w["right"]}, screen {L["vw"]})')
            for c in L['cut'][:3]: probs.append(f'{k}{tag}: text cut off: "{c["text"]}" in {c["el"]}')
            for o in L['over'][:3]: probs.append(f'{k}{tag}: text overlapping: "{o["a"]}" over "{o["b"]}"')
    probs = list(dict.fromkeys(probs))
    return result(not probs, 1 - 0.25 * len(probs), probs[:10])


def repainted(s0, s1):
    """The page body can keep its color while the parts on top of it change: what counts is whether the visitor sees it change."""
    a, b = (s0[2] if len(s0) > 2 else []), (s1[2] if len(s1) > 2 else [])
    if not a or len(a) != len(b): return False
    return sum(x[1] for x, y in zip(a, b) if x[0] != y[0]) >= .3 * max(1, sum(x[1] for x in a))


def chk_theme(B):
    probs = []; frac = 1.0; severe = False
    for k, d in B.items():
        t = d['theme']
        if not t.get('has'): return result(False, 0, ['light/dark switch #rxTheme is missing'])
        if t.get('error'): probs.append(f'{k}: the switch could not be pressed: {t["error"]}'); frac -= .5; continue
        s0, s1, s2 = t['start'], t['flipped'], t['back']
        if s0[0] == s1[0]: probs.append(f'{k}: the switch does not change the theme (stays {s0[0]})'); frac -= .5; severe = True
        elif s0[1] == s1[1] and not repainted(s0, s1): probs.append(f'{k}: the theme flag flips but the page background stays {s0[1]}'); frac -= .4; severe = True
        if s2[0] != s0[0]: probs.append(f'{k}: pressing the switch twice does not come back to {s0[0]}'); frac -= .2
    pc = B.get('pc')
    for c in (pc or {}).get('contrast', []):
        bad = [x for x in c['bad'] if x['ratio'] < x['need'] * 0.85]
        if bad or c['badCount'] > 3:
            ex = '; '.join(f'"{x["text"]}" {x["ratio"]}:1 (needs {x["need"]})' for x in (bad or c['bad'])[:3])
            probs.append(f'{c["theme"]} theme: {c["badCount"]} of {c["total"]} text blocks hard to read: {ex}')
            frac -= min(.4, .1 + c['badCount'] / max(1, c['total']))
            if c['badCount'] > 0.2 * max(1, c['total']): severe = True      # one label over a picture is for the art director's eye, not a measuring stick
    return result(not probs, frac, probs, severe=severe)


PHONE_RX = re.compile(r'(?<![\d])(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]\d{4}(?![\d])')
ADDR_RX = re.compile(r'\b(\d{1,6})\s+((?:[NSEW]\.?\s+)?[A-Za-z0-9]+)(?=[^\n]{0,40}\b(?:St|Street|Ave|Avenue|Blvd|Boulevard|Rd|Road|Dr|Drive|Ln|Lane|Way|Pkwy|Parkway|Ct|Court|Cir|Circle|Pl|Place|Hwy|Highway|Suite|Ste|UT|Utah|[NSEW])\b)')


def page_hours_lines(text):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    out = []; i = 0
    has_day = lambda l: re.search(r'\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b|\b(daily|weekdays?|weekends?)\b', l, re.I)
    has_time = lambda l: re.search(r'\b\d{1,2}(:\d{2})?\s*(a\.?m\.?|p\.?m\.?)|\bclosed\b|\d{1,2}:\d{2}\s*[-–]\s*\d{1,2}:\d{2}', l, re.I)
    while i < len(lines):
        l = lines[i]
        if has_day(l) and has_time(l) and len(l) < 120: out.append(l)
        elif has_day(l) and len(l) < 60 and i + 1 < len(lines) and has_time(lines[i + 1]) and not has_day(lines[i + 1]):
            out.append(l + ' ' + lines[i + 1]); i += 1
        i += 1
    return out


def chk_facts(B, FX, html_text):
    if not FX.sheet: return result(False, 0, ['no fact sheet for this lead, so nothing on the page can be trusted'])
    c = B['pc']['content']; text = c['text']; probs = []
    ntext = norm(text + ' ' + c['title'])
    if not any(n in ntext for n in FX.names):
        probs.append(f'business name not on the page as in the fact sheet (expected "{FX.L.get("name")}")')
    # phones
    for m in set(PHONE_RX.findall(text)):
        d = last10(m)
        if d and d not in FX.phones: probs.append(f'phone {m.strip()} is not in the fact sheet')
    for l in c['links']:
        h = l['href'] or ''
        if h.lower().startswith('tel:') and last10(h) not in FX.phones: probs.append(f'call link {h} is not a number in the fact sheet')
        if h.lower().startswith('mailto:'):
            e = urllib.parse.unquote(h[7:].split('?')[0]).lower().strip()
            if e and e not in FX.emails: probs.append(f'email link {e} is not in the fact sheet')
    for e in set(re.findall(r'[\w.+-]+@[\w-]+\.[a-z]{2,}', text, re.I)):
        if e.lower() not in FX.emails: probs.append(f'email {e} is not in the fact sheet')
    # addresses and zip codes
    scrub = PHONE_RX.sub(' ', text)
    for m in ADDR_RX.finditer(scrub):
        key = norm(m.group(1) + ' ' + m.group(2))
        if not re.search(r'(?<![a-z0-9])' + re.escape(key) + r'(?![a-z0-9])', FX.normtext):
            probs.append(f'address "{m.group(0).strip()}" does not match the fact sheet')
    for z in set(re.findall(r'\b(?:UT|Utah)\s+(\d{5})\b', scrub)):
        if not FX.has_number(z): probs.append(f'zip code {z} is not in the fact sheet')
    # hours
    hl = page_hours_lines(text)
    for l in hl:
        ds, v = parse_days(l), parse_times(l)
        if v is None or norm(l) in FX.normtext: continue      # exactly as they published it
        if not FX.hours: probs.append(f'hours "{l}" shown but the fact sheet has no hours'); break
        if not ds:
            if v not in FX.any_hours: probs.append(f'hours "{l}" do not match the fact sheet')
            continue
        wrong = [d for d in sorted(ds, key=DAYS7.index) if d in FX.hours and v not in FX.hours[d]]
        unknown = [d for d in sorted(ds, key=DAYS7.index) if d not in FX.hours and v != 'closed']
        if wrong: probs.append(f'hours "{l}" do not match the fact sheet for {", ".join(wrong)}')
        elif unknown: probs.append(f'hours "{l}" give {", ".join(unknown)} but the fact sheet has no hours for that day')
    # other things that look like facts: prices, years, counts, ratings, percentages
    claims = scrub
    for l in hl: claims = claims.replace(l, ' ')
    claims = ADDR_RX.sub(' ', claims)
    year_now = datetime.date.today().year
    pats = [(r'\$\s?(\d[\d,]*(?:\.\d{2})?)', 'price'), (r'\b(?:since|est\.?|established(?:\s+in)?|founded(?:\s+in)?|opened(?:\s+in)?|serving[^.\n]{0,30}since)\s+((?:19|20)\d{2})\b', 'year'),
            (r'\b(\d{1,3})\+?\s*(?:years?|yrs)\b', 'years'), (r'\b(\d{1,3}(?:\.\d+)?)\s*%', 'percent'), (r'\b([1-5]\.\d)\s*(?:stars?|★|/\s*5|out\s+of\s+5|rating)', 'rating'),
            (r'\b(\d[\d,]{1,})\+\s+[a-z]', 'count'), (r'\b(\d[\d,]*)\s+(?:reviews|customers|clients|patients|families|projects|homes|cars|students|members|events|weddings)\b', 'count')]
    seen = set()
    for rx, kind in pats:
        for m in re.finditer(rx, claims, re.I):
            n = m.group(1).replace(',', '')
            if (kind, n) in seen: continue
            seen.add((kind, n))
            if kind == 'year' and int(n) == year_now and re.search(r'©', m.group(0)): continue
            alts = {n, n[:-3] if n.endswith('.00') else n}
            if not any(FX.has_number(a) for a in alts):
                probs.append(f'{kind} "{m.group(0).strip()}" is not in the fact sheet')
    # outside links must come from the fact sheet
    for l in c['links']:
        h = (l['abs'] or '')
        if h.startswith('http') and not h.startswith(ORIGIN):
            u = norm_url(h)
            if not any(u == x or u.split('?')[0] == x.split('?')[0] for x in FX.urls):
                probs.append(f'link to {h[:90]} is not in the fact sheet')
    probs = list(dict.fromkeys(probs))
    return result(not probs, 1 - 0.2 * len(probs), probs[:12], hours_lines=hl)


def chk_filler(B, html, FX=None):
    probs = []; c = B['pc']['content']
    for src, label in ((c['text'], 'text'), (c['title'], 'title'), (' '.join(i['alt'] for i in c['imgs']), 'picture text')):
        for rx in (R.FILLER_RX, R.FILLER_RX_I):
            for m in rx.finditer(src or ''):
                w = m.group(0)
                if w in ('null', 'undefined', 'NaN') and not re.search(r'(^|\s)' + re.escape(w) + r'($|\s)', src): continue
                # the business's own words are never filler (a caption signed "xx", a post that says "coming soon")
                if FX is not None and FX.sheet and w.lower() in FX.raw: continue
                probs.append(f'leftover filler in {label}: "{w}"')
    for i in c['imgs']:
        if re.search(r'placehold|placeholder|dummyimage|picsum|lorempixel|placekitten|via\.placeholder', i['src'] or '', re.I): probs.append(f'placeholder picture {i["src"][:80]}')
    for s in c['secs']:
        if s['textLen'] < 3 and s['imgs'] == 0 and s['name'] not in ('header', 'footer'): probs.append(f'empty section data-sec="{s["name"]}"')
    for k, d in B.items():
        for i in d['content']['imgs']:
            if not i['src']: probs.append(f'{k}: picture with no source ({i["el"]})')
            elif i['complete'] and i['nw'] == 0: probs.append(f'{k}: broken picture {i["src"][:90]}')
        for f in d['failed']:
            if f['type'] == 'image': probs.append(f'{k}: picture failed to load {f["url"][:90]}')
    ids = set(c['ids']); ext = {}
    for l in c['links']:
        h = (l['href'] or '').strip()
        if not l['vis'] and not h: continue
        if h in ('', '#') or h.lower().startswith('javascript:'): probs.append(f'link "{l["text"] or l["el"]}" goes nowhere ({h or "no href"})')
        elif h.startswith('#/') and f'data-view="{h[2:]}"' in SEEN.get('html', ''): continue
        elif h.startswith('#') and h[1:] not in ids: probs.append(f'link "{l["text"]}" points to #{h[1:]} which is not on the page')
        elif h.lower().startswith('tel:') and len(digits(h)) < 10: probs.append(f'call link {h} has no full number')
        elif h.lower().startswith('mailto:') and '@' not in h: probs.append(f'email link {h} has no address')
        elif (l['abs'] or '').startswith('http') and not l['abs'].startswith(ORIGIN): ext[l['abs']] = l['text']
    t = time.time()
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for u, why in zip(list(ext)[:20], ex.map(probe_link, list(ext)[:20])):
            if why: probs.append(f'link {u[:90]} {why}')
    probs = list(dict.fromkeys(probs))
    return result(not probs, 1 - 0.25 * len(probs), probs[:12], link_seconds=round(time.time() - t, 1))


def chk_images(B, FX):
    probs = []; notes = []
    for k, d in B.items():
        need = 0.9 if k == 'pc' else 1.4
        for i in d['content']['imgs']:
            if not i['vis'] or not i['nw'] or i['rw'] < 40: continue
            if i['nw'] / i['rw'] < need: probs.append(f'{k}: picture is blurry for its size ({i["nw"]}px shown at {i["rw"]}px): {(i["orig"] or i["src"])[:70]}')
            if i['fit'] not in ('cover', 'contain', 'scale-down') and i['nh'] and i['rh']:
                if abs((i['nw'] / i['nh']) / (i['rw'] / i['rh']) - 1) > 0.08: probs.append(f'{k}: picture is stretched or squashed: {(i["orig"] or i["src"])[:70]}')
    for i in B['pc']['content']['imgs']:
        src = i['orig'] or i['src'] or ''
        if src.startswith('data:'):
            if not i['orig'] and (i['nw'], i['nh']) not in set(FX.images.values()):
                notes.append(f'inline picture {i["nw"]}x{i["nh"]} cannot be traced to the fact sheet (add data-orig with its source link)')
            continue
        if not src.startswith('http'): continue
        ok = strip_q(src) in FX.images or norm_url(src) in FX.urls or src.startswith('their-logo:')
        is_logo = bool(re.search(r'logo', (src + ' ' + i['alt'] + ' ' + i['cls']), re.I)) or i['inHeader']
        if is_logo and not ok: probs.append(f'logo picture {src[:80]} is not the business\'s own (not in the fact sheet)')
        elif not ok: probs.append(f'picture {src[:80]} is not from the fact sheet')
    probs = list(dict.fromkeys(probs + notes))
    return result(not probs, 1 - 0.2 * len(probs), probs[:10])


def chk_main_action(B, FX):
    c = B['pc']['content']; probs = []
    ctas = [l for l in c['links'] if l['vis'] and ((l['track'] or '').lower().find('cta') >= 0 or l['btn'])]
    # what to press, and how often, is a design decision for each business (Connor, Dec 28 2026: no forced call buttons). Only a button that does the wrong thing is a fault.
    for l in ctas:
        h = (l['href'] or '').strip()
        if h.lower().startswith('tel:'):
            if last10(h) not in FX.phones: probs.append(f'main button "{l["text"]}" dials {h[4:]}, which is not the business number')
        elif h.lower().startswith('mailto:'):
            if urllib.parse.unquote(h[7:].split('?')[0]).lower() not in FX.emails: probs.append(f'main button "{l["text"]}" emails an address not in the fact sheet')
        elif h.startswith('#'):
            if h.startswith('#/') and f'data-view="{h[2:]}"' in SEEN.get('html', ''): continue
            if h[1:] not in c['ids']: probs.append(f'main button "{l["text"]}" points to {h}, which is not on the page')
        elif h.startswith('http'):
            place = re.search(r'query_place_id=([\w-]{20,})', h)      # directions to exactly this business's Google listing
            if place and h.startswith('https://www.google.com/maps/') and place.group(1) in json.dumps(FX.F): continue
            if norm_url(h) not in FX.urls: probs.append(f'main button "{l["text"]}" opens {h[:80]}, not a link from the fact sheet')
        else:
            probs.append(f'main button "{l["text"]}" does nothing ({h or "no link"})')
    tels = [l for l in c['links'] if (l['href'] or '').lower().startswith('tel:')]
    if FX.phones and not tels: probs.append('the business phone is never a tap-to-call link')
    if FX.emails and FX.F.get('emails') and not any((l['href'] or '').lower().startswith('mailto:') for l in c['links']) and FX.emails & set(re.findall(r'[\w.+-]+@[\w-]+\.[a-z]{2,}', c['text'].lower())):
        probs.append('the email address is shown but is not a tap-to-email link')
    return result(not probs, 1 - 0.34 * len(probs), probs)


def chk_required(B, html, site_id):
    probs = []; c = B['pc']['content']
    trk = [s for s in c['scripts'] if s['site'] is not None]
    if not trk: probs.append('tracker missing (no <script data-site=...>)')
    else:
        if len(trk) > 1: probs.append(f'tracker is on the page {len(trk)} times')
        if trk[0]['site'] != site_id: probs.append(f'tracker has site id "{trk[0]["site"]}", expected "{site_id}"')
        if not (trk[0]['isTracker'] and trk[0]['hasEndpoint']): probs.append('the data-site script is not the Radix tracker from tracker/tracker.js')
    if not c['trackerRan']: probs.append('tracker did not start in the browser')
    foot = c['footerText'].lower().replace('&amp;', '&').replace('co ™', 'co™')
    if R.FOOTER_LINE not in foot and R.FOOTER_LINE not in norm(c['text']).replace('williams and co', 'williams & co') + '™':
        if R.FOOTER_LINE not in c['text'].lower(): probs.append('footer line "Site preview by Williams & Co™" missing')
    if not c['hasTheme']: probs.append('light/dark switch with id rxTheme missing')
    secs = c['secs']
    if len(secs) < 3: probs.append(f'only {len(secs)} parts tagged data-sec (every section must be)')
    for u in c['untagged'][:3]: probs.append(f'section without data-sec: {u}')
    miss = [l for l in c['links'] if l['vis'] and not l['track'] and ((l['href'] or '').lower().startswith(('tel:', 'mailto:')) or l['btn'])]
    miss += [b for b in c['buttons'] if b['vis'] and not b['track']]
    for m in miss[:4]: probs.append(f'button or main link without data-track: "{m["text"]}" ({m["el"]})')
    if not c['viewportMeta']: probs.append('no phone layout tag (meta viewport)')
    # Radix's own short disclosure must show on both sizes with its OK button and details link (Connor, Dec 20 2026).
    # Any other notice, cookie banner or consent box is still a fail.
    for k, d in B.items():
        ds = d['content'].get('disclosure', {})
        if not (ds.get('present') and ds.get('vis')): probs.append(f'{k}: the Radix disclosure line did not show')
        elif not (ds.get('hasOk') and ds.get('hasDetails')): probs.append(f'{k}: the Radix disclosure is missing its OK button or Details link')
        elif d.get('disclosure_dismissed') is False: probs.append(f'{k}: pressing OK did not close the Radix disclosure')
        if not ds.get('privacyLink'): probs.append(f'{k}: footer link "How this preview is measured" missing')
    for k, d in B.items():
        cc = d['content']
        for m in R.NOTICE_RX.finditer(cc['text']):
            probs.append(f'{k}: visible tracking notice: "{cc["text"][max(0, m.start() - 30):m.end() + 30].strip()}"'); break
        for n in cc['noticeEls']:
            probs.append(f'{k}: notice/consent element on the page: {n["el"]}' + (f' "{n["text"][:60]}"' if n['vis'] else ' (hidden)'))
    if re.search(r'data-rx-notice', html): probs.append('data-rx-notice is in the page (the notice must not come back)')
    if re.search(r'sb_(publishable|secret)_[A-Za-z0-9_-]{8,}|eyJhbGciOi[A-Za-z0-9_-]{10,}|service_role|supabase\.co/rest/', html):
        probs.append('a Supabase key or database address is inside the page')
    probs = list(dict.fromkeys(probs))
    return result(not probs, 1 - 0.2 * len(probs), probs[:12])


def chk_not_chain(FX):
    """Chain or not is judged once, in the brief, from everything known. Here only that answer and the California rule are applied."""
    probs = []; notes = []; b = FX.F.get('brief') or {}; sk = FX.F.get('skip') if isinstance(FX.F.get('skip'), dict) else {}
    if b.get('kind') in ('chain', 'large'): probs.append(f'not an independent local business: {b.get("kind_why")}')
    elif sk.get('skip'): probs.append(f'the reader marked this lead to skip: {sk.get("reason")}')
    elif b.get('kind') == 'unsure': notes.append(f'not certain it is independent: {b.get("kind_why")}')
    addr = ' '.join(str(x) for x in (FX.L.get('address'), (FX.F.get('business') or {}).get('address') if isinstance(FX.F.get('business'), dict) else None) if x)
    if (FX.F.get('lead') or {}).get('roster'): return result(True, notes=['a client Connor chose himself'])
    if R.CALIFORNIA_RX.search(addr): probs.append(f'California business ({addr}): California leads are skipped')
    return result(not probs, problems=probs, notes=notes)


SEEN = {}


def as_visited(B):
    """The page as a visitor meets it, screen by screen. One long still picture shows pinned and moving parts as empty blocks, which nobody ever sees."""
    if 'seen' not in SEEN:
        from builder import author
        shots, _, n = author.look(SEEN['html'], tempfile.mkdtemp(prefix='seen-'), True)
        SEEN['seen'] = shots, (f'Image 1 is the first screen on a computer. Images 2 to {n}: what was on that screen while scrolling down, in order, numbered. The images after that: the same on a phone, screen by screen. '
                            'Parts that stay pinned, slide sideways or change while scrolling are intended; the top menu staying in place and covering what scrolls under it is normal; text cut by the edge of a screen is only the scroll position.')
    return SEEN['seen']


def chk_look(B, S, FX, html, enabled):
    """The last look before an owner could see it: a demanding art director, with the business's own site and the chosen reference beside the new one (Connor, Dec 28 2026: nothing cheap or tacky gets through)."""
    if not enabled: return result(None, 0, ['look check skipped (--no-vision)'], skipped=True)
    if not B['pc'].get('shot') or not B['phone'].get('shot'): return result(None, 0, ['look check skipped: no screenshots'], skipped=True)
    from builder import author
    from design import blueprint as BP, references as REFS
    from reader import original
    from reader.understand import for_prompt
    seen, how = as_visited(B); before = []; what = []
    try:
        o = original.get(FX.L.get('id') or '', FX.F); k = o['shots'][:2]; before += k
        if k: what.append(f'1 to {len(k)}: their current website')
    except Exception: pass
    m = re.search(r'name="rx-ref" content="(\d+)"', html)
    try:
        r = next(x for x in REFS.live() if str(x['id']) == m.group(1)); k = BP.get(r)['frames'][:5]; what.append(f'{len(before) + 1} to {len(before) + len(k)}: the reference'); before += k
    except Exception: pass
    order = '; '.join(what) + f'; from {len(before) + 1} on THE REDESIGN. In those: {how}'
    try: a, info = author.critique(FX.L.get('name'), f"{FX.L.get('name')}, {FX.L.get('city') or ''}\n{for_prompt(FX.F.get('brief'))}", 'not shown to you: judge what is on the screen', [], before, seen, order)
    except Exception as e: return result(False, 0, [f'nobody could look at the page just now: {str(e)[:200]}'], severe=True)      # never passed unseen
    low = min(a[k] for k in ('brand', 'reference', 'craft', 'content')); ok = author.passes(a, last=os.environ.get('RX_ATTEMPT') == '2')      # the second time the scores decide, so one more opinion about a detail cannot sink a good site
    probs = [] if ok else [f"not good enough to show the owner (brand {a['brand']}, reference {a['reference']}, craft {a['craft']}, content {a['content']})"] + [f"{x.get('where')}: {x.get('what')} Do: {x.get('do')}"[:420] for x in sorted(a['fix'], key=lambda x: x.get('level') != 'blocker')[:9]]
    return result(ok, 1 if ok else min(.4, low / 10), probs, model=info['model'], tried=info['tried'], answers={k: a.get(k) for k in ('brand', 'reference', 'craft', 'content', 'show_owner', 'looks_cheap')}, severe=not ok)


def chk_purpose(B, S, FX, enabled):
    """Is it the right page for this business? Asked with the brief, their own material and their current site in view."""
    pc, ph = B['pc'].get('shot'), B['phone'].get('shot')
    if not enabled or not pc or not ph: return result(None, 0, ['purpose check skipped'], skipped=True)
    from reader.understand import for_prompt, material
    pics = list(as_visited(B)[0]); old = ''
    p = (FX.F.get('shots') or {}).get('desktop')
    if S and p:
        try: pics.append(S.req('/storage/v1/object/radix-reads/' + urllib.parse.quote(p.replace('radix-reads/', '', 1)))); old = ', the last picture is the website it has now'
        except Exception: pass
    if not old: old = '. ' + ('It has no website of its own now' if (FX.sheet or {}).get('status') != 'ok' else 'Its current website could not be shown')
    ask = R.PURPOSE.format(old=old, biz=f"{FX.L.get('name')}, {FX.L.get('city') or ''}\n{for_prompt(FX.F.get('brief'))}", own=material(FX.F, None, limit=16000), page=B['pc']['content']['text'][:9000])
    try: a, info = rolodex.ask_json(ask, pics, valid=lambda d: isinstance(d.get('right_business'), bool) and isinstance(d.get('proud'), bool) and isinstance(d.get('stop'), list) and isinstance(d.get('polish'), list) and isinstance(d.get('missing'), list), timeout=200, best=True)
    except Exception as e: return result(False, 0, [f'nobody could judge the page just now: {str(e)[:200]}'], severe=True)
    probs = ([] if a['right_business'] else ['it is not plain what this business is or does']) + ['must not be shown: ' + str(x)[:250] for x in a['stop'][:5]]
    if a.get('better') is False: probs.append('not better than what the business has now')
    better = ['missing: ' + str(x)[:200] for x in a['missing'][:4]] + ['could be better: ' + str(x)[:200] for x in a['polish'][:4]]      # worth one more try, never a reason to hold a good page back
    return result(not probs, 0 if probs else max(.2, 1 - .08 * len(better) - (0 if a['proud'] else .3)), probs + (better if probs else []), severe=bool(probs), improve=better, answers=a, model=info['model'], notes=better)


def chk_reference(html):
    """The page must be built from a design that is picked right now."""
    from design import references as REFS
    m = re.search(r'<meta name="rx-ref" content="([^"]+)"', html)
    if not m: return result(False, 0, ['the page does not say which picked design it was built from'])
    try: ok = REFS.still_picked(m.group(1))
    except Exception as ex: return result(False, 0, [str(ex)[:160]])
    return result(ok, problems=[] if ok else [f'picked design {m.group(1)} has been turned off'], ref=m.group(1))


def chk_ab(B, other_row, other_shot, version):
    other = 'b' if version == 'a' else 'a'
    if not other_row and not other_shot: return result(None, 0, [], skipped=True, note=f'version {other} not checked yet')
    sig, osig = B['pc']['sig'], (other_row or {}).get('signature') or {}
    fields = ['bodyBg', 'bodyFont', 'headFont', 'headSize', 'ctaBg', 'ctaRadius', 'headerBg', 'secOrder']
    same = [f for f in fields if osig and sig.get(f) == osig.get(f)] if osig else []
    diff = B['pc'].get('diff')
    too_close = (diff is not None and diff['pixel'] < 12 and diff['colors'] < 0.25) or len(same) >= 7 or (diff is not None and diff['pixel'] < 18 and len(same) >= 5)
    probs = [f'versions a and b look nearly the same (screen difference {diff["pixel"] if diff else "?"} of 255, same {", ".join(same) or "nothing"})'] if too_close else []
    return result(not too_close, problems=probs, diff=diff, same=same)


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser(description='Radix checker (job 6)')
    ap.add_argument('--lead', required=True); ap.add_argument('--version', choices=['a', 'b'], required=True); ap.add_argument('--file', required=True)
    ap.add_argument('--site-id'); ap.add_argument('--no-save', action='store_true'); ap.add_argument('--no-vision', action='store_true'); ap.add_argument('--keep')
    A = ap.parse_args()
    t0 = time.time(); T = {}
    S = Supa() if os.environ.get('SUPABASE_URL') and os.environ.get('SUPABASE_SERVICE_KEY') else None
    if not S: print(json.dumps({'pass': False, 'score': 0, 'problems': ['checker needs SUPABASE_URL and SUPABASE_SERVICE_KEY']})); return 1
    html = open(A.file, encoding='utf-8').read(); sha = hashlib.sha256(html.encode()).hexdigest()
    lead = (S.get(f'/rest/v1/lead_engine_leads?select=id,name,niche,city,address,phone,website&id=eq.{q(A.lead)}') or [None])[0]
    sheet = (S.get(f'/rest/v1/radix_fact_sheets?select=lead_id,status,facts&lead_id=eq.{q(A.lead)}') or [None])[0]
    if not lead and sheet: lead = (sheet.get('facts') or {}).get('lead')
    if not lead: print(json.dumps({'pass': False, 'score': 0, 'problems': [f'lead {A.lead} not found']})); return 1
    site_id = A.site_id or os.environ.get('RX_SITE_ID') or site_id_for(lead, A.version)
    FX = Facts(sheet, lead)
    other = 'b' if A.version == 'a' else 'a'
    other_row = (S.get(f'/rest/v1/radix_site_checks?select=signature,file_sha256,checked_at&lead_id=eq.{q(A.lead)}&version=eq.{other}&order=checked_at.desc&limit=1') or [None])[0]
    other_shot = None
    try: other_shot = S.req(f'/storage/v1/object/radix-reads/{q(A.lead)}/built-{other}-pc.jpg')
    except Exception: pass
    if not isinstance(other_shot, (bytes, bytearray)) or not other_shot[:2] == b'\xff\xd8': other_shot = None
    T['setup'] = round(time.time() - t0, 1)

    t = time.time(); B = browse(html, site_id, other_shot); T['browser'] = round(time.time() - t, 1)
    T['pc'] = B['pc']['seconds']; T['phone'] = B['phone']['seconds']
    SEEN['html'] = html; C = {}
    C['loads'] = chk_loads(B)
    C['layout'] = chk_layout(B)
    C['theme'] = chk_theme(B)
    C['facts'] = chk_facts(B, FX, html)
    t = time.time(); C['filler'] = chk_filler(B, html, FX); T['links'] = round(time.time() - t, 1)
    C['images'] = chk_images(B, FX)
    C['main_action'] = chk_main_action(B, FX)
    C['required'] = chk_required(B, html, site_id)
    C['not_chain'] = chk_not_chain(FX)
    C['reference'] = chk_reference(html)
    t = time.time(); C['look'] = chk_look(B, S, FX, html, not A.no_vision); T['look'] = round(time.time() - t, 1)
    t = time.time(); C['purpose'] = chk_purpose(B, S, FX, not A.no_vision); T['purpose'] = round(time.time() - t, 1)
    C['a_b_differ'] = chk_ab(B, other_row, other_shot, A.version)

    ran = {k: v for k, v in C.items() if not v.get('skipped')}
    score = round(100 * sum(R.WEIGHTS[k] * v['frac'] for k, v in ran.items()) / max(1, sum(R.WEIGHTS[k] for k in ran)))
    hard_fail = [k for k in R.WEIGHTS if C[k]['ok'] is False and (k in R.HARD or C[k].get('severe'))]
    ok = not hard_fail and score >= R.PASS_SCORE
    problems = []
    for k in R.WEIGHTS:  # hard problems first, in check order
        if k in hard_fail: problems += [f'{k}: {p}' for p in C[k]['problems']]
    for k in R.WEIGHTS:
        if k not in hard_fail: problems += [f'{k}: {p}' for p in C[k]['problems']]
    if not ok and not hard_fail: problems.insert(0, f'score {score} is under the pass mark of {R.PASS_SCORE}')
    T['total'] = round(time.time() - t0, 1)

    shots = {}
    if not A.no_save:
        for kind in ('pc', 'phone'):
            img = B[kind].get('shot')
            if not img: continue
            path = f'{A.lead}/built-{A.version}-{kind}.jpg'
            try:
                S.req('/storage/v1/object/radix-reads/' + q(path).replace('%2F', '/'), 'POST', raw=img, headers={'Content-Type': 'image/jpeg', 'x-upsert': 'true'})
                shots[kind] = 'radix-reads/' + path
            except Exception as e:
                problems.append(f'note: screenshot upload failed: {str(e)[:80]}')
    checks_out = {k: {'ok': v['ok'], 'score': round(v['frac'] * R.WEIGHTS[k], 1), 'weight': R.WEIGHTS[k], 'hard': k in R.HARD, 'problems': v['problems'],
                      **{x: v[x] for x in ('model', 'improve', 'answers', 'diff', 'same', 'notes', 'note', 'skipped', 'severe', 'hours_lines') if x in v}} for k, v in C.items()}
    if not A.no_save:
        row = {'lead_id': A.lead, 'version': A.version, 'site_id': site_id, 'pass': ok, 'score': score, 'problems': problems, 'checks': checks_out,
               'timings': T, 'signature': B['pc']['sig'], 'shots': shots, 'file_sha256': sha, 'checker_version': R.CHECKER_VERSION}
        try: S.req('/rest/v1/radix_site_checks', 'POST', row, headers={'Prefer': 'return=minimal'})
        except Exception as e: problems.append(f'note: could not save the check row: {str(e)[:80]}')
        logs = [{'lead_id': A.lead, 'job': 'check', 'step': f'{A.version}:{k}', 'ok': v['ok'] is not False,
                 'detail': {'site_id': site_id, 'version': A.version, 'skipped': bool(v.get('skipped')), 'score': checks_out[k]['score'], 'problems': v['problems'][:5]}} for k, v in C.items()]
        logs.append({'lead_id': A.lead, 'job': 'check', 'step': f'{A.version}:done', 'ok': ok, 'detail': {'site_id': site_id, 'score': score, 'pass': ok, 'hard_fail': hard_fail, 'seconds': T['total'], 'timings': T, 'problems': problems[:10]}})
        try: S.req('/rest/v1/radix_build_log', 'POST', logs, headers={'Prefer': 'return=minimal'})
        except Exception as e: print('build log write failed:', str(e)[:120], file=sys.stderr)
    if A.keep:
        os.makedirs(A.keep, exist_ok=True)
        for kind in ('pc', 'phone'):
            if B[kind].get('shot'): open(os.path.join(A.keep, f'{site_id}-{kind}.jpg'), 'wb').write(B[kind]['shot'])
        json.dump({'site_id': site_id, 'pass': ok, 'score': score, 'checks': checks_out, 'timings': T, 'signature': B['pc']['sig']},
                  open(os.path.join(A.keep, f'{site_id}-report.json'), 'w'), indent=1)
    print(json.dumps({'pass': ok, 'score': score, 'hard': [f'{k}: {p}' for k in hard_fail for p in C[k]['problems']], 'problems': problems, 'improve': C['purpose'].get('improve') or [], 'site_id': site_id, 'seconds': T['total']}))
    return 0 if ok else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({'pass': False, 'score': 0, 'problems': [f'checker crashed: {type(e).__name__}: {str(e)[:200]}']}))
        sys.exit(1)
