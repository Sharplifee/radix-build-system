#!/usr/bin/env python3
"""Put the Radix app together as one page. Usage: build_app.py out.html
Source: app/main/index.html (screens), app/main/connect.js (the shared record), app/main/data.json (owner names, client sites)."""
import json, os, sys
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app', 'main')
r = lambda n: open(os.path.join(D, n), encoding='utf-8').read()
def build():
    page, js, data = r('index.html'), r('connect.js'), json.loads(r('data.json'))
    assert page.count('/*CONNECT*/') == 1, 'the place for connect.js is missing'
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    page = page.replace('/*CONNECT*/', f'const OWNERS={j(data["owners"])}, EARLIER={j(data["earlier"])};\n' + js)
    assert '#/app/' in page and len(page) > 100_000, 'the iPhone app would refuse this page'
    return page
if __name__ == '__main__':
    open(sys.argv[1], 'w', encoding='utf-8').write(build()); print('built', os.path.getsize(sys.argv[1]))
