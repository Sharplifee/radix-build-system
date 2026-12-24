"""Turns the study of a picked design (its recipe) into a working style: colors, fonts, spacing and which layout each block uses.
The layouts themselves live in core.css. Nothing here has a look of its own: every choice comes from the recipe."""
import colorsys, os, re
HERE = os.path.dirname(os.path.abspath(__file__))

FONTS = {  # name: (css family, google spec, fallback, extra css)
 'Inter Tight': ('Inter Tight', 'Inter+Tight:wght@400;500;600;700;800', 'sans', ''), 'Inter': ('Inter', 'Inter:wght@400;500;600;700', 'sans', ''),
 'DM Sans': ('DM Sans', 'DM+Sans:wght@400;500;600;700', 'sans', ''), 'Manrope': ('Manrope', 'Manrope:wght@400;500;600;700;800', 'sans', ''),
 'Hanken Grotesk': ('Hanken Grotesk', 'Hanken+Grotesk:wght@400;500;600;700;800', 'sans', ''), 'Space Grotesk': ('Space Grotesk', 'Space+Grotesk:wght@400;500;600;700', 'sans', ''),
 'Archivo': ('Archivo', 'Archivo:wght@400;500;600;700;800', 'sans', ''), 'Archivo Wide': ('Archivo', 'Archivo:wdth,wght@125,400;125,600;125,700;125,800', 'sans', 'font-stretch:125%'),
 'Poppins': ('Poppins', 'Poppins:wght@400;500;600;700', 'sans', ''), 'Nunito': ('Nunito', 'Nunito:wght@400;600;700;800', 'sans', ''), 'Syne': ('Syne', 'Syne:wght@400;600;700;800', 'sans', ''),
 'Anton': ('Anton', 'Anton', 'cond', ''), 'Bebas Neue': ('Bebas Neue', 'Bebas+Neue', 'cond', ''), 'Barlow Condensed': ('Barlow Condensed', 'Barlow+Condensed:wght@400;500;600;700;800', 'cond', ''), 'Oswald': ('Oswald', 'Oswald:wght@400;500;600;700', 'cond', ''),
 'Instrument Serif': ('Instrument Serif', 'Instrument+Serif', 'serif', ''), 'Playfair Display': ('Playfair Display', 'Playfair+Display:wght@400;500;600;700', 'serif', ''),
 'Cormorant Garamond': ('Cormorant Garamond', 'Cormorant+Garamond:wght@400;500;600;700', 'serif', ''), 'Fraunces': ('Fraunces', 'Fraunces:wght@400;500;600;700', 'serif', ''),
 'Newsreader': ('Newsreader', 'Newsreader:wght@400;500;600;700', 'serif', ''), 'Libre Caslon Display': ('Libre Caslon Display', 'Libre+Caslon+Display', 'serif', ''), 'Bodoni Moda': ('Bodoni Moda', 'Bodoni+Moda:wght@400;500;600;700', 'serif', ''),
 'JetBrains Mono': ('JetBrains Mono', 'JetBrains+Mono:wght@400;500;700', 'mono', ''),
}
SINGLE = {'Anton', 'Bebas Neue', 'Instrument Serif', 'Libre Caslon Display'}   # one weight only
FALL = {'sans': 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif', 'cond': '"Arial Narrow",Impact,sans-serif', 'serif': 'Georgia,"Times New Roman",serif', 'mono': 'ui-monospace,Menlo,monospace'}
_heads = ', '.join(FONTS)
FIELDS = {
 'hero': [('cover', 'one big photo fills the top, words sit on it'), ('split', 'words one side, photo the other'), ('statement', 'very large headline across the page, photo below or behind it'), ('centered', 'headline centered, photo below'), ('offset', 'lots of empty space, photo pushed to one edge, headline low on the other side')],
 'hero_text': [('bottom-left', ''), ('middle-left', ''), ('center', '')],
 'hero_frame': [('full', 'photo runs edge to edge'), ('inset', 'photo sits inside a margin with rounded corners')],
 'hero_height': [('tall', 'fills the screen'), ('medium', '')],
 'headline_size': [('medium', ''), ('large', ''), ('huge', 'one of the biggest things on the page')],
 'headline_font': [(f, '') for f in FONTS], 'headline_weight': [('300', ''), ('400', ''), ('500', ''), ('600', ''), ('700', ''), ('800', '')],
 'headline_case': [('normal', ''), ('upper', 'all capitals')], 'headline_tracking': [('tight', ''), ('normal', ''), ('wide', '')],
 'body_font': [(f, '') for f in FONTS if FONTS[f][2] in ('sans', 'serif') and f not in SINGLE],
 'labels': [('mono', 'small monospaced labels above headings'), ('caps', 'small spaced capitals'), ('plain', 'small ordinary text'), ('pill', 'label inside a small rounded tag')],
 'services': [('cards', 'filled boxes'), ('outlined', 'boxes with a thin border'), ('lines', 'rows split by thin lines'), ('tiles', 'large blocks of uneven size'), ('columns', 'plain text columns, no boxes')],
 'about': [('media-right', ''), ('media-left', ''), ('centered', 'narrow centered text'), ('columns', 'heading left, text right')],
 'gallery': [('grid', 'even grid'), ('mosaic', 'one large photo with smaller ones'), ('wide', 'full-width photos stacked'), ('collage', 'photos of different sizes, staggered with empty space')],
 'quotes': [('cards', ''), ('large', 'one or two very large quotes'), ('lines', '')],
 'corners': [('sharp', ''), ('slight', ''), ('round', '')], 'button_shape': [('square', ''), ('slight', ''), ('pill', '')], 'button_fill': [('accent', 'filled with the accent color'), ('ink', 'filled black or white'), ('outline', '')],
 'spacing': [('compact', ''), ('roomy', ''), ('vast', 'very large empty areas between blocks')], 'width': [('contained', ''), ('wide', 'content runs close to the screen edges')],
 'rules': [('none', ''), ('lines', 'thin lines between sections'), ('grid', 'thin vertical lines down the page')], 'shadows': [('none', ''), ('soft', '')],
 'photo_treatment': [('natural', ''), ('black-and-white', ''), ('dimmed', 'darkened photos')],
}
TONE_KEYS = ('hero', 'services', 'about', 'gallery', 'proof', 'contact', 'footer'); BLOCKS = ('services', 'about', 'gallery', 'proof')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def valid(d):
    c = d.get('colors') or {}
    return all(str(d.get(k)) in {v for v, _ in o} for k, o in FIELDS.items()) and all(HEX.match(str(c.get(k) or '')) for k in ('bg', 'alt', 'text', 'accent', 'inverse')) \
        and sorted(d.get('order') or []) == sorted(BLOCKS) and all((d.get('tones') or {}).get(k) in ('base', 'alt', 'inverse', 'band') for k in TONE_KEYS)


def clean(d):
    r = {k: str(d[k]) for k in FIELDS}; c = d['colors']
    r['colors'] = {k: c[k].lower() for k in ('bg', 'alt', 'text', 'accent', 'inverse')}; r['colors']['band'] = c['band'].lower() if HEX.match(str(c.get('band') or '')) else None
    r['order'] = list(d['order']); r['tones'] = {k: d['tones'][k] for k in TONE_KEYS}; r['feel'] = str(d.get('feel') or '')[:200]
    return r


# ---------- color ----------
def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def hexc(c): return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in c)
def lum(h):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = (f(v / 255) for v in rgb(h)); return .2126 * r + .7152 * g + .0722 * b
def contrast(a, b): x, y = sorted((lum(a), lum(b)), reverse=True); return (x + .05) / (y + .05)
def mix(a, b, t): return hexc(tuple(x * (1 - t) + y * t for x, y in zip(rgb(a), rgb(b))))
def dark(h): return lum(h) < .22
def fit(c, bg, need):
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb(c))); step = .02 if dark(bg) else -.02
    for _ in range(60):
        if contrast(hexc(tuple(v * 255 for v in colorsys.hls_to_rgb(h, l, s))), bg) >= need: break
        l = min(1, max(0, l + step))
    return hexc(tuple(v * 255 for v in colorsys.hls_to_rgb(h, l, s)))
