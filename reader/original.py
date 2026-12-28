#!/usr/bin/env python3
"""The business's own website, all of it: every page as it looks, and everything on it in reading order, with its pictures.
(Connor, Dec 28 2026: a redesign takes everything from the original site in context and brings it into the new design. Before this the designer only ever got a handful of picked lines.)
  get(lead_id, F) -> {'pages': [{'url','title','blocks': [...]}], 'shots': [jpeg bytes], 'images': [...], 'links': [...], 'tops': [...]}"""
import io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
V = 5; MAX_PAGES = 22
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
SKIP = re.compile(r'(?i)(/cart|/checkout|/account|/login|/wp-|/tag/|/category/|/author/|/feed|/privacy|/terms|/policies/|/search|/collections/[^/]+/products|\?|#|\.(pdf|jpg|jpeg|png|webp|zip|mp4)$|mailto:|tel:)')
BLOCKS = r'''()=>{
 const out=[],T=e=>(e.innerText||e.textContent||'').replace(/\s+/g,' ').trim(),abs=u=>{try{return new URL(u,location.href).href}catch(e){return''}},cs=e=>getComputedStyle(e);
 const area=e=>e.closest('header,[role=banner],#masthead,.site-header')?'header':e.closest('footer,[role=contentinfo],#footer,.site-footer')?'footer':e.closest('nav,[role=navigation]')?'nav':'';
 const bad=e=>e.closest('script,style,noscript,template,iframe,[aria-hidden=true] svg,#cookie,.cookie');
 const leaf='h1,h2,h3,h4,h5,h6,p,li,blockquote,td,th,dt,dd,figcaption,summary,button,a,label,address';
 const seenImg=new Set();
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_ELEMENT);let e;
 while(e=w.nextNode()){ if(out.length>900)break; if(bad(e))continue; const n=e.tagName.toLowerCase();
  if(n==='img'||n==='svg'){ const r=e.getBoundingClientRect();
    if(n==='svg'){ if(area(e)==='header'&&r.width>50&&r.height>14)out.push({k:'svg',html:e.outerHTML.slice(0,60000),w:Math.round(r.width),h:Math.round(r.height),in:'header'}); continue }
    const src=abs(e.currentSrc||e.src||e.dataset.src||e.dataset.lazySrc||''); if(!/^https?:/.test(src)||seenImg.has(src))continue; seenImg.add(src);
    out.push({k:'img',src,big:abs((e.getAttribute('srcset')||'').split(',').map(x=>x.trim().split(/\s+/)).sort((a,b)=>parseInt(b[1]||0)-parseInt(a[1]||0))[0]?.[0]||src),alt:(e.alt||'').slice(0,160),nw:e.naturalWidth,nh:e.naturalHeight,w:Math.round(r.width),h:Math.round(r.height),y:Math.round(r.top+scrollY),in:area(e),href:e.closest('a')?.href||''}); continue }
  const bg=cs(e).backgroundImage; if(bg&&bg.includes('url(')){const u=abs((bg.match(/url\(["']?([^"')]+)/)||[])[1]||''),r=e.getBoundingClientRect(); if(/^https?:/.test(u)&&!seenImg.has(u)&&r.width>200&&r.height>80){seenImg.add(u);out.push({k:'img',src:u,big:u,alt:'',bg:1,nw:0,nh:0,w:Math.round(r.width),h:Math.round(r.height),y:Math.round(r.top+scrollY),in:area(e),href:''})}}
  if(!e.matches(leaf)){ const own=[...e.childNodes].filter(c=>c.nodeType===3).map(c=>c.textContent).join(' ').replace(/\s+/g,' ').trim(); if(own.length>2&&/^(div|span|strong|em|b)$/.test(n)&&!e.closest(leaf))out.push({k:'p',t:T(e).slice(0,3000),in:area(e)}); continue }
  if(e.querySelector('p,li,h1,h2,h3,h4,h5,h6,blockquote,td')) continue;
  if(e.parentElement&&e.parentElement.closest('p,li,h1,h2,h3,h4,h5,h6,blockquote,td,button,a')&&n!=='a') continue;
  const t=T(e); if(!t)continue;
  const inText=n==='a'&&e.parentElement.closest('p,li,h1,h2,h3,h4,h5,h6,td');
  out.push({k:n==='a'?(inText?'inlink':'link'):n,t:t.slice(0,3000),href:n==='a'?e.href:(e.querySelector('a[href]')?.href||''),in:area(e)});
 }
 return {title:document.title,url:location.href,blocks:out,h:document.documentElement.scrollHeight,links:[...document.querySelectorAll('a[href]')].map(a=>({t:T(a).slice(0,80),href:a.href,nav:!!a.closest('nav,header')})),video:[...document.querySelectorAll('video source[src],video[src]')].map(v=>v.src).slice(0,4),bg:cs(document.body).backgroundColor}}'''


