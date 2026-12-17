#!/usr/bin/env python3
"""Deploys a folder to a named Vercel project (creates the project the first time). Usage: deploy_web.py <folder> <project>
Needs VERCEL_TOKEN in the environment."""
import os,sys,json,base64,time,urllib.request,urllib.error
folder,name=sys.argv[1],sys.argv[2];T='teamId=team_q46WuBLlBmUi7goBwmqTPZpI';H={'Authorization':'Bearer '+os.environ['VERCEL_TOKEN'],'Content-Type':'application/json'}
def call(path,method='GET',body=None):
    try:return json.load(urllib.request.urlopen(urllib.request.Request('https://api.vercel.com'+path,method=method,data=json.dumps(body).encode() if body is not None else None,headers=H),timeout=180))
    except urllib.error.HTTPError as e:return {'_err':e.code,'_body':e.read().decode()[:300]}
p=call(f'/v9/projects/{name}?{T}')
if p.get('_err')==404:
    p=call(f'/v10/projects?{T}','POST',{'name':name,'framework':None});print('project created' if not p.get('_err') else p)
files=[]
for root,_,fs in os.walk(folder):
    for f in fs:
        full=os.path.join(root,f);files.append({'file':os.path.relpath(full,folder).replace(os.sep,'/'),'data':base64.b64encode(open(full,'rb').read()).decode(),'encoding':'base64'})
d=call(f'/v13/deployments?{T}&skipAutoDetectionConfirmation=1','POST',{'name':name,'project':name,'target':'production','projectSettings':{'framework':None},'files':files})
if d.get('_err'):print(d);sys.exit(1)
for _ in range(60):
    s=call(f'/v13/deployments/{d["id"]}?{T}')
    if s.get('readyState') in ('READY','ERROR','CANCELED'):break
    time.sleep(4)
print(name,s.get('readyState'),s.get('alias'));sys.exit(0 if s.get('readyState')=='READY' else 1)