def saturation(h):
    r = [v / 255 for v in rgb(h)]; return max(r) - min(r)
def ink(bg): return max(('#0b0b0b', '#ffffff'), key=lambda x: contrast(x, bg))


def tone(bg, text, accent, fill):
    text = fit(text, bg, 9) if contrast(text, bg) >= 3 else ink(bg)
    btn = text if fill in ('ink', 'outline') or contrast(accent, bg) < 1.6 else accent
    on = '#ffffff' if contrast('#ffffff', btn) >= 3.4 else ink(btn)      # white on a mid color, as real sites do; the color is deepened a touch to stay readable
    if contrast(on, btn) < 4.5: btn = fit(btn, on, 4.5)
    return {'bg': bg, 'surface': mix(bg, text, .055), 'surface2': mix(bg, text, .1), 'text': text, 'muted': fit(mix(text, bg, .34), bg, 5), 'line': mix(bg, text, .17),
            'accent': btn, 'on-accent': on, 'accent-ink': fit(accent, bg, 4.6)}


def modes(rec):
    c = rec['colors']; fill = rec['button_fill']; bg = c['bg']; inv = c['inverse']
    if dark(inv) == dark(bg): inv = '#0e0e0e' if not dark(bg) else '#f6f5f2'
    alt = c['alt'] if dark(c['alt']) == dark(bg) else mix(bg, c['text'], .06)
    band = c['band'] if c['band'] and contrast(c['band'], bg) > 1.25 else (c['accent'] if contrast(c['accent'], bg) > 1.6 and colorsys.rgb_to_hls(*(v / 255 for v in rgb(c['accent'])))[2] > .25 else inv)
    band = fit(band, ink(band), 6)      # words on the band stay easy to read
    def pack(bg, alt, text, inv):
        return {'base': tone(bg, text, c['accent'], fill), 'alt': tone(alt, text, c['accent'], fill), 'inverse': tone(inv, ink(inv), c['accent'], fill), 'band': tone(band, ink(band), ink(band), 'ink')}
    native = pack(bg, alt, c['text'], inv)
    other = pack(inv, mix(inv, ink(inv), .07), ink(inv), bg)
    return {'dark' if dark(bg) else 'light': native, 'light' if dark(bg) else 'dark': other}, ('dark' if dark(bg) else 'light')


