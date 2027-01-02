/*rxline*/
/* ===== one pipeline =====
   Every business is in exactly one stage. Every screen and every count reads lineMap(), so they can't disagree.
   The shared record keeps its older, finer places (see rxPlace), so nothing in the database changes. */
const HAND=new Set(['oteo','oteopriv','mckell','sleepy','moto','summit','bosch','legacy'].map(x=>'roster_'+x));
const rdLid=r=>'roster_'+(r.id==='activ'?'activauto':r.id);
const FDM={},RDM={};
function lineLead(id,f){if(LMAP[id])return;LMAP[id]={id,name:f.name,city:f.city||'',niche:f.niche||'',owner:f.owner||null,web:f.web||null,sk:f.web?'ok':'none',pres:'',score:0,rating:null,rev:0,phone:null,client:true,why:f.why||'',angle:'',found:''}}
DATA.redesigns.forEach(r=>{const id=rdLid(r);RDM[id]=r;lineLead(id,{name:r.biz,city:r.city,niche:r.niche,owner:r.contact,web:r.old,why:r.note})});
function fdReg(){for(const k in FDM)delete FDM[k];for(const d of FD.list){FDM[d.id]=d;lineLead(d.id,{name:d.name,city:d.city,niche:d.type})}lineDirty();try{localStorage.setItem('radix-finished',JSON.stringify(FD.list.map(d=>({...d,pic:null}))))}catch(e){}}
const atLead=d=>!d||(d.stage==='build'&&(!d.step||d.step==='lead'));
const siteIdOf=u=>{const m=/radix-sites\.vercel\.app\/([a-z0-9-]+)/i.exec(u||'');return m?m[1]:null};
const HANDP={designing:'inbuild',building:'inbuild',review:'review',ready:'ready',sent:'sent'};
/* finished work that nobody has moved yet: a design the builder finished, or a client project made by hand */
function workOf(id){const f=FDM[id];
 if(f&&(f.link_a||f.link_b)){const a=f.link_a||f.link_b,b=f.link_a&&f.link_b?f.link_b:null;return{p:'review',a,b,at:Date.parse(f.at)||0,job:f.job}}
 const r=RDM[id];if(!r)return null;const o=S.rd&&S.rd[r.id],p=HANDP[o?o.stage:r.stage]||null;
 return p?{p,a:r.url||null,b:null,at:o?o.at:Date.parse(r.updated)||0,hand:true}:null}
function curPlace(id){const d=S.deals[id];
 if(atLead(d)){if(d&&d.parked)return'lead';const w=workOf(id);return w?w.p:'lead'}
 if(d.stage==='build')return d.step==='queued'?'queued':d.step==='ready'&&d.vA?(d.okAt?'ready':'review'):'inbuild';
 return d.stage==='followup'||d.stage==='offer'?'engaged':d.stage==='live'?'closed':d.stage}
/* the place as the shared record knows it */
function rxPlace(id){const d=S.deals[id];if(!d)return'lead';if(d.stage==='build')return d.step==='building'||d.step==='review'?'inbuild':d.step==='ready'?'ready':d.step==='queued'?'queued':'lead';return d.stage==='live'?'closed':d.stage}
const blankDeal=()=>({stage:'build',step:'lead',price:null,terms:null,vA:null,vB:null,builtAt:null,sentAt:null,sentVia:[],next:null,attempts:0,paid:0,paidAt:null,liveAt:null,lostReason:null,offer:null,checks:{},tl:[],since:Date.now()});
const VD={};
function vDeal(id,w,real){const k=[w.p,w.a,w.b,w.at,real?real.tl.length:0].join('|');if(VD[id]&&VD[id].k===k)return VD[id].d;
 const d={...blankDeal(),...(real||{}),tl:real?real.tl.slice():[],checks:{},stage:w.p==='sent'?'sent':'build',step:w.p==='inbuild'?'building':'ready',since:w.at||Date.now(),builtAt:w.a?w.at:null};
 if(w.a){d.vA={url:w.a,site:siteIdOf(w.a),real:true};if(w.hand)d.vA.hand=true}if(w.b)d.vB={url:w.b,site:siteIdOf(w.b),real:true};
 if(w.p==='ready'||w.p==='sent')d.okAt=w.at||1;if(w.p==='sent')d.sentAt=w.at||1;
 Object.defineProperty(d,'__rxid',{value:id,enumerable:false,configurable:true});VD[id]={k,d,sig:JSON.stringify(d)};return d}
const D=id=>{let d=S.deals[id];if(atLead(d)&&!(d&&d.parked)){const w=workOf(id);if(w)d=vDeal(id,w,d)}if(d&&!d.checks)d.checks={};return d};
/* a virtual card becomes a real record the moment something about it is changed */
function vKeep(){for(const id in VD){const v=VD[id];if(JSON.stringify(v.d)===v.sig)continue;if(atLead(S.deals[id])&&!(S.deals[id]&&S.deals[id].parked))S.deals[id]=v.d;delete VD[id]}}
function own(id){let d=D(id);if(!d)d=blankDeal();if(S.deals[id]!==d)S.deals[id]=d;delete VD[id];return d}
{const _s=save;save=function(){try{vKeep();lineDirty()}catch(e){}return _s.apply(this,arguments)}}
let LM=null;function lineDirty(){LM=null}
function lineMap(){if(LM)return LM;const m={};PLACES.forEach(p=>m[p[0]]=[]);const seen=new Set(),add=id=>{if(seen.has(id)||!LMAP[id])return;seen.add(id);(m[curPlace(id)]||m.lead).push(id)};
 S.claims.forEach(c=>add(c.id));LEADS.forEach(l=>add(l.id));for(const id in RDM)add(id);for(const id in FDM)add(id);for(const id in S.deals)add(id);return LM=m}
