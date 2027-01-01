#!/usr/bin/env python3
"""Reader (job 3): every queued lead ends with one usable fact sheet in radix_fact_sheets, whatever kind of lead it is.

  Normal site      -> read it in a real browser (home + up to 7 pages), PC and phone screenshots.
  Blocked site     -> do not work around it; fall back to the lead record + public listing.
  Dead / no site   -> lead record + public listing (OpenStreetMap) + saved profile and screenshot.
  Facebook / IG    -> read the public page without signing in; if it needs a sign-in, fall back as above.

Every sheet gets: source, completeness score with named gaps, builder_ready, thin-site flag, sorted pictures with a
top-of-page pick, services/products (prices only where shown), chain/franchise and California skip flags.
Existing fact sheet keys are kept; new ones are only added.

Usage: read_site.py <lead_id> [<lead_id> ...]     Needs SUPABASE_URL and SUPABASE_SERVICE_KEY."""
import os, sys, re, json, time, urllib.parse, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from playwright.sync_api import sync_playwright
from reader.common import name_overlap, norm_name, api, log, host, digits10, PHONE_RX, EMAIL_RX, BAD_EMAIL, READER_VERSION, UA_DESKTOP, UA_PHONE, store_image
from reader.hours import ld_hours
from reader.images import sort_images
from reader.services import extract as extract_services
from reader.judge import chain_check, is_california, thin_check, completeness, builder_ready
from reader.listing import from_record, osm_lookup
from reader.social import read_social
from reader.dig import dig
from reader.understand import brief as understand, pick_pages

