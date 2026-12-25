"""Deep dig for businesses without a usable website (Connor, Dec 20 2026): go through everything they posted.

Order: find their Facebook and Instagram if the lead record has none (web search), then read the Facebook page
(about, phone, email, website, rating, photos) and its posts, then the Instagram profile (bio, website) and posts
(captions, photos). Everything kept is their own words and pictures. Pictures are copied to the private bucket
radix-reads/<lead_id>/dig-*.jpg because Facebook and Instagram picture links expire.

Source today: Apify (key row 26). Meta's own tools go first once a working Meta token exists (rows 488/489 are malformed).
Stories need a signed-in account and expire in 24 hours, so they are not read.
"""
import io, json, os, re, time, urllib.parse, urllib.request
from .understand import same_business as ask_same
from .common import api, log, store_image, PHONE_RX, EMAIL_RX, BAD_EMAIL, digits10

_key = None
def apify_key():
    global _key
    if _key is None:
        _key = os.environ.get('APIFY_TOKEN') or ''
        if not _key:
            try:
                rows = api('/rest/v1/credentials_registry?select=value&id=eq.26')
                _key = rows[0]['value'] if rows else ''
            except Exception:
                _key = ''
    return _key

def actor(name, body, timeout=150):
    k = apify_key()
    if not k: raise RuntimeError('no Apify key')
    url = f'https://api.apify.com/v2/acts/{name}/run-sync-get-dataset-items?token={k}&timeout={timeout}'
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    d = json.loads(urllib.request.urlopen(req, timeout=timeout + 30).read())
    d = d if isinstance(d, list) else [d]
    bad = [x for x in d if isinstance(x, dict) and x.get('error')]
    if bad and len(bad) == len(d): raise RuntimeError(str(bad[0].get('errorDescription') or bad[0]['error']))
    return d

def _clean(t):
    return re.sub(r'\s+', ' ', str(t or '')).strip()

def _caption(t):
    """A post's own words without the hashtag pile at the end."""
    t = re.sub(r'(\s*[•·.]\s*)+(?=#)', ' ', str(t or ''))
    t = re.sub(r'(\s#[\w]+)+\s*$', '', t)
    return _clean(t)

# A link on their profile that is not a website of their own: maps pins, other platforms, booking and link pages.
NOT_OWN_SITE = re.compile(r'(^|\.)(google\.[a-z.]+|about\.google|goo\.gl|g\.page|apple\.com|facebook\.com|fb\.(com|me)|instagram\.com|linktr\.ee|linkin\.bio|beacons\.ai|yelp\.com|youtube\.com|youtu\.be|tiktok\.com|twitter\.com|x\.com|pinterest\.com|linkedin\.com|nextdoor\.com|wa\.me|whatsapp\.com|calendly\.com|booksy\.com|vagaro\.com|styleseat\.com|doordash\.com|ubereats\.com|grubhub\.com|etsy\.com|amazon\.com|bing\.com|mapquest\.com|waze\.com|bit\.ly|tinyurl\.com)$', re.I)
def own_site(u):
    h = urllib.parse.urlparse(u if '//' in str(u) else 'https://' + str(u)).netloc.lower().split(':')[0]
    return bool(h) and '.' in h and not NOT_OWN_SITE.search(h)

_COMMON = set('the and of for in at llc inc co company utah services service shop store salon spa'.split())
def same_business(name, title, phone, page_phone):
    """The page is theirs when its phone matches or its name shares a real word with the business name."""
    if digits10(phone) and digits10(phone) == digits10(page_phone): return True
    w = lambda s: set(re.findall(r'[a-z0-9]{3,}', re.sub(r"['\u2019]", '', str(s or '').lower())))
    a, b = w(name), w(title)
    return not b or bool((a - _COMMON or a) & b)

def find_profiles(name, city):
    out = {}
    try:
        res = actor('apify~google-search-scraper', {'queries': f'"{name}" {city or ""} facebook OR instagram', 'maxPagesPerQuery': 1, 'resultsPerPage': 10}, 90)
        for page in res:
            for r in page.get('organicResults') or []:
                u = r.get('url') or ''
                if 'facebook' not in out and re.match(r'https?://(www\.|m\.)?facebook\.com/(?!share|groups|events|login)[^/?#]+', u): out['facebook'] = u.split('?')[0]
                if 'instagram' not in out and re.match(r'https?://(www\.)?instagram\.com/(?!p/|reel/|explore)[^/?#]+', u): out['instagram'] = u.split('?')[0]
    except Exception as e:
        out['_error'] = str(e)[:120]
    return out

def _size(data):
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data)); return im.size
    except Exception:
        return (0, 0)

def keep_image(lead_id, src, alt, n):
    try:
        data = urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read()
    except Exception:
        return None
    w, h = _size(data)
    if w < 300 or h < 200: return None
    path = store_image(lead_id, f'dig-{n:02d}.jpg', data)
    if not path: return None
    return {'src': src, 'stored': path, 'alt': alt[:160], 'w': w, 'h': h, 'source': 'social'}

def theirs(name, city, kind, phone, p, title, page_phone, about):
    """A matching phone settles it. Otherwise someone reads the page and decides; the name rule is only for when nobody can answer."""
    if not p: return True
    if digits10(phone) and digits10(phone) == digits10(page_phone): return True
    a = ask_same(f'{name}, {kind or "business"}, {city or "town not known"}, phone {phone or "not known"}', json.dumps({'title': title, 'about': about, 'phone': page_phone, 'address': p.get('address') or p.get('businessAddress'), 'category': p.get('categories') or p.get('businessCategoryName')}, default=str)[:1500])
    return same_business(name, title, phone, page_phone) if a is None else a