const builtIds=()=>{const s=new Set(Object.keys(FDM));for(const id in S.deals){const d=S.deals[id];if(d.builtAt||d.stage!=='build')s.add(id)}return s};
{const _r=render;render=function(){lineDirty();return _r.apply(this,arguments)}}

/* ---------- what has been opened, by him and by them ---------- */
function lineSeen(id,url){if(((RXS&&RXS.looked)||{})[url])return true;const f=FDM[id];if(!f)return false;return url===f.link_a?fdSeen(f,'a'):url===f.link_b?fdSeen(f,'b'):false}
const lineFresh=id=>{const d=D(id);return!!(d&&d.vA)&&!d.vA.hand&&!lineSeen(id,d.vA.url)&&!(d.vB&&lineSeen(id,d.vB.url))};
function rxLookMiss(id){const d=D(id),out=[];if(!d)return out;if(d.vA&&!lineFresh(id))return out;for(const[v,x]of[['A',d.vA],['B',d.vB]])if(x&&x.url)out.push({v,url:x.url});return out.slice(0,1)};
const QDAYS=()=>S.std.quiet||3,lastSent=d=>Math.max(d.sentAt||0,d.resentAt||0);
const lineQuiet=id=>{const d=S.deals[id];return!!d&&d.stage==='sent'&&Date.now()-lastSent(d)>=QDAYS()*DAY};
const lineDue=id=>{const x=dueInfo(D(id));return!!x&&(x.late||x.txt==='Due today')};
const lineFailed=id=>{const j=rxJob(id);return!!j&&j.status==='failed'&&!(D(id)&&D(id).vA)};
/* Marauder's Map: the business opened its site, so its card moves to Engaged by itself */
function lineOpened(id,at,how){const d=S.deals[id];if(!d||d.stage!=='sent'||at<(d.sentAt||0))return false;d.stage='followup';d.openedAt=at;d.next=isoD(new Date());d.tl.unshift({at,k:'open',t:'They opened the site'+(how?' on a '+how:''),by:''});
 if(Date.now()-at<6e5)toast(LMAP[id].name+' opened their site','Good time to call');return true}
function lineEngage(){let n=0;for(const a of RXU.alerts){if(!RX_VISIT.includes(a.kind))continue;let id=a.lead_id;if(!id&&a.site)id=Object.keys(S.deals).find(x=>{const d=S.deals[x];return[d.vA,d.vB].some(v=>v&&v.site===a.site)});
  if(id&&LMAP[id]&&lineOpened(id,Date.parse(a.at),a.device&&a.device!=='desktop'?a.device:a.device?'computer':''))n++}if(n){save();rxSoftRender()}return n}
const VIS={};
function visOf(id){const v=VIS[id];if(RXS&&!(v&&(v.busy||Date.now()-v.t<240000))){VIS[id]={...(v||{}),busy:true};rxCall('visits',{lead_id:id}).then(r=>{const was=JSON.stringify((VIS[id]||{}).r||null),rs=(r.sites||[]).flatMap(s=>s.recipients||[]).filter(x=>Number(x.opens)>0);
   const o=rs.length?{opens:rs.reduce((a,x)=>a+Number(x.opens),0),secs:rs.reduce((a,x)=>a+Number(x.total_seconds||0),0),last:Math.max(...rs.map(x=>Date.parse(x.last_open))),first:Math.min(...rs.map(x=>Date.parse(x.first_open))),phone:rs.some(x=>Number(x.phones)>0),pc:rs.some(x=>Number(x.desktops)>0),fwd:rs.reduce((a,x)=>a+Number(x.forwarded_devices||0),0),deep:Math.max(...rs.map(x=>Number(x.max_scroll_pct||0)))}:null;
   VIS[id]={t:Date.now(),r:o};if(o&&lineOpened(id,o.first,o.phone?'phone':'computer'))save();if(was!==JSON.stringify(o))rxSoftRender()}).catch(()=>{VIS[id]={...(VIS[id]||{}),t:Date.now()-180000,busy:false}})}return v&&v.r||null}
const whenTxt=t=>(isToday(t)?'today':fmtD(t))+', '+fmtT(t),durTxt=s=>s<90?Math.round(s)+' sec':Math.round(s/60)+' min';
function lineStatus(id,p){const d=D(id),j=rxJob(id);
 if(p==='queued')return RXU.paused?'In line. Building is off.':j&&RX_OPEN.includes(j.status)?rxStatusText(j):'In line to be designed.';
 if(p==='inbuild'){if(d&&d.vA&&d.vA.hand)return'Being designed by hand.';if(lineFailed(id))return rxStatusText(j).replace(/Not built: ?/,'');if(RXU.paused)return'Waiting. Building is off.';return j?rxStatusText(j):'Waiting for the builder.'}
 if(p==='review'&&d.vA.hand)return'Made by hand. Updated '+fmtD(d.since)+'.';if(p==='review')return lineFresh(id)?'Finished '+fmtD(d.builtAt||d.since)+'. Not opened yet.':'Finished '+fmtD(d.builtAt||d.since)+'. You\'ve seen it.';
 if(p==='ready')return'Approved'+(d.okAt>1?' '+fmtD(d.okAt):'')+'. Ready to go out.';
 if(p==='sent'){const t=lastSent(d);return(d.resentAt?'Sent again ':'Delivered ')+(t>1?whenTxt(t):'')+'. Not opened yet.'}
 if(p==='engaged'){const v=visOf(id);if(v)return`Opened ${v.opens} time${v.opens===1?'':'s'}, last ${whenTxt(v.last)}. ${durTxt(v.secs)} on it, ${v.phone&&v.pc?'phone and computer':v.phone?'phone':'computer'}.${v.fwd?' Passed along to someone else.':''}`;return d.openedAt?'Opened '+whenTxt(d.openedAt)+'.':'In conversation.'}
 return''}

