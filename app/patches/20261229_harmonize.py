#!/usr/bin/env python3
"""Radix page harmonization, 29 Dec 2026. Fast lead list with retry, shared settings note,
historical alerts collapsed, older screens kept in the same dark chassis, builds stay paused."""
import sys
from pathlib import Path

h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxoverhaul*/' in h, 'overhaul patch missing'
assert '/*rxharmonize*/' not in h, 'already patched'
root = Path(__file__).resolve().parents[1] / 'overhaul'
css = (root / 'ui.css').read_text(encoding='utf-8')
js = (root / 'harmonize.js').read_text(encoding='utf-8')

def rep(a, b, n=1):
    global h
    assert h.count(a) == n, (h.count(a), a[:90])
    h = h.replace(a, b)

rep(
    "async function rxCall(action,body){const r=await fetch(RXF,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({action,device:RXDEV,...(body||{})}),cache:'no-store'});",
    "async function rxCall(action,body){const c=new AbortController();const timer=setTimeout(()=>c.abort(),45000);let r;try{r=await fetch(RXF,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({action,device:RXDEV,...(body||{})}),cache:'no-store',signal:c.signal})}catch(e){clearTimeout(timer);const err=new Error(e&&e.name==='AbortError'?'The desk timed out':'Could not reach the desk');err.status=0;throw err}clearTimeout(timer);",
)
rep("const DEFAULT_GOAL={amt:150000,type:'revenue',date:'2027-04-01'};", "const DEFAULT_GOAL={amt:50000,type:'revenue',date:'2027-02-01'};")
rep(".mf-goal .ok{color:#7ee2a8}", ".mf-goal .ok{color:#7FA8FF}")
rep(".rxchip.ok i{background:#3ecf8e}.rxchip.off i{background:#f0a23a}", ".rxchip.ok i{background:#3D7BFF}.rxchip.off i{background:#7FA8FF}")
rep("sac:'#c8f060'", "sac:'#3D7BFF'")
rep("alerts:true,limit:40", "alerts:true,limit:100")
rep("ready:'Ready to send'", "ready:'Ready'")
rep("['ready','Ready to send'],['sent','Sent'],['followup'", "['ready','Ready'],['sent','Sent'],['followup'")
rep("['Ready to send',ready,'']", "['Ready',ready,'']")
rep("['ready','Ready to send','build']", "['ready','Ready','build']")
rep("['lead','Leads']", "['lead','Found']")
rep("['closed','Customer']", "['closed','Paid']")
rep("${fmtN(CN.embedded)} are loaded here", "${fmtN(LEADS.length)} are on this desk")

old = """ async function pull(){if(busy)return;busy=true;const t=Date.now();
  try{const r=await rxCall('leads',{});if(!r||!Array.isArray(r.leads))throw new Error('no lead list');
   const m=merge(r.leads,r.server_now,r.drop);try{rxLog('live_leads',null,{got:r.leads.length,added:m.added,filled:m.filled,ms:Date.now()-t,total:LEADS.length})}catch(_){}
   if(m.added||m.filled){const sc=document.getElementById('sc'),y=sc?sc.scrollTop:0;try{render()}catch(_){};const s2=document.getElementById('sc');if(s2)s2.scrollTop=y}}
  catch(e){try{rxLog('error',null,{action:'live_leads',msg:String(e&&e.message||e)})}catch(_){}}
  finally{busy=false}}
 setTimeout(pull,1500);setInterval(()=>{if(document.visibilityState==='visible')pull()},15*60*1000);
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&Date.now()-(window.__rxll||0)>15*60*1000){window.__rxll=Date.now();pull()}});
})();"""

new = """ async function take(r,t,attempt,source){
    if(!r||!Array.isArray(r.leads))throw new Error('no lead list');
    if(!r.leads.length&&r.refreshing)throw new Error('The stored lead list is not ready yet');
    const m=merge(r.leads,r.server_now,r.drop);
    const added=m.added,filled=m.filled,got=r.leads.length;
    if(added||filled){const sc=document.getElementById('sc'),y=sc?sc.scrollTop:0;try{render()}catch(_){};const s2=document.getElementById('sc');if(s2)s2.scrollTop=y}
    window.RX_LEADS.state='ready';window.RX_LEADS.total=LEADS.length;window.RX_LEADS.source=source;
    try{rxLog('live_leads',null,{got,added,filled,ms:Date.now()-t,total:LEADS.length,attempt,source})}catch(_){}
  }
  async function refreshLive(){
    try{const r=await rxCall('leads',{});await take(r,Date.now(),1,'live');try{render()}catch(_){}}
    catch(e){try{rxLog('error',null,{action:'live_leads_refresh',msg:String(e&&e.message||e)})}catch(_){}}
  }
  async function pull(force){if(busy&&!force)return;busy=true;const t=Date.now();window.RX_LEADS=window.RX_LEADS||{};window.RX_LEADS.state='loading';window.RX_LEADS.error=null;try{render()}catch(_){}
  let last=null;
  try{
    const sr=await fetch('leads.json',{cache:'no-store'});
    if(sr.ok){const stored=await sr.json();await take(stored,t,1,'stored');busy=false;try{render()}catch(_){};setTimeout(refreshLive,20000);return}
  }catch(e){last=e}
  for(let attempt=1;attempt<=3;attempt++){
   window.RX_LEADS.tries=attempt;
   try{
    const r=await rxCall('leads',{});
    await take(r,t,attempt,'live');
    busy=false;try{render()}catch(_){};return;
   }catch(e){last=e;try{rxLog('error',null,{action:'live_leads',msg:String(e&&e.message||e),attempt})}catch(_){}
    if(attempt<3)await new Promise(ok=>setTimeout(ok,700*attempt));}
  }
  window.RX_LEADS.state='error';window.RX_LEADS.error=String(last&&last.message||last||'Try again.');
  busy=false;try{render()}catch(_){}}
 window.rxLeadPull=pull;
 setTimeout(pull,200);setInterval(()=>{if(document.visibilityState==='visible')pull()},15*60*1000);
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&Date.now()-(window.__rxll||0)>15*60*1000){window.__rxll=Date.now();pull()}});
})();"""
rep(old, new)

# Keep the overhaul stylesheet in step with the repo copy.
start = h.find('/* Radix overhaul 2026-12-29:')
assert start > 0, 'overhaul css missing'
end = h.find('</style>', start)
assert end > start
h = h[:start] + css + '\n' + h[end:]

assert '</body>' in h
h = h.replace('</body>', '<script>' + js + '</script>\n</body>', 1)
open(sys.argv[2], 'w', encoding='utf-8').write(h)
print('harmonize applied', len(h))
