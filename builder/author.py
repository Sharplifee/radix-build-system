#!/usr/bin/env python3
"""Every site gets its own page, written from scratch around the picked design it follows (Connor, Dec 28 2026).
There is no shared layout here. A designer model sees the reference in motion, reads its blueprint and this business's words and photos, and writes
the whole page: structure, styling and behavior. It never types the business's words: it places them by token, so they stay word for word.
Then it looks at its own page next to the reference, on a computer and a phone, and corrects it until it holds up."""
import html as H, io, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
from rolodex import ai
from design import record as REC
e = lambda s: H.escape(str(s if s is not None else ''), quote=True)
PARTS = ('FONTS', 'OPENS', 'CSS', 'BODY', 'JS', 'SOURCES')


def tokens(F, c, imgs, logo, extra):
    """{token: (value put on the page, what the designer sees)}, and which ones have to appear."""
    t, must = {}, []
    def put(k, v, need=False):
        if v in (None, ''): return
        t[k] = str(v)
        if need: must.append(k)
    put('name', extra['name'], True); put('label', extra['label']); put('city', extra['city']); put('headline', c['headline'], True); put('subhead', c.get('subhead'), True)
    for n, x in enumerate(c.get('about') or [], 1): put(f'about.{n}', x, True)
    for n, x in enumerate(c.get('highlights') or [], 1): put(f'highlight.{n}', x, True)
    def rows(k, items):
        for n, x in enumerate(items, 1):
            put(f'{k}.{n}.name', x['name'], True); put(f'{k}.{n}.price', x.get('price'), True); put(f'{k}.{n}.desc', x.get('desc'), len(x.get('desc') or '') <= 220); put(f'{k}.{n}.link', x.get('href'))
            if x.get('img'): put(f'{k}.{n}.img', x['img']['url'], True)
    if c.get('services'): put('services.title', extra['names']['offer']); rows('service', c['services'])
    put('about.title', extra['names']['about']); put('photos.title', extra['names']['photos'])
    if c.get('more'): put('more.title', c['more']['title'], True); rows('more', c['more']['items'])
    for n, p in enumerate(c.get('people') or [], 1):
        put(f'person.{n}.name', p['name'], True); put(f'person.{n}.role', p.get('role'), True); put(f'person.{n}.desc', p.get('desc'))
        if p.get('img'): put(f'person.{n}.img', p['img']['url'], True)
    for n, r in enumerate(c.get('reviews') or [], 1): put(f'review.{n}.quote', r['quote'], True); put(f'review.{n}.who', r.get('who'), True)
    for n, x in enumerate(c.get('legal') or [], 1): put(f'legal.{n}', x, True)
    for n, (d, x) in enumerate(extra['hours'], 1): put(f'hours.{n}.day', d, True); put(f'hours.{n}.time', x, True)
    if extra.get('rating'): put('rating', extra['rating'], True); put('rating.count', extra['nrev'], True); put('rating.stars', extra['stars'])
    put('phone', extra.get('phone'), True); put('phone.link', extra.get('phone_link'), True); put('address', extra.get('address'), True); put('map.link', extra.get('map')); put('email', extra.get('email'), True)
    if extra.get('email'): put('email.link', 'mailto:' + extra['email'], True)
    for k, a in zip(('main', 'second'), extra['actions']): put(f'button.{k}', a['label'], k == 'main'); put(f'button.{k}.short', a['short']); put(f'button.{k}.link', a['href'], k == 'main')
    for n, (nm, u) in enumerate(extra['social'], 1): put(f'social.{n}', nm, True); put(f'social.{n}.link', u, True)
    if logo: put('logo.img', logo)
    for n, i in enumerate(imgs, 1): put(f'img.{n}', i['url'])
    t['credit'] = 'Site preview by Williams & Co\u2122'; must.append('credit')
    return t, must