TOOLS = {'square': r'squareup\.com|square\.site|squarecdn', 'vagaro': r'vagaro\.com', 'booksy': r'booksy\.com', 'calendly': r'calendly\.com', 'acuity': r'acuityscheduling\.com|as\.me', 'mindbody': r'mindbodyonline\.com|mindbody\.io', 'schedulicity': r'schedulicity\.com', 'glossgenius': r'glossgenius\.com', 'fresha': r'fresha\.com', 'styleseat': r'styleseat\.com', 'housecall pro': r'housecallpro\.com', 'jobber': r'getjobber\.com|jobber\.com', 'servicetitan': r'servicetitan\.com', 'toast': r'toasttab\.com', 'clover': r'clover\.com', 'doordash': r'doordash\.com', 'grubhub': r'grubhub\.com', 'ubereats': r'ubereats\.com', 'chownow': r'chownow\.com', 'opentable': r'opentable\.com', 'resy': r'resy\.com', 'shopify': r'cdn\.shopify\.com|myshopify\.com', 'woocommerce': r'woocommerce', 'stripe': r'js\.stripe\.com|buy\.stripe\.com', 'paypal': r'paypal\.com|paypalobjects', 'jotform': r'jotform\.com', 'typeform': r'typeform\.com', 'google forms': r'docs\.google\.com/forms', 'wufoo': r'wufoo\.com', 'mailchimp': r'mailchimp\.com|list-manage\.com', 'klaviyo': r'klaviyo\.com', 'constant contact': r'constantcontact\.com', 'google maps': r'google\.com/maps|maps\.googleapis\.com', 'youtube': r'youtube\.com/embed|youtube-nocookie', 'vimeo': r'player\.vimeo\.com', 'google analytics': r'googletagmanager\.com|google-analytics\.com', 'meta pixel': r'connect\.facebook\.net', 'tawk': r'tawk\.to', 'intercom': r'intercom\.io', 'podium': r'podium\.com', 'birdeye': r'birdeye\.com', 'demandforce': r'demandforce\.com', 'weave': r'getweave\.com', 'zocdoc': r'zocdoc\.com', 'nexhealth': r'nexhealth\.com', 'localmed': r'localmed\.com'}
PLATFORM = {'wix': r'wixstatic\.com|wix\.com', 'squarespace': r'squarespace\.com|sqspcdn|squarespace-cdn', 'wordpress': r'wp-content|wp-includes', 'godaddy': r'godaddy\.com|secureserver\.net|wsimg\.com', 'weebly': r'weebly\.com|editmysite\.com', 'webflow': r'webflow\.(com|io)|website-files\.com', 'duda': r'dudaone|multiscreensite|dudamobile', 'shopify': r'cdn\.shopify\.com', 'google sites': r'sites\.google\.com', 'joomla': r'/media/jui/|joomla', 'drupal': r'drupal'}
SOCIAL = {'facebook': r'facebook\.com/(?!sharer|share\.php|tr\b|plugins|dialog)', 'instagram': r'instagram\.com/(?!p/|explore)', 'tiktok': r'tiktok\.com/@', 'linkedin': r'linkedin\.com/(company|in)/', 'yelp': r'yelp\.com/biz', 'youtube': r'youtube\.com/(@|channel|c/|user/)', 'x': r'(twitter|x)\.com/(?!intent|share)', 'pinterest': r'pinterest\.com/', 'nextdoor': r'nextdoor\.com/', 'google listing': r'(g\.page|maps\.app\.goo\.gl|goo\.gl/maps|google\.com/maps/place)'}
WANT = ['about', 'service', 'menu', 'pricing', 'price', 'contact', 'book', 'appointment', 'gallery', 'portfolio', 'team', 'staff', 'location', 'hours', 'faq', 'shop', 'product', 'review', 'testimonial']
BLOCKED_RX = r'just a moment|attention required|access denied|are you a robot|verify you are human|captcha|request blocked|you have been blocked|cf-browser-verification|ddos protection|pardon our interruption|forbidden'
PARKED_RX = r'domain (is )?for sale|buy this domain|this domain (may be|is) for sale|parked (free|domain)|domain parking|hugedomains|sedo|dan\.com|godaddy\.com/domainsearch|this site can.t be reached|account suspended|website is (currently )?(under construction|coming soon)|future home of|is not (yet )?configured|default web site page|index of /|website expired|renew (your|this) (domain|site)'
JS_PAGE = r"""() => {
 const T=s=>(s||'').replace(/\s+/g,' ').trim();
 const vis=e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.display!=='none'};
 const uniq=a=>[...new Set(a)];
 const heads=[...document.querySelectorAll('h1,h2,h3')].filter(vis).map(e=>({l:e.tagName.toLowerCase(),t:T(e.innerText)})).filter(h=>h.t&&h.t.length<200).slice(0,60);
 const text=uniq([...document.querySelectorAll('p,li,blockquote,td,address,figcaption')].filter(vis).map(e=>T(e.innerText)).filter(t=>t.length>=30&&t.length<3000)).slice(0,220);
 const lis=uniq([...document.querySelectorAll('main li, section li, article li, .menu-item, [class*=service] h4, [class*=service] h3')].filter(vis).filter(e=>!e.closest('nav,header,footer')).map(e=>T(e.innerText)).filter(t=>t.length>=3&&t.length<=60)).slice(0,80);
 const under=[...document.querySelectorAll('h2,h3,h4,h5,h6')].filter(vis).map(e=>{const n=T(e.innerText);let x=e.nextElementSibling;if(!x&&e.parentElement)x=e.parentElement.nextElementSibling;return [n,x?T(x.innerText):'']}).filter(p=>p[0].length>=3&&p[0].length<=60&&p[1].length>=2&&p[1].length<=70).slice(0,60);
 const priced=uniq([...document.querySelectorAll('li,p,tr,div,span,h3,h4,dt,dd')].filter(e=>e.children.length<=6).map(e=>T(e.innerText)).filter(t=>/\$\s?\d/.test(t)&&t.length<=140)).slice(0,80);
 const imgs=[...document.images].filter(i=>i.currentSrc||i.src).map(i=>({src:i.currentSrc||i.src,alt:T(i.alt),w:i.naturalWidth,h:i.naturalHeight,cls:(i.className||'')+' '+(i.id||''),inHeader:!!i.closest('header,nav,[class*=header],[class*=logo],[id*=logo]')})).filter(i=>!/^data:/.test(i.src)).slice(0,80);
 const bgs=uniq([...document.querySelectorAll('section,div,header')].slice(0,400).map(e=>{const m=/url\(["']?(.*?)["']?\)/.exec(getComputedStyle(e).backgroundImage||'');return m&&!/^data:/.test(m[1])?new URL(m[1],location.href).href:null}).filter(Boolean)).slice(0,12);
 const links=[...document.querySelectorAll('a[href]')].map(a=>({href:a.href,t:T(a.innerText).slice(0,60)})).filter(a=>/^(https?:|tel:|mailto:)/.test(a.href)).slice(0,400);
 const prods=[],pseen=new Set();   // a store's product cards: name, picture, price and page
 for(const a of document.querySelectorAll('a[href*="/product"]')){const u=a.href.split(/[?#]/)[0].replace(/\/collections\/[^/]+(?=\/products\/)/,'');if(!/\/products?\/[^/]+/.test(u)||pseen.has(u))continue;
  let c=a;for(let k=0;k<7&&c&&!(c.querySelector('img')&&/[$]\s?\d/.test(c.innerText||''));k++)c=c.parentElement;if(!c||new Set([...c.querySelectorAll('a[href*="/product"]')].map(x=>x.href.split(/[?#]/)[0].split('/').pop())).size>1)continue;
  const g=[...c.querySelectorAll('img')].find(i=>!/icon|badge|star/i.test(i.className+' '+i.alt)),n=T(((c.querySelector('h2,h3,h4,h5,[class*=title],[class*=heading]')||a).innerText||a.innerText)),m=(c.innerText.match(/[$]\s?\d[\d,]*(?:\.\d\d)?/g)||[]);
  const set=g&&(g.getAttribute('srcset')||g.getAttribute('data-srcset')),src=g&&(g.currentSrc||g.src||(set&&set.trim().split(/\s+/)[0])||g.getAttribute('data-src'));if(n&&src&&!/^data:/.test(src)){pseen.add(u);prods.push({name:n.slice(0,140),img:new URL(src,location.href).href,price:m.length?m[m.length-1]:null,href:u})}if(prods.length>=80)break}
 const srcs=uniq([...document.querySelectorAll('script[src],iframe[src],link[href],form[action]')].map(e=>e.src||e.href||e.action).filter(Boolean)).slice(0,300);
 const col=(e,p)=>e?getComputedStyle(e)[p]:null;
 const btn=[...document.querySelectorAll('a,button')].filter(vis).filter(e=>{const s=getComputedStyle(e);return s.backgroundColor!=='rgba(0, 0, 0, 0)'&&parseFloat(s.paddingLeft)>=8}).slice(0,12);
 const css={bodyBg:col(document.body,'backgroundColor'),bodyColor:col(document.body,'color'),bodyFont:col(document.body,'fontFamily'),h1Font:col(document.querySelector('h1,h2'),'fontFamily'),h1Color:col(document.querySelector('h1,h2'),'color'),linkColor:col(document.querySelector('main a, p a, a'),'color'),headerBg:col(document.querySelector('header,nav,[class*=header]'),'backgroundColor'),buttons:btn.map(e=>({bg:getComputedStyle(e).backgroundColor,color:getComputedStyle(e).color,radius:getComputedStyle(e).borderRadius,t:T(e.innerText).slice(0,40)}))};
 const meta=n=>{const e=document.querySelector(`meta[name="${n}"],meta[property="${n}"]`);return e?T(e.content):null};
 const ld=[...document.querySelectorAll('script[type="application/ld+json"]')].map(s=>{try{return JSON.parse(s.textContent)}catch(e){return null}}).filter(Boolean).slice(0,8);
 const icon=(document.querySelector('link[rel~="icon"],link[rel="apple-touch-icon"]')||{}).href||null;
 return {url:location.href,title:T(document.title),desc:meta('description'),ogImage:meta('og:image'),ogSite:meta('og:site_name'),generator:meta('generator'),viewport:!!document.querySelector('meta[name=viewport]'),heads,text,lis:uniq([...lis,...under.flat()]),under,prods,priced,imgs,bgs,links,srcs,css,ld,icon,bodyText:T(document.body?document.body.innerText:'').slice(0,30000),docH:document.documentElement.scrollHeight,nav:[...document.querySelectorAll('nav a, header a')].filter(vis).map(a=>T(a.innerText)).filter(t=>t&&t.length<30).slice(0,20)};
}"""
DAYS = r'(mon|tue|wed|thu|fri|sat|sun)[a-z]*'
LEAD_COLS = 'source,id,name,niche,city,address,phone,website,maps_url,rating,reviews,site_kind,presence,alive,social,profile,screenshot_path,source'


