#!/usr/bin/env python3
"""One made-up sample page per picked design (and its flipped version), to look at. Not a business, never published.
Usage: preview.py <out folder> [photo urls...]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, 'builder')]
import build as B
from design import references as R, style_engine as SE
F = {'lead': {'name': 'Juniper & Main (sample)', 'phone': '(801) 555-0100', 'address': '100 N Main St, Anytown, UT 84000', 'city': 'Anytown', 'niche': 'sample shop', 'rating': 4.8, 'reviews': 212},
     'phones': ['(801) 555-0100'], 'emails': ['hello@example.com'], 'social': {'instagram': 'https://instagram.com/example'}, 'hours': [], 'pages': []}
C = {'headline': 'Good work, done close to home', 'subhead': 'A made-up shop used only to look at each picked design with ordinary small-business content in it.',
     'services': [{'name': n, 'desc': 'One or two short lines about what the customer gets, in plain words.'} for n in ('First service', 'Second service', 'Third service', 'Fourth service', 'Fifth service')],
     'about': 'This sample shows how an About section reads: a few plain sentences about who the business is, how long it has been around, and what it cares about. Real pages only use words from the business itself.',
     'highlights': ['Family owned since 1998', 'Open six days a week'], 'reviews': [{'quote': 'Quick, kind and fair. They fixed it the same day and explained everything.', 'who': 'Sample A.'}, {'quote': 'I have been coming here for years and would not go anywhere else.', 'who': 'Sample B.'}]}
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    imgs = [{'url': u, 'src': u, 'w': 1600, 'h': 1067, 'kind': 'img', 'alt': ''} for u in sys.argv[2:]]
    for r in R.live():
        rec = R.study(r)
        for flip in (False, True):
            st = SE.make(r, rec, flip); open(os.path.join(out, st['id'] + '.html'), 'w').write(B.render_design(F, st, C, imgs, None, 'style-preview')); print(st['id'], r['brand_name'], st['native'], rec['hero'], rec['services'], rec['gallery'])
