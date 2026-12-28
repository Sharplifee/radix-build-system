#!/usr/bin/env python3
"""The redesign itself (Connor, Dec 28 2026). One business at a time, never a formula:
 1. material(): everything on the business's current site or page, word for word, in its own context, with every picture and the real logo.
 2. direct():   a creative director studies the business, its brand and the chosen reference and decides the idea, the pages, where everything goes and how the logo lives in it.
 3. write():    a designer builds exactly that, from scratch. Words, pictures and links go in by token, so nothing can be reworded or invented.
 4. critique(): someone who has not seen the code looks at the result like a hard-to-please art director; the designer fixes it; again until it is truly good.
No layout, button, section or phrase is prescribed here. What a page needs is decided for that business."""
import concurrent.futures, html as H, io, json, os, re, sys, tempfile, urllib.error, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
from rolodex import ai
from design import record as REC
e = lambda s: H.escape(str(s if s is not None else ''), quote=True)
PARTS = ('FONTS', 'OPENS', 'CSS', 'BODY', 'JS', 'SOURCES')
JUNK = re.compile(r'(?i)^(skip to (main )?content|menu|close|open|search|toggle navigation|previous|next|submit|loading.*|copyright.*|©.*|all rights reserved.*|powered by.*|.*(uses|use) cookies.*|accept( all)?|decline|add to cart|quantity|sold out|sale|regular price|unit price.*|log ?in|cart|your cart is empty|share|tweet|pin it|read more|learn more|view all|\\W*)$')


# ---------- 1. everything they have ----------
def dead_links(urls):
    """Links on their current site that lead nowhere any more are not carried over."""
    def one(u):
        try: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36'}), timeout=12).close()
        except urllib.error.HTTPError as ex: return u if ex.code in (404, 410) else None
        except urllib.error.URLError as ex: return u if 'Name or service' in str(ex) or 'nodename' in str(ex) else None
        except Exception: return None
    with concurrent.futures.ThreadPoolExecutor(12) as ex: return {x for x in ex.map(one, list(urls)[:90]) if x}


def material(F, orig, brand, extra):
    """-> {'text': the numbered outline a designer reads, 't': {token: value}, 'links': .., 'imgs': [...], 'need': [tokens that carry real content], 'order': {n: (kind, text)}}"""
    from reader.original import outline
    from copy_writer import no_emoji      # their words stay; the little pictures strewn between them go
    t, need, order, imgs, out = {}, [], {}, [], []; n = 0; pic = {}
    def text(kind, s, href='', keep=True):
        nonlocal n
        s = no_emoji(s)
        if not s: return ''
        n += 1; t[f't{n}'] = s; order[n] = (kind, s)
        if keep and len(s) > 2 and not JUNK.match(s): need.append(n)
        return f'{kind} {{{{t{n}}}}}: {s}'
    def image(src, alt, w, h, where, stored=None):
        k = stored or re.sub(r'[?#].*$', '', src)
        if k not in pic and len(imgs) < 96: imgs.append({'id': len(imgs) + 1, 'src': src, 'stored': stored, 'alt': alt or '', 'where': where}); pic[k] = len(imgs)
        return pic.get(k)
    links = {}; host = urllib.parse.urlparse(orig.get('start') or '').netloc.replace('www.', '')
    gone = dead_links({b['href'] for p in orig.get('pages') or [] for b in p['blocks'] if str(b.get('href')).startswith('http') and not (host and host in urllib.parse.urlparse(b['href']).netloc)})
    def link(label, href):
        href = (href or '').strip()
        if not href.startswith('http') or len(links) >= 70 or href in gone: return ''
        for k, (l, u) in links.items():
            if u == href: return k
        k = f'link{len(links) + 1}'; links[k] = (label, href); return k
    for p, bl in outline(orig):
        path = re.sub(r'https?://[^/]+', '', p['url']) or '/'; rows = []; article = len(bl) > 60 and re.search(r'-\w+-\w+-\w+-', path)
        for b in bl:
            if b['k'] == 'img':
                i = image(b['big'], b.get('alt'), b['nw'], b['nh'], path) if max(b['w'], b['nw']) >= 60 else None
                if i: rows.append(f'  [picture {{{{i{i}}}}}' + (f' "{b["alt"][:70]}"' if b.get('alt') else '') + ']')
            else:
                r = text(b['k'], b['t'], keep=b.get('in') not in ('nav', 'header') and b['k'] not in ('link', 'a', 'button', 'label') and not article)
                if not r: continue
                r = '  ' + r
                h = b.get('href') or ''; own = host and host in urllib.parse.urlparse(h).netloc
                if h and (not own or re.search(r'(?i)/products?/|cart|checkout|login|portal|book|schedul|apply|form', h)) and (k := link(b['t'][:60], h)): r += f'   -> {{{{{k}}}}}'
                elif h and own: r += '   -> their page ' + (re.sub(r'https?://[^/]+', '', h)[:60] or '/')
                rows.append(r)
        if rows: out.append(f'\n=== THEIR PAGE {path}  "{p["title"][:80]}"\n' + '\n'.join(rows))
    if not orig.get('pages'):      # no website: their social pages and listing are the original
        import copy_writer as CW
        L, where, offers = CW.lines(F, full=True); last = None
        for i, x in enumerate(L):
            if where[i] != last: out.append(f'\n=== {where[i]}'); last = where[i]
            out.append('  ' + text('line', x, keep=where[i] in ('OFFER', 'about them')) + (f'   price {offers[i]["price"]}' if (offers.get(i) or {}).get('price') else ''))
        for i in F.get('images') or []: image(i.get('src') or '', i.get('alt'), i.get('w'), i.get('h'), 'their posts', i.get('stored'))
    else:
        known = ' '.join(x for _, x in order.values()).lower(); rows = [text('offer', x['name'] + (f' {x["price"]}' if x.get('price') and x['price'] not in x['name'] else '')) for x in F.get('services') or [] if x.get('price') and x['name'].lower() not in known]
        if rows: out.append('\n=== ALSO ON OFFER THERE\n  ' + '\n  '.join(rows))
        for u in F.get('background_images') or []: image(u, 'background on their site', 0, 0, 'background')
    facts = {'name': extra['name'], 'phone': extra.get('phone'), 'phone.link': extra.get('phone_link'), 'email': extra.get('email'), 'email.link': extra.get('email') and 'mailto:' + extra['email'], 'address': extra.get('address'), 'map.link': extra.get('map'), 'city': extra.get('city'),
             'rating': extra.get('rating'), 'rating.count': extra.get('nrev'), 'rating.stars': extra.get('stars'), 'credit': 'Site preview by Williams & Co\u2122'}
    for k, v in facts.items():
        if v: t[k] = str(v)
    for i, (d, x) in enumerate(extra['hours'], 1): t[f'hours{i}.day'], t[f'hours{i}.time'] = d, x
    for i, (nm, u) in enumerate(extra['social'], 1): t[f'social{i}'], t[f'social{i}.link'] = nm, u
    for k, (l, u) in links.items(): t[k] = u
    txt = '\n'.join(out)
    theirs = re.sub(r'\W+', ' ', re.sub(r'\\[nrtu"]', ' ', json.dumps([orig, F], ensure_ascii=False, default=str))).lower()      # everything they ever wrote, for telling their words from added ones
    return {'theirs': theirs, 'text': txt[:95000], 't': t, 'links': links, 'imgs': imgs, 'need': [k for k in need if f'{{{{t{k}}}}}' in txt[:95000]], 'order': order}


