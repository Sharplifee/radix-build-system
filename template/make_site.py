#!/usr/bin/env python3
"""Radix starting template v0 (Dec 17 2026): fact sheet JSON -> one self-contained page.
Guarantees on every site: light/dark switch, phone layout, the Radix tracker inlined, a visible notice.
The look here is a neutral frame; the style library (from the ten reference sites) will replace the styling.
Usage: make_site.py fact.json out.html"""
import json,sys,html,os
e=lambda s:html.escape(str(s or ''),quote=True)
F=json.load(open(sys.argv[1]));here=os.path.dirname(os.path.abspath(__file__))
tracker=open(os.path.join(here,'..','tracker','tracker.js')).read().replace('</','<\\/')
acc=F.get('brand',{}).get('accent','#2f6bff')
svc=''.join(f'<article class="card"><h3>{e(s["name"])}</h3><p>{e(s.get("desc"))}</p></article>' for s in F.get('services',[]))
hrs=''.join(f'<tr><th>{e(d)}</th><td>{e(h)}</td></tr>' for d,h in F.get('hours',[]))
links=''.join(f'<a data-track="link-{e(k)}" href="{e(v)}" rel="noopener">{e(k.title())}</a>' for k,v in F.get('links',{}).items() if v)
tel=''.join(c for c in str(F.get('phone','')) if c.isdigit())
cta=F.get('cta_href') or (f'tel:{tel}' if tel else '#contact')
page=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(F["name"])}</title><meta name="description" content="{e(F.get("tagline"))}"><meta name="robots" content="noindex">
<script>(function(){{try{{var t=localStorage.getItem('rx_theme');if(t)document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}}})()</script>
<style>
:root{{--acc:{e(acc)};--bg:#fff;--card:#f5f6f8;--tx:#12151c;--mut:#5b6472;--line:#e3e6ec}}
@media(prefers-color-scheme:dark){{:root:not([data-theme=light]){{--bg:#0c0e13;--card:#151922;--tx:#eef1f6;--mut:#9aa3b2;--line:#262b37}}}}
:root[data-theme=dark]{{--bg:#0c0e13;--card:#151922;--tx:#eef1f6;--mut:#9aa3b2;--line:#262b37}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;background:var(--bg);color:var(--tx);font:17px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif}}
.w{{max-width:1040px;margin:0 auto;padding:0 20px}}a{{color:inherit}}
header{{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);z-index:5}}
.bar{{display:flex;align-items:center;gap:14px;height:64px}}.bar b{{font-size:19px;margin-right:auto}}
nav a{{text-decoration:none;color:var(--mut);margin-left:18px;font-size:15px}}@media(max-width:720px){{nav{{display:none}}}}
.btn{{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;padding:12px 20px;border-radius:10px;font-weight:600;border:0;font-size:16px}}
.tg{{background:var(--card);color:var(--tx);border:1px solid var(--line);border-radius:10px;padding:8px 12px;font-size:14px;cursor:pointer}}
.hero{{padding:84px 0 72px}}.hero h1{{font-size:clamp(34px,6vw,60px);line-height:1.08;margin:0 0 16px;letter-spacing:-.02em}}.hero p{{font-size:20px;color:var(--mut);max-width:620px;margin:0 0 28px}}
section{{padding:64px 0;border-top:1px solid var(--line)}}h2{{font-size:30px;margin:0 0 24px;letter-spacing:-.01em}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px}}.card h3{{margin:0 0 6px;font-size:18px}}.card p{{margin:0;color:var(--mut)}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:32px}}@media(max-width:720px){{.two{{grid-template-columns:1fr}}.hero{{padding:56px 0 48px}}}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:9px 0;border-bottom:1px solid var(--line);font-weight:400}}th{{color:var(--mut)}}
.links a{{display:inline-block;margin:0 14px 8px 0}}footer{{padding:36px 0;border-top:1px solid var(--line);color:var(--mut);font-size:14px}}
</style></head><body>
<header data-sec="header"><div class="w bar"><b>{e(F["name"])}</b><nav><a href="#services">Services</a><a href="#about">About</a><a href="#contact">Contact</a></nav>
<button class="tg" id="rxTheme" data-track="theme-switch" aria-label="Switch between light and dark">Light / Dark</button>
<a class="btn" data-track="cta-top" href="{e(cta)}">{e(F.get("cta_label","Call now"))}</a></div></header>
<section class="hero" data-sec="hero" style="border-top:0"><div class="w"><h1>{e(F.get("headline") or F["name"])}</h1><p>{e(F.get("tagline"))}</p><a class="btn" data-track="cta-hero" href="{e(cta)}">{e(F.get("cta_label","Call now"))}</a></div></section>
<section id="services" data-sec="services"><div class="w"><h2>What we do</h2><div class="grid">{svc}</div></div></section>
<section id="about" data-sec="about"><div class="w"><h2>About</h2><p style="max-width:720px">{e(F.get("about"))}</p></div></section>
<section id="contact" data-sec="contact"><div class="w two"><div><h2>Hours</h2><table>{hrs}</table></div><div><h2>Find us</h2><p>{e(F.get("address"))}<br><a data-track="phone" href="tel:{e(tel)}">{e(F.get("phone"))}</a><br><a data-track="email" href="mailto:{e(F.get("email"))}">{e(F.get("email"))}</a></p><p class="links">{links}</p></div></div></section>
<footer data-sec="footer"><div class="w"><div>{e(F["name"])}</div><div data-rx-notice>This preview measures how the page is used (views, scrolling and taps) to improve the design. Nothing typed is recorded.</div><div>Site preview by Williams &amp; Co&trade;</div></div></footer>
<script>document.getElementById('rxTheme').addEventListener('click',function(){{var d=document.documentElement,c=d.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'),n=c==='dark'?'light':'dark';d.setAttribute('data-theme',n);try{{localStorage.setItem('rx_theme',n)}}catch(e){{}}}});</script>
<script data-site="{e(F["site_id"])}">{tracker}</script>
</body></html>'''
open(sys.argv[2],'w',encoding='utf-8').write(page);print('built',sys.argv[2],len(page),'chars for',F['site_id'])
