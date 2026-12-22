"""Shared helpers for the reader (job 3): Supabase REST calls, the step log, small text tools."""
import os, re, json, time, urllib.request, urllib.parse

U = os.environ.get('SUPABASE_URL', '').rstrip('/')
K = os.environ.get('SUPABASE_SERVICE_KEY', '')
H = {'apikey': K, 'Authorization': 'Bearer ' + K}
READER_VERSION = '2026-12-21.2'  # saved social handles used, map and platform links never read as their site
UA_DESKTOP = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
UA_PHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'


def api(path, method='GET', body=None, headers=None, raw=None, timeout=60):
    d = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(U + path, data=d, method=method,
                                 headers={**H, 'Content-Type': 'application/json', **(headers or {})})
    r = urllib.request.urlopen(req, timeout=timeout)
    t = r.read()
    return json.loads(t) if t and t[:1] in b'[{' else None


def log(lead, step, ok, detail=None):
    """Append one line to radix_build_log. Never raises."""
    try:
        api('/rest/v1/radix_build_log', 'POST',
            {'lead_id': lead, 'job': 'read', 'step': step, 'ok': ok, 'detail': detail or {}},
            {'Prefer': 'return=minimal'})
    except Exception as e:
        print('log failed', e)


def host(u):
    try:
        return urllib.parse.urlparse(u).netloc.lower().replace('www.', '')
    except Exception:
        return ''


def digits10(s):
    d = re.sub(r'\D', '', s or '')
    return d[-10:] if len(d) >= 10 else None


def norm_name(s):
    s = (s or '').lower()
    s = re.sub(r'\(.*?\)', ' ', s)
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    s = re.sub(r'\b(llc|inc|co|the|of|and|ut|utah|pllc|pc|ltd|corp)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def name_overlap(a, b):
    A, B = set(norm_name(a).split()), set(norm_name(b).split())
    if not A or not B:
        return 0.0
    return len(A & B) / min(len(A), len(B))


PHONE_RX = r'(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}'
EMAIL_RX = r'[\w.+-]+@[\w-]+\.[a-z]{2,}(?:\.[a-z]{2,})?'
BAD_EMAIL = r'\.(png|jpg|jpeg|gif|svg|webp)$|sentry|wixpress|example\.|@domain\.|yourname|email@'


def store_image(lead_id, name, data, ctype='image/jpeg'):
    """Save bytes to private bucket radix-reads/<lead_id>/<name>. Returns the path or None."""
    path = f'{lead_id}/{name}'
    try:
        api('/storage/v1/object/radix-reads/' + urllib.parse.quote(path), 'POST', raw=data,
            headers={'Content-Type': ctype, 'x-upsert': 'true'})
        return path
    except Exception as e:
        log(lead_id, 'image_store_failed', False, {'name': name, 'error': str(e)[:160]})
        return None


def now():
    return time.time()