def difference(a, b):
    return sum(a[k] != b[k] for k in ('hero', 'headline_font', 'services', 'about', 'gallery', 'corners', 'headline_case')) + 3 * (dark(a['colors']['bg']) != dark(b['colors']['bg']))


FLIP = {'services': {'cards': 'lines', 'outlined': 'lines', 'lines': 'outlined', 'tiles': 'cards', 'columns': 'lines'}, 'about': {'media-right': 'media-left', 'media-left': 'media-right', 'centered': 'columns', 'columns': 'centered'},
        'gallery': {'grid': 'mosaic', 'mosaic': 'grid', 'wide': 'mosaic', 'collage': 'mosaic'}, 'hero': {'cover': 'split', 'split': 'cover', 'statement': 'split', 'centered': 'split', 'offset': 'split'}}


def make(ref, rec, flip=False, adapt=None):
    """-> style dict: {'id','ref','css','google','classes':{...},'order':[...],'native':'light|dark','flip'}"""
    rec = dict(rec); adapt = adapt or {}
    rec.update(adapt.get('adapt') or {}); rec['order'] = adapt.get('order') or rec['order']      # fitted to this business
    if adapt.get('accent'): rec['colors'] = {**rec['colors'], 'accent': str(adapt['accent']).lower()}      # the business's own color on its buttons
    if adapt.get('deep') and contrast(str(adapt['deep']), '#ffffff') >= 5:      # and its own shade on the big dark areas, never another company's green
        c, d = dict(rec['colors']), str(adapt['deep']).lower(); own = c['accent'] if adapt.get('accent') else None
        for k in ('bg', 'alt', 'inverse', 'band'):
            if c.get(k) and dark(c[k]): c[k] = d if k != 'alt' else mix(d, '#ffffff', .07)
            elif c.get(k) and k in ('alt', 'band') and saturation(c[k]) > .06: c[k] = mix('#ffffff', d, .07) if k == 'alt' else (own or d)
        if dark(c['text']): c['text'] = mix(d, '#000000', .45)
        if not dark(c['bg']) and not dark(c['inverse']): c['inverse'] = d
        rec['colors'] = c
    m, native = modes(rec); native = adapt.get('opens') or native
    if flip:                      # the same picked design, arranged the other way round and opening in its opposite light/dark
        for k, t in FLIP.items(): rec[k] = t[rec[k]]
        native = 'light' if native == 'dark' else 'dark'
    hf, bf = FONTS[rec['headline_font']], FONTS[rec['body_font']]
    stack = lambda f: f'"{f[0]}",' + FALL[f[2]]
    size = {'medium': (34, 4.3, 60), 'large': (38, 6, 88), 'huge': (42, 8.6, 132)}[rec['headline_size']]
    cond = 1.18 if hf[2] == 'cond' else .86 if hf[3] else 1
    sec = {'compact': (48, 6, 84), 'roomy': (60, 8.5, 128), 'vast': (72, 12, 190)}[rec['spacing']]
    r = {'sharp': (0, 0), 'slight': (8, 6), 'round': (20, 14)}[rec['corners']]; br = {'square': 0, 'slight': 8, 'pill': 999}[rec['button_shape']]
    weight = '400' if rec['headline_font'] in SINGLE else max('400', rec['headline_weight'])
    v = {'font-head': stack(hf), 'font-body': stack(bf), 'head-weight': weight, 'head-stretch': '125%' if hf[3] else '100%', 'head-case': 'uppercase' if rec['headline_case'] == 'upper' else 'none',
         'head-tracking': {'tight': '-.03em', 'normal': '-.005em', 'wide': '.03em'}[rec['headline_tracking']], 'head-line': '.98' if hf[2] == 'cond' or rec['headline_case'] == 'upper' else '1.04',
         'h1': f'clamp({size[0] * cond:.0f}px,{size[1] * cond:.2f}vw,{size[2] * cond:.0f}px)', 'h2': f'clamp({28 * cond:.0f}px,{(3.4 if size[2] < 80 else 4.4) * cond:.2f}vw,{(44 if size[2] < 80 else 62) * cond:.0f}px)', 'h3': f'{20 * cond:.0f}px',
         'sec': f'clamp({sec[0]}px,{sec[1]}vw,{sec[2]}px)', 'r': f'{r[0]}px', 'r-sm': f'{r[1]}px', 'r-btn': f'{br}px', 'maxw': '1480px' if rec['width'] == 'wide' else '1200px',
         'shadow': '0 10px 34px rgba(0,0,0,.10)' if rec['shadows'] == 'soft' else 'none', 'photo': {'natural': 'none', 'black-and-white': 'grayscale(1) contrast(1.05)', 'dimmed': 'brightness(.82)'}[rec['photo_treatment']]}
    css = [f"/* Radix style made from picked design {ref['id']} */", ':root{' + ';'.join(f'--rx-{k}:{x}' for k, x in v.items()) + '}']
    vs = lambda t: ';'.join(f'--rx-{k}:{x}' for k, x in t.items())
    for mode, t in m.items():
        for name in ('base', 'alt', 'inverse', 'band'):
            sel = f':root[data-theme={mode}]' + ('' if name == 'base' else f' .t-{name}'); css.append(f'{sel}{{{vs(t[name])}' + (f';color-scheme:{mode}' if name == 'base' else '') + '}')
    css.append(':root:not([data-theme]){' + vs(m[native]['base']) + '}')
    css.append(open(os.path.join(HERE, 'core.css')).read())
    cv = tone('#101010', '#ffffff', rec['colors']['accent'], rec['button_fill'])     # on a dark photo the button has to stand out
    css.append(f".rx main>.h-cover.rx-has-media{{--rx-accent:{cv['accent']};--rx-on-accent:{cv['on-accent']}}}")
    for mode, t in m.items():
        if dark(t[rec['tones']['hero']]['bg']): css.append(f':root[data-theme={mode}] .rx-header .rx-logo{{background:#fff;padding:4px 8px;border-radius:var(--rx-r-sm)}}')
    fams = list(dict.fromkeys([hf[1], bf[1]] + ([FONTS['JetBrains Mono'][1]] if rec['labels'] == 'mono' else [])))
    tones = dict(rec['tones'])
    return {'id': f"ref-{ref['id']}" + ('-flip' if flip else ''), 'ref': ref['id'], 'css': '\n'.join(css), 'google': 'https://fonts.googleapis.com/css2?' + '&'.join('family=' + f for f in fams) + '&display=swap',
            'native': native, 'flip': flip, 'order': rec['order'], 'tones': tones, 'rec': rec,
            'body': f"rx lab-{rec['labels']} rules-{rec['rules']} btn-{rec['button_fill']}"}