def listing(t, must, imgs, logo_note):
    out = []
    for k, v in t.items():
        if k in ('credit', 'rating.stars') or k.startswith('img.') or k.endswith('.img') or (k.endswith('.link') and not k.startswith(('service', 'more'))): continue
        if k.endswith('.link'): continue
        out.append(f'{{{{{k}}}}}{" *" if k in must else ""} = {v}')
    out.append('{{credit}} * = Site preview by Williams & Co\u2122   (small, in the footer)')
    if 'rating.stars' in t: out.append('{{rating.stars}} = a ready star drawing, filled exactly as far as the rating; size it with .rx-stars{width:..}, its colors are .rx-stars .on / .off (fill)')
    out.append('LINKS (for href): ' + ', '.join('{{' + k + '}}' for k in t if k.endswith('.link')))
    if logo_note: out.append('{{logo.img}} = their logo, ' + logo_note)
    pics = [f'{{{{img.{n}}}}} {i["w"]}x{i["h"]}px' + (' cut-out on a plain backdrop' if i.get('ground') else '') + (f' | {i["alt"][:70]}' if i.get('alt') else '') for n, i in enumerate(imgs, 1)]
    out.append('PHOTOS (for src, numbered as in the photo sheet; the first are the strongest):\n' + ('\n'.join(pics) if pics else 'none: this business has no usable photos'))
    named = [k for k in t if k.endswith('.img') and k != 'logo.img']
    if named: out.append('PICTURES THAT BELONG TO ONE ITEM OR PERSON (use only with it, about 400 to 900px wide): ' + ', '.join('{{' + k + '}}' for k in named))
    return '\n'.join(out)


RULES = '''HARD RULES
Words: never type the business's words. Place them with the tokens, for example <h1>{{headline}}</h1>. {{headline:1-3}} gives only words 1 to 3 of a token and {{headline:4-}} the rest, so you can split a line over several elements (put aria-label="{{headline}}" on the parent when you cut it into letters or pieces). The only words you may type yourself are tiny interface labels of up to 3 plain words (Menu, Close, Contact, Call, Hours, Find us, Scroll, Next, 01, 02 ...). No slogans, no claims, no invented facts, no other numbers. Every token marked * must be on the page at least once as readable text (or as a working link or picture), and nothing important may exist only inside a hover.
If there is no {{logo.img}}, the name set in type is the logo: do not draw a mark or symbol for the business. Nothing of the reference's own words, brand name, logo, illustrations or photos may appear. Its design is what you are carrying over.
Pictures: only the picture tokens. Always object-fit cover or contain with a set aspect ratio; never show a picture wider than its own pixels on a computer, nor wider than 0.7 of its pixels on a phone. Never cut off faces. If there are few or no photos, build the drama from type, color, drawn lines, shapes and movement instead of leaving picture-shaped holes. Never repeat one photo more than twice.
Tags: every section, the header and the footer carry data-sec="a-short-name", and the header and footer are real <header> and <footer> elements. Section ids for menu links. Exactly one <h1>. Every link that is a button and every tel:/mailto: link and every <button> carries data-track="..."; main action buttons use data-track="cta-..." and the class btn. External links get target="_blank" rel="noopener".
Light and dark: include one small <button id="rxTheme" type="button" data-track="theme-switch" aria-label="Switch light and dark">{{theme.icon}}</button> placed discreetly in the header or menu bar, always visible on a computer and a phone. The page starts in the look the design calls for. Write all colors as CSS variables on html[data-theme="light"] and html[data-theme="dark"], and set the body background from them, so that both looks are complete and everything stays readable in both (4.5:1 for small text, 3:1 for large). A section that is deliberately dark or colored may stay so in both.
Behavior: plain JavaScript, no libraries, no outside files except Google Fonts. Everything has to work with a mouse wheel, touch and keyboard. Scroll effects run from one requestAnimationFrame loop using position:sticky tracks and transforms; never take over the scroll wheel. Anything that appears on scroll must also be visible if scripts fail (add the hidden state only under html.js, a class your script sets first) and must be reached by normal scrolling. Respect prefers-reduced-motion: show everything, in place. While you hold a pinned scene there must always be something readable on the screen.
Never let text run over other text, over a face, or off the edge. Never cut a word with overflow hidden. No sideways scrolling of the page itself (body overflow-x: clip). Text that sits over a photo needs a real scrim. On a phone (390px) nothing is smaller than 14px, tap targets are at least 44px, long scroll tracks are shorter, and the main button is reachable on the first screen. Any repeated decoration text (a running strip) is aria-hidden="true".
Leave out cookie notices, forms, chat bubbles, and page counters that pretend to be data.'''

