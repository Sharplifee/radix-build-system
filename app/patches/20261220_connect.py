#!/usr/bin/env python3
"""Radix page: connect the app to the shared record (Job 1, App connection). Dec 20, 2026.
- Talks only to the radix-app edge function. No key in the page.
- Sync: this device and the shared record are merged on open, after every move, every 15 seconds, and on coming back
  online. Moves made offline wait in an outbox on the device and go up when the connection returns. First connect merges
  what the device already has; nothing is wiped.
- Adding a lead to the queue (or dragging it into In build) asks the build system for a build. No questions, no form.
- Cards and profiles show the real build: Building, Ready (with both new-site links and the old site), Build failed.
  The stand-in build step, its made-up links and the duplicate build checklist are gone.
- Lead profile shows the saved picture of the business's current site; Facebook and Instagram links come from the record.
- Bell lists finished builds and, once job 7's radix-insights is in, who is looking at a site right now.
- Today's lead counts come from the same lead list as the Leads page.
- Every action, request, retry and error goes to radix_events.
Usage: 20261220_connect.py in.html out.html"""
import sys
h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rx1*/' not in h, 'already patched'

JS = r'''/*rx1*/
/* ---------- connection to the shared record (radix-app) ---------- */
const RXF='https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/radix-app',RXK='radix-sync-v1',RX_OPEN=['queued','reading','building','checking'];
const RXDEV=(()=>{try{let d=localStorage.getItem('radix-device');if(!d){d='d'+Math.random().toString(36).slice(2,10)+Date.now().toString(36).slice(-4);localStorage.setItem('radix-device',d)}return d}catch(e){return'd-nostore'}})();
let RXS=null;const RXU={net:'start',builds:{},media:{},bell:[],looking:[],ins:null,fails:0,busy:false,again:false,timer:null,n:0,ever:false,pend:false};
function rxSave(){try{localStorage.setItem(RXK,JSON.stringify(RXS))}catch(e){}}
function rxLog(kind,lead_id,detail){if(!RXS)return;RXS.log.push({kind,lead_id:lead_id||null,detail:detail||{},at:new Date().toISOString()});if(RXS.log.length>400)RXS.log.splice(0,RXS.log.length-400)}
function rxTrim(d){if(!d)return null;const o={};for(const k in d)if(k!=='tl')o[k]=d[k];o.tl=(d.tl||[]).filter(e=>!e.test).slice(0,40);return o}
function rxFp(id){const d=S.deals[id];return curPlace(id)+'|'+((S.q&&S.q[id])||'')+'|'+(d?JSON.stringify(rxTrim(d)):'')}
function rxBaseline(){const cur=S;try{S=seed();S.q={};for(const id in S.deals){const d=S.deals[id];if(d.stage==='build'&&d.step==='queued')d.step='lead'}const fp={};for(const id in S.deals)fp[id]=rxFp(id);return fp}finally{S=cur}}
const rxHref=u=>u?(u+(u.includes('?')?'&':'?')+'r=desk'):u;
function rxJob(id){return RXU.builds[id]||null}
function rxIdOf(d){for(const id in S.deals)if(S.deals[id]===d)return id;return null}
/* card label from the real build */
function rxLabel(d){if(!d||d.stage!=='build')return null;const id=d.__rxid&&S.deals[d.__rxid]===d?d.__rxid:rxIdOf(d);if(!id)return null;try{Object.defineProperty(d,'__rxid',{value:id,enumerable:false,configurable:true})}catch(e){}
 const j=rxJob(id);if(!j)return null;if(j.status==='failed')return'Build failed';if(j.status==='published'&&d.step==='ready')return'Ready';if(RX_OPEN.includes(j.status)&&j.status!=='queued')return'Building';return null}
function rxStatusText(j){if(!j)return'';return{queued:'Waiting for the build system to pick it up.',reading:'Reading the business and its current site.',building:'Building version A and version B.',checking:'Checking both versions.',published:'Both versions are built, checked and live.',failed:'The build stopped'+(j.error?': '+String(j.error).slice(0,140):'.')}[j.status]||j.status}
/* ---------- device <-> shared record ---------- */
function rxScan(first){if(!RXS||!S)return 0;const ids=new Set([...Object.keys(S.deals),...Object.keys(S.q||{}),...Object.keys(RXS.fp)]);let n=0;
 for(const id of ids){if(!LMAP[id])continue;const f=rxFp(id),old=RXS.fp[id]||'lead||';if(f===old)continue;
  const prev=old.split('|')[0],now=curPlace(id),d=S.deals[id];RXS.fp[id]=f;
  let at=Date.now();if(first){const t=d&&(d.tl||[]).find(e=>!e.test);at=t&&t.at?Math.min(t.at,Date.now()):Date.now()}
  at=Math.max(at,(RXS.at[id]||0)+1);RXS.at[id]=at;
  RXS.out[id]={lead_id:id,place:now,day:(S.q&&S.q[id])||null,deal:rxTrim(d),at};n++;
  if(prev!==now)rxLog('move',id,{from:prev,to:now,day:(S.q&&S.q[id])||null,first:!!first});
  if((now==='queued'||now==='inbuild')&&prev!==now&&!(prev==='queued'&&now==='inbuild')){const j=rxJob(id);if(!(j&&RX_OPEN.includes(j.status)))RXS.qb[id]=at}}
 if(n){rxSave();rxChip()}return n}
function rxMergeTl(a,b){const seen=new Set(),out=[];for(const e of[...(a||[]),...(b||[])]){const k=e.k+'|'+e.t+'|'+Math.round((e.at||0)/6e5);if(seen.has(k))continue;seen.add(k);out.push(e)}return out.sort((x,y)=>(y.at||0)-(x.at||0))}
function rxApply(rows){let ch=0;for(const r of rows){const id=r.lead_id,at=Number(r.at);if(!LMAP[id])continue;const mine=RXS.out[id];
  if(mine&&mine.at>=at)continue;if(!mine&&(RXS.at[id]||0)>=at)continue;
  const loc=S.deals[id];
  if(r.deal){const tl=rxMergeTl(loc?loc.tl:[],r.deal.tl||[]);S.deals[id]={...r.deal,tl}}else if(loc){loc.stage='build';loc.step='lead'}
  if(!S.q)S.q={};if(r.day&&r.place==='queued')S.q[id]=String(r.day).slice(0,10);else delete S.q[id];
  delete RXS.out[id];RXS.at[id]=at;RXS.fp[id]=rxFp(id);ch++;rxLog('took_remote',id,{place:r.place,day:r.day,from_device:r.device})}
 if(ch){save();rxSoftRender()}return ch}
function rxSoftRender(){if(document.querySelector('.ov')||(document.activeElement&&/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))||document.body.classList.contains('dragging')){RXU.pend=true;clearTimeout(RXU.pt);RXU.pt=setTimeout(rxSoftRender,1500);return}RXU.pend=false;try{render()}catch(e){rxLog('error',null,{where:'render',msg:String(e)})}}
async function rxCall(action,body){const r=await fetch(RXF,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({action,device:RXDEV,...(body||{})}),cache:'no-store'});
 let j={};try{j=await r.json()}catch(e){}if(!r.ok){const e=new Error(j.error||('HTTP '+r.status));e.status=r.status;throw e}return j}
function rxWatchIds(){const out=new Set();for(const id in S.deals){const p=curPlace(id);if(p==='queued'||p==='inbuild'||p==='ready')out.add(id)}for(const id in RXU.builds)if(RX_OPEN.includes(RXU.builds[id].status))out.add(id);for(const id in RXS.qb)out.add(id);return[...out].slice(0,800)}
function rxApplyBuilds(jobs){let ch=0;for(const id in jobs){const j=jobs[id],was=RXU.builds[id];RXU.builds[id]=j;if(!LMAP[id])continue;const d=S.deals[id];if(!d)continue;const p=curPlace(id);
  if(!was||was.status!==j.status)rxLog('build_status',id,{status:j.status,job:j.id});
  if(RX_OPEN.includes(j.status)&&j.status!=='queued'){if(p==='queued'){d.stage='build';d.step='building';if(S.q)delete S.q[id];addEv(id,'build','The build system started building both versions');ch++}}
  else if(j.status==='published'&&j.link_a&&j.link_b){
   const real=d.vA&&d.vA.real;
   if(p==='queued'||p==='inbuild'||(p==='ready'&&!real)){d.stage='build';d.step='ready';if(S.q)delete S.q[id];d.vA={style:'slate',url:j.link_a,site:j.site_a,real:true};d.vB={style:'warm',url:j.link_b,site:j.site_b,real:true};d.builtAt=Date.parse(j.finished_at)||Date.now();addEv(id,'build','Both versions built, checked and published');ch++}
   else if(real&&(d.vA.url!==j.link_a||d.vB.url!==j.link_b)){d.vA={...d.vA,url:j.link_a,site:j.site_a};d.vB={...d.vB,url:j.link_b,site:j.site_b};ch++}}}
 if(ch){save();rxScan()}return ch}
async function rxSync(why){if(!RXS)return;if(RXU.busy){RXU.again=true;return}RXU.busy=true;RXU.n++;if(RXU.net!=='ok')RXU.net='saving';rxChip();const t0=Date.now();let changed=0;
 try{rxScan();
  const outs=Object.values(RXS.out);
  for(let i=0;i<outs.length;i+=150){const chunk=outs.slice(i,i+150),j=await rxCall('move',{moves:chunk});
   for(const t of j.taken||[]){const o=RXS.out[t.lead_id];if(o&&o.at===Number(t.at))delete RXS.out[t.lead_id]}
   const older=j.older||[];for(const id of older){delete RXS.out[id];RXS.at[id]=0}
   for(const b of j.rejected||[]){delete RXS.out[b.lead_id];rxLog('move_rejected',b.lead_id,b)}
   rxLog('sync_push',null,{sent:chunk.length,taken:(j.taken||[]).length,older:older.length,why});
   if(older.length){const st=await rxCall('state',{lead_ids:older});changed+=rxApply(st.rows||[])}}
  for(const id of Object.keys(RXS.qb).slice(0,10)){try{const j=await rxCall('queue_build',{lead_id:id});delete RXS.qb[id];rxLog('queue_build',id,{already:!!j.already,job:j.job&&j.job.id,skipped:j.skipped||null});
    if(j.job)RXU.builds[id]={...(RXU.builds[id]||{}),...j.job};if(j.skipped==='california'){toast('Not built','California businesses are skipped',);}changed++}
   catch(e){rxLog('error',id,{action:'queue_build',msg:String(e.message),status:e.status||0});if(!e.status)throw e;if(e.status!==429&&e.status<500)delete RXS.qb[id]}}
  const st=await rxCall('state',{since:RXS.cursor});changed+=rxApply(st.rows||[]);if(st.rows&&st.rows.length){RXS.cursor=new Date(Date.parse(st.cursor)-5000).toISOString();rxLog('sync_pull',null,{rows:st.rows.length,why})}
  const ids=rxWatchIds();if(ids.length){const b=await rxCall('builds',{lead_ids:ids});RXU.buildsOn=b.connected!==false;changed+=rxApplyBuilds(b.jobs||{})}
  if(RXU.n%4===1){try{const b=await rxCall('builds',{recent:true});RXU.bell=Object.values(b.jobs||{}).map(j=>({...j,name:(b.names||{})[j.lead_id]||(LMAP[j.lead_id]||{}).name||''})).filter(j=>j.name).sort((x,y)=>Date.parse(y.finished_at)-Date.parse(x.finished_at)).slice(0,12)}catch(e){}}
  if(RXU.ins!==false?RXU.n%4===1:RXU.n%40===1){try{const v=await rxCall('visits',{now:true});RXU.ins=!!v.connected;RXU.looking=rxLooking(v)}catch(e){}}
  if(RXS.log.length){const ev=RXS.log.splice(0,100);try{await rxCall('log',{events:ev})}catch(e){RXS.log.unshift(...ev);throw e}}
  if(RXU.net!=='ok'&&RXU.ever&&RXU.fails)rxLog('back_online',null,{after_tries:RXU.fails});
  RXU.net='ok';RXU.ever=true;RXU.fails=0;RXU.err=null;RXU.last=Date.now();
 }catch(e){RXU.fails++;RXU.err=String(e.message||e);RXU.net=(!e.status||navigator.onLine===false)?'offline':'error';rxLog(RXU.fails>1?'retry':'sync_error',null,{msg:RXU.err,status:e.status||0,why,try:RXU.fails})}
 finally{RXU.busy=false;rxSave();rxChip();if(changed)rxSoftRender();if(RXU.again){RXU.again=false;setTimeout(()=>rxSync('again'),60)}else rxPlan()}}
function rxPlan(){clearTimeout(RXU.timer);const waiting=Object.keys(RXS.out).length+Object.keys(RXS.qb).length;let ms=document.hidden?60000:15000;if(RXU.fails)ms=Math.min(60000,1000*Math.pow(2,Math.min(RXU.fails,6)));else if(waiting)ms=3000;RXU.timer=setTimeout(()=>rxSync('timer'),ms)}
function rxSoon(why){clearTimeout(RXU.soon);RXU.soon=setTimeout(()=>{if(rxScan())rxSync(why||'change')},250)}
function rxLooking(v){const arr=[];const walk=x=>{if(Array.isArray(x))x.forEach(walk);else if(x&&typeof x==='object'){if(x.site||x.lead_id)arr.push(x);else Object.values(x).forEach(walk)}};walk(v.now||v.viewers||v.live||v.rows||[]);
 const bySite={};for(const id in RXU.builds){const j=RXU.builds[id];if(j.site_a)bySite[j.site_a]=id;if(j.site_b)bySite[j.site_b]=id}
 return arr.map(x=>{const lid=x.lead_id||bySite[x.site]||null;return{lead_id:lid,site:x.site||null,name:lid&&LMAP[lid]?LMAP[lid].name:(x.site||'A site')}}).slice(0,8)}
function rxBellCount(){if(!RXS)return 0;const seen=RXS.seenBell||0;return RXU.bell.filter(j=>Date.parse(j.finished_at)>seen).length+RXU.looking.length}
/* ---------- what the page shows ---------- */
function rxChipHTML(){if(!RXS)return'';const w=new Set([...Object.keys(RXS.out),...Object.keys(RXS.qb)]).size;
 const [t,c]=RXU.net==='ok'?(w?['Saving…','']:['Synced','ok']):RXU.net==='offline'?['Offline'+(w?' · '+w+' waiting':''),'off']:RXU.net==='error'?(RXU.ever?['Retrying'+(w?' · '+w+' waiting':''),'off']:['Not connected yet','off']):['Connecting…',''];
 return`<span class="rxchip ${c}" role="status" title="${RXU.last?'Last synced '+fmtT(RXU.last):'Shared record'}"><i></i>${t}</span>`}
function rxChip(){const h=rxChipHTML();document.querySelectorAll('.rxchip').forEach(e=>{e.outerHTML=h})}
function rxLinks(id){const j=rxJob(id),d=S.deals[id],l=LMAP[id];if(!l)return'';const old=l.web&&!/instagram\.com|facebook\.com/i.test(l.web)?l.web:null;
 const A=d&&d.vA&&d.vA.real?d.vA.url:(j&&j.status==='published'?j.link_a:null),B=d&&d.vB&&d.vB.real?d.vB.url:(j&&j.status==='published'?j.link_b:null);
 if(A&&B)return`<div class="rxl"><span class="pill p-ok"><i></i>Ready</span><a class="rxa" href="${esc(rxHref(A))}" target="_blank" rel="noopener">New site A</a><a class="rxa" href="${esc(rxHref(B))}" target="_blank" rel="noopener">New site B</a>${old?`<a class="rxa old" href="${esc(old)}" target="_blank" rel="noopener">Old site</a>`:''}</div>`;
 if(j&&j.status==='failed')return`<div class="rxl"><span class="pill p-red"><i></i>Build failed</span><button class="rxa" data-rxretry="${id}">Try again</button></div>`;
 if(j&&RX_OPEN.includes(j.status))return`<div class="rxl"><span class="pill p-acc"><i></i>${j.status==='queued'?'Build waiting':'Building'}</span></div>`;
 if(RXS&&RXS.qb[id])return`<div class="rxl"><span class="pill p-mut"><i></i>Build requested</span></div>`;return''}
function rxVersions(id){const d=S.deals[id],l=LMAP[id],m=RXU.media[id],b=(m&&m.built)||{};const old=l.web&&!/instagram\.com|facebook\.com/i.test(l.web)?l.web:null;
 return`<div class="card pad sec rxv"><div class="sech"><h3>The new sites</h3>${pill('Ready','p-ok')}</div><div class="rxvg">${[['A',d.vA,b.a_pc],['B',d.vB,b.b_pc]].map(([v,x,shot])=>`<a class="rxvc" href="${esc(rxHref(x.url))}" target="_blank" rel="noopener">${shot?`<img src="${esc(shot)}" alt="Version ${v} of the new site" loading="lazy">`:`<span class="rxvph">Version ${v}</span>`}<b>Version ${v}</b><span>${esc(String(x.url).replace(/^https?:\/\//,''))}</span></a>`).join('')}${old?`<a class="rxvc old" href="${esc(old)}" target="_blank" rel="noopener">${m&&m.current?`<img src="${esc(m.current)}" alt="Their current site" loading="lazy">`:`<span class="rxvph">Current site</span>`}<b>Their site now</b><span>${esc(hostOf(old))}</span></a>`:''}</div></div>`}
function rxBuildCard(id){const d=S.deals[id];if(!d||d.stage!=='build')return'';const j=rxJob(id),p=curPlace(id);if(d.vA&&d.vA.real&&p==='ready')return'';
 const steps=[['queued','Queued'],['reading','Reading'],['building','Building'],['checking','Checking'],['published','Live']],ix=j?steps.findIndex(s=>s[0]===j.status):-1;
 return`<div class="card pad sec rxb"><div class="sech"><h3>Build</h3>${j?pill(j.status==='failed'?'Build failed':j.status==='published'?'Ready':j.status==='queued'?'Waiting':'Building',j.status==='failed'?'p-red':j.status==='published'?'p-ok':'p-acc'):RXS&&RXS.qb[id]?pill('Requested','p-mut'):pill('Not started','p-mut')}</div>
 ${j?`<div class="rxsteps">${steps.map((s,i)=>`<i class="${j.status==='failed'?'':i<ix?'done':i===ix?'on':''}">${s[1]}</i>`).join('')}</div><p class="muted">${esc(rxStatusText(j))}</p>`:`<p class="muted">${p==='queued'||p==='inbuild'?(RXS&&RXS.qb[id]?'Asking the build system. It goes up as soon as this device is online.':'Not sent to the build system yet.'):'Add it to the queue and both versions are built on their own.'}</p>`}
 ${j&&j.status==='failed'?`<button class="btn sm" data-rxretry="${id}">Try the build again</button>`:!j&&(p==='queued'||p==='inbuild')&&!(RXS&&RXS.qb[id])?`<button class="btn sm" data-rxretry="${id}">Start the build</button>`:''}</div>`}
function rxProfile(id){const m=RXU.media[id],l=LMAP[id];if(!l)return'';const d=S.deals[id];
 const shot=m&&m.current?`<a class="rxshot" href="${esc(m.current)}" target="_blank" rel="noopener"><img src="${esc(m.current)}" alt="Their current site" loading="lazy"><span>Their site today</span></a>`:m&&m.done?'':`<div class="rxshot wait"><span>Loading a picture of their current site…</span></div>`;
 return`<div class="rxprof" data-rxmedia="${id}">${rxLinks(id)}${shot}</div>`}
function rxMedia(){document.querySelectorAll('[data-rxmedia]').forEach(el=>{const id=el.dataset.rxmedia,m=RXU.media[id];if(m&&(m.done&&Date.now()-m.t<8.4e5||m.busy))return;
 RXU.media[id]={...(m||{}),busy:true};rxCall('lead_media',{lead_id:id}).then(r=>{const l=LMAP[id];let soc=false;
  if(l&&r.social){l.lk=l.lk||{};if(r.social.fb&&!l.lk.fb&&!l.fb){l.lk.fb=r.social.fb;soc=true}if(r.social.ig&&!l.lk.ig&&!l.ig){l.lk.ig=r.social.ig;soc=true}}
  RXU.media[id]={...r,done:true,busy:false,t:Date.now()};rxLog('lead_media',id,{shot:!!r.current,built:Object.keys(r.built||{}).length,social_added:soc});rxSoftRender()})
  .catch(e=>{RXU.media[id]={done:true,busy:false,t:Date.now(),err:String(e.message)};rxLog('error',id,{action:'lead_media',msg:String(e.message)});rxSoftRender()})})}
function rxRequest(id,why){const l=LMAP[id];RXS.qb[id]=Date.now();rxLog('build_request',id,{why});rxSave();toast('Build requested',l?l.name:'');rxSync('request');rxSoftRender()}
/* ---------- wire it into the page ---------- */
{const _save=save;save=function(){_save.apply(this,arguments);if(RXS)rxSoon('save')}}
{const _render=render;render=function(){_render.apply(this,arguments);try{rxCountsFix();rxMedia()}catch(e){}}}
{const _so=socialOf;socialOf=function(l){const r=_so(l);if(r&&!r.link&&l.lk){const k=r.net==='Instagram'?l.lk.ig:l.lk.fb;if(k)r.link=k}return r}}
{const _th=thumb;thumb=function(id,big){const d=S.deals[id];if(d&&d.vA&&d.vA.real){const m=RXU.media[id],s=m&&m.built&&m.built.a_pc;return s?`<div class="thumb rxth ${big?'big':''}"><img src="${esc(s)}" alt="" loading="lazy"></div>`:`<div class="thumb rxth ${big?'big':''}"><span>A · B</span><small>Ready</small></div>`}return _th(id,big)}}
{const _na=nextAction;nextAction=function(id){const d=D(id),j=rxJob(id);
 if(d&&d.stage==='build'){
  if(d.step==='queued')return{label:j&&RX_OPEN.includes(j.status)?'Build requested':'Start build',sub:j?rxStatusText(j):'Both versions are built on their own. No questions.',run:()=>{if(j&&RX_OPEN.includes(j.status)){go('#/app/pipeline/'+id);return}rxRequest(id,'start_button')}};
  if(d.step==='building'||d.step==='review'||(d.step==='ready'&&!d.vA))return{label:j&&j.status==='failed'?'Try the build again':'Building both versions',sub:j?rxStatusText(j):'Waiting on the build system.',run:()=>{if(!j||j.status==='failed')rxRequest(id,'retry');else go('#/app/pipeline/'+id)}}}
 return _na(id)}}
builtModal=function(id){const l=LMAP[id],j=rxJob(id),d=D(id);
 const m=modal(head(id,'Both versions come from the build system')+`<p class="sub">No links are typed in by hand. ${esc(rxStatusText(j)||'This business has not been sent to the build system yet.')}</p>${rxLinks(id)}<div class="mdf"><button class="btn out" data-act="closeModal">Close</button>${!j||j.status==='failed'?`<button class="btn" id="rxgo">${j?'Try the build again':'Start the build'}</button>`:''}</div>`);
 const b=$('#rxgo',m);if(b)b.onclick=()=>{closeModal();rxRequest(id,'built_modal')};rxLog('built_modal',id,{status:j?j.status:null})};
delete ACT.autolink;
{const _pv=ACT.preview;ACT.preview=function(dd){const x=D(dd.id),v=dd.v==='A'?x.vA:x.vB;if(v&&v.real){window.open(rxHref(v.url),'_blank','noopener');return}return _pv.apply(this,arguments)}}
{const _bp=bellPop;bellPop=function(){const base=_bp(),items=RXU.bell.slice(0,6),seen=(RXS&&RXS.seenBell)||0;
 const live=RXU.ins===true?(RXU.looking.length?RXU.looking.map(x=>`<a href="#/app/pipeline/${esc(x.lead_id||'')}"><b>Someone is looking at ${esc(x.name)}'s site right now</b><small>Live</small></a>`).join(''):'<div class="muted rxbm">Nobody is on a site right now.</div>'):'<div class="muted rxbm">Live viewers: not connected yet.</div>';
 const fin=RXU.buildsOn===false?'<div class="muted rxbm">Builds: not connected yet.</div>':items.length?items.map(j=>`<a href="#/app/pipeline/${esc(j.lead_id)}" class="${Date.parse(j.finished_at)>seen?'rxnew':''}"><b>${j.status==='published'?'Ready':'Build failed'}: ${esc(j.name)}</b><small>${fmtD(Date.parse(j.finished_at))} · ${fmtT(Date.parse(j.finished_at))}</small></a>`).join(''):'<div class="muted rxbm">No finished builds this week.</div>';
 return base.replace('<div class="pop">',`<div class="pop"><div class="poph">Builds</div>${fin}<div class="poph">On your sites</div>${live}`)}}
{const _bell=ACT.bell;ACT.bell=function(){if(RXS){RXS.seenBell=Date.now();rxSave()}return _bell.apply(this,arguments)}}
function rxCountsFix(){const rows=allLeadRows(),k={none:0,social:0,starter:0,down:0,dead:0,ok:0,found:0};for(const l of rows)k[l.sk]=(k[l.sk]||0)+1;
 CN.total=rows.length;CN.kinds=k;CORPUS.retrieved=CORPUS.scored=rows.length;CORPUS.kinds=k;CORPUS.redesignable=k.none+k.social+k.starter+k.down+k.dead;let q=0;for(const id in S.deals)if(curPlace(id)==='queued')q++;CORPUS.queued=q}
window.addEventListener('click',e=>{const t=e.target;if(!t||!t.closest)return;const a=t.closest('a.rxa,a.rxvc,a.rxshot');if(a){e.stopPropagation();rxLog('open_link',null,{href:String(a.getAttribute('href')).split('?')[0]});return}
 const r=t.closest('[data-rxretry]');if(r){e.preventDefault();e.stopPropagation();rxRequest(r.dataset.rxretry,'button')}},true);
window.addEventListener('online',()=>{rxLog('online');rxSync('online')});window.addEventListener('offline',()=>{RXU.net='offline';rxLog('offline');rxChip()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)rxSync('visible')});
window.addEventListener('error',e=>{try{rxLog('page_error',null,{msg:String(e.message).slice(0,300),src:String(e.filename||'').slice(-60),line:e.lineno})}catch(_){}});
window.addEventListener('unhandledrejection',e=>{try{rxLog('page_error',null,{msg:String(e.reason&&e.reason.message||e.reason).slice(0,300)})}catch(_){}});
function rxStart(){let s=null;try{s=JSON.parse(localStorage.getItem(RXK))}catch(e){}
 if(s&&s.v===1&&s.snap===CN.asOf&&s.dev===RXDEV){RXS=s;RXS.log=RXS.log||[];RXS.qb=RXS.qb||{};rxLog('open',null,{waiting:Object.keys(RXS.out).length})}
 else{RXS={v:1,snap:CN.asOf,dev:RXDEV,fp:rxBaseline(),at:{},out:{},qb:{},cursor:null,seenBell:Date.now(),log:[]};const n=rxScan(true);rxLog('first_connect',null,{local_changes:n})}
 rxSave();rxChip();rxCountsFix();try{render()}catch(e){}rxSync('open');window.__rx={get S(){return RXS},U:RXU,sync:rxSync,scan:rxScan}}
'''