def walk_ld(o, out):
    if isinstance(o, list):
        for x in o:
            walk_ld(x, out)
    elif isinstance(o, dict):
        if any(k in o for k in ('telephone', 'address', 'openingHours', 'openingHoursSpecification', 'sameAs', 'hasOfferCatalog')):
            out.append(o)
        for v in o.values():
            if isinstance(v, (dict, list)):
                walk_ld(v, out)


class SiteRefused(Exception):
    def __init__(self, kind, why):
        super().__init__(why)
        self.kind, self.why = kind, why


def read_website(lead_id, site, browser, base):
    """Returns (facts_from_site, shots). Raises SiteRefused('blocked'|'dead', why) when the site cannot be used."""
    pages, shots = [], {}
    cx = browser.new_context(viewport={'width': 1366, 'height': 900}, user_agent=UA_DESKTOP, ignore_https_errors=True)
    try:
        p = cx.new_page()
        p.set_default_timeout(25000)

        def grab(u, first=False):
            resp = p.goto(u, wait_until='domcontentloaded')
            p.wait_for_timeout(1800)
            try:
                p.evaluate('()=>window.scrollTo(0,document.body.scrollHeight)'); p.wait_for_timeout(500)
                p.evaluate('()=>window.scrollTo(0,0)'); p.wait_for_timeout(200)
            except Exception:
                pass
            d = p.evaluate(JS_PAGE)
            if first:
                st = resp.status if resp else None
                head = (d['title'] + ' ' + d['bodyText'][:1500]).lower()
                if st in (401, 403, 429) or (re.search(BLOCKED_RX, head) and len(d['bodyText']) < 2500):
                    raise SiteRefused('blocked', f'site refused automated visit (HTTP {st}, "{d["title"][:60]}")')
                if (st and st >= 500) or st == 404:
                    raise SiteRefused('dead', f'home page answered HTTP {st}')
                if len(d['bodyText']) < 80 and not d['imgs']:
                    p.wait_for_timeout(5000)  # slow script-built pages: look again before calling it empty
                    d = p.evaluate(JS_PAGE)
                    head = (d['title'] + ' ' + d['bodyText'][:1500]).lower()
                if re.search(PARKED_RX, head) or (len(d['bodyText']) < 80 and not d['imgs']):
                    raise SiteRefused('dead', 'parked, for sale, expired or empty page')
            return d
        try:
            home = grab(site, first=True)
        except SiteRefused:
            raise
        except Exception as e:
            msg = str(e)
            # A dropped or reset connection is how some sites refuse automated visitors; DNS/refused/cert/timeouts mean dead.
            kind = 'blocked' if re.search(r'ERR_EMPTY_RESPONSE|ERR_CONNECTION_RESET|ERR_HTTP2_PROTOCOL_ERROR|ERR_CONNECTION_CLOSED', msg) else 'dead'
            raise SiteRefused(kind, msg.split('\n')[0][:200])
        pages.append(home)
        h0 = host(home['url'])
        try:
            shots['desktop'] = p.screenshot(type='jpeg', quality=70)
        except Exception:
            pass
        seen, cand = {home['url'].split('#')[0].rstrip('/')}, []
        for a in home['links']:
            u = a['href'].split('#')[0].rstrip('/')
            if not u.startswith('http') or host(u) != h0 or u in seen or re.search(r'\.(pdf|jpg|jpeg|png|gif|zip|mp4)(\?|$)', u, re.I):
                continue
            s = (u + ' ' + a['t']).lower()
            score = max([len(WANT) - i for i, w in enumerate(WANT) if w in s] or [0])
            seen.add(u)
            cand.append((score, u))
        cand.sort(key=lambda x: -x[0]); words = {a['href'].split('#')[0].rstrip('/'): a['t'] for a in reversed(home['links'])}
        for u in pick_pages(base['lead'].get('name'), [(u, words.get(u, '')) for _, u in cand]) or [u for _, u in cand[:7]]:
            try:
                pages.append(grab(u))
            except Exception as e:
                log(lead_id, 'page_failed', False, {'url': u, 'error': str(e)[:160]})
        full = next((u for _, u in cand if re.search(r'/(collections/all|shop|store|products)/?$', u)), None)      # a store: its whole range
        if full and full not in {pg['url'].split('#')[0].rstrip('/') for pg in pages} and any(pg.get('prods') for pg in pages):
            try: pages.append(grab(full))
            except Exception: pass
        try:
            ph = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA_PHONE, ignore_https_errors=True)
            q = ph.new_page(); q.set_default_timeout(25000)
            q.goto(site, wait_until='domcontentloaded'); q.wait_for_timeout(1800)
            shots['phone'] = q.screenshot(type='jpeg', quality=70)
            base['phone_sideways_scroll'] = q.evaluate('()=>document.documentElement.scrollWidth>document.documentElement.clientWidth+2')
            ph.close()
        except Exception as e:
            log(lead_id, 'phone_shot_failed', False, {'error': str(e)[:160]})
    finally:
        cx.close()

    alltext = ' \n '.join(pg['bodyText'] for pg in pages)
    allsrc = ' '.join(s for pg in pages for s in pg['srcs']) + ' ' + ' '.join(a['href'] for pg in pages for a in pg['links'])
    phones = collections.Counter(digits10(m) for m in re.findall(PHONE_RX, alltext) if digits10(m))
    phones.update(digits10(a['href']) for pg in pages for a in pg['links'] if a['href'].startswith('tel:') and digits10(a['href']))
    emails = collections.Counter(e.lower() for e in re.findall(EMAIL_RX, alltext, re.I) if not re.search(BAD_EMAIL, e, re.I))
    emails.update(a['href'][7:].split('?')[0].lower() for pg in pages for a in pg['links'] if a['href'].startswith('mailto:') and '@' in a['href'])
    hours = []
    for pg in pages:
        for m in re.finditer(r'((?:' + DAYS + r'|\bM\s?[-–]\s?(?:F|Th|Sa|Su|S)\b|weekdays|weekends|daily|every ?day)(?:\s*(?:-|–|to|through|&|,)\s*' + DAYS + r')?\s*:?\s*(?:closed|by appointment|\d{1,2}(?::\d{2})?\s*(?:am|pm)?\s*(?:-|–|to)\s*\d{1,2}(?::\d{2})?\s*(?:am|pm)?))', pg['bodyText'], re.I):
            s = re.sub(r'\s+', ' ', m.group(1)).strip()
            key = re.sub(r'[^a-z0-9]', '', s.lower().replace('am', '').replace('pm', ''))
            if key not in [re.sub(r'[^a-z0-9]', '', x.lower().replace('am', '').replace('pm', '')) for x in hours]:
                s = re.sub(r'^M\s?[-–]\s?(F|Th|Sa|Su|S)\b', lambda k: 'Mon–' + {'f': 'Fri', 'th': 'Thu', 'su': 'Sun'}.get(k.group(1).lower(), 'Sat'), s, flags=re.I)      # their short form, written so a stranger reads it
                hours.append(s)
    ld = []
    [walk_ld(pg['ld'], ld) for pg in pages]
    social = {}
    for pg in pages:
        for a in pg['links']:
            for k, rx in SOCIAL.items():
                if k not in social and re.search(rx, a['href'], re.I):
                    social[k] = a['href']
    tools = {}
    for k, rx in TOOLS.items():
        if re.search(rx, allsrc, re.I):
            hit = [a for pg in pages for a in pg['links'] if re.search(rx, a['href'], re.I)]
            tools[k] = {'links': sorted({a['href'] for a in hit})[:5], 'labels': sorted({a['t'] for a in hit if a['t']})[:5]}
    platform = [k for k, rx in PLATFORM.items() if re.search(rx, allsrc + ' ' + (home.get('generator') or ''), re.I)]
    imgs = {}
    for pg in pages:
        for i in pg['imgs']:
            if i['src'] not in imgs:
                imgs[i['src']] = i
    logo = next((i['src'] for i in home['imgs'] if re.search('logo', (i['src'] + ' ' + i['alt'] + ' ' + i['cls']), re.I)), None) or next((i['src'] for i in home['imgs'] if i['inHeader']), None)
    years = [int(y) for y in re.findall(r'(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})', alltext, re.I)]
    about = []
    if home.get('desc') and len(home['desc']) > 40 and ' | ' not in home['desc']:
        about.append(home['desc'])
    about_pages = [pg for pg in pages if re.search(r'about|story|who-we-are|our-team', pg['url'], re.I)] + [home]
    for pg in about_pages:
        for t in pg['text']:
            if len(t) >= 80 and not re.search(r'cookie|privacy|©|copyright|all rights reserved', t, re.I) and t not in about:
                about.append(t)
            if len(about) >= 8:
                break
        if len(about) >= 8:
            break
    ld_addr = None
    for o in ld:
        a = o.get('address')
        if isinstance(a, dict) and a.get('streetAddress'):
            ld_addr = ', '.join(x for x in [a.get('streetAddress'), a.get('addressLocality'), a.get('addressRegion')] if x)
            break
    og = urllib.parse.urljoin(home['url'], home['ogImage']) if home.get('ogImage') else None
    home['ogImage'] = og
    lead_name = (base['lead'].get('name') or '')
    site_words = ' '.join([home['title'], home.get('ogSite') or '', alltext[:20000]])
    matches = {'name': name_overlap(lead_name, home['title'] + ' ' + (home.get('ogSite') or '')) >= 0.5 or all(w in site_words.lower() for w in norm_name(lead_name).split()[:2]),
               'phone': bool(digits10(base['lead'].get('phone')) and digits10(base['lead'].get('phone')) in phones),
               'city': bool(base['lead'].get('city') and base['lead']['city'].lower() in site_words.lower())}
    if not any(matches.values()):
        raise SiteRefused('dead', 'the site at this address is not this business (no matching name, phone or city)')
    sorted_imgs, best, dropped, counts = sort_images(list(imgs.values()), og, sorted({b for pg in pages for b in pg['bgs']}), logo)
    loc_links = {a['href'] for pg in pages for a in pg['links'] if re.search(r'/locations?/[a-z0-9-]+|/restaurants?/[a-z0-9-]+/|/stores?/[a-z0-9-]+', a['href'], re.I) and host(a['href']) == h0}
    franchise = any(re.search(r'franchis(e|ing) (opportunit|info)|own a franchise|become a franchisee|franchise with us', (a['t'] + ' ' + a['href']).lower()) for pg in pages for a in pg['links'])
    finder = any(re.search(r'find a (location|restaurant|store|clinic|office)|all locations|location finder|store locator', (a['t'] + ' ' + a['href']).lower()) for pg in pages for a in pg['links'])
    f = {
        'site_matches_lead': matches,
        'chain_signals': {'franchise_link': franchise, 'location_finder': finder, 'location_pages': len(loc_links)},
        'final_url': home['url'], 'title': home['title'], 'description': home['desc'], 'site_name': home['ogSite'], 'nav': home['nav'],
        'platform': platform, 'generator': home['generator'], 'has_phone_layout_tag': home['viewport'],
        'copyright_year': max(years) if years else None, 'logo': logo, 'icon': home['icon'], 'og_image': home['ogImage'], 'brand': home['css'],
        'phones': [p for p, _ in phones.most_common(4)], 'emails': [e for e, _ in emails.most_common(4)],
        'hours_found': hours[:14] or ld_hours(ld), 'structured_data': ld[:4], 'social': social, 'tools': tools,
        'pages': [{'url': pg['url'], 'title': pg['title'], 'headings': pg['heads'], 'text': pg['text'], 'short': list(dict.fromkeys(pg['lis'] + pg['priced']))[:160], 'under': pg.get('under') or []} for pg in pages],
        'links': [{'href': u, 't': t} for u, t in {a['href']: a['t'] for pg in reversed(pages) for a in reversed(pg['links']) if a['href'].startswith('http') and host(a['href']) != h0}.items()][:80],
        'products': list({x['href']: x for pg in pages for x in pg.get('prods') or []}.values())[:120],
        'store': [{'href': u, 't': t} for u, t in {a['href'].split('?')[0].split('#')[0]: a['t'] for pg in reversed(pages) for a in reversed(pg['links']) if host(a['href']) == h0 and re.search(r'/(collections/[\w-]+|collections|shop|store)/?$', a['href'].split('?')[0].split('#')[0])}.items()][:12]
                 if any(host(a['href']) == h0 and re.search(r'/(cart|products?/[\w-]+)', a['href']) for pg in pages for a in pg['links']) else [],
        'images': sorted_imgs, 'best_image': best, 'image_counts': counts, 'images_dropped': dropped,
        'background_images': sorted({b for pg in pages for b in pg['bgs']})[:12],
        'about_text': about[:8], 'services': extract_services(pages, ld), 'thin': thin_check(pages), 'ld_address': ld_addr,
    }
    base['_bodies'] = {pg['url']: pg['bodyText'] for pg in pages}
    return f, shots, len(pages)


