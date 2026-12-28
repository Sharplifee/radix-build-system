#!/usr/bin/env python3
"""Visits a picked design the way a person does and records how it looks AND behaves: scrolling, pinned scenes, moving parts,
the menu, hovers, the phone version. (Connor, Dec 28 2026: the sites all looked alike because only colors and fonts were taken from stills.)
A site that refuses automated visitors is left alone; the saved screenshots are used instead.
  record.record(url, out_dir) -> {'frames': [...], 'phone': [...], 'menu': path|None, 'hover': [...], 'facts': {...}}"""
import io, json, os, re, sys
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

FACTS = r'''()=>{
 const V=innerHeight,W=innerWidth,cs=e=>getComputedStyle(e),T=e=>(e.innerText||'').replace(/\s+/g,' ').trim(),out={};
 const R=e=>{const r=e.getBoundingClientRect();return{x:Math.round(r.left),y:Math.round(r.top+scrollY),w:Math.round(r.width),h:Math.round(r.height)}};
 const tag=e=>e.tagName.toLowerCase()+(typeof e.className==='string'&&e.className?'.'+e.className.trim().split(/\s+/).slice(0,2).join('.'):'');
 const all=[...document.body.querySelectorAll('*')].slice(0,9000),vis=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&cs(e).visibility!=='hidden'};
 const seen=new Set(),type=[];for(const e of all){if(!vis(e)||![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim().length>1))continue;const s=cs(e),k=[s.fontFamily.split(',')[0].replace(/["']/g,''),Math.round(parseFloat(s.fontSize)),s.fontWeight,s.letterSpacing,s.textTransform].join('|');if(seen.has(k))continue;seen.add(k);type.push({font:k,line:s.lineHeight,color:s.color,chars:T(e).length,at:R(e).y})}
 out.type=type.sort((a,b)=>parseFloat(b.font.split('|')[1])-parseFloat(a.font.split('|')[1])).slice(0,22);
 out.sticky=all.filter(e=>vis(e)&&cs(e).position==='sticky').slice(0,14).map(e=>({el:tag(e),...R(e),top:cs(e).top,insideHeight:R(e.parentElement).h}));
 out.fixed=all.filter(e=>vis(e)&&cs(e).position==='fixed').slice(0,8).map(e=>({el:tag(e),...R(e),blend:cs(e).mixBlendMode,blur:cs(e).backdropFilter}));
 out.loops=document.getAnimations().filter(a=>a.effect&&a.effect.getTiming().iterations===Infinity).slice(0,12).map(a=>({el:a.effect.target?tag(a.effect.target):'',name:a.animationName||'',ms:a.effect.getTiming().duration}));
 out.sideways=all.filter(e=>vis(e)&&e.scrollWidth>e.clientWidth*1.25&&e.clientWidth>W*.4&&e.clientHeight>120).slice(0,8).map(e=>({el:tag(e),...R(e),holds:e.scrollWidth,overflow:cs(e).overflowX,snap:cs(e).scrollSnapType}));
 out.blocks=[...document.querySelectorAll('section,header,footer,main>*,main>div>*')].filter(e=>vis(e)&&R(e).h>80).slice(0,40).map(e=>{const s=cs(e);return{...R(e),bg:s.backgroundColor,pad:s.paddingTop+' '+s.paddingLeft,disp:s.display,cols:s.gridTemplateColumns.slice(0,90),radius:s.borderRadius,text:T(e).length,pics:e.querySelectorAll('img,video,canvas').length}});
 out.media={video:document.querySelectorAll('video').length,canvas:document.querySelectorAll('canvas').length,img:document.images.length};
 out.round=[...new Set(all.filter(vis).map(e=>cs(e).borderRadius).filter(r=>r!=='0px'))].slice(0,8);
 out.eases=[...new Set(all.map(e=>cs(e).transition).filter(t=>t&&!/^(all|none)( 0s.*)?$/.test(t)))].slice(0,10);
 out.accordion=document.querySelectorAll('details,[aria-expanded]').length;out.page=document.documentElement.scrollHeight;return out}'''
MOVE = r'''()=>{const m=window.__m||(window.__m=new Map());const V=innerHeight;let n=0;for(const e of document.body.querySelectorAll('*')){if(n++>6000)break;const r=e.getBoundingClientRect();if(r.width<40||r.height<14||r.bottom<-V||r.top>2*V)continue;const s=getComputedStyle(e);if(s.transform==='none'&&s.opacity==='1'&&s.clipPath==='none'&&!m.has(e))continue;const a=m.get(e)||[];a.push([Math.round(scrollY),s.transform.replace(/matrix(3d)?\(|\)/g,'').split(',').map(x=>+(+x).toFixed(2)).join(','),+(+s.opacity).toFixed(2),s.clipPath.slice(0,60)]);m.set(e,a)}}'''
MOVED = r'''()=>{const out=[],T=e=>(e.innerText||'').replace(/\s+/g,' ').trim();for(const [e,a] of (window.__m||new Map())){const t=new Set(a.map(x=>x[1])),o=new Set(a.map(x=>x[2])),c=new Set(a.map(x=>x[3]));if(t.size<3&&o.size<2&&c.size<2)continue;const r=e.getBoundingClientRect();out.push({el:e.tagName.toLowerCase()+(typeof e.className==='string'?'.'+e.className.trim().split(/\s+/)[0]:''),w:Math.round(r.width),h:Math.round(r.height),pic:!!e.querySelector('img,video')||/^(IMG|VIDEO)$/.test(e.tagName),chars:T(e).length,steps:t.size,scrolls:[a[0][0],a[a.length-1][0]],transform:[...t].slice(0,1).concat([...t].slice(-1)),opacity:[...o].slice(0,4),clip:c.size>1?[...c].slice(0,2):undefined})}return out.sort((a,b)=>b.steps-a.steps||b.w*b.h-a.w*a.h).slice(0,30)}'''


