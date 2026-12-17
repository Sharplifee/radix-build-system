#!/usr/bin/env python3
"""Publisher: put one built page live and record it. Usage: publish.py <site_id> <file.html> [lead_id] [version]
Needs SUPABASE_URL and SUPABASE_SERVICE_KEY in the environment. Link is https://radix-sites.vercel.app/<site_id>"""
import os,sys,json,re,urllib.request
sid,path=sys.argv[1].lower(),sys.argv[2];lead=sys.argv[3] if len(sys.argv)>3 else None;ver=sys.argv[4] if len(sys.argv)>4 else None
assert re.fullmatch(r'[a-z0-9][a-z0-9-]{1,90}',sid),'bad site id'
U=os.environ['SUPABASE_URL'].rstrip('/');K=os.environ['SUPABASE_SERVICE_KEY'];H={'apikey':K,'Authorization':'Bearer '+K}
b=open(path,'rb').read()
r=urllib.request.urlopen(urllib.request.Request(f'{U}/storage/v1/object/radix-sites/{sid}.html',data=b,method='POST',headers={**H,'Content-Type':'text/html; charset=utf-8','x-upsert':'true','cache-control':'max-age=30'}));print('stored',r.status,len(b),'bytes')
url='https://radix-sites.vercel.app/'+sid
row={'site_id':sid,'lead_id':lead,'version':ver,'url':url,'bytes':len(b)}
r=urllib.request.urlopen(urllib.request.Request(f'{U}/rest/v1/radix_sites?on_conflict=site_id',data=json.dumps(row).encode(),method='POST',headers={**H,'Content-Type':'application/json','Prefer':'resolution=merge-duplicates'}));print('recorded',r.status,url)
