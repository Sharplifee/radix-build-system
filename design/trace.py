"""Where every part of a redesign came from (Connor, Dec 22 2026): which picked website, where on it, what was changed for the
business and why. So anything he dislikes can be traced to its source and never used again, and anything he loves can be found again.

A layer he blocks for one reference (radix_reference_notes, verdict 'avoid') has to come from another picked design from then on."""
from design import style_engine as SE

LAYERS = {   # key: (name people see, the settings that make it up)
 'menu': ('Header and menu', []), 'motion': ('Movement and things to play with', []),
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


def build(ref, x, sources, seen, own, opens):
    """sources: {part: what the page's designer says it took from the reference}. seen: where each part is on the reference's screenshot. own: what came from the business."""
    r = {'id': ref['id'], 'name': ref['brand_name'], 'url': ref['url'], 'found_under': ref['search_label'], 'top_shot': ref.get('screenshot'), 'full_shot': ref.get('full_screenshot') or ref.get('screenshot')}
    out = [{'key': k, 'title': title, 'now': str(sources.get(k) or 'Follows the reference.')[:400], 'from': r, 'how': 'as is', 'seen': (seen or {}).get(k)} for k, (title, _) in LAYERS.items()]
    c = next(e for e in out if e['key'] == 'colors')
    if x.get('accent') or x.get('deep'): c['how'] = 'changed'; c['was'] = "the reference's own colors"; c['why'] = (x.get('adapt_why') or {}).get('colors') or 'Fitted to this business.'
    return {'reference': r, 'fit': x.get('fit'), 'why': x.get('why'), 'opens': opens, 'layers': out, 'own': own}