/* ---------- moving a business ---------- */
function approve(id){const miss=rxLookMiss(id);if(miss.length){window.open(rxHref(miss[0].url),'_blank','noopener');rxLooked(miss[0].url);toast('Take a look first','Then tap Mark complete again.');setTimeout(()=>render(),400);return}
 const d=own(id);d.stage='build';d.step='ready';d.okAt=Date.now();d.parked=false;if(S.q)delete S.q[id];addEv(id,'stage','Marked complete');save();toast('Complete',LMAP[id].name+' is ready to deliver');render()}
function placeDeal(id,key,day){const l=LMAP[id];if(!l)return;qState();if(key==='followup'||key==='offer')key='engaged';const cur=curPlace(id);closeModal();
 if(key===cur&&!(key==='queued'&&day&&S.q[id]!==day))return;
 const now=D(id),has=!!(now&&now.vA);
 if(['review','ready','sent'].includes(key)&&!has){toast('No design yet',l.name+' moves there once its site is designed');render();return}
 if(key==='ready')return approve(id);
 if(key==='sent')return sendModal(id);
 if(key==='closed'){own(id);return closeModal2(id)}
 if(key==='lost'){own(id);return lostModal(id)}
 const d=own(id);
 if(key==='lead'){delete S.q[id];d.stage='build';d.step='lead';d.parked=true;d.okAt=null;addEv(id,'stage','Moved back to Leads')}
 else if(key==='queued'){const iso=day||S.q[id]||qNextOpen();d.stage='build';d.step='lead';d.okAt=null;d.redoAt=Date.now();queueLead(id,iso)}
 else if(key==='inbuild'){delete S.q[id];d.stage='build';d.step='building';d.okAt=null;d.redoAt=Date.now();addEv(id,'stage','Moved to In Design')}
 else if(key==='review'){delete S.q[id];d.stage='build';d.step='ready';d.okAt=null;d.parked=false;addEv(id,'stage','Moved to Review')}
 else if(key==='engaged'){delete S.q[id];d.stage='followup';if(!d.next)d.next=isoD(new Date());addEv(id,'stage','Moved to Engaged')}
 save();toast(key==='queued'?'Queued for '+dLabel(S.q[id]):'Moved to '+PLACE_NAME[key],RXU.paused&&(key==='queued'||key==='inbuild')?l.name+' waits there. Building is off.':l.name);
 const sc0=document.getElementById('sc'),y=sc0?sc0.scrollTop:0;render();const sc1=document.getElementById('sc');if(sc1)sc1.scrollTop=y}
/* when building is on, everything in the queue is built without being asked twice */
function lineAuto(){if(RXU.paused!==false||!RXS)return;for(const id in S.deals){const d=S.deals[id],j=rxJob(id);if(rxPlace(id)!=='queued'||HAND.has(id)||RXS.qb[id])continue;if(!j||(!RX_OPEN.includes(j.status)&&Date.parse(j.finished_at||j.requested_at||0)<(d.redoAt||d.since||0)))RXS.qb[id]=Date.now()}}

/* ---------- deliver ---------- */
function deliverText(id,again){const l=LMAP[id],d=D(id),o=first(ownerOf(l))||'there',two=!!d.vB,u=d.vA.url,links=two?`${d.vA.url} and ${d.vB.url}`:u;
 return again?`Hi ${o}, I sent over the new website for ${l.name} a few days ago and wanted to make sure it reached you. Here it is again: ${links}. It's finished, and there are no strings.`
  :`Hi ${o}, I ${rxHad(l)?'rebuilt the':'built a'} website for ${l.name}.${rxNote(id)} It's finished${two?`, and there are two versions to pick from: ${links}`:`. You can see it here: ${links}`}. No strings. ${two?'Tell me which you like':'Tell me what you think'}.`}