WRITE = '''You are one of the best web designers and front-end developers working today. Write a complete one-page website for the small business below. It has to follow the reference design so closely in composition, scale, type, rhythm, movement and interaction that someone who knows the reference recognizes it at once, while everything in it is about this business.

THE REFERENCE: pictures 1 to {nref} show it ({order}).
Its blueprint:
{blueprint}

THE BUSINESS{photos}
{biz}
Why this design was chosen for it: {why}
{color}

ITS WORDS AND PICTURES (token = what it says; * = must be used)
{listing}

HOW TO WORK
Carry over the reference's SIGNATURE moves first: at least five of them, working, including its opening composition, its way of moving through the page and one thing people can play with (drag, open, switch, hover) if the reference has one. Then fit this business's material to the reference's sections, in whatever order serves this business. When the reference needs something this business lacks (a video, a cut-out portrait, forty photos), find the equivalent that keeps the same effect with what there is. Do not fall back to the usual small-business page: header bar, headline with photo beside it, grid of cards, about, contact. If a section you are writing could sit on any website, redesign it from the blueprint.
Set the type at the reference's scale: if its headline fills the screen, so does yours, fitted to the real length of these words. Use the space it uses. Make long lists beautiful and easy to scan in the reference's own manner. The closing part with phone, address, hours and buttons should be as designed as the opening.
{others}
{rules}

Answer with exactly these parts and nothing before, between or after them, no code fences:
===FONTS===
one https://fonts.googleapis.com/css2?... address with every family and weight used
===OPENS===
light or dark
===CSS===
all styles, phone styles included
===BODY===
everything inside <body>, without scripts
===JS===
all behavior
===SOURCES===
JSON: for each of {layers}: one plain sentence saying what you took from the reference for it and how it shows on this page'''

REVIEW = '''You are the design director. Pictures 1 to {nref} show the reference design ({order}). The pictures after them show a page a designer just wrote for {name} that has to carry that same design over to this business: first the page on a computer (1440 wide), then sheets of what was on screen while scrolling it in order, then the phone version.
The reference's blueprint, signature part:
{sig}

Problems a machine found on the page (each has to be fixed unless it is plainly a deliberate, readable effect):
{found}

Look hard at what is really on the screen, on both sizes. Judge:
1. Likeness: would someone who knows the reference recognize its composition, scale, rhythm and movement here, or did it slide back into an ordinary small-business page?
2. Faults: empty or half-empty screens, blank picture frames, words over words or faces, cut-off words, unreadable text, awkward gaps, clumsy line breaks, tiny or giant type that does not fit, heads cut off, sections that look unfinished, anything clumsy on the phone, dead stretches of scrolling.
3. Is it plain within one screen what this business is and how to reach it?
Then correct the page yourself. You see its code below. Give edits: each "find" must be copied exactly from the code and occur exactly once in that part; "replace" is what takes its place. To add styles, use {{"part": "CSS", "append": "..."}}. Fix causes, not symptoms, and strengthen the likeness where it is weak: rewrite a whole section when it needs it. If nothing needs changing, give no edits.
{rules}

JSON shape: {{"likeness": 0-10, "quality": 0-10, "faults": ["plain words, worst first"], "edits": [{{"part": "BODY", "find": "...", "replace": "..."}}, {{"part": "CSS", "append": "..."}}]}}

THE CODE
{code}'''

THEME_ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>'
TOK = re.compile(r'\{\{\s*([a-z]+(?:\.[a-z0-9]+)*)\s*(?::\s*(\d+)\s*(-)?\s*(\d+)?)?\s*\}\}')
OK_WORDS = re.compile(r"^[\s\W\d]*(?:[A-Za-z'\u2019&]+[\s\W\d]*){0,4}$")


def split(text):
    out = {}; bits = re.split(r'^===([A-Z]+)===\s*$', text or '', flags=re.M)
    for k, v in zip(bits[1::2], bits[2::2]): out[k] = re.sub(r'^\s*```[a-z]*\s*\n|\n```\s*$', '', v.strip())
    return out