def load_pictures(M):
    """Every picture at its best size, duplicates and dead ones left out."""
    from PIL import Image
    from build import prepare_image, ahash
    from reader.original import _st, _g
    def one(i):
        try:
            b = _st(i['stored']) if i.get('stored') else _g(i['src']); im = Image.open(io.BytesIO(b)); im.load()
            if im.mode in ('P', 'LA', 'PA'): im = im.convert('RGBA')
            alpha = im.mode == 'RGBA' and im.getextrema()[3][0] < 200
            if alpha:
                if max(im.size) > 1600: im.thumbnail((1600, 1600))
                o = io.BytesIO(); im.save(o, 'WEBP', quality=88); d, w, h = o.getvalue(), *im.size
            else: d, w, h = prepare_image(b, 2200)
            if not d or min(w, h) < 50 or max(w, h) < 110: return None
            return {**i, 'data': d, 'w': w, 'h': h, 'cut': alpha, 'ah': ahash(d)}
        except Exception: return None
    with concurrent.futures.ThreadPoolExecutor(6) as ex: got = [x for x in ex.map(one, M['imgs']) if x]
    keep = []; M['same'] = {}
    for x in got:
        twin = next((y for y in keep if abs(x['w'] / x['h'] - y['w'] / y['h']) < .04 and bin(x['ah'] ^ y['ah']).count('1') <= 3), None)
        if twin:
            M['same'][x['id']] = twin['id']
            if x['w'] > twin['w'] * 1.15: twin.update({k: x[k] for k in ('data', 'w', 'h', 'src', 'stored')})
        else: keep.append(x)
    M['imgs'] = keep; return M


