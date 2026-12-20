#!/usr/bin/env python3
"""Heat maps for Radix sites: taps and pointer movement from every visit, drawn over the page's own screenshot,
one for computer and one for phone, with a scroll band on the right (how many visits reached each depth).
Usage: heatmap.py [site_id ...]   (no ids = every site with visits in the last 2 hours)
Saves to private bucket radix-reads/heatmaps/<site>-pc.png and -phone.png."""
import os, sys, json, time, io, urllib.parse
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
import common as C
HOST = 'https://radix-sites.vercel.app/'
SIZES = {'pc': dict(w=1366, h=900, dpr=1, mobile=False, devices=('desktop',)),
         'phone': dict(w=390, h=844, dpr=1, mobile=True, devices=('phone', 'tablet'))}
MAX_H = 9000

def events(site):
    rows, off = [], 0
    while True:
        q = f"select=session,device,vw,kind,data&site=eq.{urllib.parse.quote(site)}&kind=in.(tap,move,beat,leave,open)&or=(tag.is.null,tag.neq.desk)&order=id&limit=5000&offset={off}"
        b = C.select('radix_site_events', q); rows += b
        if len(b) < 5000: return rows
        off += 5000

def shot(site, sz):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': sz['w'], 'height': sz['h']}, device_scale_factor=sz['dpr'], is_mobile=sz['mobile'], has_touch=sz['mobile'])
        ctx.route('**/functions/v1/radix-track', lambda r: r.abort())          # our own screenshot is not a visit
        ctx.add_init_script("try{localStorage.setItem('rx_ok','1')}catch(e){}")  # page without the disclosure bar
        pg = ctx.new_page(); pg.goto(HOST + site, wait_until='load', timeout=45000)
        try: pg.wait_for_load_state('networkidle', timeout=6000)
        except Exception: pass
        pg.evaluate("async()=>{for(let y=0;y<document.documentElement.scrollHeight;y+=600){scrollTo(0,y);await new Promise(r=>setTimeout(r,60))}scrollTo(0,0)}")
        pg.wait_for_timeout(500)
        doc_h = pg.evaluate("Math.max(document.body.scrollHeight,document.documentElement.scrollHeight)")
        png = pg.screenshot(full_page=True, clip={'x': 0, 'y': 0, 'width': sz['w'], 'height': min(doc_h, MAX_H)})
        b.close()
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR), doc_h

def draw(site, kind, rows):
    sz = SIZES[kind]
    mine = [r for r in rows if (r.get('device') or '') in sz['devices']]
    sessions = {}
    for r in mine:
        s = sessions.setdefault(r['session'], {'doc_h': None, 'depth': 0, 'taps': [], 'pts': []})
        d = r.get('data') or {}
        if d.get('doc_h'): s['doc_h'] = d['doc_h']
        if r['kind'] in ('beat', 'leave'): s['depth'] = max(s['depth'], d.get('depth') or 0)
        if r['kind'] == 'tap' and d.get('xp') is not None and d.get('y') is not None: s['taps'].append((d['xp'], d['y']))
        if r['kind'] == 'move': s['pts'] += [(pt[1], pt[2]) for pt in d.get('pts', []) if len(pt) >= 3]
    if not sessions: return None, {'visits': 0}
    img, doc_h = shot(site, sz)
    H, W = img.shape[:2]
    sm = 4; heat = np.zeros((H // sm + 1, W // sm + 1), np.float32)
    def add(xp, y, sdoc, wgt):
        yy = y * (doc_h / sdoc) if sdoc else y
        cx, cy = int(xp / 1000 * W) // sm, int(yy) // sm
        if 0 <= cy < heat.shape[0] and 0 <= cx < heat.shape[1]: heat[cy, cx] += wgt
    taps = pts = 0
    for s in sessions.values():
        for xp, y in s['pts']: add(xp, y, s['doc_h'], 1.0); pts += 1
        for xp, y in s['taps']: add(xp, y, s['doc_h'], 6.0); taps += 1
    heat = cv2.GaussianBlur(heat, (0, 0), sigmaX=max(6, W / sm / 60))
    if heat.max() > 0:
        norm = (heat / heat.max() * 255).astype(np.uint8)
        norm = cv2.resize(norm, (W, H), interpolation=cv2.INTER_LINEAR)
        col = cv2.applyColorMap(norm, cv2.COLORMAP_JET)
        alpha = cv2.LUT(norm, np.clip(np.arange(256) * 0.9, 0, 200).astype(np.uint8)).astype(np.float32)[..., None] / 255
        img = (img * (1 - alpha) + col * alpha).astype(np.uint8)
    # scroll band: share of visits that reached each depth
    depths = [s['depth'] for s in sessions.values()]
    band = 28; out = np.full((H, W + band, 3), 255, np.uint8); out[:, :W] = img
    for y0 in range(0, H, 8):
        pct = (y0 + 8) / H * 100
        share = sum(1 for d in depths if d >= pct) / len(depths)
        g = int(255 * (1 - share)); out[y0:y0 + 8, W:] = (g, int(80 + 175 * (1 - share)), 255) if share else (235, 235, 235)
    for mark in (25, 50, 75):
        y = int(H * mark / 100); cv2.line(out, (W, y), (W + band, y), (60, 60, 60), 1)
    ok, png = cv2.imencode('.png', out)
    stats = {'visits': len(sessions), 'taps': taps, 'pointer_samples': pts, 'avg_depth': round(sum(depths) / len(depths)), 'page_height': doc_h}
    return png.tobytes(), stats

def main(ids):
    if not ids:
        rows = C.select('radix_site_events', f"select=site&at=gte.{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - 7200))}&limit=20000")
        ids = sorted({r['site'] for r in rows})
    res = {}
    for site in ids:
        t = time.time(); rows = events(site); res[site] = {}
        for kind in SIZES:
            try:
                png, st = draw(site, kind, rows)
                if png: C.upload('radix-reads', f'heatmaps/{site}-{kind}.png', png, 'image/png')
                if png and os.environ.get('HEATMAP_COPY'):
                    os.makedirs(os.environ['HEATMAP_COPY'], exist_ok=True); open(os.path.join(os.environ['HEATMAP_COPY'], f'{site}-{kind}.png'), 'wb').write(png)
                st['seconds'] = round(time.time() - t, 1); res[site][kind] = st
            except Exception as e:
                res[site][kind] = {'error': str(e)[:200]}
        C.log('heatmap', None, all('error' not in v for v in res[site].values()), {'site': site, **res[site]})
    print(json.dumps(res, indent=1))

if __name__ == '__main__': main(sys.argv[1:])