def problems(p, t, must):
    """What makes a draft unusable before anyone looks at it."""
    bad = [f'part {k} is missing' for k in PARTS if not p.get(k)]
    if bad: return bad
    body = p['BODY']; used = {m.group(1) for m in TOK.finditer(body + p['JS'] + p['CSS'])}
    bad += [f'unknown token {{{{{k}}}}}' for k in sorted(used - set(t) - {'theme.icon'})][:8]
    miss = [k for k in must if k not in used]
    if miss: bad.append('these must be on the page and are not: ' + ', '.join('{{' + k + '}}' for k in miss[:30]))
    if 'id="rxTheme"' not in body: bad.append('the light/dark button #rxTheme is missing')
    if len(re.findall(r'<h1\b', body)) != 1: bad.append('there must be exactly one <h1>')
    for w, rx in (('<header', r'<header\b[^>]*data-sec='), ('<footer', r'<footer\b[^>]*data-sec=')):
        if not re.search(rx, body): bad.append(f'{w}> with data-sec is missing')
    if re.search(r'<script\b|<link\b|<iframe\b|<form\b|\son[a-z]+=', body): bad.append('no scripts, links, frames, forms or inline handlers in BODY')
    if re.search(r'(?i)https?://(?!fonts\.g|www\.w3\.org)', body + p['CSS'] + p['JS']): bad.append('no outside addresses: use the tokens')
    if re.search(r'\bfetch\(|XMLHttpRequest|innerHTML\s*=\s*[^;]*location|\beval\(|document\.cookie|localStorage', p['JS']): bad.append('the script may not load, store or evaluate anything')
    plain = re.sub(r'(?s)<svg.*?</svg>', ' ', body); plain = re.sub(r'(?s)<!--.*?-->', ' ', plain); typed = []
    for x in re.split(r'<[^>]+>', plain):
        x = H.unescape(TOK.sub(' ', x)).strip()
        if x and (not OK_WORDS.match(x) or re.search(r'\d{3,}|%|\$', x)): typed.append(x[:80])
    if typed: bad.append('words were typed instead of placed by token (only labels of up to 3 words are allowed): ' + ' | '.join(typed[:6]))
    if not re.match(r'https://fonts\.googleapis\.com/css2\?', p['FONTS'].split()[0] if p['FONTS'].split() else ''): bad.append('FONTS must be one Google Fonts css2 address')
    return bad


def fill(p, t):
    def sub(m, raw=False):
        k = m.group(1); v = THEME_ICON if k == 'theme.icon' else t.get(k, '')
        if m.group(2):
            w = v.split(); a = int(m.group(2)); b = (int(m.group(4)) if m.group(4) else len(w)) if m.group(3) else a; v = ' '.join(w[a - 1:b])
        return v if raw or k in ('theme.icon', 'rating.stars') else e(v)
    return {'BODY': TOK.sub(sub, p['BODY']), 'CSS': TOK.sub(lambda m: sub(m, True), p['CSS']), 'JS': TOK.sub(lambda m: json.dumps(sub(m, True))[1:-1], p['JS'])}


def page(p, t, head, theme_js, switch_js, tracker, sid, origins):
    f = fill(p, t); body = f['BODY']
    # where each picture came from, for the checker
    body = re.sub(r'<img\b([^>]*?)\ssrc="([^"]+)"', lambda m: f'<img{m.group(1)} src="{m.group(2)}"' + (f' data-orig="{e(origins[H.unescape(m.group(2))])}"' if H.unescape(m.group(2)) in origins else ''), body)
    opens = 'dark' if 'dark' in p['OPENS'].lower() else 'light'
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' + head
            + f'<script>{theme_js % opens}</script><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{e(p["FONTS"].split()[0].replace("&amp;", "&"))}">'
            + '<style>\n*,*::before,*::after{box-sizing:border-box}img{max-width:100%}\n' + f['CSS'].replace('</', '<\\/') + '</style></head><body>' + body
            + f'<script>try{{{chr(10)}(function(){{{f["JS"].replace("</", "<" + chr(92) + "/")}{chr(10)}}})()}}catch(err){{document.documentElement.classList.remove("js");console.error(err)}}</script>'
            + f'<script>{switch_js}</script><script data-site="{e(sid)}">{tracker}</script></body></html>')


