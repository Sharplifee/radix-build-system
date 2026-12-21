#!/usr/bin/env python3
"""Radix page: the lead list comes live from the database on every open (in the background), instead of only the copy
frozen into the page on Dec 17. New businesses are added, missing details on existing ones are filled in, and the
"Data as of" time becomes the real time. Re-checks every 15 minutes while open. Dec 21 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxliveleads*/' not in h,'already patched'
assert 'function rxCall' in h and 'const LEADS=DATA.leads' in h,'expected app pieces missing'
JS=r'''/*rxliveleads*/
(function(){let busy=false;
 function merge(rows,now){let added=0,filled=0;
  for(const r of rows){const l=LMAP[r.id];
   if(!l){LEADS.push(r);LMAP[r.id]=r;added++;continue}
   let ch=false;for(const k of ['web','phone','email','emails','ab','why','choke','press','rating','found','alive']){if((l[k]==null||l[k]==='')&&r[k]!=null&&r[k]!==''){l[k]=r[k];ch=true}}
   if(r.lk){l.lk=l.lk||{};for(const k in r.lk)if(!l.lk[k]){l.lk[k]=r.lk[k];ch=true}}
   if(r.upd&&(!l.upd||r.upd>l.upd)&&r.sk&&r.sk!==l.sk){l.sk=r.sk;l.upd=r.upd;ch=true}
   if(ch)filled++}
  try{CN.total=LEADS.length;if(now)ASOF.setTime(Date.parse(now))}catch(_){}
  return{added,filled}}
 async function pull(){if(busy)return;busy=true;const t=Date.now();
  try{const r=await rxCall('leads',{});if(!r||!Array.isArray(r.leads))throw new Error('no lead list');
   const m=merge(r.leads,r.server_now);try{rxLog('live_leads',null,{got:r.leads.length,added:m.added,filled:m.filled,ms:Date.now()-t,total:LEADS.length})}catch(_){}
   if(m.added||m.filled){const sc=document.getElementById('sc'),y=sc?sc.scrollTop:0;try{render()}catch(_){};const s2=document.getElementById('sc');if(s2)s2.scrollTop=y}}
  catch(e){try{rxLog('error',null,{action:'live_leads',msg:String(e&&e.message||e)})}catch(_){}}
  finally{busy=false}}
 setTimeout(pull,1500);setInterval(()=>{if(document.visibilityState==='visible')pull()},15*60*1000);
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&Date.now()-(window.__rxll||0)>15*60*1000){window.__rxll=Date.now();pull()}});
})();
'''
i=h.rfind('</script>');h=h[:i]+JS+h[i:]
open(sys.argv[2],'w',encoding='utf-8').write(h);print('live leads added')