def known_good(lead_id):
    r = api('/rest/v1/radix_fact_sheets?select=facts&lead_id=eq.' + urllib.parse.quote(lead_id)) or []
    return (r[0].get('facts') or {}) if r else {}


def save(lead_id, row):
    f = row.get('facts') or {}
    if row.get('status') not in ('ok', 'skipped') and not f.get('pages') and not f.get('images'):
        old = known_good(lead_id)
        notes = ' '.join((f.get('social_dig') or {}).get('notes') or []).lower()
        # a bad moment on the web never wipes out what was already read. Two exceptions: what was read turned out to be another business's page, or nobody ever weighed it (no brief, so nothing can be built from it)
        if (old.get('pages') or old.get('images')) and old.get('brief') and 'is another business' not in notes:
            log(lead_id, 'read_kept_old', True, {'why': 'this read found nothing, the last one did'}); row = {k: v for k, v in row.items() if k in ('lead_id', 'read_at', 'reader_version')}
            api('/rest/v1/radix_fact_sheets?lead_id=eq.' + urllib.parse.quote(lead_id), 'PATCH', row, {'Prefer': 'return=minimal'}); return
    api('/rest/v1/radix_fact_sheets?on_conflict=lead_id', 'POST', row, {'Prefer': 'resolution=merge-duplicates,return=minimal'})