CSS = r'''
/* rx1: connection to the shared record */
.rxchip{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 10px;border-radius:999px;border:1px solid var(--line);font-size:11.5px;color:var(--muted);white-space:nowrap;margin-right:4px}
.rxchip i{width:7px;height:7px;border-radius:50%;background:var(--faint,#777)}
.rxchip.ok i{background:#3ecf8e}.rxchip.off i{background:#f0a23a}
@media(max-width:700px){.rxchip{height:24px;padding:0 8px;font-size:11px}}
.rxl{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:8px;min-width:0}
.rxa{display:inline-flex;align-items:center;height:28px;padding:0 10px;border-radius:9px;border:1px solid rgba(61,123,255,.45);background:var(--acc-t);color:var(--ink);font-size:12px;font-weight:500;text-decoration:none;white-space:nowrap}
.rxa.old{background:transparent;border-color:var(--line);color:var(--muted)}
.rxa:hover{border-color:rgba(61,123,255,.8)}
.rxprof{margin:12px 0 4px;min-width:0}
.rxshot{display:block;margin-top:10px;border-radius:12px;overflow:hidden;border:1px solid var(--line);position:relative;max-width:100%}
.rxshot img{display:block;width:100%;height:auto;max-height:260px;object-fit:cover;object-position:top}
.rxshot span{position:absolute;left:8px;bottom:8px;font-size:11px;padding:3px 8px;border-radius:7px;background:rgba(0,0,0,.6);color:#fff}
.rxshot.wait{height:64px;display:grid;place-items:center}.rxshot.wait span{position:static;background:none;color:var(--muted)}
.rxvg{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.rxvc{display:flex;flex-direction:column;gap:3px;padding:8px;border-radius:12px;border:1px solid var(--line);color:var(--ink);text-decoration:none;min-width:0}
.rxvc img,.rxvph{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;object-position:top;border-radius:8px;background:var(--s2,#1b1f27)}
.rxvph{display:grid;place-items:center;color:var(--muted);font-size:12px}
.rxvc b{font-size:13px}.rxvc span{font-size:11.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rxvc.old{opacity:.85}
.rxsteps{display:flex;gap:4px;margin:6px 0 8px;flex-wrap:wrap}
.rxsteps i{font-style:normal;font-size:11px;padding:3px 8px;border-radius:7px;border:1px solid var(--line);color:var(--muted)}
.rxsteps i.done{color:var(--ink)}.rxsteps i.on{border-color:rgba(61,123,255,.7);background:var(--acc-t);color:var(--ink)}
.rxb .btn{margin-top:8px}
.rxth{display:grid;place-items:center;align-content:center;gap:2px;overflow:hidden}
.rxth img{width:100%;height:100%;object-fit:cover;object-position:top}
.rxth span{font-weight:600;font-size:13px}.rxth small{font-size:10.5px;color:var(--muted)}
.rxbm{padding:8px 10px;font-size:12.5px}
.pop a.rxnew b::before{content:'';display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--acc);margin-right:6px;vertical-align:middle}
'''

