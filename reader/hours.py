"""Turn opening-hours text into plain 12-hour lines (Mountain time, AM/PM)."""
import re

DAYS = {'mo': 'Mon', 'tu': 'Tue', 'we': 'Wed', 'th': 'Thu', 'fr': 'Fri', 'sa': 'Sat', 'su': 'Sun', 'ph': 'Holidays'}


def t12(hhmm):
    m = re.match(r'(\d{1,2}):?(\d{2})?', hhmm)
    if not m:
        return hhmm
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if h == 24:
        h = 0
    suf = 'AM' if h < 12 else 'PM'
    h12 = h % 12 or 12
    return f'{h12}:{mi:02d} {suf}'


def osm_to_lines(s):
    """'Mo-Fr 08:00-17:00; Sa 09:00-13:00; Su off' -> ['Mon–Fri 8:00 AM–5:00 PM', 'Sat 9:00 AM–1:00 PM', 'Sun closed']"""
    if not s:
        return []
    s = s.strip()
    if s == '24/7':
        return ['Open 24 hours, every day']
    out = []
    for part in s.split(';'):
        part = part.strip()
        if not part:
            continue
        m = re.match(r'^([A-Za-z,\- ]+?)\s+(.+)$', part)
        if not m:
            out.append(part)
            continue
        days, times = m.group(1), m.group(2).strip()

        def dname(d):
            return DAYS.get(d.strip().lower()[:2], d.strip())
        dd = re.sub(r'([A-Za-z]{2})', lambda x: dname(x.group(1)), days).replace('-', '–').replace(' ', '')
        if times.lower() in ('off', 'closed'):
            out.append(f'{dd} closed')
            continue
        tt = []
        for rng in times.split(','):
            r = re.match(r'(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})', rng.strip())
            tt.append(f'{t12(r.group(1))}–{t12(r.group(2))}' if r else rng.strip())
        out.append(f'{dd} ' + ', '.join(tt))
    return out


def ld_hours(ld_items):
    """Pull hours from schema.org data found on the site."""
    out = []
    for o in ld_items or []:
        oh = o.get('openingHours')
        if isinstance(oh, str):
            out += osm_to_lines(oh) if re.search(r'\d', oh) else []
        elif isinstance(oh, list):
            for x in oh:
                if isinstance(x, str):
                    out += osm_to_lines(x)
        for spec in o.get('openingHoursSpecification') or []:
            if not isinstance(spec, dict):
                continue
            days = spec.get('dayOfWeek')
            days = days if isinstance(days, list) else [days]
            dn = '/'.join(str(d).split('/')[-1][:3] for d in days if d)
            if spec.get('opens') and spec.get('closes'):
                out.append(f"{dn} {t12(spec['opens'])}–{t12(spec['closes'])}")
    seen, res = set(), []
    for x in out:
        if x.lower() not in seen:
            seen.add(x.lower())
            res.append(x)
    return res[:14]