def read(lead_id, browser):
    t0 = time.time()
    rows = api('/rest/v1/lead_engine_leads?select=' + LEAD_COLS + '&id=eq.' + urllib.parse.quote(lead_id))
    if not rows:
        log(lead_id, 'lookup', False, {'error': 'lead not found'}); print(lead_id, 'not found'); return None
    L = rows[0]
    rec = from_record(L)
    site = (L.get('website') or '').strip()
    is_social_url = bool(re.search(r'facebook\.com|instagram\.com|linktr\.ee|fb\.me', site, re.I))
    base = {'lead': {k: L.get(k) for k in ('id', 'name', 'niche', 'city', 'address', 'phone', 'website')}, 'known_social': L.get('social')}
    log(lead_id, 'start', True, {'website': site or None, 'site_kind': L.get('site_kind')})

    # Skip checks first: chains and California never get a build.
    chain = chain_check(L)
    roster = L.get('source') == 'client roster'      # Connor chose these himself: the lead rules (California, chains) are not for them
    ca = is_california(L) and not roster
    base['lead']['roster'] = roster
    skip = {'skip': ca, 'reason': 'california' if ca else None}      # chains are judged in the brief, once everything is read

    f = {**base, **{k: None for k in ('final_url', 'title', 'description', 'site_name', 'generator', 'has_phone_layout_tag', 'copyright_year', 'logo', 'icon', 'og_image')},
         'nav': [], 'platform': [], 'brand': {}, 'phones': [], 'emails': [], 'hours_found': [], 'structured_data': [], 'social': {}, 'tools': {},
         'pages': [], 'images': [], 'background_images': [], 'shots': {}, 'about_text': [], 'services': [], 'best_image': None}
    status, source, used, pages_n, site_note, shots = 'no_own_site', 'lead record', ['lead record'], 0, None, {}

    if skip['skip']:
        status = 'skipped'
    elif browser is None:
        status, site_note = 'failed', 'browser crashed; fact sheet built from the lead record only'
    elif site.startswith('http') and not is_social_url:
        try:
            sf, shots, pages_n = read_website(lead_id, site, browser, base)
            f.update(sf); status, source = 'ok', 'website'; used = ['website', 'lead record']
        except SiteRefused as e:
            status, site_note = e.kind, e.why
            log(lead_id, 'site_' + e.kind, False, {'url': site, 'why': e.why})
        except Exception as e:
            status, site_note = 'dead', str(e)[:200]
            log(lead_id, 'site_failed', False, {'url': site, 'error': str(e)[:200]})

    # Social page: when the business has no usable website of its own.
    social_page = None
    if status not in ('ok', 'skipped'):
        cand = [rec['social'].get('facebook'), rec['social'].get('instagram'), site if is_social_url else None]
        cand = [c for c in cand if c and re.search(r'facebook\.com|instagram\.com|fb\.me', c, re.I)]
        if cand and browser is not None:
            cx = browser.new_context(viewport={'width': 1280, 'height': 900}, user_agent=UA_DESKTOP, locale='en-US')
            try:
                for u in cand[:2]:
                    sp = read_social(cx, lead_id, u)
                    log(lead_id, 'social_' + sp['status'], sp['status'] in ('read', 'share_card_only'), {'url': u, 'images': len(sp.get('images') or [])})
                    if sp['status'] in ('read', 'share_card_only'):
                        social_page = sp
                        break
                    social_page = social_page or sp
            finally:
                cx.close()

    # Deep dig (Connor, Dec 20 2026): no usable website means going through everything they posted.
    dug = None
    # A working website can still leave out most of what they are: few photos or few words means their posts are read too (Dec 22 2026).
    own_photos = sum((i.get('w') or 0) >= 700 and i.get('kind') != 'logo' and not i.get('stock') for i in f.get('images') or [])
    lacking = status == 'ok' and (own_photos < 6 or (f.get('thin') or {}).get('text_chars', 0) < 2500)
    if (status not in ('ok', 'skipped') or lacking) and not skip['skip']:
        try:
            dug = dig(lead_id, L.get('name'), L.get('city'), {**{k: v for k, v in (known_good(lead_id).get('social') or {}).items() if k in ('facebook', 'instagram') and isinstance(v, str)}, **(rec.get('social') or {}), **({'facebook': site} if 'facebook' in site else {}), **({'instagram': site} if 'instagram' in site else {}), **{k: v for k, v in (f.get('social') or {}).items() if k in ('facebook', 'instagram')}}, phone=L.get('phone'), kind=L.get('niche'))
        except Exception as e:
            log(lead_id, 'social_dig', False, {'error': str(e)[:200]})
        # their profile often names their real website: read it like any other site
        for w in (dug or {}).get('websites') or []:
            if browser is None or status == 'ok': break
            try:
                sf, shots, pages_n = read_website(lead_id, w, browser, base)
                f.update(sf); status, source = 'ok', 'website'; used = ['website (found on their social page)', 'lead record']
                log(lead_id, 'website_found_on_social', True, {'url': w}); break
            except Exception as e:
                log(lead_id, 'website_found_on_social', False, {'url': w, 'error': str(e)[:160]})

    # Public listing details: every lead (fills hours and gaps on site reads too).
    listing = None if skip['skip'] else osm_lookup(L)

    # ---- merge, record first for identity, then best source for each field ----
    biz = dict(rec['business'])
    if f.get('ld_address') and not biz.get('address'):
        biz['address'] = f['ld_address']
    if listing and not biz.get('address'):
        biz['address'] = listing.get('address')
    f['business'] = biz
    if not f['about_text'] and rec.get('about_text'):
        f['about_text'] = rec['about_text']; f['about_from'] = 'listing'      # someone else's description of them: a clue, never page copy
    f['phones'] = list(dict.fromkeys((f.get('phones') or []) + rec['phones'] + ([listing['phone']] if listing and listing.get('phone') else [])))[:4]
    f['emails'] = list(dict.fromkeys((f.get('emails') or []) + rec['emails'] + ([listing['email'].lower()] if listing and listing.get('email') else [])))[:4]
    f['social'] = {**rec['social'], **(f.get('social') or {})}
    if listing:
        for k in ('facebook', 'instagram'):
            if listing.get(k) and k not in f['social']:
                f['social'][k] = listing[k] if listing[k].startswith('http') else f'https://www.{k}.com/{listing[k].lstrip("@")}'
        if not f['hours_found'] and listing.get('hours'):
            f['hours_found'] = listing['hours']; f['hours_source'] = 'openstreetmap'
        if listing.get('description') and not f['about_text']:
            f['about_text'] = [listing['description']]; f['about_from'] = 'listing'
        used.append('openstreetmap')
    if f['hours_found'] and 'hours_source' not in f:
        f['hours_source'] = 'website'
    if social_page and social_page['status'] in ('read', 'share_card_only'):
        used.append(social_page['source'] + ' page')
        if source == 'lead record':
            source = social_page['source']
        f['phones'] = list(dict.fromkeys(f['phones'] + social_page.get('phones', [])))[:4]
        f['emails'] = list(dict.fromkeys(f['emails'] + social_page.get('emails', [])))[:4]
        if social_page.get('about'):
            if f.get('about_from') == 'listing' or not f['about_text']: f['about_text'] = [social_page['about']]; f.pop('about_from', None)
        if social_page.get('shot'):
            f['shots']['social_page'] = social_page['shot']
        imgs, best, dropped, counts = sort_images(social_page.get('images'), None, None, None)
        f['images'], f['best_image'], f['image_counts'], f['images_dropped'] = imgs, best, counts, dropped
        if not f['title']:
            f['title'] = social_page.get('name')
    if dug and dug.get('wrong_facebook'): f['social'].pop('facebook', None)
    if dug and dug.get('wrong_instagram'): f['social'].pop('instagram', None)
    if dug and (dug['posts'] or dug['images'] or dug['about']):
        used.append('social dig')
        if source == 'lead record': source = 'social dig'
        f['phones'] = list(dict.fromkeys(f['phones'] + dug['phones']))[:4]
        f['emails'] = list(dict.fromkeys(f['emails'] + dug['emails']))[:4]
        if dug['about'] and f.get('about_from') == 'listing': f['about_text'] = []; f.pop('about_from')
        f['about_text'] = list(dict.fromkeys((f['about_text'] or []) + dug['about']))
        f['social'] = {**f['social'], **dug['social']}
        if dug['posts']:
            f['pages'] = (f.get('pages') or []) + [{'url': (f['social'].get('instagram') or f['social'].get('facebook') or ''), 'title': 'Their posts',
                                                     'headings': [], 'text': [p['text'] for p in dug['posts']]}]
        if dug['images']:
            imgs, best, dropped, counts = sort_images((f.get('images') or []) + dug['images'], None, None, None)
            f['images'], f['best_image'], f['image_counts'], f['images_dropped'] = imgs, best, counts, dropped
        f['social_dig'] = {k: dug[k] for k in ('rating', 'categories', 'websites', 'notes', 'seconds')}
        f['social_dig']['posts'] = len(dug['posts'])
    f['social_page'] = {k: v for k, v in (social_page or {}).items() if k != 'images'} or None
    f['listing'] = listing
    f['old_site_screenshot'] = rec['old_site_screenshot']
    f['record_notes'] = rec['record_notes']
    if 'thin' not in f or status != 'ok':
        f['thin'] = {'is_thin': True, 'text_chars': sum(len(t) for t in f['about_text']), 'text_blocks': len(f['about_text']),
                     'note': 'No website text to work from. Write little; use only what is listed here.'}
    f['site_problem'] = site_note
    f['chain'] = chain
    f['skip'] = skip
    f['source'] = source
    f['sources_used'] = list(dict.fromkeys(used))
    # Everything found is now read once by someone who can weigh it. Nobody free to answer means the read is tried again, never guessed.
    f['brief'] = None; bodies = f.pop('_bodies', None) or base.pop('_bodies', None)
    if not skip['skip']:
        br = understand(f, chain, bodies, shots.get('desktop')); f['brief'] = br
        if br.get('address'):      # they moved: the old address, and the map pin that goes with it, are not shown
            f['old_address'] = f['lead'].get('address') or biz.get('address'); f['lead']['address'] = biz['address'] = br['address']; biz.pop('maps_url', None); f['social'].pop('google listing', None)
        biz['type_read'], biz['type_read_by'] = br['type'], br['by']; chain['is_chain'] = br['kind'] in ('chain', 'large'); chain['why'] = br.get('kind_why')
        if chain['is_chain'] and not roster: skip = f['skip'] = {'skip': True, 'reason': 'chain or franchise' if br['kind'] == 'chain' else 'big company'}
        log(lead_id, 'brief', True, {k: br.get(k) for k in ('type', 'kind', 'kind_why', 'open', 'buildable', 'why_not', 'action', 'must_show', 'careful', 'by')})
    score, gaps, have = completeness(f)
    ready, why_not = builder_ready(f, score)
    f['completeness'] = {'score': score, 'gaps': gaps, 'have': have}
    f['builder_ready'] = ready
    f['not_ready_reason'] = why_not
    f['reader_version'] = READER_VERSION
    for k, img in shots.items():
        path = store_image(lead_id, f'home-{k}.jpg', img)
        if path:
            f['shots'][k] = path
    f['read_seconds'] = round(time.time() - t0, 1)
    save(lead_id, {'lead_id': lead_id, 'source_url': site or None, 'status': status, 'pages': pages_n, 'facts': f,
                   'source': source, 'completeness': score, 'builder_ready': ready, 'skip_reason': skip['reason'],
                   'reader_version': READER_VERSION, 'read_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})
    summary = {'status': status, 'source': source, 'score': score, 'ready': ready, 'gaps': gaps, 'pages': pages_n,
               'images': len(f['images']), 'services': len(f['services']), 'thin': f['thin']['is_thin'],
               'chain': chain['is_chain'], 'skip': skip['reason'], 'seconds': f['read_seconds']}
    log(lead_id, 'done', True, summary)
    print(lead_id, '|', L.get('name'), '|', json.dumps(summary), flush=True)
    return summary


def main(ids):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for lid in ids:
            try:
                read(lid, browser)
            except Exception as e:
                log(lid, 'crash', False, {'error': str(e)[:300]})
                print(lid, 'CRASH', str(e)[:200], flush=True)
                try:
                    read(lid, None)  # still leave a fact sheet, from the record alone
                except Exception as e2:
                    log(lid, 'crash_fallback_failed', False, {'error': str(e2)[:300]})
                try:
                    browser.close()
                except Exception:
                    pass
                browser = pw.chromium.launch()
        browser.close()


if __name__ == '__main__':
    main(sys.argv[1:])