function sendModal(id){const l=LMAP[id],miss=rxLookMiss(id);if(miss.length){window.open(rxHref(miss[0].url),'_blank','noopener');rxLooked(miss[0].url);toast('Take a look first','Then tap Deliver again.');setTimeout(()=>render(),400);return}
 const d=D(id);if(!d||!d.vA)return;const again=d.stage!=='build',sites=[d.vA,d.vB].filter(x=>x&&x.site&&!x.hand).map(x=>x.site),dm=dmOf(l),ph=(dm.phone||l.phone||'').replace(/[^\d+]/g,''),em=dm.email||l.email||'';
 const m=modal(head(id,again?'Send it again':'Deliver the site')+`<div class="field"><label>Message</label><textarea class="inp" id="msg" style="height:150px">${esc(deliverText(id,again))}</textarea></div>
 <p class="sub dlk" id="dlk">${sites.length?'Making their private link…':'This site was made by hand, so opens can\'t be tracked.'}</p>
 <div class="dlb"><a class="btn out${ph?'':' dis'}" id="dtx">${ic('msg')}Text</a><a class="btn out${em?'':' dis'}" id="dem">${ic('send')}Email</a><button class="btn out" id="dcp">${ic('link')}Copy</button></div>
 <div class="field"><label>Sent by</label><div class="chips" id="via">${['Text','Email','Instagram DM','Facebook','In person'].map(v=>`<button type="button" class="chip o" data-v="${v}">${v}</button>`).join('')}</div></div>
 <div class="err" id="er"></div><div class="mdf"><button class="btn out" data-act="closeModal">Cancel</button><button class="btn" id="save">${again?'Mark sent again':'Mark delivered'}</button></div>`);
 const msg=$('#msg',m),sel=new Set(),pick=(v,on)=>{const b=$$('#via .chip',m).find(x=>x.dataset.v===v);if(!b)return;on?sel.add(v):sel.delete(v);b.classList.toggle('on',on)};
 $$('#via .chip',m).forEach(b=>b.onclick=()=>pick(b.dataset.v,!sel.has(b.dataset.v)));
 const wire=()=>{const t=encodeURIComponent(msg.value);if(ph)$('#dtx',m).href='sms:'+ph+'?&body='+t;if(em)$('#dem',m).href='mailto:'+em+'?subject='+encodeURIComponent('Your new website for '+l.name)+'&body='+t};wire();msg.oninput=wire;
 $('#dtx',m).onclick=()=>{if(ph)pick('Text',true)};$('#dem',m).onclick=()=>{if(em)pick('Email',true)};
 $('#dcp',m).onclick=()=>{const ok=()=>toast('Message copied');try{navigator.clipboard.writeText(msg.value).then(ok,()=>{msg.focus();msg.select()})}catch(e){msg.focus();msg.select()}};
 if(sites.length)rxCall('deliver_link',{lead_id:id,name:ownerOf(l)||null,sites}).then(r=>{if(!m.isConnected)return;let n=0;for(const x of[d.vA,d.vB]){const k=x&&r.links&&r.links[x.site];if(k){msg.value=msg.value.split(x.url).join(k.link);n++}}wire();
   $('#dlk',m).textContent=n?'That link is private to them. When they open it, this card moves to Engaged and tells you.':'Opens on this link can\'t be tied to them.';rxLog('deliver_link',id,{n})})
  .catch(e=>{if(m.isConnected)$('#dlk',m).textContent='The private link could not be made, so opens may not be tied to them. Close this and try again when you\'re online.';rxLog('error',id,{action:'deliver_link',msg:String(e.message||e)})});
 $('#save',m).onclick=()=>{if(!sel.size){$('#er',m).textContent='Tap how you sent it.';return}const x=own(id),via=[...sel];x.sentVia=[...new Set([...(x.sentVia||[]),...via])];
  if(again){x.resentAt=Date.now();x.resends=(x.resends||0)+1;addEv(id,'resend','Sent again by '+via.join(' and ').toLowerCase())}
  else{x.stage='sent';x.sentAt=Date.now();x.okAt=x.okAt||Date.now();x.next=null;if(S.q)delete S.q[id];addEv(id,'send','Delivered by '+via.join(' and ').toLowerCase()+(ownerOf(l)?' to '+ownerOf(l):''))}
  save();closeModal();toast(again?'Sent again':'Delivered',l.name);render();if(sites.length)rxCall('deliver_link',{lead_id:id,sites,sent:true}).catch(()=>{})}};

/* ---------- the next step for each stage ---------- */
{const _na=nextAction;nextAction=function(id){const p=curPlace(id),l=LMAP[id],d=D(id);
 if(p==='lead')return{label:'Add to the queue',sub:'Goes in for '+dLabel(qNextOpen())+'.',run:()=>placeDeal(id,'queued')};
 if(p==='queued'&&RXU.paused)return{label:'Change the day',sub:'Building is off. It waits here until you turn it on.',run:()=>moveMenu(id)};
 if(p==='inbuild'&&d&&d.vA)return{label:'Move to Review',sub:'When the design is finished.',run:()=>placeDeal(id,'review')};
 if(p==='inbuild'&&RXU.paused&&lineFailed(id))return{label:'Back to Leads',sub:rxStatusText(rxJob(id)).replace(/Not built: ?/,''),run:()=>placeDeal(id,'lead')};
 if(p==='inbuild'&&RXU.paused)return{label:'Move it',sub:'Building is off. It waits here until you turn it on.',run:()=>moveMenu(id)};
 if(p==='review')return{label:'Mark complete',sub:'Happy with it? It moves on and waits to be delivered.',run:()=>approve(id)};
 if(p==='ready')return{label:'Deliver',sub:'Sends them a private link, so you see when they open it.',run:()=>sendModal(id)};
 if(p==='sent')return lineQuiet(id)?{label:'Send it again',sub:`Not opened in ${Math.floor((Date.now()-lastSent(d))/DAY)} days.`,run:()=>sendModal(id)}:{label:'Log a call',sub:'It moves to Engaged by itself when they open it.',run:()=>callModal(id)};
 const a=_na(id);if(p==='engaged'&&!d.attempts&&/ again$/.test(a.label))a.label=a.label.replace(/ again$/,'');return a}}
function nextUp(){const m=lineMap();return m.engaged.filter(lineDue)[0]||m.ready[0]||m.sent.find(lineQuiet)||m.engaged[0]||m.sent[0]||null};
{const _rq=rxRequest;rxRequest=function(id,why){if(RXU.paused){toast('Building is off','Nothing is designed until you turn it on');return}return _rq(id,why)}}

