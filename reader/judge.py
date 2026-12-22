"""Chain / franchise flag, California skip, thin-site flag, completeness score with named gaps."""
import re
import urllib.parse
from .common import api, norm_name, host

# Big companies, chains and franchises. Matched against the normalised business name.
CHAINS = [
    "mcdonald", "ruth s chris", "morton s", "fleming s", "texas de brazil", "fogo de chao", "p f chang", "starbucks", "subway", "walmart", "intermountain health", "intermountain medical", "target store", "costco", "home depot", "lowe s", "great clips", "sport clips",
    "supercuts", "fantastic sams", "cost cutters", "jiffy lube", "h r block", "jackson hewitt", "liberty tax", "state farm",
    "allstate", "farmers insurance", "american family insurance", "edward jones", "re max", "remax", "keller williams",
    "coldwell banker", "century 21", "berkshire hathaway", "exp realty", "chick fil a", "wendy s", "taco bell", "papa john",
    "domino s", "pizza hut", "little caesars", "crumbl", "swig", "sodalicious", "fiiz", "cafe rio", "costa vida", "cafe zupas",
    "jimmy john", "firehouse subs", "jersey mike", "wingers", "dutch bros", "7 eleven", "maverik", "chevron", "sinclair",
    "walgreens", "cvs", "autozone", "o reilly auto", "napa auto", "les schwab", "big o tires", "discount tire", "midas",
    "meineke", "valvoline", "grease monkey", "take 5 oil", "orangetheory", "planet fitness", "anytime fitness", "gold s gym",
    "vasa fitness", "crunch fitness", "f45", "massage envy", "hand stone", "european wax", "the joint chiropractic",
    "aspen dental", "kumon", "mathnasium", "sylvan learning", "molly maid", "merry maids", "servpro", "servicemaster",
    "stanley steemer", "chem dry", "mr rooter", "roto rooter", "mr handyman", "two men and a truck", "u haul",
    "public storage", "extra space storage", "life storage", "ups store", "fedex", "verizon", "at t", "t mobile", "cricket wireless",
    "wells fargo", "chase bank", "zions bank", "keybank", "us bank", "mountain america", "america first credit",
    "revere health", "instacare", "lowes", "harmons", "ross dress", "tj maxx", "kohl s",
    "petco", "petsmart", "banfield", "vca animal", "sherwin williams", "ace hardware", "true value", "nothing bundt",
    "kneaders", "great harvest", "yogurtland", "menchie", "baskin robbins", "dairy queen", "sonic drive", "arby s",
    "burger king", "five guys", "in n out", "olive garden", "applebee", "chili s", "ihop", "denny s", "village inn",
    "black bear diner", "texas roadhouse", "buffalo wild wings", "panda express", "mo bettahs", "r r barbeque",
    "jamba", "smoothie king", "tropical smoothie", "dickey s", "golden corral", "red robin", "cheesecake factory",
    "barnes noble", "best buy", "staples", "office depot", "michaels", "hobby lobby", "joann", "goodwill", "deseret industries",
    "dollar tree", "family dollar", "dollar general", "big 5", "dick s sporting", "scheels", "sportsman s warehouse",
    "ulta", "sephora", "sally beauty", "pearle vision", "visionworks", "lenscrafters", "america s best", "eyemart",
    "heartland dental", "smile direct", "western dental", "jcpenney", "macy s",
    "nordstrom", "dillard", "bath body works", "victoria s secret", "gamestop", "rent a center", "aaron s", "check city",
    "advance america", "ace cash", "titlemax", "h&r block", "a1 storage", "storage mart", "cubesmart", "kfc",
    "popeyes", "carl s jr", "jack in the box", "del taco", "rubio s", "qdoba", "chipotle", "noodles company", "pei wei",
    "red lobster", "outback steakhouse", "famous dave", "sizzler", "cracker barrel", "waffle house", "culver s",
    "raising cane", "wingstop", "slim chickens", "cold stone", "krispy kreme", "dunkin", "tim hortons", "einstein bros",
    "paradise bakery", "panera", "potbelly", "which wich", "blaze pizza", "mod pizza", "papa murphy", "marco s pizza",
    "hungry howie", "round table pizza", "beto s", "lin s market", "ridley s", "maceys", "macey s", "sprouts",
    "whole foods", "trader joe", "fresh market", "natural grocers", "winco", "fred meyer", "albertsons", "safeway",
]


# Hosted booking, ordering and site-builder addresses that many unrelated businesses share.
HOSTED = (r'facebook|instagram|linktr|google|yelp|square\.site|squareup|wixsite|godaddysites|business\.site|weebly|order\.online|'
          r'doordash|toasttab|clover|vagaro|booksy|glossgenius|styleseat|fresha|myshopify|carrd\.co|mindbody|schedulicity|setmore|'
          r'acuityscheduling|calendly|beacons\.ai|taplink|linkin\.bio|wordpress\.com|blogspot|squarespace\.com|ueniweb|yolasite|site123|jimdo')