def _open(make, timeout, tries=5):
    """Storage and web hiccups (busy, 5xx, cut connections) are waited out; a real "not there" is reported at once."""
    for n in range(tries):
        try: return urllib.request.urlopen(make(), timeout=timeout).read()
        except urllib.error.HTTPError as ex:
            if (ex.code < 500 and ex.code != 429) or n == tries - 1: raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if n == tries - 1: raise
        time.sleep(3 + 6 * n)


def _st(path, data=None, ct='image/jpeg'):
    U, K = os.environ['SUPABASE_URL'].rstrip('/'), os.environ['SUPABASE_SERVICE_KEY']; h = {'apikey': K, 'Authorization': 'Bearer ' + K}; u = f'{U}/storage/v1/object/radix-reads/{urllib.parse.quote(path)}'
    if data is None: return _open(lambda: urllib.request.Request(u, headers=h), 60)
    _open(lambda: urllib.request.Request(u, data=data, method='POST', headers={**h, 'Content-Type': ct, 'x-upsert': 'true'}), 90)


def _g(u, tries=3):
    for n in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'image/avif,image/webp,image/*,*/*'}), timeout=30).read(15_000_000)
        except urllib.error.HTTPError as ex:
            if ex.code != 429 or n == tries - 1: raise
            time.sleep(5 + 8 * n)


def merge(lead_id, F):
    """What the full visit found, added to the fact sheet, so the inspector knows it is theirs."""
    try: o = json.loads(_st(f'{lead_id}/original.json'))
    except Exception: return F
    F['original'] = {'text': [b['t'] for p in o['pages'] for b in p['blocks'] if b.get('t')], 'images': sorted({u for p in o['pages'] for b in p['blocks'] if b['k'] == 'img' for u in (b['src'], b['big'])}), 'links': [x['href'] for x in o['links']] + [b['href'] for p in o['pages'] for b in p['blocks'] if b.get('href')]}
    return F


def visit(start, most=MAX_PAGES, also=()):
    from playwright.sync_api import sync_playwright
    host = urllib.parse.urlparse(start).netloc.replace('www.', ''); todo, seen, pages = [start, *also], set(), []; gap = 2500; waits = 0
    key = lambda u: re.sub(r'(index|home)\.(html?|php)$|/home/?$', '', u.split('#')[0].split('?')[0]).rstrip('/').replace('www.', '').replace('http:', 'https:')
    with sync_playwright() as p:
        exe = '/usr/bin/google-chrome'; b = p.chromium.launch(**({'executable_path': exe} if os.path.exists(exe) else {}), args=['--no-sandbox'])
        c = b.new_context(viewport={'width': 1440, 'height': 900}, user_agent=UA)
        while todo and len(pages) < most:
            u = todo.pop(0)
            if key(u) in seen: continue
            seen.add(key(u)); g = c.new_page()
            try:
                if pages: g.wait_for_timeout(gap)      # one page at a time, unhurried: some sites ask visitors to slow down
                r = g.goto(u, wait_until='domcontentloaded', timeout=45000)
                if r and r.status == 429 and waits < 8:
                    waits += 1; gap = min(12000, gap * 2); w = r.headers.get('retry-after', ''); g.close(); time.sleep(min(60, int(w) if w.isdigit() else 20)); seen.discard(key(u)); todo.insert(0, u); continue
                if r and r.status >= 400: sys.stderr.write(f'original: {u}: {r.status}\n'); g.close(); continue
                g.wait_for_timeout(2500 if pages else 5000)
                if not pages and re.search(r'(?i)just a moment|verify you are human|access denied', g.title()): b.close(); return []
                h = g.evaluate('document.documentElement.scrollHeight')
                for y in range(0, min(h, 16000), 700): g.evaluate(f'scrollTo(0,{y})'); g.wait_for_timeout(110)      # wakes up pictures that load late
                g.evaluate('scrollTo(0,0)'); g.wait_for_timeout(500)
                d = g.evaluate(BLOCKS); d['shot'] = g.screenshot(type='jpeg', quality=72, full_page=True, clip={'x': 0, 'y': 0, 'width': 1440, 'height': min(max(h, 900), 9000)}); d['top'] = g.screenshot(type='jpeg', quality=88) if not pages else None
                pages.append(d); L = [x for x in d['links'] if urllib.parse.urlparse(x['href']).netloc.replace('www.', '') == host and not SKIP.search(re.sub(r'^https?://[^/]+', '', x['href']).split('#')[0]) and (x['nav'] or urllib.parse.urlparse(x['href']).path.strip('/').split('/')[-1].count('-') < 5)]
                for x in sorted(L, key=lambda x: (not x['nav'], len(urllib.parse.urlparse(x['href']).path.strip('/').split('/')))):
                    if key(x['href']) not in seen and x['href'] not in todo and not re.search(r'/20\d\d/|/blogs?/[^/]+/', x['href']): todo.append(x['href'])
            except Exception as ex: sys.stderr.write(f'original: {u}: {str(ex)[:120]}\n')
            g.close()
        b.close()
    return pages


