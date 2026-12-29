#!/usr/bin/env python3
"""Radix page overhaul, 29 Dec 2026. Restyles the desk, opens on Today, and puts every lead on one pipeline.
Builds stay paused: the page will not request a new build. Existing screens stay reachable."""
import sys
from pathlib import Path
h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxoverhaul*/' not in h, 'already patched'
root = Path(__file__).resolve().parents[1] / 'overhaul'
css = (root / 'ui.css').read_text(encoding='utf-8')
js = (root / 'ui.js').read_text(encoding='utf-8')
assert '</style>' in h and '</body>' in h
h = h.replace('</style>', css + '\n</style>', 1)
flag = "<script>window.RX_BUILDS_PAUSED=true;</script>"
assert '<body>' in h
h = h.replace('<body>', '<body>' + flag, 1)
h = h.replace('const MP_COL=[\'#7ee2a8\',\'#f5c26b\',\'#9db8ff\']', 'const MP_COL=[\'#7FA8FF\',\'#3D7BFF\',\'#9C9CAA\']', 1)
# Do not enqueue a build when a card moves, while the stop is in force.
old = "if((now==='queued'||now==='inbuild')&&prev!==now&&!(prev==='queued'&&now==='inbuild')){const j=rxJob(id);if(!(j&&RX_OPEN.includes(j.status)))RXS.qb[id]=at}"
new = "if(!window.RX_BUILDS_PAUSED&&(now==='queued'||now==='inbuild')&&prev!==now&&!(prev==='queued'&&now==='inbuild')){const j=rxJob(id);if(!(j&&RX_OPEN.includes(j.status)))RXS.qb[id]=at}"
assert h.count(old) == 1, h.count(old)
h = h.replace(old, new, 1)
h = h.replace('</body>', '<script>' + js + '</script>\n</body>', 1)
open(sys.argv[2], 'w', encoding='utf-8').write(h)
print('overhaul applied', len(h))
