"""Read what a public Facebook or Instagram page shows without signing in. Never signs in.
If the page is behind a sign-in wall, returns status 'login_wall' and the caller falls back to the lead record."""
import re, urllib.request
from .common import PHONE_RX, EMAIL_RX, BAD_EMAIL, digits10, store_image, log

JS = r"""() => {
 const T=s=>(s||'').replace(/\s+/g,' ').trim();
 const meta=n=>{const e=document.querySelector(`meta[property="${n}"],meta[name="${n}"]`);return e?T(e.content):null};
 const imgs=[...document.images].map(i=>({src:i.currentSrc||i.src,alt:T(i.alt),w:i.naturalWidth,h:i.naturalHeight})).filter(i=>/^https/.test(i.src)&&i.w>=200&&i.h>=150).slice(0,30);
 const pw=!!document.querySelector('input[name="pass"],input[type="password"]');
 return {url:location.href,title:T(document.title),ogTitle:meta('og:title'),ogDesc:meta('og:description'),ogImage:meta('og:image'),desc:meta('description'),body:T(document.body?document.body.innerText:'').slice(0,12000),imgs,pw};
}"""

WALL = r'log in to facebook|log into facebook|you must log in|see more of .* on facebook|create new account|log in to instagram|sign up to see photos|login • instagram|this content isn.t available'


def read_social(ctx, lead_id, url):
    kind = 'instagram' if 'instagram.com' in url else 'facebook'
    out = {'source': kind, 'url': url, 'status': 'failed'}
    p = ctx.new_page()
    p.set_default_timeout(25000)
    try:
        resp = p.goto(url, wait_until='domcontentloaded')
        p.wait_for_timeout(3500)
        d = p.evaluate(JS)
    except Exception as e:
        out['error'] = str(e)[:200]
        p.close()
        return out
    out['http'] = resp.status if resp else None
    body = d.get('body') or ''
    login_url = re.search(r'/login|/accounts/login|checkpoint', d.get('url') or '', re.I)
    wall_words = re.search(WALL, body[:3000], re.I)
    name = d.get('ogTitle') or re.sub(r'\s*[|\-–]\s*(Facebook|Instagram).*$', '', d.get('title') or '')
    desc = d.get('ogDesc') or d.get('desc')
    usable_body = len(body) > 400 and not (login_url or (wall_words and len(body) < 1500))
    if login_url or (not usable_body and not desc):
        out['status'] = 'login_wall'
        p.close()
        return out
    out['status'] = 'read' if usable_body else 'share_card_only'
    out['name'] = name or None
    about = desc or ''
    if kind == 'facebook':
        about = re.sub(r'^[\d,.]+[KkMm]?\s+likes?\s*·?\s*[\d,.]*[KkMm]?\s*(talking about this)?\.?\s*', '', about).strip()
        about = re.sub(r'^[\d,.]+[KkMm]?\s+(people )?(like|follow) this\.?\s*', '', about).strip()
        nm = re.escape((name or '').strip())
        if nm:
            about = re.sub(r'^' + nm + r'\.\s*', '', about).strip()
        about = re.sub(r'^([\d,.]+[KkMm]?\s+(followers|likes|were here|talking about this)\s*[·.]?\s*)+', '', about, flags=re.I).strip()
    else:
        m = re.search(r'Followers?,.*?Posts?\s*-\s*(.*)$', about)
        about = ''
    out['about'] = about if about and len(about) > 15 and not re.search(WALL, about, re.I) else None
    text = body if usable_body else ''
    out['phones'] = sorted({digits10(m) for m in re.findall(PHONE_RX, text) if digits10(m)})[:3]
    out['emails'] = sorted({e.lower() for e in re.findall(EMAIL_RX, text, re.I) if not re.search(BAD_EMAIL, e, re.I)})[:3]
    hrs = re.findall(r'((?:Always open|Open now|Closed now|Opens? (?:at )?\d{1,2}(?::\d{2})?\s*(?:AM|PM))[^\n·]{0,40})', text)
    out['hours_hint'] = hrs[:3]
    fol = re.search(r'([\d,.]+[KkMm]?)\s+(followers|likes)', (desc or '') + ' ' + text[:2000], re.I)
    out['followers'] = fol.group(1) if fol else None
    # Pictures: social CDN links expire, so keep copies in the private radix-reads bucket.
    imgs, kept = (d.get('imgs') or []), []
    if d.get('ogImage'):
        imgs = [{'src': d['ogImage'], 'alt': 'share image', 'w': 0, 'h': 0}] + imgs
    seen = set()
    for i, im in enumerate(imgs):
        if im['src'] in seen or len(kept) >= 8:
            continue
        seen.add(im['src'])
        try:
            data = urllib.request.urlopen(urllib.request.Request(im['src'], headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read()
            if len(data) < 6000:
                continue
            path = store_image(lead_id, f'social-{kind}-{len(kept)+1}.jpg', data)
            kept.append({'src': im['src'], 'stored': path, 'alt': im.get('alt') or '', 'w': im.get('w') or 0, 'h': im.get('h') or 0,
                         'cls': 'social', 'inHeader': False, 'bytes': len(data)})
        except Exception as e:
            log(lead_id, 'social_image_failed', False, {'error': str(e)[:120]})
    out['images'] = kept
    try:
        out['shot'] = store_image(lead_id, f'social-{kind}-page.jpg', p.screenshot(type='jpeg', quality=65))
    except Exception:
        pass
    p.close()
    return out