/* ---------- pieces ---------- */
const openSite=(id,x,label,cls)=>`<a class="btn ${cls||''}" data-look="${esc(x.url)}" data-id="${id}" href="${esc(x.hand?x.url:rxHref(x.url))}" target="_blank" rel="noopener">${label}</a>`;
function picOf(id){const f=FDM[id],r=RDM[id],m=RXU.media[id],b=m&&m.built;return f&&f.pic||b&&(b.a_pc||b.b_pc)||r&&r.thumb&&typeof RACK!=='undefined'&&RACK[r.thumb]||null}
function thumb(id,big){const l=LMAP[id],s=picOf(id);return s?`<div class="thumb rxth ${big?'big':''}"><img src="${esc(s)}" alt="" loading="lazy"></div>`:`<div class="thumb none ${big?'big':''}"><span>${D(id)&&D(id).vA?'Designed':'Not designed yet'}</span></div>`};
function pathBar(id){const p=curPlace(id),d=D(id);if(p==='lost')return`<div class="path" aria-label="Stage"><i class="lost">Lost${d.lostReason?' · '+esc(d.lostReason):''}</i></div>`;
 const o=PLACES.filter(x=>x[0]!=='lost'),ix=o.findIndex(x=>x[0]===p);return`<div class="lnp" role="img" aria-label="${esc(PLACE_NAME[p])}, step ${ix+1} of ${o.length}">${o.map((x,i)=>`<i class="${i===ix?'on':i<ix?'done':''}"></i>`).join('')}</div><div class="lnpt"><b>${PLACE_NAME[p]}</b><span>${ix<o.length-1?'Next: '+o[ix+1][1]:'Sold'}</span></div>`}
function rxLinks(id){const d=D(id),l=LMAP[id],j=rxJob(id);if(!l)return'';const old=l.web&&!/instagram\.com|facebook\.com/i.test(l.web)?l.web:null,a=(u,t,c,k)=>`<a class="rxa ${c||''}" ${k?`data-look="${esc(u)}" data-id="${id}"`:''} href="${esc(k?(k.hand?u:rxHref(u)):u)}" target="_blank" rel="noopener">${t}</a>`;
 if(d&&d.vA)return`<div class="rxl">${a(d.vA.url,d.vB?'New site A':'New site','',d.vA)}${d.vB?a(d.vB.url,'New site B','',d.vB):''}${old?a(old,'Old site','old'):''}</div>`;
 if(lineFailed(id))return`<div class="rxl"><span class="pill p-red"><i></i>Design stopped</span></div>`;return''};
const STDESC={lead:'Businesses worth a new site. Add the ones you want designed.',queued:'In line to be designed, by day.',inbuild:'Being designed now.',review:'Finished designs. Open each one, then mark it complete.',ready:'Approved and ready to go out.',sent:'Delivered, and waiting for them to open it.',engaged:'They opened it. Call, offer, close.',lost:'Said no, or not a fit.'};
const STEMPTY={lead:'No leads match.',queued:'Nothing in line. Add businesses from Leads.',inbuild:'Nothing is being designed.',review:'Nothing to review.',ready:'Designs you mark complete in Review land here.',sent:'Nothing delivered yet.',engaged:'When a business opens its site, it lands here by itself.',lost:'Nothing lost.'};
function lineNote(k,m){if(k==='review'){const n=m.review.filter(lineFresh).length;return n?[n+' new','lnw']:null}if(k==='sent'){const n=m.sent.filter(lineQuiet).length;return n?[n+' no activity','lwn']:null}
 if(k==='inbuild'){const n=m.inbuild.filter(lineFailed).length;return n?[n+' stopped','lwn']:null}if(k==='engaged'){const n=m.engaged.filter(lineDue).length;return n?[n+' to call','lnw']:null}if(k==='queued'){const n=qCount(isoD(new Date(today0())));return n?[n+' today','']:null}return null}