def dig(lead_id, name, city, social, max_posts=30, max_images=24, phone=None, kind=None):
    t0 = time.time()
    social = {k: v for k, v in (social or {}).items() if v}
    got = {'phones': [], 'emails': [], 'about': [], 'posts': [], 'images': [], 'websites': [], 'social': {}, 'rating': None, 'categories': [], 'notes': []}
    if not (social.get('facebook') or social.get('instagram')):
        found = find_profiles(name, city)
        if not (found.get('facebook') or found.get('instagram')): time.sleep(3); found = find_profiles(name, city)      # one empty answer is not proof they have no page
        if found.get('_error'): got['notes'].append('profile search failed: ' + found.pop('_error'))
        social.update(found); got['social'].update(found)
    pics = []
    fb = social.get('facebook')
    if fb:
        try:
            p = (actor('apify~facebook-pages-scraper', {'startUrls': [{'url': fb}]}) or [{}])[0]
            if not theirs(name, city, kind, phone, p, p.get('title') or p.get('pageName'), p.get('phone'), p.get('intro')):
                got['notes'].append(f"that Facebook page is another business: {p.get('title')}"); got['wrong_facebook'] = True; got['social'].pop('facebook', None); social.pop('facebook', None); fb = None; p = {}
            for k in ('intro',):
                if p.get(k): got['about'].append(_clean(p[k]))
            if p.get('phone'): got['phones'].append(p['phone'])
            if p.get('email') and not re.search(BAD_EMAIL, p['email'], re.I): got['emails'].append(p['email'].lower())
            for w in (p.get('websites') or []) + ([p['website']] if p.get('website') else []):
                if w and own_site(w): got['websites'].append(w)
            got['rating'] = p.get('rating'); got['categories'] = [c for c in (p.get('categories') or []) if c != 'Page']
            for k in ('coverPhotoUrl', 'profilePictureUrl'):
                if p.get(k): pics.append((p[k], f"{name} {k[:5]}"))
            ig = next((x for x in (p.get('instagram') or []) if isinstance(x, dict) and x.get('url')), None) if isinstance(p.get('instagram'), list) else None
            if ig and not social.get('instagram'): social['instagram'] = ig['url']; got['social']['instagram'] = ig['url']
        except Exception as e:
            got['notes'].append('facebook page: ' + str(e)[:100])
        try:
            for post in (actor('apify~facebook-posts-scraper', {'startUrls': [{'url': fb}], 'resultsLimit': max_posts}) if fb else []):
                t = _caption(post.get('text'))
                if len(t) >= 20: got['posts'].append({'text': t, 'from': 'facebook', 'url': post.get('url')})
                for m in post.get('media') or []:
                    u = m.get('photo_image', {}).get('uri') if isinstance(m.get('photo_image'), dict) else (m.get('thumbnail') or m.get('url'))
                    if u and str(u).startswith('http'): pics.append((u, t[:120]))
        except Exception as e:
            got['notes'].append('facebook posts: ' + str(e)[:100])
    ig = social.get('instagram')
    if ig:
        handle = re.sub(r'.*instagram\.com/', '', ig).strip('/').split('/')[0].split('?')[0]
        try:
            p = (actor('apify~instagram-profile-scraper', {'usernames': [handle]}) or [{}])[0]
            if not theirs(name, city, kind, phone, p, p.get('fullName') or handle, p.get('businessPhoneNumber'), p.get('biography')):
                got['notes'].append(f'that Instagram page is another business: {handle}'); got['wrong_instagram'] = True; got['social'].pop('instagram', None); ig = None; p = {}
            if p.get('biography'): got['about'].append(_clean(p['biography']))
            if p.get('externalUrl') and own_site(p['externalUrl']): got['websites'].append(p['externalUrl'])
            if p.get('businessCategoryName'): got['categories'].append(p['businessCategoryName'])
            if p.get('businessEmail'): got['emails'].append(p['businessEmail'].lower())
            if p.get('businessPhoneNumber'): got['phones'].append(p['businessPhoneNumber'])
        except Exception as e:
            got['notes'].append('instagram profile: ' + str(e)[:100])
        try:
            for post in (actor('apify~instagram-post-scraper', {'username': [handle], 'resultsLimit': max_posts}) if ig else []):
                t = _caption(post.get('caption'))
                if len(t) >= 20: got['posts'].append({'text': t, 'from': 'instagram', 'url': post.get('url')})
                for u in [post.get('displayUrl')] + list(post.get('images') or [])[:3]:
                    if u: pics.append((u, t[:120]))
        except Exception as e:
            got['notes'].append('instagram posts: ' + str(e)[:100])
    # phones and emails written inside their own posts and bios
    for t in got['about'] + [p['text'] for p in got['posts']]:
        got["phones"] += re.findall(PHONE_RX, t)
        got['emails'] += [e.lower() for e in re.findall(EMAIL_RX, t) if not re.search(BAD_EMAIL, e, re.I)]
    seen = set(); got['phones'] = [p for p in got['phones'] if digits10(p) and not (digits10(p) in seen or seen.add(digits10(p)))][:4]
    got['emails'] = list(dict.fromkeys(got['emails']))[:4]
    got['websites'] = list(dict.fromkeys(got['websites']))[:3]
    n = 0; done = set()
    for src, alt in pics:
        if n >= max_images or src in done: continue
        done.add(src)
        im = keep_image(lead_id, src, alt, n)
        if im: got['images'].append(im); n += 1
    got['seconds'] = round(time.time() - t0, 1)
    log(lead_id, 'social_dig', bool(got['posts'] or got['images'] or got['about']),
        {'facebook': bool(fb), 'instagram': bool(ig), 'posts': len(got['posts']), 'images': len(got['images']),
         'websites': got['websites'], 'notes': got['notes'], 'seconds': got['seconds']})
    return got
