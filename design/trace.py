"""Where every part of a redesign came from (Connor, Dec 22 2026): which picked website, where on it, what was changed for the
business and why. So anything he dislikes can be traced to its source and never used again, and anything he loves can be found again.

A layer he blocks for one reference (radix_reference_notes, verdict 'avoid') has to come from another picked design from then on."""
from design import style_engine as SE

LAYERS = {   # key: (name people see, the settings that make it up)
 'top': ('Top of the page', ['hero', 'hero_text', 'hero_frame', 'hero_height']),
 'headline': ('Headline lettering', ['headline_font', 'headline_size', 'headline_weight', 'headline_case', 'headline_tracking']),
 'body': ('Reading text', ['body_font']), 'labels': ('Small labels', ['labels']), 'colors': ('Colors', ['colors']), 'rhythm': ('Light and dark sections', ['tones']),
 'offers': ('Services or menu layout', ['services']), 'about': ('About section layout', ['about']), 'photos': ('Photo layout', ['gallery']), 'photo_look': ('How photos are treated', ['photo_treatment']),
 'reviews': ('Review layout', ['quotes']), 'buttons': ('Buttons', ['button_shape', 'button_fill']), 'corners': ('Corners and shadows', ['corners', 'shadows']),
 'spacing': ('Spacing and width', ['spacing', 'width']), 'lines': ('Dividing lines', ['rules']), 'order': ('Order of the sections', ['order'])}
FIELD_LAYER = {f: k for k, (_, fs) in LAYERS.items() for f in fs}
SAY = {'services': 'offers', 'proof': 'reviews', 'gallery': 'photos', 'inverse': 'flipped light/dark', 'base': 'main background', 'alt': 'second background', 'band': 'colored band'}


def say(key, rec):
    """A layer in plain words."""
    if key == 'colors': return ', '.join(f'{n} {rec["colors"][k]}' for k, n in (('bg', 'background'), ('text', 'text'), ('accent', 'buttons and highlights'), ('band', 'band')) if rec['colors'].get(k))
    if key == 'rhythm': return ', '.join(f'{SAY.get(k, k)}: {SAY.get(v, v)}' for k, v in rec['tones'].items())
    if key == 'order': return ', then '.join(SAY.get(k, k) for k in rec['order'] if k != 'more')
    out = []
    for f in LAYERS[key][1]:
        why = dict(SE.FIELDS[f]).get(rec[f]); out.append(why or (f'{f.split("_")[-1]} {rec[f]}' if f.startswith('headline_') and f != 'headline_font' else rec[f].replace('-', ' ')))
    return ', '.join(out)


def borrow(rec, x, recs):
    """Layers taken from other picked designs because he blocked this one's."""
    rec = dict(rec)
    for key, rid in (x.get('borrow') or {}).items():
        for f in LAYERS[key][1]: rec[f] = recs[str(rid)][f]
    return rec


def build(ref, base, x, st, refs, seen, page):
    """base: the reference as studied. x: the decision for this business. st: the finished style. seen: {ref id: where each layer is on its screenshot}.
    page: what came from the business itself."""
    final = st['rec']; adapted = x.get('adapt') or {}; why = x.get('adapt_why') or {}; out = []
    snap = lambda r: {'id': r['id'], 'name': r['brand_name'], 'url': r['url'], 'found_under': r['search_label'], 'top_shot': r.get('screenshot'), 'full_shot': r.get('full_screenshot') or r.get('screenshot')}
    for key, (title, fields) in LAYERS.items():
        src = refs.get(str((x.get('borrow') or {}).get(key))) or ref; ch = [f for f in fields if f in adapted and adapted[f] != base.get(f)] or (['colors'] if key == 'colors' and (x.get('accent') or x.get('deep')) and final['colors'] != borrow(base, x, page['recs'])['colors'] else [])
        turned = not ch and key != 'order' and any(final[f] != (borrow(base, x, page['recs'])).get(f) for f in fields if f not in ('colors', 'tones'))
        moved = key == 'order' and list(final['order']) != list(base['order'])
        e = {'key': key, 'title': title, 'now': say(key, final), 'from': snap(src), 'how': 'changed' if ch or moved else 'turned' if turned else 'as is', 'seen': (seen.get(str(src['id'])) or {}).get(key)}
        if ch or moved or turned: e['was'] = say(key, base)
        if ch: e['why'] = '; '.join(dict.fromkeys(str(why[f]) for f in ch if why.get(f))) or None
        elif moved: e['why'] = why.get('order') or 'Set for what this business has to show first.'
        elif turned: e['why'] = 'The same design arranged the other way, because only one of your picks suited this business.'
        elif key in (x.get('borrow') or {}): e['why'] = f"You blocked this part of {ref['brand_name']}, so it comes from {src['brand_name']}."
        out.append(e)
    return {'reference': snap(ref), 'fit': x.get('fit'), 'why': x.get('why'), 'opens': st['native'], 'layers': out, 'own': page['own']}
