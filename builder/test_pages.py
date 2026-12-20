#!/usr/bin/env python3
"""Opens built pages at PC and phone size, in light and dark, and reports problems.
Usage: test_pages.py <shots_dir> page1.html [page2.html ...]
Per page and view it checks: page errors, console errors, images that did not load, sideways scroll,
the theme switch actually flipping the theme, and that the main call button is visible on a phone.
Prints one JSON line per page; exit 1 if any page has a problem. Screenshots go to <shots_dir> (never the repo)."""
import json, os, sys
from playwright.sync_api import sync_playwright

VIEWS = {'pc': dict(viewport={'width': 1366, 'height': 900}),
         'phone': dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)}

def run(shots, files):
    os.makedirs(shots, exist_ok=True); bad = 0
    with sync_playwright() as p:
        br = p.chromium.launch()
        for f in files:
            res = {'file': os.path.basename(f), 'problems': []}
            for vname, vopt in VIEWS.items():
                for scheme in ('light', 'dark'):
                    ctx = br.new_context(color_scheme=scheme, **vopt)
                    # keep the tracker from sending test visits as real ones
                    ctx.route('**/functions/v1/radix-track', lambda r: r.fulfill(status=204, body=''))
                    pg = ctx.new_page(); errs = []
                    pg.on('pageerror', lambda ex: errs.append('page error: ' + str(ex)[:120]))
                    pg.on('console', lambda m: errs.append('console: ' + m.text[:120]) if m.type == 'error' else None)
                    pg.goto('file://' + os.path.abspath(f), wait_until='load', timeout=60000)
                    pg.evaluate("async()=>{for(let y=0;y<document.body.scrollHeight;y+=600){window.scrollTo(0,y);await new Promise(r=>setTimeout(r,60))}window.scrollTo(0,0)}")
                    pg.evaluate("()=>{document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')}")
                    try: pg.wait_for_function("[...document.images].every(i=>i.complete)", timeout=20000)
                    except Exception: pass
                    pg.evaluate("async()=>{for(let y=0;y<document.body.scrollHeight;y+=500){window.scrollTo(0,y);await new Promise(r=>setTimeout(r,40))}window.scrollTo(0,0)}")
                    try: pg.wait_for_function("[...document.images].every(i=>i.complete&&i.naturalWidth>0)", timeout=15000)
                    except Exception: pass
                    pg.wait_for_timeout(300)
                    info = pg.evaluate("""()=>{const d=document.documentElement;
                      const broken=[...document.images].filter(i=>i.complete&&i.naturalWidth===0).map(i=>i.src.slice(-50));
                      const wide=[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.right>d.clientWidth+1&&getComputedStyle(e).position!=='fixed'&&!e.closest('.rx-hero-overlay')}).slice(0,3).map(e=>e.tagName+'.'+e.className);
                      const bg=getComputedStyle(document.body).backgroundColor;
                      const cb=document.querySelector('.rx-callbar,.b5-callbar');const cbv=cb?getComputedStyle(cb).display!=='none':false;
                      return {sw:d.scrollWidth,cw:d.clientWidth,broken,wide,bg,callbar:cbv,h:d.scrollHeight}}""")
                    tag = f'{vname}-{scheme}'
                    if info['sw'] > info['cw'] + 1: res['problems'].append(f'{tag}: sideways scroll {info["sw"]}>{info["cw"]} {info["wide"]}')
                    if info['broken']: res['problems'].append(f'{tag}: broken images {info["broken"]}')
                    if vname == 'phone' and not info['callbar']: res['problems'].append(f'{tag}: no call bar on phone')
                    dark_bg = sum(int(x) for x in info['bg'][4:-1].split(',')[:3]) < 200
                    if (scheme == 'dark') != dark_bg: res['problems'].append(f'{tag}: page background {info["bg"]} does not match {scheme}')
                    # theme switch must flip it
                    pg.click('#rxTheme'); pg.wait_for_timeout(150)
                    bg2 = pg.evaluate("getComputedStyle(document.body).backgroundColor")
                    if bg2 == info['bg']: res['problems'].append(f'{tag}: theme switch did nothing')
                    pg.click('#rxTheme'); pg.wait_for_timeout(150)
                    res['problems'] += [f'{tag}: {x}' for x in errs]
                    shot = os.path.join(shots, os.path.basename(f).replace('.html', f'-{tag}.jpg'))
                    pg.screenshot(path=shot, full_page=True, type='jpeg', quality=70)
                    res[tag] = {'height': info['h']}
                    ctx.close()
            res['pass'] = not res['problems']; bad += not res['pass']
            print(json.dumps(res), flush=True)
        br.close()
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(run(sys.argv[1], sys.argv[2:]))