def record(url, out, max_frames=22):
    from playwright.sync_api import sync_playwright
    os.makedirs(out, exist_ok=True); got = {'frames': [], 'phone': [], 'menu': None, 'hover': [], 'facts': {}, 'refused': None}
    with sync_playwright() as p:
        exe = '/usr/bin/google-chrome'
        b = p.chromium.launch(**({'executable_path': exe} if os.path.exists(exe) else {}), args=['--no-sandbox', '--enable-unsafe-swiftshader'])
        def shot(g, name, q=78): f = os.path.join(out, name); g.screenshot(path=f, type='jpeg', quality=q, timeout=60000); return f
        def opened(vp, mobile=False):
            c = b.new_context(viewport=vp, user_agent=UA if not mobile else UA.replace('Macintosh; Intel Mac OS X 10_15_7', 'iPhone; CPU iPhone OS 18_0 like Mac OS X'), is_mobile=mobile, has_touch=mobile, device_scale_factor=1)
            g = c.new_page(); r = g.goto(url, wait_until='domcontentloaded', timeout=60000)
            if r and r.status >= 400: return None, r.status
            g.wait_for_timeout(6000)
            for t in ('Reject all', 'Decline', 'Reject', 'Only necessary', 'Close', 'No thanks'):      # shut what covers the page, choosing the private option
                try:
                    x = g.get_by_role('button', name=re.compile('^' + t, re.I)).first
                    if x.is_visible(timeout=250): x.click(timeout=1200); g.wait_for_timeout(500); break
                except Exception: pass
            return g, 200
        g, st = opened({'width': 1440, 'height': 900})
        if g is None or re.search(r'(?i)just a moment|verify you are human|access denied|attention required', g.title() + ' ' + g.inner_text('body')[:300]):
            got['refused'] = st; b.close(); return got
        got['facts'] = g.evaluate(FACTS); got['frames'].append({'y': 0, 'file': shot(g, 'd00.jpg')}); g.mouse.move(720, 450); last = -1; n = 1; still = 0
        total = got['facts']['page']; stride = max(540, min(1400, total / max_frames))
        while n < max_frames:
            y0 = g.evaluate('scrollY'); target = y0 + stride
            for _ in range(int(stride // 110)):
                g.mouse.wheel(0, 110); g.wait_for_timeout(28)
                if _ % 3 == 0: g.evaluate(MOVE)
            g.wait_for_timeout(850); g.evaluate(MOVE); y = g.evaluate('scrollY')
            got['frames'].append({'y': int(y), 'file': shot(g, f'd{n:02d}.jpg')}); n += 1
            still = still + 1 if abs(y - last) < 4 else 0; last = y
            if still >= 2 or y + 900 >= g.evaluate('document.documentElement.scrollHeight') - 4: break
        got['facts']['moved'] = g.evaluate(MOVED); got['facts']['late'] = {k: v for k, v in g.evaluate(FACTS).items() if k in ('sticky', 'page', 'loops')}
        g.evaluate('scrollTo(0,0)'); g.wait_for_timeout(900)
        try:
            m = g.locator('button,a,[role=button],div').filter(has_text=re.compile(r'^\s*(menu)\s*$', re.I)).first
            if not m.is_visible(timeout=400): m = g.locator('[aria-label*=menu i],[class*=burger i],[class*=hamburger i]').first
            if m.is_visible(timeout=400): m.click(timeout=2500); g.wait_for_timeout(1500); got['menu'] = shot(g, 'menu.jpg')
        except Exception: pass
        g.context.close()
        try:
            g, st = opened({'width': 390, 'height': 844}, True)
            if g:
                h = g.evaluate('document.documentElement.scrollHeight'); s = max(700, h / 9)
                for k in range(9):
                    got['phone'].append({'y': int(g.evaluate('scrollY')), 'file': shot(g, f'p{k:02d}.jpg')})
                    for _ in range(int(s // 90)): g.evaluate('scrollBy(0,90)'); g.wait_for_timeout(22)
                    g.wait_for_timeout(700)
                    if g.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-4'): got['phone'].append({'y': int(g.evaluate('scrollY')), 'file': shot(g, 'p99.jpg')}); break
        except Exception as e: got['phone_error'] = str(e)[:120]
        b.close()
    return got


def sheet(frames, cols=4, w=480, q=80):
    """Frames in reading order, each with its number and how far down the page it was taken."""
    from PIL import Image, ImageDraw, ImageFont
    ims = [Image.open(f['file']).convert('RGB') for f in frames]; hs = [round(i.height * w / i.width) for i in ims]; h = max(hs) + 24; rows = (len(ims) + cols - 1) // cols
    o = Image.new('RGB', (cols * (w + 8), rows * h), '#777'); d = ImageDraw.Draw(o)
    for n, (f, im) in enumerate(zip(frames, ims)):
        x, y = n % cols * (w + 8), n // cols * h; o.paste(im.resize((w, hs[n])), (x, y + 20)); d.text((x + 4, y + 3), f'{n + 1}  scrolled {f["y"]}px', fill='white', font=ImageFont.load_default(14))
    b = io.BytesIO(); o.save(b, 'JPEG', quality=q); return b.getvalue()


if __name__ == '__main__':
    r = record(sys.argv[1], sys.argv[2]); open(os.path.join(sys.argv[2], 'rec.json'), 'w').write(json.dumps(r)); print(len(r['frames']), 'frames', len(r['phone']), 'phone', r['refused'], json.dumps(r['facts'])[:300])
