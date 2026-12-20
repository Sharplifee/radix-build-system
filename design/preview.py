#!/usr/bin/env python3
"""Job 4: preview every style, and the reference renderer for the markup in design/MARKUP.md.

python3 design/preview.py [--out design/dist]
    builds <out>/<style_id>/index.html for every style from design/sample-fact.json, plus <out>/index.html (the gallery).
    Add ?theme=dark or ?theme=light to any preview link to force a theme.
python3 design/preview.py --content facts.json --style <id> --page out.html [--brand '#hex']
    renders one page from a simple content file (the shape of sample-fact.json). Used for tests on real leads.

render(content, style_id, brand_hex=None) is importable. The builder (job 5) may use it or write its own markup,
as long as it follows design/MARKUP.md. This file never adds the tracker; the builder does."""
import argparse, html, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brand as B  # noqa: E402

e = lambda s: html.escape(str(s or ''), quote=True)


def sample_image(kind, style):
    """Abstract placeholder picture for previews only (no people, no stock). Real builds use the business's own photos."""
    c = style['colors']['light']
    a, b2, s2 = c['accent'], c['surface2'], c['surface']
    if kind == 'hero':
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 800'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
               f"<stop offset='0' stop-color='{b2}'/><stop offset='1' stop-color='{a}'/></linearGradient></defs>"
               f"<rect width='1200' height='800' fill='url(#g)'/><circle cx='880' cy='260' r='170' fill='{s2}' opacity='.55'/>"
               f"<path d='M0 640 C260 520 460 700 700 600 S1060 500 1200 560 V800 H0Z' fill='{s2}' opacity='.7'/>"
               f"<path d='M0 700 C300 640 520 760 820 690 S1100 650 1200 680 V800 H0Z' fill='{a}' opacity='.55'/></svg>")
    else:
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 900 900'><rect width='900' height='900' fill='{b2}'/>"
               f"<rect x='120' y='160' width='420' height='560' rx='18' fill='{s2}'/><rect x='380' y='300' width='400' height='440' rx='18' fill='{a}' opacity='.75'/>"
               f"<circle cx='250' cy='300' r='70' fill='{a}' opacity='.35'/></svg>")
    import urllib.parse
    return 'data:image/svg+xml;utf8,' + urllib.parse.quote(svg)


THEME_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/>'
              '<path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>')
THEME_JS = ("(function(){try{var q=new URLSearchParams(location.search).get('theme');var t=q||localStorage.getItem('rx_theme');"
            "if(t==='dark'||t==='light')document.documentElement.setAttribute('data-theme',t)}catch(e){}})()")
SWITCH_JS = ("document.getElementById('rxTheme').addEventListener('click',function(){var d=document.documentElement,"
             "c=d.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'),n=c==='dark'?'light':'dark';"
             "d.setAttribute('data-theme',n);try{localStorage.setItem('rx_theme',n)}catch(e){}});")


