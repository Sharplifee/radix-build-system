"""Facts from the lead's own record and from public listing details (OpenStreetMap, free, no key).
Used for every lead; it is the whole fact sheet when there is no usable website."""
import os, re, json, time, fcntl, urllib.request, urllib.parse
from .common import digits10, name_overlap, log
from .hours import osm_to_lines

NOMINATIM = 'https://nominatim.openstreetmap.org/search'
UA = 'RadixReader/1.0 (Williams & Co; github.com/Sharplifee/radix-build-system)'
_LOCK = '/tmp/radix_nominatim.lock'


def _polite_wait():
    """Nominatim allows 1 request a second in total. A file lock keeps parallel workers on this runner in line."""
    with open(_LOCK, 'a+') as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        try:
            last = float(fh.read() or 0)
        except ValueError:
            last = 0
        gap = time.time() - last
        if gap < 1.2:
            time.sleep(1.2 - gap)
        fh.seek(0)
        fh.truncate()
        fh.write(str(time.time()))
        fcntl.flock(fh, fcntl.LOCK_UN)


def coords(lead):
    m = re.search(r'query=(-?\d+\.\d+),(-?\d+\.\d+)', lead.get('maps_url') or '')
    return (float(m.group(1)), float(m.group(2))) if m else None


def osm_lookup(lead):
    name, city = lead.get('name') or '', lead.get('city') or ''
    if not name:
        return None
    st = re.search(r',\s*([A-Z]{2})\b(?:\s+\d{5})?', lead.get('address') or '')
    q = ', '.join(x for x in (name, city, st.group(1) if st else 'Utah') if x)
    url = NOMINATIM + '?' + urllib.parse.urlencode({'q': q, 'format': 'jsonv2', 'limit': 3, 'extratags': 1,
                                                     'addressdetails': 1, 'countrycodes': 'us'})
    _polite_wait()
    try:
        rows = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=20).read())
    except Exception as e:
        log(lead.get('id'), 'listing_lookup_failed', False, {'source': 'openstreetmap', 'error': str(e)[:160]})
        return None
    c = coords(lead)
    lead_phone = digits10(lead.get('phone'))
    for r in rows:
        ex = r.get('extratags') or {}
        rname = r.get('name') or (r.get('display_name') or '').split(',')[0]
        ov = name_overlap(name, rname)
        near = False
        if c:
            try:
                near = abs(float(r['lat']) - c[0]) < 0.02 and abs(float(r['lon']) - c[1]) < 0.02
            except Exception:
                pass
        ph = digits10(ex.get('phone') or ex.get('contact:phone'))
        if (lead_phone and ph == lead_phone) or (ov >= 0.6 and (near or not c)):
            addr = r.get('address') or {}
            street = ' '.join(x for x in [addr.get('house_number'), addr.get('road')] if x)
            return {
                'source': 'openstreetmap', 'name': rname, 'match': 'phone' if (lead_phone and ph == lead_phone) else 'name and place',
                'phone': ph, 'website': ex.get('website') or ex.get('contact:website'),
                'email': ex.get('email') or ex.get('contact:email'),
                'hours_raw': ex.get('opening_hours'), 'hours': osm_to_lines(ex.get('opening_hours')),
                'address': ', '.join(x for x in [street, addr.get('city') or addr.get('town'), addr.get('state')] if x) or None,
                'facebook': ex.get('contact:facebook'), 'instagram': ex.get('contact:instagram'),
                'cuisine': ex.get('cuisine'), 'description': ex.get('description'),
                'osm': f"https://www.openstreetmap.org/{r.get('osm_type')}/{r.get('osm_id')}",
            }
    return None


NOT_A_PROFILE = {'fb-answers', 'pages', 'people', 'groups', 'events', 'share', 'sharer', 'login', 'watch', 'photo', 'photos', 'reel', 'reels', 'explore', 'stories', 'plugins', 'tr', 'help', 'policies', 'ksltv'}

def social_from_record(lead):
    out = {}
    soc = lead.get('social') or {}
    if isinstance(soc, str):
        try:
            soc = json.loads(soc)
        except Exception:
            soc = {}
    keymap = {'fb': 'facebook', 'facebook': 'facebook', 'ig': 'instagram', 'instagram': 'instagram', 'tiktok': 'tiktok',
              'yelp': 'yelp', 'x': 'x', 'twitter': 'x', 'linkedin': 'linkedin', 'youtube': 'youtube', 'li': 'linkedin', 'yt': 'youtube', 'tt': 'tiktok'}
    for k, v in (soc.items() if isinstance(soc, dict) else []):
        key = keymap.get(k.lower(), k.lower())
        if isinstance(v, str) and v.startswith('{'):
            try: v = json.loads(v)
            except Exception: continue
        if isinstance(v, dict):      # saved as a handle: {"h": "amysdogsalon", ...}
            h = str(v.get('h') or '').strip().strip('/@')
            if key in ('facebook', 'instagram') and re.fullmatch(r'[\w.\-]{3,80}', h) and h.lower() not in NOT_A_PROFILE and not h.endswith('.php'):
                v = f'https://www.{key}.com/{h}'
        if isinstance(v, str) and v.startswith('http'):
            out[key] = v
    card = ((lead.get('profile') or {}).get('card') or {}).get('links') or {}
    for k, v in card.items() if isinstance(card, dict) else []:
        if isinstance(v, str) and v.startswith('http'):
            out.setdefault(keymap.get(k.lower(), k.lower()), v)
    w = lead.get('website') or ''
    if re.search(r'facebook\.com', w, re.I):
        out.setdefault('facebook', w)
    if re.search(r'instagram\.com', w, re.I):
        out.setdefault('instagram', w)
    return out


def from_record(lead):
    """Everything the lead record itself knows, in fact sheet terms."""
    prof = lead.get('profile') or {}
    emails = [e for e in (prof.get('emails') or []) + ((prof.get('card') or {}).get('emails') or []) if isinstance(e, str) and '@' in e]
    about = prof.get('about') if isinstance(prof.get('about'), str) else None
    if about: about = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), about)
    about_sentence = about if about and (len(about) > 70 or re.search(r'[.!]\s', about)) else None
    cats = [] if about_sentence else [x.strip() for x in (about or '').split(',') if x.strip()][:6]
    btype = lead.get('niche') if lead.get('niche') and lead.get('niche') not in ('local business',) else None
    if not btype and cats:
        btype = cats[0]
    return {
        'business': {'name': lead.get('name'), 'type': btype, 'categories': cats,
                     'address': lead.get('address'), 'city': lead.get('city'), 'rating': float(lead['rating']) if lead.get('rating') else None,
                     'reviews': lead.get('reviews'), 'maps_url': lead.get('maps_url')},
        'about_text': [about_sentence] if about_sentence else [],
        'phones': [p for p in [digits10(lead.get('phone'))] if p],
        'emails': sorted(set(e.lower() for e in emails))[:4],
        'social': social_from_record(lead),
        'old_site_screenshot': {'bucket': 'lead-engine', 'path': lead['screenshot_path']} if lead.get('screenshot_path') else None,
        'record_notes': {'presence': lead.get('presence'), 'site_kind': lead.get('site_kind'),
                         'verified': (prof.get('verified') or {}).get('result')},
    }
