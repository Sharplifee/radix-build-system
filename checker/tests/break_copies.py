#!/usr/bin/env python3
"""Job 6 proof: take one good built page, break it on purpose in many ways, and show each copy fails for the right reason.
Usage: python3 checker/tests/break_copies.py --lead <lead_id> --version a --file <good.html> [--out DIR]
Every copy is checked with --no-save --no-vision so nothing is written. Exit 0 only if every broken copy fails on the expected check
and the untouched page passes."""
import argparse, json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ap = argparse.ArgumentParser(); ap.add_argument('--lead', required=True); ap.add_argument('--version', default='a'); ap.add_argument('--file', required=True); ap.add_argument('--out', default='/tmp/rx-broken')
A = ap.parse_args(); os.makedirs(A.out, exist_ok=True)
good = open(A.file, encoding='utf-8').read()
sid = re.search(r'<script data-site="([^"]+)"', good).group(1)
tel = re.search(r'href="tel:(\d+)"', good)


def before(tag, add): return lambda h: h.replace(tag, add + tag, 1)


def wrong_phone(h):
    d = tel.group(1); w = d[:-1] + str((int(d[-1]) + 1) % 10)
    h = h.replace(f'tel:{d}', f'tel:{w}')
    return re.sub(r'\(\d{3}\) \d{3}-\d{4}', f'({w[-10:-7]}) {w[-7:-4]}-{w[-4:]}', h)


CASES = [  # (name, change, check that must fail, words that must appear in its problem)
    ('wrong phone number', wrong_phone, 'facts', 'not in the fact sheet'),
    ('tracking notice in the footer', before('</footer>', '<p>This site records visits so we can improve it.</p>'), 'required', 'tracking notice'),
    ('cookie banner', before('</body>', '<div class="cookie-banner" style="position:fixed;bottom:0;left:0;right:0;background:#222;color:#fff;padding:14px">We use cookies to improve your experience. <button>Accept</button></div>'), 'required', 'notice'),
    ('old data-rx-notice back', before('</footer>', '<div data-rx-notice>Visits to this page are recorded.</div>'), 'required', 'data-rx-notice'),
    ('element wider than the screen', before('</h1>', '<span style="display:block;width:1700px;height:8px;background:#ccc"></span>'), 'layout', 'wider than the screen'),
    ('placeholder text', lambda h: re.sub(r'(<section id="about"[^>]*>.*?<p[^>]*>)', r'\1Lorem ipsum dolor sit amet, consectetur adipiscing elit. ', h, count=1, flags=re.S), 'filler', 'lorem'),
    ('wrong tracker site id', lambda h: h.replace(f'data-site="{sid}"', 'data-site="some-other-site-a"'), 'required', 'expected'),
    ('footer line missing', lambda h: h.replace('Site preview by Williams &amp; Co&trade;', '').replace('Site preview by Williams & Co™', ''), 'required', 'footer line'),
    ('made-up claim (year and price)', before('</h1>', ' <small>Serving Utah since 1987. Haircuts from $19.</small>'), 'facts', 'not in the fact sheet'),
    ('wrong hours', lambda h: re.sub(r'(Sat(?:urday)?[^<]{0,6}?)\b10\s*am', r'\g<1>9 am', h, count=1, flags=re.I), 'facts', 'hours'),
    ('broken picture', before('</h1>', '<img src="https://radix-sites.vercel.app/no-such-picture.jpg" alt="shop" width="300" height="200">'), 'filler', 'picture'),
    ('link that goes nowhere', before('</h1>', ' <a class="btn" data-track="cta-extra" href="#">Book now</a>'), 'filler', 'goes nowhere'),
    ('overlapping text', before('</h1>', '<span style="position:absolute;margin-top:-40px;margin-left:-200px;font-size:30px">Overlap here now</span>'), 'layout', 'overlapping'),
    ('Supabase key in the page', before('</body>', '<script>var k="sb_publishable_ABCDEFGHijklmnop1234";</script>'), 'required', 'Supabase key'),
    ('light/dark switch does nothing', lambda h: h.replace("d.setAttribute('data-theme',n)", "void 0"), 'theme', 'does not change'),
    ('dark mode unreadable', before('</style>', ':root[data-theme=dark]{--tx:#1a1d24;--mut:#22252c}'), 'theme', 'hard to read'),
    ('main button without data-track', lambda h: h.replace('data-track="cta-hero"', ''), 'required', 'data-track'),
    ('empty section', before('<footer', '<section data-sec="gallery"><div class="w"></div></section>'), 'filler', 'empty section'),
    ('picture not from the fact sheet', before('</h1>', '<img src="https://upload.wikimedia.org/wikipedia/commons/thumb/4/47/PNG_transparency_demonstration_1.png/280px-PNG_transparency_demonstration_1.png" alt="x" width="280" height="210">'), 'images', 'not from the fact sheet'),
    ('script error on the page', before('</body>', '<script>window.doesNotExist.boom()</script>'), 'loads', 'page error'),
]


def run(path):
    p = subprocess.run(['python3', 'checker/check.py', '--lead', A.lead, '--version', A.version, '--file', path, '--no-save', '--no-vision', '--site-id', sid],
                       cwd=ROOT, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


rc, v = run(A.file)
ok_all = rc == 0 and v['pass']
print(f"{'untouched page':34} exit={rc} pass={v['pass']} score={v['score']}  {'; '.join(v['problems'][:2])[:160]}")
report = [{'case': 'untouched page', 'expect': 'pass', 'exit': rc, 'pass': v['pass'], 'score': v['score'], 'problems': v['problems'], 'right_reason': ok_all}]
for name, fn, check, words in CASES:
    h = fn(good)
    if h == good: print(f'{name:34} COULD NOT APPLY'); ok_all = False; report.append({'case': name, 'applied': False}); continue
    path = os.path.join(A.out, re.sub(r'\W+', '-', name) + '.html'); open(path, 'w', encoding='utf-8').write(h)
    rc, v = run(path)
    hit = [p for p in v['problems'] if p.startswith(check + ':') and words.lower() in p.lower()]
    right = rc == 1 and v['pass'] is False and bool(hit)
    ok_all &= right
    print(f"{name:34} exit={rc} pass={v['pass']} score={v['score']:3} {'RIGHT REASON' if right else 'WRONG/MISSED'}: {(hit or v['problems'] or [''])[0][:150]}")
    report.append({'case': name, 'expect_check': check, 'exit': rc, 'pass': v['pass'], 'score': v['score'], 'right_reason': right, 'matched': hit[:2], 'problems': v['problems'][:6]})
json.dump(report, open(os.path.join(A.out, 'broken-report.json'), 'w'), indent=1)
print('ALL CAUGHT FOR THE RIGHT REASON' if ok_all else 'SOME CASES WRONG — see report', '|', os.path.join(A.out, 'broken-report.json'))
sys.exit(0 if ok_all else 1)