def render(F, style_id, brand_hex=None, extra_head='', extra_body=''):
    st = json.load(open(os.path.join(HERE, 'styles', style_id, 'style.json')))
    css = open(os.path.join(HERE, 'styles', style_id, 'base.css')).read()
    if brand_hex: css += B.brand_css(st, brand_hex)
    img = lambda k: (F.get('images') or {}).get(k)
    src = lambda v, k: sample_image(k, st) if v and v.startswith('sample:') else v
    hero_img, about_img = img('hero'), img('about')
    tel = ''.join(c for c in str(F.get('phone', '')) if c.isdigit())
    cta = F.get('cta_href') or (f'tel:{tel}' if tel else '#contact')
    cta_label = F.get('cta_label') or ('Call us' if tel else 'Get in touch')
    nav = []
    parts = []
    # hero
    eyebrow = ' · '.join(x for x in [F.get('type_label'), F.get('city')] if x)
    parts.append(
        f'<section class="rx-hero{" rx-has-media" if hero_img else ""}" data-sec="hero"><div class="rx-wrap rx-hero-in"><div class="rx-hero-text">'
        + (f'<p class="rx-eyebrow">{e(eyebrow)}</p>' if eyebrow else '')
        + f'<h1>{e(F.get("headline") or F["name"])}</h1>'
        + (f'<p class="rx-lead">{e(F.get("tagline"))}</p>' if F.get('tagline') else '')
        + f'<div class="rx-actions"><a class="rx-btn rx-btn-primary" data-track="cta-hero" href="{e(cta)}">{e(cta_label)}</a>'
        + ('<a class="rx-btn rx-btn-ghost" data-track="hero-services" href="#services">See services</a>' if F.get('services') else '')
        + '</div></div>'
        + (f'<figure class="rx-hero-media"><img src="{e(src(hero_img, "hero"))}" alt="{e(F.get("hero_alt", ""))}" loading="eager"></figure>' if hero_img else '')
        + '</div></section>')
    if F.get('services'):
        nav.append(('services', 'Services'))
        cards = ''.join(f'<article class="rx-svc"><h3>{e(s["name"])}</h3>' + (f'<p>{e(s.get("desc"))}</p>' if s.get('desc') else '')
                        + (f'<p class="rx-price">{e(s["price"])}</p>' if s.get('price') else '') + '</article>' for s in F['services'])
        parts.append(f'<section class="rx-services" id="services" data-sec="services"><div class="rx-wrap"><div class="rx-head"><p class="rx-eyebrow">What we do</p>'
                     f'<h2>{e(F.get("services_title", "Services"))}</h2></div><div class="rx-svc-grid">{cards}</div></div></section>')
    if F.get('about'):
        nav.append(('about', 'About'))
        parts.append(f'<section class="rx-about{" rx-has-media" if about_img else ""}" id="about" data-sec="about"><div class="rx-wrap rx-about-in"><div class="rx-about-text">'
                     f'<p class="rx-eyebrow">About</p><h2>{e(F.get("about_title", "About " + F["name"]))}</h2><p>{e(F["about"])}</p></div>'
                     + (f'<figure class="rx-about-media"><img src="{e(src(about_img, "about"))}" alt="" loading="lazy"></figure>' if about_img else '')
                     + '</div></section>')
    if F.get('rating') and F.get('reviews'):
        r = float(F['rating']); stars = '★' * int(round(r)) + '☆' * (5 - int(round(r)))
        quotes = ''.join(f'<blockquote class="rx-quote">“{e(q["text"])}”<cite>{e(q.get("by"))}</cite></blockquote>' for q in F.get('quotes', []))
        parts.append(f'<section class="rx-proof" data-sec="proof"><div class="rx-wrap rx-proof-in"><div class="rx-rating"><span class="rx-rating-num">{r:.1f}</span>'
                     f'<span class="rx-stars" aria-label="{r:.1f} out of 5 stars">{stars}</span><span class="rx-rating-note">from {int(F["reviews"]):,} Google reviews</span></div>'
                     + (f'<div class="rx-quotes">{quotes}</div>' if quotes else '') + '</div></section>')
    if tel or F.get('address') or F.get('hours') or F.get('email'):
        nav.append(('contact', 'Contact'))
        hours = ''.join(f'<tr><th>{e(d)}</th><td>{e(h)}</td></tr>' for d, h in F.get('hours', []))
        maps = F.get('maps_url') or (('https://maps.google.com/?q=' + html.escape(F['address'].replace(' ', '+'))) if F.get('address') else '')
        parts.append(
            '<section class="rx-contact" id="contact" data-sec="contact"><div class="rx-wrap rx-contact-in"><div class="rx-contact-main">'
            + f'<p class="rx-eyebrow">Visit or call</p><h2>{e(F.get("contact_title", "Get in touch"))}</h2>'
            + (f'<a class="rx-phone" data-track="phone" href="tel:{e(tel)}">{e(F.get("phone"))}</a>' if tel else '')
            + (f'<p class="rx-contact-line">{e(F["address"])}</p>' if F.get('address') else '')
            + (f'<p class="rx-contact-line"><a data-track="email" href="mailto:{e(F["email"])}">{e(F["email"])}</a></p>' if F.get('email') else '')
            + '<div class="rx-actions">' + (f'<a class="rx-btn rx-btn-primary" data-track="cta-contact" href="{e(cta)}">{e(cta_label)}</a>')
            + (f'<a class="rx-btn rx-btn-ghost" data-track="directions" href="{e(maps)}" rel="noopener">Directions</a>' if maps else '') + '</div></div>'
            + (f'<div class="rx-hours"><h3>Hours</h3><table>{hours}</table></div>' if hours else '')
            + '</div></section>')
    social = ''.join(f'<a data-track="link-{e(k)}" href="{e(v)}" rel="noopener">{e(k.title())}</a>' for k, v in (F.get('links') or {}).items() if v)
    navhtml = ''.join(f'<a href="#{k}">{v}</a>' for k, v in nav)
    logo = f'<img class="rx-logo" src="{e(F["logo"])}" alt="">' if F.get('logo') else ''
    page = (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(F["name"])}</title><meta name="robots" content="noindex">'
            f'<script>{THEME_JS}</script>'
            f'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            f'<link rel="stylesheet" href="{e(st["fonts"]["google_css"])}">'
            f'<style>\n{css}</style>{extra_head}</head><body class="rx">'
            f'<header class="rx-header" data-sec="header"><div class="rx-wrap rx-bar"><a class="rx-brand" href="#" data-track="brand">{logo}<span>{e(F["name"])}</span></a>'
            f'<nav class="rx-nav">{navhtml}</nav><button class="rx-theme" id="rxTheme" data-track="theme-switch" aria-label="Switch light and dark">{THEME_ICON}</button>'
            f'<a class="rx-btn rx-btn-primary" data-track="cta-top" href="{e(cta)}">{e(cta_label)}</a></div></header><main>'
            + ''.join(parts) +
            f'</main><footer class="rx-footer" data-sec="footer"><div class="rx-wrap rx-footer-in"><div class="rx-footer-name">{e(F["name"])}</div>'
            f'<nav class="rx-social">{social}</nav><p class="rx-credit">Site preview by Williams &amp; Co™</p></div></footer>'
            f'<script>{SWITCH_JS}</script>{extra_body}</body></html>')
    return page