def look(html_text, out, count=False):
    """What a visitor sees: the first screen, then the page scrolled with a wheel, on a computer and a phone. -> [jpeg], [script errors]"""
    from playwright.sync_api import sync_playwright
    f = os.path.join(out, 'draft.html'); open(f, 'w', encoding='utf-8').write(html_text); errs = []; pics = []; pcs = 0
    with sync_playwright() as p:
        exe = '/usr/bin/google-chrome'; b = p.chromium.launch(**({'executable_path': exe} if os.path.exists(exe) else {}), args=['--no-sandbox'])
        for kind, vp, most in (('pc', (1440, 900), 25), ('ph', (390, 844), 20)):
            c = b.new_context(viewport={'width': vp[0], 'height': vp[1]}, user_agent='HeadlessChrome radix', is_mobile=kind == 'ph', has_touch=kind == 'ph'); g = c.new_page()
            g.on('pageerror', lambda x: errs.append(str(x)[:200])); g.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' and 'Failed to load' not in m.text else None)
            g.goto('file://' + f, wait_until='load', timeout=60000); g.wait_for_timeout(2600); g.evaluate("()=>{const d=document.querySelector('[data-rx-disclosure]');if(d)d.remove()}")
            tot = g.evaluate('document.documentElement.scrollHeight'); stride = max(vp[1] * .8, tot / most); fr = []
            for n in range(most + 1):
                q = os.path.join(out, f'{kind}{n:02d}.jpg'); g.screenshot(path=q, type='jpeg', quality=80); fr.append({'y': int(g.evaluate('scrollY')), 'file': q})
                if g.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-3'): break
                for _ in range(8): g.evaluate(f'scrollBy({{top:{stride / 8},behavior:"instant"}})'); g.wait_for_timeout(45)
                g.wait_for_timeout(750)
            if kind == 'pc':
                pics.append(open(fr[0]['file'], 'rb').read())
                for k in range(1, len(fr), 6): pics.append(REC.sheet(fr[k:k + 6], 3, 640))
            else:
                for k in range(0, len(fr), 10): pics.append(REC.sheet(fr[k:k + 10], 5, 300))
            c.close(); pcs = pcs if kind == 'ph' else len(pics)
        b.close()
    errs = list(dict.fromkeys(errs))[:6]
    return (pics, errs, pcs) if count else (pics, errs)


def apply(p, edits):
    p = dict(p); missed = 0
    for x in edits or []:
        k = x.get('part')
        if k not in ('CSS', 'BODY', 'JS', 'FONTS', 'OPENS'): missed += 1; continue
        if x.get('append'): p[k] += '\n' + x['append']; continue
        if x.get('find') and p[k].count(x['find']) == 1: p[k] = p[k].replace(x['find'], x.get('replace') or '')
        elif k in ('FONTS', 'OPENS') and x.get('replace'): p[k] = x['replace']
        else: missed += 1
    return p, missed