def get(lead_id, F, fresh=False):
    """Remembered for two weeks in the private bucket."""
    at = f'{lead_id}/original'
    if not fresh:
        try:
            o = json.loads(_st(at + '.json'))
            if o.get('v') == V and time.time() - o['at'] < 14 * 86400: o['shots'] = [_st(p) for p in o['shot_paths']]; o['top'] = _st(at + '-top.jpg') if o['shot_paths'] else None; return o
        except Exception: pass
    start = F.get('final_url') or F.get('url') or (F.get('pages') or [{}])[0].get('url') or ''
    pages = [] if not start or re.search(r'facebook|instagram', start) else visit(re.sub(r'^(https?://[^/]+/).*', r'\1', start), also=[x for x in (p.get('url') for p in F.get('pages') or []) if x and not SKIP.search(re.sub(r'^https?://[^/]+', '', x)) and '/blog' not in x])
    from PIL import Image, ImageDraw, ImageFont
    Image.MAX_IMAGE_PIXELS = None; shots = []; ims = []
    for d in pages: i = Image.open(io.BytesIO(d['shot'])).convert('RGB'); ims.append((d, i))
    if ims:      # the home page large, in two columns; the other pages side by side
        d, i = ims[0]; w = 900; i = i.resize((w, round(i.height * w / i.width))); half = max(900, (i.height + 1) // 2); o = Image.new('RGB', (w * 2 + 10, half), '#777'); o.paste(i.crop((0, 0, w, half)), (0, 0)); (o.paste(i.crop((0, half, w, i.height)), (w + 10, 0)) if i.height > half else None); f = io.BytesIO(); o.thumbnail((1900, 2600)); o.save(f, 'JPEG', quality=80); shots.append(f.getvalue())
        rest = ims[1:16]
        for k in range(0, len(rest), 5):
            g = rest[k:k + 5]; o = Image.new('RGB', (5 * 390, 1500), '#777'); dr = ImageDraw.Draw(o)
            for n, (d, i) in enumerate(g): i = i.resize((380, round(i.height * 380 / i.width))).crop((0, 0, 380, 1476)); o.paste(i, (n * 390, 24)); dr.text((n * 390 + 3, 4), re.sub(r'https?://[^/]+', '', d['url'])[:46], fill='white', font=ImageFont.load_default(14))
            f = io.BytesIO(); o.save(f, 'JPEG', quality=78); shots.append(f.getvalue())
    have = {re.sub(r'\W', '', d['url'].split('//')[-1].replace('www.', '')) for d in pages}      # pages read on an earlier visit that would not open today
    for q in F.get('pages') or []:
        if not q.get('url') or re.sub(r'\W', '', q['url'].split('//')[-1].replace('www.', '')) in have or re.search(r'facebook|instagram', q['url']): continue
        tx = [h.get('t') for h in q.get('headings') or []]
        pages.append({'title': q.get('title') or '', 'url': q['url'], 'links': [], 'blocks': [{'k': 'h2' if t in tx else 'p', 't': t, 'in': '', 'href': ''} for t in dict.fromkeys(tx + list(q.get('text') or []) + list(q.get('short') or [])) if t]})
    out = {'v': V, 'at': time.time(), 'start': start, 'shot_paths': [], 'pages': [{k: v for k, v in d.items() if k not in ('shot', 'top', 'links')} for d in pages], 'links': list({x['href']: x for d in pages for x in d['links'] if x['href'].startswith('http')}.values())}
    for n, s in enumerate(shots): p = f'{at}-{n}.jpg'; _st(p, s); out['shot_paths'].append(p)
    if pages and pages[0].get('top'): _st(at + '-top.jpg', pages[0]['top'])
    _st(at + '.json', json.dumps(out).encode(), 'application/json'); out['shots'] = shots; out['top'] = pages[0].get('top') if pages else None
    return out


def outline(o):
    """[(page title, [block, ...])] without what repeats on every page."""
    count = {}
    for p in o['pages']:
        for t in {b.get('t') or b.get('src') for b in p['blocks']}: count[t] = count.get(t, 0) + 1
    seen = set(); out = []; many = max(3, len(o['pages']) * .5)
    for n, p in enumerate(o['pages']):
        bl = []
        for b in p['blocks']:
            k = b.get('t') or b.get('src')
            if b['k'] in ('svg', 'inlink') or not k or (count[k] >= many and n) or k in seen: continue
            seen.add(k); bl.append(b)
        if bl: out.append((p, bl))
    return out


if __name__ == '__main__':
    F = json.load(open(f'/tmp/lo/F-{sys.argv[1]}.json')); t = time.time(); o = get(sys.argv[1], F, '--fresh' in sys.argv)
    for i, s in enumerate(o['shots']): open(f'/tmp/orig/{sys.argv[1]}-{i}.jpg', 'wb').write(s)
    print(sys.argv[1], round(time.time() - t), 's', len(o['pages']), 'pages', len(o['shots']), 'sheets', sum(len(b.get('t') or '') for p, bl in outline(o) for b in bl), 'chars', sum(b['k'] == 'img' for p, bl in outline(o) for b in bl), 'imgs')
    for p, bl in outline(o): print('  ', p['url'][:90], len(bl))