TEST_BRANDS = ['#3c7096', '#e4002b', '#f2c200', '#7ac143', '#ff69b4', '#00a3ad']


def gallery(styles, out):
    cards = []
    for s in styles:
        st = json.load(open(os.path.join(HERE, 'styles', s['id'], 'style.json')))
        sw = lambda m: ''.join(f'<i style="background:{st["colors"][m][k]}" title="{k} {st["colors"][m][k]}"></i>' for k in ('bg', 'surface', 'text', 'muted', 'accent', 'hero_bg'))
        brands = ''.join(f'<i style="background:{(B.brand_vars(st, h) or {"light": {"accent": h}})["light"]["accent"]}" title="brand {h} fitted to {(B.brand_vars(st, h) or {"light": {"accent": h}})["light"]["accent"]}"></i>' for h in TEST_BRANDS)
        pats = ' · '.join(f'{k} {v["variant"]}' for k, v in st['patterns'].items())
        cards.append(f'''<article class="g-card"><div class="g-frames"><div class="g-pc"><iframe src="{s['id']}/?theme=light" loading="lazy" title="{e(s['name'])} on a PC, light"></iframe></div>
<div class="g-ph"><iframe src="{s['id']}/?theme=dark" loading="lazy" title="{e(s['name'])} on a phone, dark"></iframe></div></div>
<div class="g-meta"><h2>{e(s['name'])}</h2><p class="g-mood">{e(s['mood'])}</p>
<p class="g-row"><b>Light</b><span class="g-sw">{sw('light')}</span><b>Dark</b><span class="g-sw">{sw('dark')}</span></p>
<p class="g-row"><b>Brand colors fitted</b><span class="g-sw">{brands}</span></p>
<p class="g-small">{e(st['fonts']['heading']['family'])} + {e(st['fonts']['body']['family'])} · {e(pats)}</p>
<p class="g-small">Fits: {e(', '.join(s['fits'][:9]))}…</p>
<p class="g-links"><a href="{s['id']}/?theme=light">Open light</a><a href="{s['id']}/?theme=dark">Open dark</a></p></div></article>''')
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radix style library</title><meta name="robots" content="noindex"><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f5f2;color:#151515;font:16px/1.55 Inter,system-ui,-apple-system,'Segoe UI',sans-serif}}
header{{padding:48px 24px 16px;max-width:1240px;margin:0 auto}}h1{{font-size:clamp(30px,5vw,52px);letter-spacing:-.03em;margin:0 0 8px;line-height:1.05}}header p{{color:#555;max-width:44em;margin:0}}
main{{max-width:1240px;margin:0 auto;padding:16px 24px 64px;display:grid;gap:28px}}
.g-card{{background:#fff;border:1px solid #e3e3de;border-radius:18px;overflow:hidden;display:grid;grid-template-columns:1.35fr 1fr}}
.g-frames{{background:#ecebe6;display:flex;gap:14px;align-items:flex-end;padding:18px}}
.g-pc{{flex:1;aspect-ratio:16/10;border-radius:10px;overflow:hidden;background:#fff;box-shadow:0 6px 20px rgba(0,0,0,.12);position:relative}}
.g-pc iframe{{position:absolute;top:0;left:0;width:1280px;height:800px;border:0;transform:scale(var(--k,.4));transform-origin:0 0;pointer-events:none}}
.g-ph{{width:118px;aspect-ratio:9/19;border-radius:16px;overflow:hidden;background:#000;box-shadow:0 6px 20px rgba(0,0,0,.18);position:relative;flex:none;border:4px solid #111}}
.g-ph iframe{{position:absolute;top:0;left:0;width:375px;height:792px;border:0;transform:scale(.293);transform-origin:0 0;pointer-events:none}}
.g-meta{{padding:24px}}.g-meta h2{{margin:0 0 6px;font-size:24px;letter-spacing:-.02em}}.g-mood{{color:#444;margin:0 0 14px}}
.g-row{{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:0 0 10px;font-size:13px}}.g-sw{{display:inline-flex;gap:3px}}.g-sw i{{width:22px;height:22px;border-radius:6px;border:1px solid rgba(0,0,0,.12)}}
.g-small{{font-size:13px;color:#555;margin:0 0 6px}}.g-links{{display:flex;gap:16px;margin:14px 0 0}}.g-links a{{color:#1a4fd0;font-weight:600}}
@media(max-width:860px){{.g-card{{grid-template-columns:1fr}}}}
footer{{text-align:center;color:#666;font-size:13px;padding:0 0 40px}}
</style></head><body><header><h1>Radix style library</h1><p>{len(styles)} looks the builder picks from. Each preview uses a made-up sample business and placeholder art; real builds use the business's own words and photos. Left frame: PC in light. Right frame: phone in dark. Every text color passes the 4.5:1 readability check in both modes.</p></header>
<main>{''.join(cards)}</main><footer>Radix Design · style library v1 · Dec 20, 2026</footer>
<script>function f(){{document.querySelectorAll('.g-pc').forEach(function(b){{b.style.setProperty('--k',b.clientWidth/1280)}})}}addEventListener('resize',f);f();</script></body></html>'''
    open(os.path.join(out, 'index.html'), 'w').write(page)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'dist'))
    ap.add_argument('--content'); ap.add_argument('--style'); ap.add_argument('--page'); ap.add_argument('--brand')
    o = ap.parse_args()
    if o.content:
        F = json.load(open(o.content))
        open(o.page, 'w').write(render(F, o.style, o.brand)); print('wrote', o.page); return
    styles = json.load(open(os.path.join(HERE, 'index.json')))['styles']
    F = json.load(open(os.path.join(HERE, 'sample-fact.json')))
    for s in styles:
        d = os.path.join(o.out, s['id']); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w').write(render(F, s['id']))
    gallery(styles, o.out)
    open(os.path.join(o.out, 'vercel.json'), 'w').write(json.dumps({"cleanUrls": True, "headers": [{"source": "/(.*)", "headers": [{"key": "X-Robots-Tag", "value": "noindex"}]}]}))
    print('built', len(styles), 'previews + gallery in', o.out)


if __name__ == '__main__':
    main()