def photo_sheet(imgs):
    from PIL import Image, ImageDraw, ImageFont
    W = 380; cols = 4; o = Image.new('RGB', (cols * W, (len(imgs) + cols - 1) // cols * 300), 'white'); d = ImageDraw.Draw(o)
    for n, i in enumerate(imgs):
        im = Image.open(io.BytesIO(i['data'])).convert('RGB'); im.thumbnail((W - 8, 268)); x, y = n % cols * W + 4, n // cols * 300; o.paste(im, (x, y + 28)); d.text((x + 2, y + 4), f'img.{n + 1}', fill='black', font=ImageFont.load_default(18))
    b = io.BytesIO(); o.save(b, 'JPEG', quality=84); return b.getvalue()


def write(make_page, t, must, imgs, logo_note, bp, order, biz, x, name, layers, machine, draft=None, told=None, other='', rounds=3, say=print):
    """-> (page html, parts, info). make_page(parts) builds the full page; machine(html) returns what the automatic inspector finds."""
    info = {'models': [], 'rounds': []}; lst = listing(t, must, imgs, logo_note); refpics = bp['frames'][:9]
    color = '\n'.join(filter(None, [f"This business's own color, for highlights and buttons instead of the reference's: {x['accent']} ({(x.get('adapt_why') or {}).get('colors', '')})" if x.get('accent') else '',
                                    f"For large dark or colored areas: {x['deep']}" if x.get('deep') else '', ('The studio owner does not want these parts of this reference; solve them in another way: ' + ', '.join(x['leave_out'])) if x.get('leave_out') else '', 'Keep the reference\'s color rhythm (where it is light, dark, loud or quiet), in this business\'s colors.']))
    if draft: p = draft
    else:
        ask = WRITE.format(nref=len(refpics), order=order, blueprint=bp['text'], biz=biz, why=x.get('why') or '', color=color, listing=lst, rules=RULES, photos=f', with its photos in picture {len(refpics) + 1}' if imgs else '',
                           others=other, layers=', '.join(f'"{k}" ({v})' for k, v in layers.items()))
        pics = refpics + ([photo_sheet(imgs)] if imgs else []); note = ''; p = None
        for n in range(3):
            text, i = ai.ask_text(ask + note, pics, valid=lambda s: None if all(f'==={k}===' in s for k in PARTS[:5]) else 'the page came back incomplete'); info['models'].append(i['model']); p = split(text); p.setdefault('SOURCES', '{}'); bad = problems(p, t, must); say(f'draft {n + 1}: {len(text)} characters by {i["model"]} in {i["seconds"]}s, {bad or "usable"}')
            if not bad: break
            if n < 2 and len(bad) <= 4:      # small slips: have them corrected instead of writing it all again
                p2 = mend(p, bad, lst); bad2 = problems(p2, t, must) if p2 else bad
                if p2 and not bad2: p = p2; bad = []; break
                if p2 and len(bad2) < len(bad): p, bad = p2, bad2
            note = '\n\nYour last draft could not be used: ' + '; '.join(bad) + '. Write the full page again without these faults.'
        if bad: raise RuntimeError('the page could not be written properly: ' + '; '.join(bad)[:300])
    best = None; tmp = tempfile.mkdtemp(prefix='draft-'); say('looking at drafts in ' + tmp)
    for n in range(rounds):
        html_text = make_page(p); shots, errs = look(html_text, tmp); found = list(told or []) + [f'script error: {x_}' for x_ in errs] + machine(html_text); told = None
        code = '\n'.join(f'==={k}===\n{p[k]}' for k in PARTS[:5]); sig = bp['text'][bp['text'].find('SIGNATURE'):][:6500]; pics = refpics[:6] + shots[:10]
        a, i = ai.ask_json(REVIEW.format(nref=len(refpics[:6]), order=order, name=name, sig=sig, found='\n'.join('- ' + str(f)[:260] for f in found[:16]) or 'none', rules=RULES + '\n\nTOKENS\n' + lst, code=code), pics,
                           valid=lambda d: isinstance(d.get('edits'), list) and isinstance(d.get('likeness'), (int, float)) and isinstance(d.get('quality'), (int, float)), timeout=900, best=True)
        score = a['likeness'] + a['quality'] - 1.5 * min(4, len(found)); info['rounds'].append({'likeness': a['likeness'], 'quality': a['quality'], 'machine': len(found), 'faults': a.get('faults', [])[:6], 'model': i['model']})
        say(f'look {n + 1}: likeness {a["likeness"]}, quality {a["quality"]}, machine found {len(found)}: {found[:4]} | {a.get("faults", [])[:4]}')
        if best is None or score > best[0]: best = (score, p, html_text, found)
        if not a['edits'] or (a['likeness'] >= 8.5 and a['quality'] >= 8.5 and not found): break
        q, missed = apply(p, a['edits']); bad = problems(q, t, must)
        if bad: q2 = mend(q, bad, lst); bad = problems(q2, t, must) if q2 else bad; q = q2 or q
        if bad: say(f'  corrections left faults and were dropped: {bad[:3]}'); break
        say(f'  {len(a["edits"]) - missed} corrections made, {missed} did not fit'); p = q
    else:
        html_text = make_page(p); found = machine(html_text)      # the last corrections, not looked at yet, count only when they did not make it worse
        if len(found) <= len(best[3]): best = (best[0] + .1, p, html_text, found)
    info['left'] = best[3]; return best[2], best[1], info


def mend(p, bad, lst):
    try:
        a, _ = ai.ask_json('This page code has faults that keep it from being used:\n' + '\n'.join('- ' + b for b in bad) + '\n\nCorrect only these, keeping the design. Give edits: "find" must be copied exactly from the code and occur exactly once in that part.\n' + RULES + '\n\nTOKENS\n' + lst +
                           '\n\nJSON shape: {"edits": [{"part": "BODY", "find": "...", "replace": "..."}, {"part": "CSS", "append": "..."}]}\n\nTHE CODE\n' + '\n'.join(f'==={k}===\n{p[k]}' for k in PARTS[:5]), valid=lambda d: isinstance(d.get('edits'), list), timeout=600, best=True)
        return apply(p, a['edits'])[0]
    except Exception: return None
