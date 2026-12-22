#!/usr/bin/env python3
"""One made-up sample page per picked design (and its flipped version), to look at. Not a business, never published.
Usage: preview.py <out folder> [photo urls...]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, 'builder')]
import build as B
from design import references as R, style_engine as SE
KIT = {'type': 'sample shop', 'label': 'Sample shop', 'names': {'offer': 'Services', 'photos': 'Photos', 'about': 'About'}, 'action': {'do': 'call', 'url': None, 'label': None}, 'second': None, 'email': 'hello@example.com', 'hours': ['Mon-Fri 9am-5pm', 'Sat 10am-2pm', 'Sunday closed']}
F = {'lead': {'name': 'Juniper & Main (sample)', 'phone': '(801) 555-0100', 'address': '100 N Main St, Anytown, UT 84000', 'city': 'Anytown'}, 'business': {'rating': 4.8, 'reviews': 212}, 'brief': KIT,
     'phones': ['(801) 555-0100'], 'emails': ['hello@example.com'], 'social': {'instagram': 'https://instagram.com/example'}, 'pages': []}
offer = lambda n, d=True, p=None: {'name': n, 'desc': 'One or two short lines about what the customer gets, in plain words.' if d else '', 'price': p}
C = {'headline': 'Good work, done close to home', 'subhead': 'A made-up shop used only to look at each picked design with ordinary small-business content in it.', 'services': [offer(n + ' service') for n in ('First', 'Second', 'Third', 'Fourth', 'Fifth')],
     'about': ['This sample shows how an About section reads: a few plain sentences about who the business is and what it cares about.', 'A second paragraph sits on its own, the way the business wrote it. Real pages only use words from the business itself.'],
     'highlights': ['Family owned since 1998', 'Open six days a week'], 'more': None, 'show_rating': True, 'reviews': [{'quote': 'Quick, kind and fair. They fixed it the same day and explained everything.', 'who': 'Sample A.'}, {'quote': 'I have been coming here for years and would not go anywhere else.', 'who': 'Sample B.'}]}
# a business with a lot to show: a long price list, online booking, a team, twelve photos, no phone-first
FULL = ({**F, 'brief': {**KIT, 'label': 'HVAC & sample salon', 'names': {'offer': 'Price list', 'photos': 'Our work', 'about': 'Our story'}, 'action': {'do': 'book', 'url': 'https://booking.example.com/juniper', 'label': 'Book online'}, 'second': {'do': 'call', 'url': None, 'label': None}}},
        {**C, 'services': [offer(f'Sample treatment number {n}', n % 3 == 0, f'${n * 5 + 20}') for n in range(1, 19)], 'more': {'title': 'Meet the team', 'items': [offer(n) for n in ('Dana', 'Sam', 'Ruth')]}})
# a business with very little: no photos, no services, one line
BARE = ({**F, 'emails': [], 'brief': {**KIT, 'email': None, 'hours': []}, 'business': {}}, {**C, 'services': [], 'highlights': [], 'reviews': [], 'about': C['about'][:1], 'subhead': ''})
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    imgs = [{'url': u, 'src': u, 'w': 1600, 'h': 1067, 'kind': 'img', 'alt': '', 'top': n == 1} for n, u in enumerate(sys.argv[2:], 1)]
    for r in R.live():
        rec = R.study(r)
        for flip in (False, True):
            st = SE.make(r, rec, flip)
            for kind, (f, c), ph in (('', (F, C), imgs[:7]), ('-full', FULL, imgs), ('-bare', BARE, [])): open(os.path.join(out, st['id'] + kind + '.html'), 'w').write(B.render_design(f, st, c, ph, None, 'style-preview'))
            print(st['id'], r['brand_name'], st['native'], rec['hero'], rec['services'], rec['gallery'])
