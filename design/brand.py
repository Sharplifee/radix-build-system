#!/usr/bin/env python3
"""Job 4: use a business's own brand color inside a Radix style without breaking readability.

brand_color(facts)              -> '#rrggbb' or None (reads the fact sheet's `brand` block; ignores greys, black, white)
brand_css(style, hex)           -> CSS text to put right after the style's base.css (overrides accent colors in light and dark)
brand_vars(style, hex)          -> {'light': {...}, 'dark': {...}} the same values as a dict (the contrast check uses this)

Rules: the hue stays the business's own. Lightness moves until
  - button text (on_accent) on the accent reaches 4.5:1, and
  - the accent used as text (accent_ink) reaches 4.5:1 on the page background and on the card surface,
separately for light and dark. Styles marked brand strength 'muted' lower the saturation first.
If the brand color is a grey, near-black or near-white, the style keeps its own accent.

CLI: python3 design/brand.py <style_id> <fact_sheet.json | #hex>   prints the CSS override"""
import colorsys, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AA = 4.5


def parse(c):
    if not c or not isinstance(c, str): return None
    c = c.strip().lower()
    m = re.match(r"rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.]+%?))?\s*\)", c)
    if m:
        a = m.group(4)
        if a is not None:
            a = float(a[:-1]) / 100 if a.endswith('%') else float(a)
            if a < 0.6: return None
        return tuple(int(round(float(m.group(i)))) for i in (1, 2, 3))
    m = re.match(r"#([0-9a-f]{3}|[0-9a-f]{6})$", c)
    if m:
        h = m.group(1)
        if len(h) == 3: h = ''.join(x * 2 for x in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return None


def hexs(rgb): return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    la, lb = lum(parse(a) if isinstance(a, str) else a), lum(parse(b) if isinstance(b, str) else b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hls(rgb): return colorsys.rgb_to_hls(*(v / 255 for v in rgb))


def from_hls(h, l, s): return tuple(v * 255 for v in colorsys.hls_to_rgb(h, l, s))


def is_neutral(rgb):
    h, l, s = hls(rgb)
    return s < 0.18 or l < 0.08 or l > 0.94 or (max(rgb) - min(rgb)) < 28


def brand_color(facts):
    """Pick the business's main brand color from a fact sheet (the `facts` object or the whole row)."""
    if not facts: return None
    f = facts.get('facts', facts)
    b = f.get('brand') or {}
    if isinstance(b, dict) and b.get('accent'):  # simple sample fact sheets
        rgb = parse(b['accent'])
        return hexs(rgb) if rgb and not is_neutral(rgb) else None
    cands = []
    for btn in (b.get('buttons') or []):
        cands.append(btn.get('bg'))
    cands += [b.get('linkColor'), b.get('headerBg'), b.get('h1Color')]
    counts = {}
    for c in cands:
        rgb = parse(c)
        if rgb and not is_neutral(rgb): counts[rgb] = counts.get(rgb, 0) + 1
    if not counts: return None
    best = max(counts.items(), key=lambda kv: (kv[1], hls(kv[0])[2]))[0]
    return hexs(best)


def _fit(h, l, s, test, direction):
    """Move lightness in `direction` (-1 darker, +1 lighter) until test(rgb) passes."""
    for _ in range(120):
        rgb = from_hls(h, l, s)
        if test(rgb): return rgb
        l = min(1, max(0, l + 0.01 * direction))
    return from_hls(h, l, s)


def brand_vars(style, brand_hex):
    rgb = parse(brand_hex) if brand_hex else None
    if not rgb or is_neutral(rgb): return None
    h, l, s = hls(rgb)
    if style.get('brand', {}).get('strength') == 'muted': s = min(s, 0.45)
    out = {}
    for mode in ('light', 'dark'):
        c = style['colors'][mode]
        bg, surf = c['bg'], c['surface']
        dark_mode = lum(parse(bg)) < 0.2
        # accent (button fill): pick white or near-black text, whichever the brand lightness suits, then fit
        start_l = l if not dark_mode else max(l, 0.55)
        trial = from_hls(h, start_l, s)
        on = '#ffffff' if ratio('#ffffff', trial) >= ratio('#111111', trial) else '#111111'
        if dark_mode and on == '#ffffff' and start_l < 0.5: on = '#ffffff'
        direction = -1 if on == '#ffffff' else +1
        acc = _fit(h, start_l, s, lambda x: ratio(on, x) >= AA + 0.1, direction)
        # accent as text: must read on bg and surface
        ink_dir = -1 if not dark_mode else +1
        ink = _fit(h, l if not dark_mode else max(l, 0.6), s,
                   lambda x: ratio(x, bg) >= AA + 0.1 and ratio(x, surf) >= AA + 0.1, ink_dir)
        out[mode] = {'accent': hexs(acc), 'on_accent': on, 'accent_ink': hexs(ink)}
    return out


def brand_css(style, brand_hex):
    v = brand_vars(style, brand_hex)
    if not v: return ''
    blk = lambda d: ';'.join(f"--rx-{k.replace('_', '-')}:{x}" for k, x in d.items())
    return ("/* brand color " + brand_hex + " fitted by design/brand.py */\n"
            ":root{" + blk(v['light']) + "}\n"
            "@media(prefers-color-scheme:dark){:root:not([data-theme=light]){" + blk(v['dark']) + "}}\n"
            ":root[data-theme=dark]{" + blk(v['dark']) + "}\n")


def load_style(sid):
    return json.load(open(os.path.join(HERE, 'styles', sid, 'style.json')))


if __name__ == '__main__':
    if len(sys.argv) != 3: print(__doc__); sys.exit(2)
    st = load_style(sys.argv[1]); arg = sys.argv[2]
    hx = arg if arg.startswith('#') else brand_color(json.load(open(arg)))
    css = brand_css(st, hx)
    print(css or f'/* no usable brand color ({hx}); style keeps its own accent */')
