"""Shared helpers for the insights scripts. Needs SUPABASE_URL and SUPABASE_SERVICE_KEY."""
import os, json, urllib.request, urllib.parse
U = os.environ['SUPABASE_URL'].rstrip('/'); K = os.environ['SUPABASE_SERVICE_KEY']
H = {'apikey': K, 'Authorization': 'Bearer ' + K}

def req(method, path, body=None, headers=None, raw=False, timeout=120):
    h = dict(H); h.update(headers or {})
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)): data = bytes(body)
        else: data = json.dumps(body).encode(); h.setdefault('Content-Type', 'application/json')
    r = urllib.request.urlopen(urllib.request.Request(U + path, data=data, method=method, headers=h), timeout=timeout)
    b = r.read()
    return b if raw else (json.loads(b) if b else None)

def rpc(fn, args): return req('POST', f'/rest/v1/rpc/{fn}', args)
def select(table, query): return req('GET', f'/rest/v1/{table}?{query}')
def insert(table, rows): return req('POST', f'/rest/v1/{table}', rows, {'Prefer': 'return=minimal'})
def upload(bucket, path, data, ctype):
    return req('POST', f'/storage/v1/object/{bucket}/{path}', data, {'Content-Type': ctype, 'x-upsert': 'true'})
def download(bucket, path, public=False):
    return req('GET', f'/storage/v1/object/{"public/" if public else ""}{bucket}/{path}', raw=True)
def log(step, lead, ok, detail):
    try: insert('radix_build_log', [{'job': 'insights', 'step': step, 'lead_id': lead, 'ok': ok, 'detail': detail}])
    except Exception: pass