function lineGrid(on){const m=lineMap();return`<nav class="ln" aria-label="Pipeline stages">${PLACES.slice(0,7).map(([k,t])=>{const x=lineNote(k,m);return`<a class="lnc${on===k?' on':''}" href="#/app/pipeline/${k}" data-dropk="${k}"${on===k?' aria-current="true"':''}><span>${t}</span><b class="num">${fmtN(m[k].length)}</b>${x?`<small class="${x[1]}">${x[0]}</small>`:''}</a>`}).join('')}</nav>`}
function lineCard(id){const l=LMAP[id],p=curPlace(id),d=D(id),s=picOf(id),o=ownerOf(l),quiet=p==='sent'&&lineQuiet(id),fresh=p==='review'&&lineFresh(id),bad=p==='inbuild'&&lineFailed(id);
 const tag=fresh?'<em class="ltag lnw">New</em>':quiet?'<em class="ltag lwn">No activity</em>':bad?'<em class="ltag lwn">Stopped</em>':p==='engaged'&&d.offer?`<em class="ltag lnw">${money(d.offer.amt)}${d.offer.terms==='monthly'?'/mo':''} offer</em>`:'';
 const sub=[l.niche,(l.city||'').replace(/,\s*[A-Z]{2}$/,'')].filter(Boolean).join(' · '),na=nextAction(id);let btn;
 const act=(t,c)=>`<button class="btn ${c||''}" data-act="runNext" data-id="${id}">${esc(t)}</button>`;
 if(p==='lead')btn=`<button class="btn" data-place="queued" data-id="${id}">Add to queue</button>`;
 else if(p==='review')btn=fresh?openSite(id,d.vA,'Open the site')+(d.vB?openSite(id,d.vB,'Version B','out'):act('Mark complete','out')):act('Mark complete')+openSite(id,d.vA,d.vB?'Version A':'Open the site','out')+(d.vB?openSite(id,d.vB,'Version B','out'):'');
 else if(p==='ready')btn=act('Deliver')+openSite(id,d.vA,'Open the site','out');
 else if(p==='sent')btn=quiet?act('Send it again'):act('Log a call','out');
 else if(p==='inbuild'&&d&&d.vA)btn=openSite(id,d.vA,'Open the design','out')+act('To Review','out');
 else btn=act(na.label,p==='queued'||(p==='inbuild'&&!bad)?'out':'');
 const big=s&&(p==='review'||p==='ready'),row=s&&!big;
 return`<article class="card lc${big?' big':''}${row?' lrw':''}" role="button" tabindex="0" ${p==='lead'||p==='queued'?'data-dragl':'data-drag'}="${id}" data-act="openDeal" data-id="${id}">
 ${s?`<div class="lcp"><img src="${esc(s)}" alt="" loading="lazy" draggable="false">${big?tag:''}</div>`:''}
 <div class="lcb"><div class="lct"><b>${esc(l.name)}</b>${!big&&tag?tag:p==='lead'&&l.score?`<span class="score ${sc(l.score)}">${l.score}</span>`:''}</div><span class="lcm">${esc(sub)}${p==='lead'&&l.rating?` · ★ ${l.rating}`:''}</span>
 ${p==='lead'?`${l.ab&&l.ab.toLowerCase()!==(l.niche||'').toLowerCase()?`<p class="lcs">${esc(l.ab)}</p>`:''}<div class="lcf">${siteChip(l)}<span class="muted">${o?esc(o):'Owner not found yet'}</span></div>`:`<p class="lcs">${esc(lineStatus(id,p))}</p>`}</div>
 <div class="lca">${btn}<button class="btn ghost lcmv" data-movem="${id}" aria-label="Move ${esc(l.name)}">Move</button></div></article>`}
const jobAt=id=>{const d=D(id);return d?d.builtAt||d.since||0:0};
function lineSort(k,ids){const sc_=id=>LMAP[id].score||0;
 if(k==='review')return ids.sort((a,b)=>lineFresh(b)-lineFresh(a)||jobAt(b)-jobAt(a));if(k==='ready')return ids.sort((a,b)=>(D(a).okAt||0)-(D(b).okAt||0));
 if(k==='sent')return ids.sort((a,b)=>lineQuiet(b)-lineQuiet(a)||lastSent(D(a))-lastSent(D(b)));if(k==='engaged')return ids.sort((a,b)=>lineDue(b)-lineDue(a)||(D(b).openedAt||0)-(D(a).openedAt||0));
 if(k==='inbuild')return ids.sort((a,b)=>lineFailed(b)-lineFailed(a)||jobAt(b)-jobAt(a));if(k==='queued')return ids.sort((a,b)=>{const x=S.q[a]||'9',y=S.q[b]||'9';return x<y?-1:x>y?1:sc_(b)-sc_(a)});
 if(k==='lead')return ids.sort((a,b)=>ui.leadSort==='rating'?(LMAP[b].rating||0)-(LMAP[a].rating||0)||sc_(b)-sc_(a):ui.leadSort==='name'?LMAP[a].name.localeCompare(LMAP[b].name):(LMAP[b].inbound?1:0)-(LMAP[a].inbound?1:0)||sc_(b)-sc_(a));return ids}
const LKIND=[['all','Any website'],['ok','Dated site'],['down','Site is down'],['starter','Template site'],['social','Facebook or Instagram'],['none','No website']];
const lineHit=(l,q)=>(l.name+' '+(l.niche||'')+' '+(l.city||'')+' '+(ownerOf(l)||'')).toLowerCase().includes(q);
const lineSel=(k,cur,opts,label)=>`<label class="lsel"><select data-lsel="${k}" aria-label="${label}">${opts.map(([v,t])=>`<option value="${esc(v)}"${String(cur)===String(v)?' selected':''}>${esc(t)}</option>`).join('')}</select>${ic('chevR')}</label>`;
function screenPipeline(r){if(r.id){if(!LMAP[r.id])return`<div class="empty">Loading this business…</div>`;return bizPage(r.id)}
 const m=lineMap(),k=ui.stage=r.st||ui.stage||(m.review.length?'review':'lead'),q=(ui.leadQ||'').trim().toLowerCase();let ids=m[k].slice();const total=ids.length;
 if(k==='lead'){if(ui.leadF!=='all')ids=ids.filter(id=>leadIn(LMAP[id],ui.leadF));if(ui.leadV)ids=ids.filter(id=>vertOf(LMAP[id])===ui.leadV)}
 if(q)ids=ids.filter(id=>lineHit(LMAP[id],q));lineSort(k,ids);
 const n=ui.more&&ui.more.k===k?ui.more.n:24,show=ids.slice(0,n),name=k==='lost'?'Lost':PLACE_NAME[k];
 const other=q?PLACES.filter(p=>p[0]!==k).map(([x,t])=>[x,t,m[x].filter(id=>lineHit(LMAP[id],q)).length]).filter(x=>x[2]):[];
 const verts=k==='lead'?[['','Any industry'],...vertGroups(m.lead.map(id=>LMAP[id])).map(([v,rows])=>[v,`${v} (${fmtN(rows.length)})`])]:[];
 let list;if(k==='queued'&&!q){const g=[];show.forEach(id=>{const iso=S.q[id]||'',t=iso&&iso>=isoD(new Date(today0()))?dLabel(iso):'Earlier';if(!g.length||g[g.length-1][0]!==t)g.push([t,[]]);g[g.length-1][1].push(id)});list=g.map(([t,a])=>`<h3 class="lday">${t[0].toUpperCase()+t.slice(1)} <span>${a.length} of ${S.std.sites}</span></h3><div class="lcg">${a.map(lineCard).join('')}</div>`).join('')}
 else list=`<div class="lcg">${show.map(lineCard).join('')}</div>`;
 return`<div class="head lhead"><h1>Pipeline</h1><div class="lout"><a href="#/app/customers">Customers <b class="num">${m.closed.length}</b></a><a href="#/app/pipeline/lost" data-dropk="lost">Lost <b class="num">${m.lost.length}</b></a></div></div>
 ${lineGrid(k)}
 <div class="lsh"><div><h2>${name}</h2><p>${STDESC[k]}</p></div></div>
 ${(k==='queued'||k==='inbuild')&&RXU.paused?`<div class="lpause">${ic('info')}<span>Building is off, so nothing new is designed until you turn it on.</span></div>`:''}
 <div class="ltools"><label class="sfield">${ic('search')}<input id="lq" placeholder="Search ${esc(name)}" aria-label="Search this stage" value="${esc(ui.leadQ)}"></label>${k==='lead'?lineSel('leadF',ui.leadF,LKIND,'Website')+lineSel('leadV',ui.leadV||'',verts,'Industry')+lineSel('leadSort',ui.leadSort,[['score','Best first'],['rating','Top rated'],['name','A to Z']],'Order'):''}</div>
 ${other.length?`<p class="loth">Also found in ${other.map(([x,t,c])=>`<a href="#/app/${x==='closed'?'customers':'pipeline/'+x}">${t} (${c})</a>`).join(' ')}</p>`:''}
 ${ids.length?list:`<div class="empty">${q||(k==='lead'&&total)?'Nothing here matches.':STEMPTY[k]}</div>`}
 ${ids.length>n?`<button class="more" data-act="lineMore" data-k="${k}">Show more, ${fmtN(ids.length-n)} left</button>`:''}`}
