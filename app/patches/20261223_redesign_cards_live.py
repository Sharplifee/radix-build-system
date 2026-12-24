#!/usr/bin/env python3
"""Redesigns: a client card shows the site the builder made for it (picture, both links) and moves itself to Review when it is
finished. Client ids in the builder are roster_<card id>. Dec 23 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxroster*/' not in h
def rep(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a[:80]); h=h.replace(a,b)
rep("function rdAll(){\n const out=DATA.redesigns.map(r=>{const o=S.rd[r.id];return{...r,stage:o?o.stage:r.stage,at:o?o.at:(r.updated?Date.parse(r.updated):null),local:!!o}});",
"""/*rxroster*/const RDL={jobs:{},pics:{},at:0,busy:false};
async function rdPull(){if(RDL.busy||Date.now()-RDL.at<20000)return;RDL.busy=true;RDL.at=Date.now();
 try{const b=await rxCall('builds',{lead_ids:DATA.redesigns.map(r=>rdLid(r))}),was=JSON.stringify(RDL.jobs);RDL.jobs=b.jobs||{};
  for(const id in RDL.jobs){const j=RDL.jobs[id];if(j.link_a||j.link_b){const k=j.finished_at||j.id;if((RDL.pics[id]||{}).k!==k||Date.now()-RDL.pics[id].t>600000){const m=await rxCall('lead_media',{lead_id:id});RDL.pics[id]={k,t:Date.now(),u:(m.built||{}).a_pc||(m.built||{}).b_pc||null}}}}
  if(was!==JSON.stringify(RDL.jobs)&&/redesigns/.test(location.hash)){const y=scrollY;render();scrollTo(0,y)}
 }catch(e){}finally{RDL.busy=false}}
setInterval(()=>{if(!document.hidden&&/redesigns/.test(location.hash))rdPull()},25000);
function rdLid(r){return 'roster_'+(r.id==='activ'?'activauto':r.id)}
function rdLive(r){const j=RDL.jobs[rdLid(r)];if(!j)return r;
 if(RX_OPEN.includes(j.status))return{...r,stage:r.stage==='brief'||r.stage==='designing'?'building':r.stage,evidence:'The builder is working on it now'};
 const a=j.link_a||j.link_b;if(!a)return r;const done=Date.parse(j.finished_at)||0;
 return{...r,url:rxHref(a),urlB:j.link_a&&j.link_b?rxHref(j.link_b):null,shot:(RDL.pics[rdLid(r)]||{}).u,ver:j.link_a&&j.link_b?'Versions A and B':'One version',evidence:'Built and checked by Radix',at:Math.max(r.at||0,done),stage:['brief','designing','building'].includes(r.stage)&&!(r.local&&r.at>done)?'review':r.stage}}
function rdAll(){rdPull();
 const out=DATA.redesigns.map(r=>{const o=S.rd[r.id];return rdLive({...r,stage:o?o.stage:r.stage,at:o?o.at:(r.updated?Date.parse(r.updated):null),local:!!o})});""")
rep("function rdThumb(r){","function rdThumb(r){if(r.shot)return`<img src=\"${esc(r.shot)}\" alt=\"New site for ${esc(r.biz)}\" loading=\"lazy\" style=\"object-fit:cover;object-position:top\">`;\n ")
rep(" if(r.old&&r.url)a.push("," if(r.urlB)a.push(ext(r.urlB,`Version B ${ic('chevR')}`,'rdl'));\n if(r.old&&r.url)a.push(")
rep("ext(r.url,`${esc(hostOf(r.url))} ${ic('chevR')}`,'rdl')","ext(r.url,`${r.urlB?'Version A':r.shot?'New site':esc(hostOf(r.url))} ${ic('chevR')}`,'rdl')")
h=h.replace('Leavitt law firm (name unconfirmed)','Leavitt Family Law Group').replace('Exact firm name not confirmed yet','Divorce and family law, Henderson, NV')
open(sys.argv[2],'w',encoding='utf-8').write(h);print('client cards show their new sites')
