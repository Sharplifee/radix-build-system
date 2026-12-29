#!/usr/bin/env python3
"""Apply one patch to the live Radix app and publish it. Usage: patch_app.py app/patches/<file>.py [source project] [target projects...]
Pulls the live page in a real browser (so it always builds on what is live), applies the patch, deploys it to
radix-mockup and radix-review (radix-desk mirrors them), checks the live result, then saves it as the staged copy.
Needs VERCEL_TOKEN, SUPABASE_URL, SUPABASE_SERVICE_KEY."""
import os,sys,json,base64,time,subprocess,hashlib,urllib.request,urllib.error
from playwright.sync_api import sync_playwright
patch=sys.argv[1];SRC=(sys.argv[2:3] or ['radix-mockup'])[0];TARGETS=sys.argv[3:] or ['radix-mockup','radix-review','radix-desk'];LIVE=f'https://{SRC}.vercel.app/';T='teamId=team_q46WuBLlBmUi7goBwmqTPZpI'
VH={'Authorization':'Bearer '+os.environ['VERCEL_TOKEN'],'Content-Type':'application/json'}
U=os.environ['SUPABASE_URL'].rstrip('/');K=os.environ['SUPABASE_SERVICE_KEY'];SH={'apikey':K,'Authorization':'Bearer '+K}
def pull(pw,url):
    b=pw.chromium.launch();p=b.new_page();p.goto(url,wait_until='load',timeout=90000);p.wait_for_timeout(5000)
    assert p.title()=='Radix','live page did not load: '+p.title()
    h=p.evaluate("async()=>{const r=await fetch(location.origin+'/?x='+Date.now(),{cache:'no-store'});return await r.text()}");b.close();return h
def vercel(path,method='GET',body=None):
    try:return json.load(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com'+path,method=method,data=json.dumps(body).encode() if body is not None else None,headers=VH),timeout=240))
    except urllib.error.HTTPError as e:return {'_err':e.code,'_body':e.read().decode()[:300]}
def store(name,data):
    return urllib.request.urlopen(urllib.request.Request(f'{U}/storage/v1/object/lead-engine/deploy/{name}',data=data,method='POST',headers={**SH,'Content-Type':'text/html','x-upsert':'true'}),timeout=240).status
with sync_playwright() as pw:
    live=pull(pw,LIVE);assert 'const DATA=JSON.parse(' in live and len(live)>1500000,'live page looks wrong'
    print('live pulled',len(live),hashlib.md5(live.encode()).hexdigest())
    open('/tmp/in.html','w',encoding='utf-8').write(live)
    r=subprocess.run([sys.executable,patch,'/tmp/in.html','/tmp/out.html'],capture_output=True,text=True);print(r.stdout.strip(),r.stderr.strip()[-400:])
    if r.returncode:sys.exit('patch did not apply; nothing was published')
    out=open('/tmp/out.html',encoding='utf-8').read();stamp=time.strftime('%Y%m%d-%H%M',time.gmtime())
    print('backup of live saved',store(f'{SRC}-live.backup-{stamp}utc.html',live.encode()))
    ids=[]
    for name in TARGETS:
        files=[{'file':'index.html','data':base64.b64encode(out.encode()).decode(),'encoding':'base64'}]
        # The desk reads this stored list on open, so a slow function call cannot block the first lead paint.
        try:
            lead_req=urllib.request.Request(U.rstrip('/')+'/functions/v1/radix-app',data=json.dumps({'action':'leads'}).encode(),headers={'content-type':'application/json'})
            lead_body=urllib.request.urlopen(lead_req,timeout=60).read()
            lead_json=json.loads(lead_body)
            if isinstance(lead_json.get('leads'),list) and lead_json['leads']:
                files.append({'file':'leads.json','data':base64.b64encode(lead_body).decode(),'encoding':'base64'})
                print('stored lead list attached',len(lead_json['leads']))
        except Exception as e:
            print('stored lead list not attached',e)
        d=vercel(f'/v13/deployments?{T}&skipAutoDetectionConfirmation=1','POST',{'name':name,'target':'production','projectSettings':{'framework':None},'files':files})
        if d.get('_err'):sys.exit(f'deploy {name} failed: {d}')
        ids.append((name,d['id']))
    for name,did in ids:
        for _ in range(60):
            s=vercel(f'/v13/deployments/{did}?{T}')
            if s.get('readyState') in ('READY','ERROR','CANCELED'):break
            time.sleep(4)
        print(name,s.get('readyState'))
        if s.get('readyState')!='READY':sys.exit(name+' did not go live')
    want=hashlib.md5(out.encode()).hexdigest();ok=False
    for wait in (6,10,15,20,30):  # the live copy can lag a few seconds behind a finished publish
        time.sleep(wait);now=pull(pw,f'https://{TARGETS[0]}.vercel.app/');ok=hashlib.md5(now.encode()).hexdigest()==want
        if ok:break
        print('live not updated yet, checking again')
    print('live matches the patched page:',ok,len(now))
    if SRC=='radix-mockup':print('staged copy saved',store('radix-review.html',out.encode()))
    sys.exit(0 if ok else 1)