ACT.lineMore=function(d){ui.more={k:d.k,n:(ui.more&&ui.more.k===d.k?ui.more.n:24)+24};render()};
document.addEventListener('change',e=>{const s=e.target.closest&&e.target.closest('[data-lsel]');if(!s||s.dataset.lsel==='quiet')return;ui[s.dataset.lsel]=s.value||null;if(s.dataset.lsel==='leadF'&&!s.value)ui.leadF='all';ui.more=null;render()});
function bizPage(id){return curPlace(id)==='lead'?`<div class="dealpage"><div class="dtop"><button class="btn ghost sm" data-act="go" data-h="#/app/pipeline">${ic('chevL')} Pipeline</button></div>${leadPane(LMAP[id])}</div>`:dealPage(id)}
/* what Marauder's Map saw, on the business page */
function lineVisit(id){const d=D(id),p=curPlace(id);if(!d||!d.sentAt)return'';const v=visOf(id),cell=(a,b)=>`<div><small>${a}</small><b class="num">${b}</b></div>`;
 return`<div class="card pad sec lvis"><div class="sech"><h3>What they did with it</h3>${lineQuiet(id)?'<em class="ltag lwn">No activity</em>':''}</div>${v?`<div class="lvg">${cell('Opened',v.opens+(v.opens===1?' time':' times'))}${cell('Last opened',whenTxt(v.last))}${cell('Time on it',durTxt(v.secs))}${cell('Read down to',Math.round(v.deep)+'%')}${cell('On',v.phone&&v.pc?'Phone and computer':v.phone?'Phone':'Computer')}${v.fwd?cell('Passed along',v.fwd+' other device'+(v.fwd===1?'':'s')):''}</div>`:`<p class="muted">${d.openedAt?'Opened '+whenTxt(d.openedAt)+'.':'Delivered '+(d.sentAt>1?whenTxt(d.sentAt):'')+'. Not opened yet.'}</p>`}</div>`}

/* ---------- today ---------- */
function doFirst(){const m=lineMap(),R=[],names=a=>{const n=a.slice(0,2).map(id=>LMAP[id].name);return esc(n.join(', '))+(a.length>2?` and ${a.length-2} more`:'')},row=(k,t,s,h)=>R.push(`<a class="dfr" href="${h}"><span>${k}</span><div><b>${t}</b><small>${s}</small></div>${ic('chevR')}</a>`),n1=(n,a,b)=>n+' '+(n===1?a:b||a+'s'),to=(a,k)=>a.length===1?'#/app/pipeline/'+a[0]:'#/app/pipeline/'+k;
 const due=m.engaged.filter(lineDue),fresh=m.review.filter(lineFresh),quiet=m.sent.filter(lineQuiet),bad=m.inbuild.filter(lineFailed),owe=m.closed.filter(id=>{const d=D(id);return(d.paid||0)<(d.price||0)});
 if(due.length)row('Call',n1(due.length,'business opened its site','businesses opened their sites'),names(due),to(due,'engaged'));
 if(fresh.length)row('Review',n1(fresh.length,'finished design')+' you haven\'t opened',names(fresh),to(fresh,'review'));else if(m.review.length)row('Review',n1(m.review.length,'design')+' to mark complete',names(m.review),to(m.review,'review'));
 if(m.ready.length)row('Deliver',n1(m.ready.length,'site')+' ready to go out',names(m.ready),to(m.ready,'ready'));
 if(quiet.length)row('Resend',n1(quiet.length,'site')+' with no activity',names(quiet),to(quiet,'sent'));
 if(bad.length)row('Fix',n1(bad.length,'design')+' stopped partway',names(bad),to(bad,'inbuild'));
 if(owe.length)row('Collect',n1(owe.length,'customer')+' still to pay',names(owe),'#/app/customers');
 const have=qCount(isoD(new Date(today0()))),want=S.std.sites;if(have<want&&qDays()[0]===isoD(new Date(today0())))row('Queue',`Add ${want-have} lead${want-have===1?'':'s'} for today`,`${have} of ${want} queued`,'#/app/pipeline/lead');
 return`<section class="card dfc"><h2>Do these first</h2>${R.length?R.join(''):'<p class="muted dfn">Nothing is waiting on you.</p>'}</section>`}