def picture_sheets(imgs, per=40):
    from PIL import Image, ImageDraw, ImageFont
    out = []
    for k in range(0, len(imgs), per):
        g = imgs[k:k + per]; W = 236; o = Image.new('RGB', (8 * W, (len(g) + 7) // 8 * 236), '#8a8a8a'); d = ImageDraw.Draw(o)
        for n, i in enumerate(g):
            im = Image.open(io.BytesIO(i['data'])).convert('RGBA'); im.thumbnail((W - 8, 206)); x, y = n % 8 * W + 4, n // 8 * 236; o.paste(im, (x, y + 24), im); d.text((x, y + 3), f'i{i["id"]}  {i["w"]}x{i["h"]}' + (' cut-out' if i['cut'] else ''), fill='white', font=ImageFont.load_default(15))
        b = io.BytesIO(); o.save(b, 'JPEG', quality=80); out.append(b.getvalue())
    return out


def fact_list(M, brand):
    t = M['t']; L = [f'{{{{{k}}}}} = {t[k]}' for k in ('name', 'phone', 'email', 'address', 'city', 'rating', 'rating.count') if k in t]
    L += [f'{{{{{k}}}}} = {v}' for k, v in t.items() if re.match(r'hours\d+\.|social\d+$', k)]
    L.append('For href: ' + ', '.join('{{' + k + '}}' for k in t if k.endswith('.link')))
    if 'rating.stars' in t: L.append('{{rating.stars}} = a ready drawing of their Google stars (class rx-stars, set its width; colors via .rx-stars .on/.off fill)')
    L.append('{{credit}} = Site preview by Williams & Co\u2122 (small, in the footer, required)')
    if M['links']: L.append('LINKS OUT, for href (things that live elsewhere: booking, login, shop, videos, articles, documents):\n  ' + '\n  '.join(f'{{{{{k}}}}} "{l}" {u[:110]}' for k, (l, u) in M['links'].items()))
    if brand.get('names'): L.append('THEIR LOGO, for img src, all on a clear background: ' + ', '.join(f'{{{{{n}}}}} {brand["size"][n][0]}x{brand["size"][n][1]}' for n in brand['names']) + f'. It spells "{(brand["logo"] or {}).get("spells")}".')
    else: L.append('No usable logo was found: set their name in type with real care. Never draw a symbol for them.')
    return '\n'.join(L)


# ---------- 2. the creative direction ----------
TASTE = '''What usually makes work look cheap. These are warnings from an experienced eye, not a checklist: when the reference does one of the matters of style below beautifully and it suits this business, use it with intent. Three are never fine: a logo sitting in a box, the same call to act over and over, and real content of theirs gone missing.
- a page that could belong to any business in the trade; sections that exist because websites have them
- the same call button or phone number again and again. One clear way to act where a visitor is ready for it, in the words and with the action this business really uses (shop, book, log in, visit, read, call), and quiet links elsewhere
- the logo sitting in a box, pill or patch, or shrunk into a corner as an afterthought; a logo that clashes with what surrounds it
- clip-art, drawn objects, icon rows, emoji-like symbols, fake seals, decorative blobs, glows and particles standing in for real pictures and real substance; toy buttons and gimmicks
- a tiny capital-letter label above every heading; everything in cards; everything rounded; running strips of slogans; text squeezed small to look refined
- a borrowed color mood that is not theirs; type that has nothing to do with who they are
- soft, badly cropped or repeated photos, heads cut off, photos of the wrong thing beside a text
- lost content: a real service, person, story, price, answer or product of theirs that is no longer there'''

DIRECT = '''You are the creative director of a small studio known for sites owners fall in love with. You are redesigning the online home of {name}, and you treat it as the only job on your desk.

THE PICTURES, in order: {order}

THE BUSINESS
{biz}

THEIR BRAND
{brand}

THE REFERENCE the studio owner picked for its design (its design is the standard and the starting point for the look and behavior; its words, brand and pictures are not used). Why this one: {why}
{blueprint}

EVERYTHING THEY HAVE, word for word, by page and in order. Each piece has a token.
{material}

FACTS
{facts}
{others}

Think it through as a person would: who comes here and why, what this owner is proud of, what is strong and weak now, what their logo, colors and pictures suggest, and which of the reference's ideas make THIS business better, which do not suit it, and how each changes to become theirs. The result has to be recognizably them at first glance, recognizably of the reference's quality and character, and clearly better than what they have.
{taste}

Write the direction the designer will build from, in plain text, tight and concrete (about 900 to 1300 words, more only when there are many pages):
IDEA: the one idea that makes this site theirs and nobody else's, in two or three sentences.
LOOK: exact colors by role, starting from their real brand colors (hex); type (real Google Fonts) that belongs with their logo; picture treatment; the rhythm of light and dark. Say where the reference leads and where the brand leads.
LOGO: which version goes where, at what size, on what ground, and how it becomes part of the composition instead of being placed on it.
FROM THE REFERENCE: the five to eight moves carried over, each with how it is re-thought with this business's own material.
PAGES: every page of the new site, first "home". Keep the pages their visitors know where they earn it, merge thin ones. For each page: its address word, its sections in order, and for each section what it says and shows with the exact tokens and pictures, its composition, and what moves or can be used. All real content has a place; long texts can sit on their own page or open on demand, never cut or reworded.
ACTIONS: what visitors can do, where and with which exact link and wording.
LEAVE OUT: tokens (ranges allowed, like t12-t19) of leftovers only: menus, repeats, expired notices, boilerplate, search-engine filler that says the same thing again; one reason per group.
PHONE: what changes.'''

BUILD = '''You are the designer and front-end developer who builds this. You are among the best working today, and this goes to the owner of {name} with your name on it. Build the whole site, every page in the direction below, to the last detail.

THE PICTURES, in order: {order}

THE DIRECTION
{direction}

THE REFERENCE'S BLUEPRINT (how its design is built)
{blueprint}

THEIR MATERIAL, word for word, with tokens
{material}

FACTS
{facts}

{taste}

HOW IT FITS TOGETHER
Words: never type their words; place them: <h1>{{{{t12}}}}</h1>. {{{{t12:1-4}}}} is words 1 to 4 of it and {{{{t12:5-}}}} the rest, for splitting a line. {{{{flow t40-t58}}}} sets a run of their text as headings, paragraphs and lists in their order (class "flow", style it well): made for bios, answers, articles, policies. You may type only short interface words (up to 4: Menu, Close, Back, Our work, Next). No slogans, claims or numbers of your own.
Pictures: <img src="{{{{i7}}}}" alt="...">; also usable in CSS as url({{{{i7}}}}). Give each a sensible size for its real pixels: never larger on a computer than it is, never past 0.7 of it on a phone. Set object-position so faces and subjects stay whole.
Pages: put <header> first, then one <main data-view="home"> and one <main data-view="address-word"> for each further page, then <footer>. Links between them are href="#/address-word", home is href="#/home"; in-page links are href="#some-id". The frame shows one page at a time, sets the title from data-title, scrolls to the top, and fires the event "rx:view" on document (detail.view) so your script can start that page. Mark up sections as <section>. One <h1> per page.
Light and dark: colors are CSS variables on html[data-theme="light"] and html[data-theme="dark"], body background included, both complete and readable, with the right logo version in each (show one, hide the other). The page opens in the look of the direction. Put <button id="rxTheme" type="button" aria-label="Switch light and dark">{{{{theme.icon}}}}</button> somewhere quiet, such as the footer, visible without opening anything.
Craft: plain HTML, CSS and JavaScript, no libraries or outside files except Google Fonts. Scroll effects use position: sticky and transforms driven by one requestAnimationFrame loop, never taking over the wheel; anything that appears on scroll is hidden only under html.js and always arrives; prefers-reduced-motion shows everything. A header that stays on screen has its own solid ground, or hides while reading; words never slide visibly under a logo or menu. Emptiness is composed: no screen on the way down is mostly blank without a reason one can see. Nothing overlaps or is cut by accident, nothing scrolls sideways but what is meant to, text over pictures has a real ground. Body text is comfortable to read (16px or more), small text 13px or more. The phone version (390px) is designed, not shrunk. No form fields (the preview cannot send anything: link to their own live form, email or phone), cookie bars or chat bubbles. Do not add translations or captions of your own.

Answer with exactly these parts and nothing else, no code fences:
===FONTS===
one https://fonts.googleapis.com/css2?... address with every family and weight used
===OPENS===
light or dark
===CSS===
===BODY===
everything inside <body>, without scripts
===JS===
===SOURCES===
JSON: for each of {layers}: one plain sentence saying what was taken from the reference for it and how it became this business's own'''

CRITIC = '''You are the most demanding art director in the business, brought in to judge a redesign before the owner of {name} sees it. You did not make it and owe nobody kindness. You judge only what is on the screen.
THE PICTURES, in order: {order}

THE BUSINESS
{biz}

THE DIRECTION IT WAS MEANT TO FOLLOW (short)
{direction}

WHAT THE STUDIO REFUSES
{taste}

{found}
Look at every screen, computer and phone, slowly. Put the redesign beside their current site and beside the reference. Then answer honestly:
- Would this owner recognize their business at once: logo, colors, pictures, people, tone? Is the logo a natural part of the design, clean and at ease on its ground, everywhere it appears?
- Would the person who picked the reference see its quality, composition and behavior here, or a watered-down version?
- Does it look expensive or cheap? Where exactly does it look like a template, a gimmick or a machine's work?
- Is the type set well: size, weight, line breaks, spacing, alignment? Is the space used on purpose? Any dead, empty, crowded or broken screen? Anything clumsy on the phone?
- Do pictures show what the words beside them say, sharp and well cropped?
- Is their real content all there and easy to find? Are the calls to act right for this business, and few?
Not yours to judge: the small studio credit, the line "How this preview is measured" and the light/dark switch in the footer belong to the studio. All words are the business's own and may not be corrected or rewritten, so when one reads badly, ask for another of their lines instead or for less prominence; the site can only use pictures and facts they have published, so never hold a missing portrait, photo, price or detail against it unless you can see it exists; short buttons and menu words are the designer's.
Scores: 10 = you would put it in the studio's portfolio; 8 = proud to show the owner; 6 = competent but ordinary; 4 = looks cheap. Do not be generous.
JSON shape: {{"brand": 0-10, "reference": 0-10, "craft": 0-10, "content": 0-10, "looks_cheap": ["what and where, if anything"], "fix": [{{"level": "blocker" or "refine", "where": "page and place", "what": "what is wrong", "do": "exactly what to do instead"}}] (worst first, up to 14), "better_than_now": true|false (clearly better than what they have today), "show_owner": true|false}}
A "blocker" is something an ordinary owner or customer would see as broken, wrong or embarrassing: things colliding, cut off or unreadable; a blank or half-finished screen; the logo boxed, wrong, blurred or missing; clip-art or gimmicks; the same photo repeated side by side, or a clearly soft, wrong or badly cropped one in a leading place; a main service, page or person of theirs missing; a link or button that misleads. Everything else, however much you would like it better, is "refine". Name a blocker only when you can see it.'''

FIX = '''You built this site for {name}. An art director has judged it. Make it right: fix causes, not symptoms, and rebuild whole sections when that is what it takes. Do not add decoration to hide a weak idea.
THE PICTURES, in order: {order}

THE ART DIRECTOR
{notes}
{found}

THE DIRECTION
{direction}

{taste}

THEIR MATERIAL
{material}

FACTS
{facts}

Same rules as before: their words, pictures and links only by token ({{{{t12}}}}, {{{{t12:1-4}}}}, {{{{flow t40-t58}}}}, {{{{i7}}}}, {{{{link3}}}}), typed words only as short interface labels, pages as <main data-view="...">.
Answer with edits. Each "find" is copied exactly from the code and occurs exactly once in that part; "replace" takes its place. {{"part": "CSS", "append": "..."}} adds styles at the end; {{"part": "BODY", "view": "who-we-are", "replace": "..."}} replaces everything inside that page.
JSON shape: {{"edits": [{{"part": "BODY", "find": "...", "replace": "..."}}]}}

THE CODE
{code}'''

THEME_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>'
TOK = re.compile(r'\{\{\s*([a-z][a-z0-9.-]*)\s*(?::\s*(\d+)\s*(-)?\s*(\d+)?)?\s*\}\}')
FLOW = re.compile(r'\{\{\s*flow\s+((?:t\d+\s*(?:-\s*t\d+)?\s*,?\s*)+)\}\}')
OK_WORDS = re.compile(r"^[\s\W\d]*(?:[^\W\d_'\u2019]+(?:['\u2019][^\W\d_]+)?[\s\W\d]*){0,6}$")
ROUTER = """(function(){var V=[].slice.call(document.querySelectorAll('[data-view]')),T=document.title;document.documentElement.classList.add('js');
function show(n,to){var v=V.filter(function(x){return x.getAttribute('data-view')===n})[0]||V[0];if(!v)return;V.forEach(function(x){x.hidden=x!==v});n=v.getAttribute('data-view');document.documentElement.setAttribute('data-page',n);document.title=(v!==V[0]&&v.getAttribute('data-title')?v.getAttribute('data-title')+' | ':'')+T;
document.querySelectorAll('a[href^="#/"]').forEach(function(a){if(a.getAttribute('href')==='#/'+n)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
if(to)to.scrollIntoView();else window.scrollTo(0,0);document.dispatchEvent(new CustomEvent('rx:view',{detail:{view:n}}));window.dispatchEvent(new Event('resize'));window.dispatchEvent(new Event('scroll'))}
function go(){var h=decodeURIComponent(location.hash||'');if(h.indexOf('#/')===0)return show(h.slice(2));var el=h.length>1&&document.getElementById(h.slice(1)),v=el&&el.closest('[data-view]');if(v)show(v.getAttribute('data-view'),el);else if(!h)show(V[0]&&V[0].getAttribute('data-view'))}
window.addEventListener('hashchange',go);window.__rxgo=go})();"""


def split(text):
    out = {}; bits = re.split(r'^===([A-Z]+)===\s*$', text or '', flags=re.M)
    for k, v in zip(bits[1::2], bits[2::2]): out[k] = re.sub(r'^\s*```[a-z]*\s*\n|\n```\s*$', '', v.strip())
    return out


def ranges(s):
    out = set()
    for a, b in re.findall(r't(\d+)(?:\s*(?:-|to|\u2013)\s*t?(\d+))?', s or ''): out.update(range(int(a), int(b or a) + 1) if int(b or a) - int(a) < 900 else [int(a)])
    return out


def used(p):
    src = p['BODY'] + p['JS'] + p['CSS']; return {int(m.group(1)[1:]) for m in TOK.finditer(src) if re.fullmatch(r't\d+', m.group(1))} | {n for m in FLOW.finditer(src) for n in ranges(m.group(1))}


NEUTRAL = set('''a about address after all and any appointment areas around at back before book business by call client clients close closed company contact customer customers day days directions email every facebook faq featured find follow for from front full gallery get google here hi home hours how in instagram is it latest learn list location locations map meet menu message more mon monday tue tuesday wed wednesday thu thursday fri friday sat saturday sun sunday next now of on online open opening order our out page people phone photos photo pick pictures practice preview previous products questions rating read recent recognition request reservations rest review reviews said say schedule see send service services shop show since site social staff start stop store stories story team text the their this to today top until up us view visit we welcome what where who why with work you your am pm'''.split())


def problems(p, M, brand, left_out=()):
    """What makes a draft unusable before anyone looks at it."""
    bad = [f'part {k} is missing' for k in PARTS[:5] if not p.get(k) and k != 'JS']
    if bad: return bad
    p.setdefault('JS', ''); t = M['t']; body = p['BODY']; ids = {f'i{i["id"]}' for i in M['imgs']} | {f'i{k}' for k in M['same']}; ok = set(t) | ids | set(brand.get('names') or ()) | {'theme.icon'}
    toks = {m.group(1) for m in TOK.finditer(body + p['JS'] + p['CSS'])}; wrong = sorted(toks - ok)
    if wrong: bad.append('these tokens do not exist: ' + ', '.join('{{' + k + '}}' for k in wrong[:14]))
    miss = [k for k in ('phone', 'address', 'email', 'credit') if k in t and k not in toks and not any(t[k] in t[f't{n}'] for n in used(p) if f't{n}' in t)]
    if miss: bad.append('not on the site: ' + ', '.join('{{' + k + '}}' for k in miss))
    if brand.get('names') and not toks & set(brand['names']): bad.append('their logo is nowhere on the site')
    if 'id="rxTheme"' not in body: bad.append('the button #rxTheme is missing')
    views = re.findall(r'data-view="([^"]+)"', body)
    if not views or views[0] != 'home': bad.append('there has to be a first <main data-view="home">')
    for k in ('header', 'footer'):
        if not re.search(rf'<{k}\b', body): bad.append(f'<{k}> is missing')
    dead = sorted({x for x in re.findall(r'href="#/([^"]*)"', body) if x not in views})
    if dead: bad.append('links to pages that do not exist: ' + ', '.join(dead[:8]))
    idz = set(re.findall(r'\bid="([^"]+)"', body)); dead = sorted({x for x in re.findall(r'href="#([^"/][^"]*)"', body) if x not in idz})
    if dead: bad.append('links to places that do not exist: #' + ', #'.join(dead[:8]))
    if re.search(r'<script\b|<link\b|<iframe\b|<form\b|\son[a-z]+=', body): bad.append('no scripts, links, frames, forms or inline handlers in BODY')
    out = [u for u in re.findall(r'https?://[^\s"\'()<>]+', body + p['CSS'] + p['JS']) if not re.match(r'https?://(fonts\.g|www\.w3\.org)', u)]
    if out: bad.append('no typed web addresses, use the link tokens: ' + ', '.join(out[:3]))
    if re.search(r'\bfetch\(|XMLHttpRequest|\beval\(|document\.cookie|localStorage', p['JS']): bad.append('the script may not load, store or evaluate anything')
    plain = re.sub(r'(?s)<svg.*?</svg>|<!--.*?-->', ' ', body); typed = []
    for x in re.split(r'<[^>]+>', plain):
        x = H.unescape(TOK.sub(' ', FLOW.sub(' ', x))).strip()
        if x and (not OK_WORDS.match(x) or re.search(r'\d{3,}|%|\$', x)): typed.append(x[:80])
    if typed: bad.append('words were typed instead of placed by token: ' + ' | '.join(typed[:8]))
    if re.search(r'<(input|textarea|select)\b', body): bad.append('no form fields: this preview cannot send anything. Link to their own live form or page, or to email or phone, instead')
    own = re.sub(r'\W+', ' ', ' '.join(s for _, s in M['order'].values()) + ' ' + ' '.join(str(v) for v in t.values())).lower() + ' ' + M.get('theirs', ''); extra = []
    for tag_, x in re.findall(r'<([a-z][a-z0-9]*)\b[^>]*>([^<>]+)', re.sub(r'(?s)<svg.*?</svg>|<!--.*?-->|<(a|button|nav|summary|label|footer)\b.*?</\1>', ' ', body)):
        x = H.unescape(TOK.sub(' ', FLOW.sub(' ', x))).strip(); w = re.sub(r"[^\w\s]+", ' ', x.replace("'", '').replace('\u2019', '')).lower().split(); real = [k for k in w if re.search(r'[^\W\d_]{2,}', k)]
        if len(real) < 2 or re.sub(r'\W+', ' ', x).strip().lower() in own or all(k in NEUTRAL for k in real): continue
        extra.append(x[:60])
    if extra: bad.append('words that are not theirs were added (taglines, captions, translations, reworded headings). Put their own words there, or a plain label such as Services, Reviews, Find us, or nothing: ' + ' | '.join(extra[:12]))
    mixed = [re.sub(r'<[^>]+>', '', x).strip()[:70] for x in re.findall(r'(?s)<(?:p|blockquote|li)\b[^>]*>(.*?)</(?:p|blockquote|li)>', body) if TOK.search(x) and re.search(r'[^\W\d_]{2,}', H.unescape(re.sub(r'(?s)<(a|button|svg)\b.*?</\1>|<[^>]+>', ' ', TOK.sub(' ', FLOW.sub(' ', x)))))]
    if mixed: bad.append('their sentences were changed or mixed with typed words: ' + ' | '.join(mixed[:6]))
    if not re.match(r'https://fonts\.googleapis\.com/css2\?', (p['FONTS'].split() or [''])[0]): bad.append('FONTS must be one Google Fonts css2 address')
    lost = [n for n in M['need'] if n not in used(p) and n not in left_out]; tot = sum(len(M['order'][n][1]) for n in M['need']) or 1; gone = sum(len(M['order'][n][1]) for n in lost)
    if gone / tot > .06: bad.append(f'{round(100 * gone / tot)}% of their content has no place yet. Missing: ' + '; '.join(f't{n} "{M["order"][n][1][:60]}"' for n in sorted(lost, key=lambda n: -len(M['order'][n][1]))[:26]))
    return bad


def flow(m, M):
    out, li = [], False
    for n in sorted(ranges(m.group(1))):
        if n not in M['order']: continue
        k, s = M['order'][n]
        if JUNK.match(s): continue
        if k == 'li' and not li: out.append('<ul>'); li = True
        if k != 'li' and li: out.append('</ul>'); li = False
        tag = {'h1': 'h2', 'h2': 'h2', 'h3': 'h3', 'h4': 'h4', 'h5': 'h4', 'h6': 'h4', 'li': 'li', 'blockquote': 'blockquote', 'summary': 'h3', 'dt': 'h4'}.get(k, 'p'); out.append(f'<{tag}>{e(s)}</{tag}>')
    return '<div class="flow">' + ''.join(out) + ('</ul>' if li else '') + '</div>'


def fill(p, M, url):
    """url(token) gives the public address of a picture or logo."""
    t = M['t']
    def sub(m, raw=False):
        k = m.group(1)
        if k == 'theme.icon': return THEME_ICON
        if re.fullmatch(r'i\d+', k) or k.startswith(('logo', 'symbol')): return url(k)
        v = t.get(k, '')
        if m.group(2):
            w = v.split(); a = int(m.group(2)); b = (int(m.group(4)) if m.group(4) else len(w)) if m.group(3) else a; v = ' '.join(w[a - 1:b])
        return v if raw or k == 'rating.stars' else e(v)
    return {'BODY': TOK.sub(sub, FLOW.sub(lambda m: flow(m, M), p['BODY'])), 'CSS': TOK.sub(lambda m: sub(m, True), p['CSS']), 'JS': TOK.sub(lambda m: json.dumps(sub(m, True))[1:-1], p['JS'])}


def tag(body):
    """The markers the tracker and the inspector need, so the designer never has to think about them."""
    slug = lambda s: re.sub(r'[^a-z0-9]+', '-', H.unescape(re.sub(r'<[^>]+>', '', s)).lower()).strip('-')[:28] or 'x'; n = [0]
    def sec(m):
        if 'data-sec=' in m.group(0): return m.group(0)
        if m.group(1) != 'section': return f'<{m.group(1)} data-sec="{m.group(1)}"{m.group(2) or ""}>'
        n[0] += 1; c = re.search(r'\b(?:id|class)="([\w-]+)', m.group(2) or ''); return f'<{m.group(1)} data-sec="{(slug(c.group(1)) if c else m.group(1)) + (str(n[0]) if m.group(1) == "section" else "")}"{m.group(2) or ""}>'
    body = re.sub(r'<(section|header|footer)\b([^>]*)>', sec, body)
    def act(m):
        a = m.group(2)
        if 'data-track=' in a: return m.group(0)
        h = (re.search(r'href="([^"]*)"', a) or [None, ''])[1]; kind = 'phone' if h.startswith('tel:') else 'email' if h.startswith('mailto:') else 'theme-switch' if 'rxTheme' in a else 'nav-' + h[2:] if h.startswith('#/') else 'nav-' + h[1:] if h.startswith('#') else ('link-' if h else 'button-') + slug(m.group(3))
        return f'<{m.group(1)} data-track="{e(kind)}"{" target=_blank rel=noopener" if h.startswith("http") and "target=" not in a else ""}{a}>{m.group(3)}</{m.group(1)}>'
    return re.sub(r'(?s)<(a|button)\b([^>]*)>(.*?)</\1>', act, body)


def page(p, M, url, head, theme_js, switch_js, tracker, sid, origins):
    f = fill(p, M, url); body = tag(f['BODY'])
    body = re.sub(r'<img\b([^>]*?)\ssrc="([^"]+)"', lambda m: f'<img{m.group(1)} src="{m.group(2)}"' + (f' data-orig="{e(origins[H.unescape(m.group(2))])}"' if H.unescape(m.group(2)) in origins else ''), body)
    opens = 'dark' if 'dark' in p['OPENS'].lower() else 'light'
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' + head
            + f'<script>{theme_js % opens}</script><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{e(p["FONTS"].split()[0].replace("&amp;", "&"))}">'
            + '<style>\n*,*::before,*::after{box-sizing:border-box}img{max-width:100%}[hidden]{display:none!important}\n' + f['CSS'].replace('</', '<\\/') + '</style></head><body>' + body + f'<script>{ROUTER}</script>'
            + f'<script>try{{{chr(10)}(function(){{{f["JS"].replace("</", "<" + chr(92) + "/")}{chr(10)}}})()}}catch(err){{document.documentElement.classList.remove("js");console.error(err)}}</script><script>__rxgo()</script>'
            + f'<script>{switch_js}</script><script data-site="{e(sid)}">{tracker}</script></body></html>')


def look(html_text, out, count=False, probe=False):
    """What a visitor sees: the first screen, then the home page scrolled with a wheel, then every other page, on a computer and a phone. -> [jpeg], [faults], how many of the pictures are the computer"""
    from playwright.sync_api import sync_playwright
    f = os.path.join(out, 'draft.html'); open(f, 'w', encoding='utf-8').write(html_text); errs = []; pics = []; pcs = 0; js = open(os.path.join(ROOT, 'checker', 'probe.js')).read() if probe else ''
    with sync_playwright() as p:
        exe = '/usr/bin/google-chrome'; b = p.chromium.launch(**({'executable_path': exe} if os.path.exists(exe) else {}), args=['--no-sandbox'])
        for kind, vp, most in (('pc', (1440, 900), 25), ('ph', (390, 844), 20)):
            c = b.new_context(viewport={'width': vp[0], 'height': vp[1]}, user_agent='HeadlessChrome radix', is_mobile=kind == 'ph', has_touch=kind == 'ph'); g = c.new_page()
            g.on('pageerror', lambda x: errs.append('script error: ' + str(x)[:200])); g.on('console', lambda m: errs.append('script error: ' + m.text[:200]) if m.type == 'error' and 'Failed to load' not in m.text else None)
            g.goto('file://' + f, wait_until='load', timeout=60000); g.wait_for_timeout(2600); g.evaluate("()=>{const d=document.querySelector('[data-rx-disclosure]');if(d)d.remove()}")
            def roll(name, most):
                tot = g.evaluate('document.documentElement.scrollHeight'); stride = max(vp[1] * .8, tot / most); fr = []
                for n in range(most + 1):
                    q = os.path.join(out, f'{kind}-{name}-{n:02d}.jpg'); g.screenshot(path=q, type='jpeg', quality=80); fr.append({'y': int(g.evaluate('scrollY')), 'file': q, 'name': name})
                    if g.evaluate('scrollY+innerHeight>=document.documentElement.scrollHeight-3'): break
                    for _ in range(8): g.evaluate(f'scrollBy({{top:{stride / 8},behavior:"instant"}})'); g.wait_for_timeout(45)
                    g.wait_for_timeout(700)
                if probe:
                    for flip in (0, 1):
                        L = g.evaluate(js, 'layout'); w = f'{name} page, {"computer" if kind == "pc" else "phone"}{", other theme" if flip else ""}'
                        if L['sideways'] > 1: errs.append(f'{w}: the page scrolls sideways by {L["sideways"]}px')
                        errs.extend(f'{w}: text cut off: "{x["text"]}" in {x["el"]}' for x in L['cut'][:3]); errs.extend(f'{w}: words over words: "{x["a"]}" over "{x["b"]}"' for x in L['over'][:3])
                        q = [x for x in g.evaluate(js, 'contrast')['bad'] if x['ratio'] < x['need'] * .85]
                        if q: errs.append(f'{w}: hard to read: ' + '; '.join(f'"{x["text"]}" {x["ratio"]}:1' for x in q[:4]))
                        g.evaluate("()=>{const h=document.documentElement;h.dataset.theme=h.dataset.theme==='dark'?'light':'dark'}"); g.wait_for_timeout(350)
                return fr
            fr = roll('home', most)
            if kind == 'pc':
                pics.append(open(fr[0]['file'], 'rb').read())
                for k in range(1, len(fr), 6): pics.append(REC.sheet(fr[k:k + 6], 3, 640))
            else:
                for k in range(0, len(fr), 10): pics.append(REC.sheet(fr[k:k + 10], 5, 300))
            views = g.evaluate("[...document.querySelectorAll('[data-view]')].map(v=>v.dataset.view).slice(1)"); more = []
            for v in views[:14]:
                g.evaluate('v=>{location.hash="#/"+v}', v); g.wait_for_timeout(1100); more += roll(v, 4 if kind == 'pc' else 3)
            if kind == 'pc':
                for k in range(0, min(len(more), 27), 9): pics.append(REC.sheet(more[k:k + 9], 3, 600))
            else:
                for k in range(0, min(len(more), 24), 12): pics.append(REC.sheet(more[k:k + 12], 6, 280))
            if kind == 'pc': pcs = len(pics)
            c.close()
        b.close()
    errs = list(dict.fromkeys(errs))[:24]
    return (pics, errs, pcs) if count else (pics, errs)


def apply(p, edits):
    p = dict(p); missed = 0
    for x in edits or []:
        k = x.get('part')
        if k not in ('CSS', 'BODY', 'JS', 'FONTS', 'OPENS'): missed += 1; continue
        if x.get('append'): p[k] += '\n' + x['append']; continue
        if x.get('view') and k == 'BODY':
            m = re.search(rf'(?s)(<main\b[^>]*data-view="{re.escape(x["view"])}"[^>]*>)(.*?)(</main>)', p[k])
            if m: p[k] = p[k][:m.end(1)] + re.sub(r'(?s)^\s*<main\b[^>]*>|</main>\s*$', '', x.get('replace') or '') + p[k][m.start(3):]
            else: missed += 1
            continue
        if x.get('find') and p[k].count(x['find']) == 1: p[k] = p[k].replace(x['find'], x.get('replace') or '')
        elif k in ('FONTS', 'OPENS') and x.get('replace'): p[k] = x['replace']
        else: missed += 1
    return p, missed


# ---------- the work ----------
def critique(name, biz, direction, found, before, shots, orders):
    """before: pictures of the current site and the reference. A fresh pair of eyes, never shown the code."""
    a, i = ai.ask_json(CRITIC.format(name=name, biz=biz, direction=direction[:5000], taste=TASTE, order=orders, found=('A machine also found (check them on screen, some may be on purpose):\n- ' + '\n- '.join(found[:14])) if found else ''), before + shots,
                       valid=lambda d: all(isinstance(d.get(k), (int, float)) for k in ('brand', 'reference', 'craft', 'content')) and isinstance(d.get('fix'), list) and isinstance(d.get('show_owner'), bool), timeout=600, best='top')
    return a, i


def easy(b):
    """Worth fixing and pointed out to the designer, but never a reason to lose a whole site."""
    return 'no place yet' in b or 'not theirs were added' in b


def passes(a, last=False):
    """Good enough for the owner to see: nothing broken or embarrassing, clearly them, clearly better than today. Refinements never hold a site back."""
    return (last or not [x for x in a['fix'] if x.get('level') == 'blocker']) and a.get('better_than_now') is not False and a['brand'] >= 6 and a['craft'] >= 5.5


def write(M, brand, orig, bp, bporder, biz, why, name, layers, make_page, machine, hard, other='', draft=None, told=None, rounds=4, say=print):
    """-> (page html, parts, info)"""
    info = {'models': [], 'rounds': []}; facts = fact_list(M, brand); pics_all = picture_sheets(M['imgs']); B = brand.get('read') or {}
    brand_txt = json.dumps(B, ensure_ascii=False)[:5200]; refpics = bp['frames'][:8]; sheet = [brand['sheet']] if brand.get('sheet') else []; now = (orig.get('shots') or [])[:3]
    desc = lambda g: '; '.join(f'{a} to {b} {w}' if b > a else f'{a} {w}' for a, b, w in g)
    def order(parts):
        g, n = [], 1
        for k, w in parts:
            if k: g.append((n, n + k - 1, w)); n += k
        return desc(g)
    base = [(len(now), 'their current website (home page large, then its other pages)'), (len(sheet), 'their real logo in the versions available'), (len(pics_all), 'all their pictures with numbers'), (len(refpics), f'the reference ({bporder})')]; bpics = now + sheet + pics_all + refpics
    if draft: p, direction, left = draft['parts'], draft['direction'], set(draft['left'])
    else:
        direction, i = ai.ask_text(DIRECT.format(name=name, order=order(base), biz=biz, brand=brand_txt, why=why, blueprint=bp['text'][:15000], material=M['text'], facts=facts, others=other, taste=TASTE), bpics, valid=lambda s: None if 'PAGES' in s and 'LOGO' in s and len(s) > 2500 else 'the direction is incomplete')
        info['models'].append(i['model']); say(f'direction by {i["model"]} in {i["seconds"]}s, {len(direction)} characters'); m = re.search(r'(?s)LEAVE OUT\W*(.*?)(?:\n\W*PHONE\b|$)', direction); left = ranges(m.group(1)) if m else set()
        ask = BUILD.format(name=name, order=order(base), direction=direction, blueprint=bp['text'][:15000], material=M['text'], facts=facts, taste=TASTE, layers=', '.join(f'"{k}" ({v})' for k, v in layers.items())); note = ''; bad = ['not written']
        for n in range(3):
            text, i = ai.ask_text(ask + note, bpics, valid=lambda s: None if all(f'==={k}===' in s for k in PARTS[:5]) else 'the site came back incomplete', timeout=1500); info['models'].append(i['model']); p = split(text); p.setdefault('SOURCES', '{}'); bad = problems(p, M, brand, left); say(f'draft {n + 1}: {len(text)} characters by {i["model"]} in {i["seconds"]}s, {len(re.findall("data-view=", p.get("BODY", "")))} pages, {[b[:160] for b in bad] or "usable"}')
            for k in range(2):
                if not bad or 'is missing' in bad[0]: break
                q = mend(p, bad, M, facts)
                if not q: break
                b2 = problems(q, M, brand, left)
                if len(b2) < len(bad) or len(' '.join(b2)) < len(' '.join(bad)): p, bad = q, b2; say(f'  mended, left: {[b[:120] for b in bad]}')
                else: break
            if not bad or all(easy(b) for b in bad): break
            note = '\n\nYour last draft could not be used: ' + '; '.join(bad)[:2500] + '. Write it all again without these faults.'
        if bad and not all(easy(b) for b in bad): raise RuntimeError('the site could not be written properly: ' + '; '.join(bad)[:300])
    best = None; tmp = tempfile.mkdtemp(prefix='draft-'); say('looking at drafts in ' + tmp); before = now[:2] + refpics[:5]
    for n in range(rounds):
        html_text = make_page(p); shots, errs, pcs = look(html_text, tmp, True, True); found = list(told or []) + errs + machine(html_text); told = None; found = list(dict.fromkeys(found))
        o = order([(len(now[:2]), 'their current website'), (len(refpics[:5]), 'the reference'), (pcs, 'THE REDESIGN on a computer: the first screen, then the home page while scrolling, then the other pages (each screen carries its page name)' ), (len(shots) - pcs, 'the redesign on a phone')])
        a, i = critique(name, biz, direction, found, before, shots, o); score = a['brand'] + a['reference'] + a['craft'] * 1.5 + a['content'] - .3 * min(8, len(found)) - 1.5 * len([x for x in a['fix'] if x.get('level') == 'blocker'])
        info['rounds'].append({k: a.get(k) for k in ('brand', 'reference', 'craft', 'content', 'show_owner', 'looks_cheap')} | {'machine': len(found), 'fix': [f'{x.get("level")}: {x.get("where")}: {x.get("what")}'[:200] for x in a['fix'][:8]]}); say(f'look {n + 1}: brand {a["brand"]} reference {a["reference"]} craft {a["craft"]} content {a["content"]} show owner {a["show_owner"]}, machine {len(found)} {found[:3]}\n   cheap: {a.get("looks_cheap")}\n   fix: ' + '\n        '.join(f'{x.get("level")}: {x.get("where")}: {x.get("what")}'[:220] for x in a['fix'][:8]))
        if best is None or score > best[0]: best = (score, p, html_text, found, a)
        elif score < best[0] - 2: p = best[1]      # it got worse: start again from the better one
        if n == rounds - 1 or (passes(a) and n and len(found) < 4): break      # always one round of refinement, more only while something is wrong
        notes = json.dumps({'looks_cheap': a.get('looks_cheap'), 'fix': a['fix']}, ensure_ascii=False, indent=1); code = '\n'.join(f'==={k}===\n{p[k]}' for k in PARTS[:5])
        try: r, i = ai.ask_json(FIX.format(name=name, order=o + '; the last ones: their logo versions and all their pictures', notes=notes, found=('A machine found:\n- ' + '\n- '.join(found[:20])) if found else '', direction=direction, taste=TASTE, material=M['text'], facts=facts, code=code), before[-3:] + shots + sheet + pics_all, valid=lambda d: isinstance(d.get('edits'), list) and d['edits'], timeout=1500, best='top')
        except Exception as ex: say('  could not be corrected: ' + str(ex)[:200]); break
        q, missed = apply(p, r['edits']); bad = problems(q, M, brand, left)
        if bad: q2 = mend(q, bad, M, facts); b2 = problems(q2, M, brand, left) if q2 else bad; q, bad = (q2, b2) if q2 and len(b2) <= len(bad) else (q, bad)
        if bad and not all(easy(b) for b in bad): say(f'  corrections left faults and were dropped: {[b[:160] for b in bad[:3]]}'); continue
        say(f'  {len(r["edits"]) - missed} corrections made, {missed} did not fit, by {i["model"]} in {i["seconds"]}s'); p = q
    # what can be measured is repaired on its own, so one stray rule never sinks a good site
    machine(best[2])
    for n in range(3):
        if not hard: break
        say(f'  repair {n + 1}: {[h[:140] for h in hard[:4]]}'); was = list(hard); q = mend(best[1], was[:14], M, facts)
        if not q or [b for b in problems(q, M, brand, left) if not easy(b)]: continue
        h2 = make_page(q); machine(h2)
        if len(hard) <= len(was): best = (best[0], q, h2, list(hard), best[4])
        else: machine(best[2])
    info['left'] = best[3]; info['verdict'] = {k: best[4][k] for k in ('brand', 'reference', 'craft', 'content', 'show_owner')} | {'passes': passes(best[4])}
    return best[2], best[1], {**info, 'direction': direction, 'left_out': sorted(left)}


def mend(p, bad, M, facts):
    try:
        a, _ = ai.ask_json('The code of this site has faults that keep it from being used:\n' + '\n'.join('- ' + b for b in bad) + '\n\nCorrect only these, keeping the design and doing it as well as the rest. Their words go in only by token ({{t12}}, {{t12:1-4}}, {{flow t40-t58}}), pictures {{i7}}, links {{link3}}; you may type only interface labels of up to 4 words. Content that has no place yet goes where it belongs in context, on the page about that subject.\n'
                           'Answer with edits: "find" is copied exactly from the code and occurs exactly once in that part. {"part": "CSS", "append": "..."} adds styles; {"part": "BODY", "view": "name", "replace": "..."} replaces everything inside that page.\nJSON shape: {"edits": [{"part": "BODY", "find": "...", "replace": "..."}]}\n\nTHEIR MATERIAL\n' + M['text'] + '\n\nFACTS\n' + facts + '\n\nTHE CODE\n' + '\n'.join(f'==={k}===\n{p[k]}' for k in PARTS[:5]), valid=lambda d: isinstance(d.get('edits'), list), timeout=1200, best='top')
        return apply(p, a['edits'])[0]
    except Exception: return None
