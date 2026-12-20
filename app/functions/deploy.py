#!/usr/bin/env python3
"""Deploy the radix-app edge function from this folder. Usage: SUPABASE_ACCESS_TOKEN=... python3 app/functions/deploy.py
Uses the Supabase Management API. JWT check is off on purpose: the app page has no login and holds no key."""
import os, json, uuid, urllib.request
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, 'radix-app', 'index.ts'), encoding='utf-8').read()
b = '----x' + uuid.uuid4().hex
meta = json.dumps({'entrypoint_path': 'index.ts', 'name': 'radix-app', 'verify_jwt': False})
body = (f'--{b}\r\nContent-Disposition: form-data; name="metadata"\r\n\r\n{meta}\r\n--{b}\r\nContent-Disposition: form-data; name="file"; filename="index.ts"\r\nContent-Type: application/typescript\r\n\r\n{src}\r\n--{b}--\r\n').encode()
r = urllib.request.Request('https://api.supabase.com/v1/projects/lbvaosyfikkpvcwksiph/functions/deploy?slug=radix-app', data=body, method='POST',
    headers={'Authorization': 'Bearer ' + os.environ['SUPABASE_ACCESS_TOKEN'], 'Content-Type': 'multipart/form-data; boundary=' + b})
print(json.load(urllib.request.urlopen(r, timeout=120)).get('version'))