function screenToday(){return`<div class="head"><div><div class="eyebrow">${new Date().toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric'})}</div><h1>Today</h1></div></div>
 ${doFirst()}
 <div class="lsec"><h2>The whole line</h2><a href="#/app/customers">Customers <b class="num">${lineMap().closed.length}</b></a></div>${lineGrid()}
 <div class="tgrid ltoday">${mathFlow()}${repCard()}</div>`}

/* ---------- numbers: results, goal and calendar in one place ---------- */
{const _n=screenNumbers,_g=screenGoals;screenNumbers=function(){const v=ui.numV||'results',s=S.std.sites;
 return`<div class="head"><h1>Numbers</h1><div class="seg" role="group" aria-label="Show">${[['results','Results'],['goal','Goal'],['calendar','Calendar']].map(([k,t])=>`<button class="${v===k?'on':''}" data-act="numV" data-v="${k}">${t}</button>`).join('')}</div></div>
 ${v==='goal'?_g():v==='calendar'?`<section class="card mf" aria-label="Revenue calendar">${planHTML(planOf(),true)}</section>`:`${statusBand()}<div class="lgap"></div>${_n()}<section class="card hero2 lgap2"><div class="hh"><div class="eyebrow">Sites delivered, last 14 days</div></div><div class="chartw">${areaChart(series(e=>e.k==='send'),s,{labels:dayLabels(14),aria:'Sites delivered per day, last 14 days, dashed line is the standard',stdLabel:'standard '+s})}</div></section>`}`}}
ACT.numV=function(d){ui.numV=d.v;if(location.hash!=='#/app/numbers')location.hash='#/app/numbers';else render()};

/* ---------- settings: the real references, read live ---------- */
const REFP='https://taste-library-lemon.vercel.app/#/references',REFS={list:[],state:'',at:0,busy:false};
async function refPull(){if(REFS.busy||Date.now()-REFS.at<30000)return;REFS.busy=true;REFS.at=Date.now();const was=REFS.state+REFS.list.map(x=>x.id);
 try{const j=await rxCall('references',{});REFS.list=Array.isArray(j.references)?j.references:[];REFS.state='ok'}catch(e){REFS.list=[];REFS.state='error';rxLog('error',null,{action:'references',msg:String(e.message||e)})}
 REFS.busy=false;if(was!==REFS.state+REFS.list.map(x=>x.id)&&route().screen==='settings')rxSoftRender()}
function refsCard(){refPull();const n=REFS.list.length;return`<div class="card pad refc"><div class="sech"><h3>Design references</h3><a class="btn ghost sm" href="${REFP}" target="_blank" rel="noopener">Change my picks</a></div>
 <p class="sub">${REFS.state==='ok'?n?`Your ${n} pick${n===1?'':'s'} from Radix.designs™. Every redesign follows one of these and nothing else.`:'You haven\'t picked any on Radix.designs™, so nothing can be designed.':REFS.state==='error'?'Your picks could not be loaded just now.':'Loading your picks…'}</p>
 <div class="refg">${REFS.list.map(r=>`<a href="${esc(r.url)}" target="_blank" rel="noopener"><span>${r.screenshot?`<img src="${esc(r.screenshot)}" alt="" loading="lazy">`:''}</span><b>${esc(r.brand_name||hostOf(r.url))}</b><small>${esc(r.search_label||r.category||'')}</small></a>`).join('')}</div></div>`}
function runCard(){return`<div class="card pad"><div class="sech"><h3>Designing and delivery</h3>${RXU.paused==null?'':pill(RXU.paused?'Building is off':'Building is on',RXU.paused?'p-mut':'p-acc')}</div><p class="sub">${RXU.paused?'Nothing new is designed until you turn building on. Queued businesses keep their place.':'Queued businesses are designed on their own.'}</p>
 <div class="lqs"><span>Mark a delivered site "No activity" after</span>${lineSel('quiet',QDAYS(),[2,3,4,5,7,10,14].map(n=>[n,n+' days']),'Days without activity')}</div></div>`}
document.addEventListener('change',e=>{const s=e.target.closest&&e.target.closest('[data-lsel=quiet]');if(!s)return;S.std.quiet=+s.value||3;save();render()});
window.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('[data-look]');if(!a)return;const id=a.dataset.id,f=FDM[id];rxLooked(a.dataset.look);rxLog('open_finished',id,{version:f&&a.dataset.look===f.link_b&&f.link_a?'b':'a'});e.stopPropagation();setTimeout(()=>render(),400)},true);
try{FD.list=JSON.parse(localStorage.getItem('radix-finished')||'[]');if(!Array.isArray(FD.list))FD.list=[];for(const d of FD.list){FDM[d.id]=d;lineLead(d.id,{name:d.name,city:d.city,niche:d.type})}}catch(e){FD.list=[]}
