#!/usr/bin/env python3
"""Radix page: Marauder's Map on the app itself (visits, time of day, run time, device, screens, taps, replay,
heat maps, live). One name for every link ("radix-app"); which link was used is kept on each visit. Dec 21 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert 'marauders-map.js' not in h,'already patched'
tag='<script src="https://cdn.jsdelivr.net/gh/Sharplifee/garage@main/marauders-map/web/marauders-map.js" data-app="radix-app" defer></script>\n'
i=h.find('</head>'); assert i>0
h=h[:i]+tag+h[i:]
open(sys.argv[2],'w',encoding='utf-8').write(h);print('marauders map added')