def chain_check(lead):
    """Returns {'is_chain': bool, 'maybe': bool, 'reasons': [...]}. Only is_chain=True means skip."""
    name = norm_name(lead.get('name'))
    reasons, strong, weak = [], False, False
    padded = f' {name} '
    for c in CHAINS:
        if f' {c} ' in padded:
            reasons.append(f'known chain or franchise name: {c}')
            strong = True
            break
    site = lead.get('website') or ''
    h = host(site)
    if h and not re.search(HOSTED, h):
        try:
            n = api('/rest/v1/lead_engine_leads?select=id&website=ilike.*' + h.replace('*', '') + '*&limit=20') or []
            if len(n) >= 6:
                reasons.append(f'{len(n)} leads share the web address {h}')
                strong = True
            elif len(n) >= 2:
                reasons.append(f'{len(n)} leads share the web address {h}: likely one practice or group listed more than once; build it once')
                weak = True
        except Exception:
            pass
    if re.search(r'/locations?/|/store-locator|/find-a-location|/our-locations', site, re.I):
        reasons.append('web address points to one location page of a bigger site')
        weak = True
    if name and len(name) > 3:
        try:
            q = (lead.get('name') or '').replace('*', '').replace(',', ' ').strip()
            n = api('/rest/v1/lead_engine_leads?select=id&name=ilike.' + urllib.parse.quote(q) + '&limit=20') or []
            if len(n) >= 4:
                reasons.append(f'{len(n)} leads have the same name')
                strong = True
        except Exception:
            pass
    return {'is_chain': strong, 'maybe': weak and not strong, 'reasons': reasons}


def is_california(lead):
    a = ' '.join(str(lead.get(k) or '') for k in ('address', 'city'))
    return bool(re.search(r',\s*CA\b|\bCalifornia\b|,\s*CA\s+9\d{4}', a))


def thin_check(pages):
    text_chars = sum(len(t) for pg in pages or [] for t in (pg.get('text') or []))
    blocks = sum(len(pg.get('text') or []) for pg in pages or [])
    is_thin = text_chars < 900 or blocks < 5
    return {'is_thin': is_thin, 'text_chars': text_chars, 'text_blocks': blocks,
            'note': 'Very little text on the source. Write less; do not pad.' if is_thin else None}


WEIGHTS = [('name', 10), ('business type', 10), ('phone', 12), ('address', 8), ('email', 5), ('hours', 10),
           ('about text', 10), ('services', 10), ('pictures', 10), ('top picture', 5), ('logo', 5), ('social links', 5)]


def completeness(f):
    have = {
        'name': bool((f.get('business') or {}).get('name')),
        'business type': bool((f.get('business') or {}).get('type')),
        'phone': bool(f.get('phones')),
        'address': bool((f.get('business') or {}).get('address')),
        'email': bool(f.get('emails')),
        'hours': bool(f.get('hours_found')),
        'about text': bool(f.get('about_text')),
        'services': bool(f.get('services')),
        'pictures': len([i for i in f.get('images') or [] if i.get('kind') not in ('logo', 'decoration')]),
        'top picture': bool(f.get('best_image')),
        'logo': bool(f.get('logo')),
        'social links': bool(f.get('social')),
    }
    score, gaps = 0, []
    for k, w in WEIGHTS:
        v = have[k]
        if k == 'pictures':
            score += w if v >= 3 else (w // 2 if v >= 1 else 0)
            if v == 0:
                gaps.append('no pictures')
            elif v < 3:
                gaps.append('few pictures')
        elif v:
            score += w
        else:
            gaps.append('no ' + k)
    return score, gaps, {k: (v if isinstance(v, bool) else v) for k, v in have.items()}


def builder_ready(f, score):
    b = f.get('business') or {}
    contact = bool(f.get('phones') or f.get('emails') or b.get('address'))
    if (f.get('skip') or {}).get('skip'):
        return False, (f['skip'].get('reason'))
    if not b.get('name') or not b.get('type'):
        return False, 'missing name or business type'
    if not contact:
        return False, 'no way to contact the business'
    own = sum(len(x) for p in f.get('pages') or [] for x in (p.get('text') or []) + [h.get('t') or '' for h in p.get('headings') or []]) + sum(len(x) for x in f.get('about_text') or [])
    said = ' '.join([f.get('description') or ''] + (f.get('about_text') or []))
    if re.search(r'(?i)\b(?:not|no longer)\b[^.!?]{0,25}\b(?:taking|accepting)\b[^.!?]{0,15}\bnew (?:clients|customers|patients)|permanently closed|closed (?:our|my) doors|gone out of business', said):
        return False, 'they say they are closed or not taking new customers'
    if own < 300:
        return False, f'only {own} characters of their own words could be found online, not enough to build from'
    if score < 40:
        return False, f'completeness {score} is under 40'
    return True, None