E = [
    # card label comes from the real build
    ("const stLabel=d=>d.stage==='build'?(STEP_NAME[d.step]||'Lead'):STAGE_NAME[d.stage];",
     "const stLabel=d=>rxLabel(d)||(d.stage==='build'?(STEP_NAME[d.step]||'Lead'):STAGE_NAME[d.stage]);", 1),
    # bell count includes finished builds and live viewers; sync chip in the top bar
    ("const od=overdue().length;", "const od=overdue().length+rxBellCount();", 1),
    ('<div class="tacts">', '<div class="tacts">${rxChipHTML()}', 1),
    # the Leads count and Today's counts share one source
    ("if(k==='leads')return fmtN(CN.total+S.claims.length);", "if(k==='leads')return fmtN(CN.total);", 1),
    # pipeline cards and lead rows show both new links and the old site
    ('<div class="bf">${siteChip(l)}</div>', '<div class="bf">${siteChip(l)}</div>${rxLinks(id)}', 1),
    ('${leadActs(l.id)}</div>`}', '${rxLinks(l.id)}${leadActs(l.id)}</div>`}', 1),
    # lead profile: real build, links, picture of the current site
    ('${l.ab?`<p class="ab2">${esc(l.ab)}</p>`:\'\'}<div class="dpills" style="margin-top:10px">${siteChip(l,true)}</div>',
     '${l.ab?`<p class="ab2">${esc(l.ab)}</p>`:\'\'}<div class="dpills" style="margin-top:10px">${siteChip(l,true)}</div>${rxProfile(l.id)}', 1),
    # deal page: real versions instead of drawn previews, build card instead of the duplicate checklist
    ('<div class="dcols"><div class="dmain">', '<div class="dcols"><div class="dmain">${rxProfile(id)}', 1),
    ('${d.vA?`<div class="card pad sec"><div class="sech"><h3>Site versions</h3>', '${d.vA&&d.vA.real?rxVersions(id):d.vA?`<div class="card pad sec"><div class="sech"><h3>Site versions</h3>', 1),
    ("${d.stage==='build'?taskList(id):''}", "${rxBuildCard(id)}", 1),
    ('${taskList(id)}', '${rxBuildCard(id)}', 1),
    ('${d.vA?`<div class="sec"><h3>Drafts</h3>', '${d.vA&&d.vA.real?rxVersions(id):d.vA?`<div class="sec"><h3>Drafts</h3>', 1),
    # start after the page boots
    ("\nboot();", "\n" + JS + "\nboot();try{rxStart()}catch(e){console.warn('radix sync did not start',e)}", 1),
    ("</style>", CSS + "</style>", 1),
]
for old, new, n in E:
    c = h.count(old)
    assert c == n, f'expected {n} of {old[:70]!r}, found {c}'
    h = h.replace(old, new)
open(sys.argv[2], 'w', encoding='utf-8').write(h)
print('patched: connected to radix-app, real builds, sync, bell, counts, event log')
