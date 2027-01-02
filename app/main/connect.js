/* === connect.js === the shared Radix record: pipeline, builds, redesigns, references, settings and alerts.
   The page holds no key. Everything goes through the radix-app function. Nothing here starts a build unless building is on. */
const RXF='https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/radix-app', RXK='radix-sync-v3', RX_OPEN=['queued','reading','building','checking'];
const RXDEV=(()=>{ try{ let d=localStorage.getItem('radix-device'); if(!d){ d='d'+Math.random().toString(36).slice(2,10)+Date.now().toString(36).slice(-4); localStorage.setItem('radix-device',d); } return d; }catch(e){ return 'd-nostore'; } })();
const RXU={net:'start',ever:false,last:0,fails:0,busy:false,again:false,n:0,timer:0,soon:0,paused:null,builds:{},media:{},fin:[],finAt:0,finOk:null,alerts:[],looking:[],extra:{},refs:{list:[],state:'loading',at:0}};
let RXS=null;
(function(){
  const blank={fp:{},at:{},out:{},qb:{},log:[],past:{},looked:{},seenBell:0,cursor:'1970-01-01T00:00:00Z',lists:{}};
  try{ RXS={...blank,...JSON.parse(localStorage.getItem(RXK)||'{}')}; }catch(e){ RXS={...blank}; }
  /* first open after the old version: keep what was already looked at, and anything it had not sent yet */
  if(!RXS.from){ RXS.from='v3'; try{ const o=JSON.parse(localStorage.getItem('radix-sync-v1')||'null'); if(o){ RXS.looked=o.looked||{}; RXS.seenBell=o.seenBell||0; RXS.old=Object.values(o.out||{}); } }catch(e){} }
})();
function rxKeep(){ try{ localStorage.setItem(RXK,JSON.stringify(RXS)); }catch(e){} }
function rxLog(kind,lead_id,detail){ RXS.log.push({kind,lead_id:lead_id||null,detail:detail||{},at:new Date().toISOString()}); if(RXS.log.length>400) RXS.log.splice(0,RXS.log.length-400); }
async function rxCall(action,body){
  const c=new AbortController(), timer=setTimeout(()=>c.abort(),45000); let r;
  try{ r=await fetch(RXF,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({action,device:RXDEV,...(body||{})}),cache:'no-store',signal:c.signal}); }
  catch(e){ const err=new Error(e&&e.name==='AbortError'?'Radix took too long to answer':'Could not reach Radix'); err.status=0; throw err; }
  finally{ clearTimeout(timer); }
  let j={}; try{ j=await r.json(); }catch(e){}
  if(!r.ok){ const e=new Error(j.error||('HTTP '+r.status)); e.status=r.status; throw e; }
  return j;
}

/* ---------- this app's deal <-> the shared one ---------- */
const placeOf=id=>{ const d=D(id); return !d?'lead':d.stage==='building'||d.stage==='review'?'inbuild':d.stage==='live'?'closed':d.stage; };
const isLocalLead=id=>/^(custom|ref)-/.test(id);
function rxMergeTl(a,b){ const seen=new Set(), out=[]; for(const e of [...(a||[]),...(b||[])]){ if(!e||e.test) continue; const k=e.k+'|'+e.t+'|'+Math.round((e.at||0)/6e4); if(seen.has(k)) continue; seen.add(k); out.push(e); } return out.sort((x,y)=>(x.at||0)-(y.at||0)); }
function rxOut(id){
  const d=D(id); if(!d){ const tl=RXS.past[id]; return tl&&tl.length?{stage:'build',step:'lead',tl:[...tl].reverse().slice(0,60),vA:null,vB:null,checks:{}}:null; }
  const inB=BUILD.includes(d.stage), o={...d}; delete o.id; delete o.step;
  o.stage=inB?'build':d.stage; if(inB) o.step=d.stage;
  o.sentVia=d.via||[]; o.lostReason=d.lost||null; o.tl=[...(d.tl||[])].reverse().slice(0,60);
  return o;
}
function rxIn(id,row){
  const r=row.deal||{}, p=row.place; if(p==='lead') return null;
  const stage=p==='inbuild'?(r.step==='review'?'review':'building'):p==='closed'?(r.stage==='live'?'live':'closed'):p;
  const d={...newDeal(id,stage),...r,id,stage}; delete d.step;
  d.tl=rxMergeTl([],r.tl); d.via=r.via||r.sentVia||[]; d.lost=r.lost||r.lostReason||''; d.checks=r.checks||{}; d.doors=r.doors||{}; d.paid=+r.paid||0; d.domain=r.domain||'';
  d.day=row.day?String(row.day).slice(0,10):(r.day||todayIso());
  if(d.reached==null) d.reached=d.tl.some(e=>e.k==='call'&&e.spoke);
  if(isCust(d)&&!d.closedAt) d.closedAt=(d.tl.find(e=>/clos/i.test(e.t||''))||{}).at||+row.at;
  if(!d.since) d.since=+row.at||Date.now();
  return d;
}
const rxFp=id=>{ const d=D(id); return placeOf(id)+'|'+(d&&d.stage==='queued'?d.day:'')+'|'+(d?JSON.stringify(rxOut(id)):''); };
function rxScan(){
  let n=0;
  for(const id of new Set([...Object.keys(S.deals),...Object.keys(RXS.fp)])){
    if(!LM[id]||isLocalLead(id)) continue;
    const d=D(id); if(d&&RXS.past[id]){ d.tl=rxMergeTl(RXS.past[id],d.tl); delete RXS.past[id]; }
    const f=rxFp(id), old=RXS.fp[id]||'lead||'; if(f===old) continue;
    const prev=old.split('|')[0], now=placeOf(id);
    if(!d){ try{ const was=JSON.parse(old.split('|').slice(2).join('|')||'{}'); if(was.tl) RXS.past[id]=rxMergeTl([],was.tl).concat({at:Date.now(),k:'stage',t:'Moved back to Leads'}); }catch(e){} }
    RXS.fp[id]=rxFp(id);
    const at=Math.max(Date.now(),(RXS.at[id]||0)+1); RXS.at[id]=at;
    RXS.out[id]={lead_id:id,place:now,day:d&&d.stage==='queued'?d.day:null,deal:rxOut(id),at}; n++;
    if(prev!==now) rxLog('move',id,{from:prev,to:now,day:d&&d.day||null});
    /* a lead added to the queue is built by itself, whenever building is on */
    if(now==='queued'&&prev!=='queued'&&RXU.paused===false&&!rxOpenJob(id)) RXS.qb[id]=at;
  }
  if(n) rxKeep();
  return n;
}
function rxApply(rows){
  let ch=0;
  for(const r of rows){
    const id=r.lead_id, at=+r.at, mine=RXS.out[id];
    if(mine?mine.at>=at:(RXS.at[id]||0)>=at) continue;
    if(!LM[id]){ (RXS.wait=RXS.wait||{})[id]=r; continue; }
    const loc=D(id), d=rxIn(id,r);
    if(d){ if(loc) d.tl=rxMergeTl(loc.tl,d.tl); S.deals[id]=d; delete RXS.past[id]; }
    else { if(r.deal&&r.deal.tl&&r.deal.tl.length) RXS.past[id]=rxMergeTl([],r.deal.tl); delete S.deals[id]; }
    delete RXS.out[id]; RXS.at[id]=at; RXS.fp[id]=rxFp(id); ch++;
  }
  if(ch) saveLocal();
  return ch;
}
/* rows that arrived before their business did */
function rxLate(){ const w=RXS.wait; if(!w||!Object.keys(w).some(id=>LM[id])) return; RXS.wait={}; if(rxApply(Object.values(w))) rxDraw(); }

/* ---------- builds ---------- */
const rxJob=id=>RXU.builds[id]||null;
const rxOpenJob=id=>{ const j=rxJob(id); return j&&RX_OPEN.includes(j.status)?j:null; };
const rxDone=id=>RXU.fin.find(f=>f.id===id)||null;
const rxBuilt=id=>{ const j=rxJob(id); return !!(rxDone(id)||(j&&j.status==='published'&&(j.link_a||j.link_b))); };
const rxHref=u=>u?(/radix-sites\.vercel\.app/.test(u)?u+(u.includes('?')?'&':'?')+'r=desk':u):u;
function rxLinks(id){ const j=rxJob(id), f=rxDone(id), x=j&&j.status==='published'?j:f; return x?[['A',x.link_a,x.site_a],['B',x.link_b,x.site_b]].filter(v=>v[1]).map(([v,url,site])=>({v,url,site:site||null,real:true})):[]; }
function rxSetVersions(d,list){ const a=list[0]||null, b=list[1]||null; const ch=JSON.stringify([d.vA&&d.vA.url,d.vB&&d.vB.url])!==JSON.stringify([a&&a.url,b&&b.url].map(x=>x||null)); d.vA=a; d.vB=b; return ch; }
function rxApplyBuilds(jobs){
  let ch=0;
  for(const id in jobs){
    const j=jobs[id], was=RXU.builds[id]; RXU.builds[id]=j; if(!was||was.status!==j.status||was.link_a!==j.link_a||was.link_b!==j.link_b) ch++;
    const d=D(id); if(!d) continue;
    if(was&&was.status!==j.status) rxLog('build_status',id,{status:j.status,job:j.id});
    if(RX_OPEN.includes(j.status)&&j.status!=='queued'&&d.stage==='queued'){ d.stage='building'; d.since=Date.now(); ev(id,'build','Radix started building'); ch++; }
    else if(j.status==='published'){
      const L2=rxLinks(id), real=d.vA&&d.vA.real; if(!L2.length) continue;
      if(d.stage==='queued'&&Date.parse(j.finished_at)<(d.since||0)) continue;          /* queued again after this build */
      if(['queued','building','review'].includes(d.stage)||(d.stage==='ready'&&!real)){ rxSetVersions(d,L2); d.stage='ready'; d.since=Date.now(); d.builtAt=Date.parse(j.finished_at)||Date.now(); ev(id,'build',L2.length>1?'Both versions built, checked and live':'Redesign built, checked and live'); ch++; }
      else if(real&&rxSetVersions(d,L2)) ch++;
    }
  }
  if(ch) saveLocal();
  return ch;
}
const RX_SAY={queued:'Waiting for its turn to build',reading:'Reading the business and its current site',building:'Building the redesign',checking:'Checking the redesign',failed:'The build stopped'};
const rxWhy=j=>String(j&&j.error||'').replace(/^Not built:\s*/i,'').split(' | ')[0].slice(0,220);
function rxNext(id){
  const d=D(id), j=rxJob(id), open=rxOpenJob(id);
  if(open) return {label:RX_SAY[open.status], sub:'Radix is working on it. It moves to Ready to send by itself.', act:'buildInfo'};
  if(j&&j.status==='failed') return {label:RXU.paused?'See what stopped it':'Try building again', sub:rxWhy(j)||'The last build did not finish.', act:RXU.paused?'buildInfo':'startBuild'};
  if(RXU.paused!==false) return {label:'In the queue', sub:RXU.paused?'Building is switched off right now, so this waits in the queue.':'Checking whether building is on.', act:'buildInfo'};
  return {label:'Build it now', sub:'Radix reads their site and builds two versions from your picked references.', act:'startBuild'};
}
function rxCardNote(d){
  const j=rxJob(d.id), open=rxOpenJob(d.id);
  if(open) return RX_SAY[open.status]; if(j&&j.status==='failed'&&d.stage!=='ready') return 'Build stopped';
  if(d.vA) return d.vB?'Two versions':'One version'; return RXU.paused?'Building is off':'';
}
function versionList(id){ const d=D(id); return d&&d.vA?[['A',d.vA],['B',d.vB]].filter(x=>x[1]).map(([v,x])=>({...x,v:x.v||v})):rxLinks(id); }
function versionTiles(id){
  const vs=versionList(id), m=(RXU.media[id]||{}).built||{}, f=rxDone(id);
  return '<div class="vt'+(vs.length>1?' two':'')+'">'+vs.map(x=>{
    const k=String(x.v).toLowerCase(), pic=m[k+'_pc']||(f&&(k==='a'||!f.link_a)?f.pic:null);
    return '<a class="vtile" href="'+esc(rxHref(x.url))+'" target="_blank" rel="noopener" data-look="'+esc(x.url)+'" data-lid="'+esc(id)+'"><span class="vp">'+(pic?'<img src="'+esc(pic)+'" alt="" loading="lazy">':'<span class="small muted">Open to see it</span>')+'</span><span class="between small"><b>'+(vs.length>1?'Version '+esc(x.v):'The new site')+'</b><span class="link">Open'+ic('arrow','sm')+'</span></span></a>'; }).join('')+'</div>';
}
function versionsBlock(id){
  const l=L(id), vs=versionList(id), m=RXU.media[id]||{}, na=D(id)?rxNext(id):null, real=vs.some(x=>x.real);
  const now=m.current?'<a class="vtile" href="'+esc(l.web||m.website||m.current)+'" target="_blank" rel="noopener"><span class="vp"><img src="'+esc(m.current)+'" alt="" loading="lazy"></span><span class="between small"><b>'+(l.web?'Their site now':'Their page now')+'</b><span class="link">Open'+ic('arrow','sm')+'</span></span></a>':'';
  if(vs.length) return '<div data-media="'+esc(id)+'"><div class="between" style="margin-bottom:8px"><h3>'+(vs.length>1?'The new sites':'The new site')+'</h3>'+(real?'<button class="link small" data-act="source" data-id="'+esc(id)+'">Where this design came from</button>':'')+'</div>'+versionTiles(id)+(now?'<div style="margin-top:12px">'+now+'</div>':'')+'</div>';
  return '<div class="stack" data-media="'+esc(id)+'" style="gap:12px">'+(na?'<div class="card flat" style="padding:16px"><h3>'+esc(na.label)+'</h3><p class="small muted" style="margin-top:4px">'+esc(na.sub)+'</p></div>':'')+now+'</div>';
}
/* pictures of their site and of the finished versions; the links last 15 minutes */
function rxMedia(){
  $$('[data-media]').forEach(el=>{
    const id=el.dataset.media, m=RXU.media[id]; if(!id||isLocalLead(id)||(m&&(m.busy||Date.now()-m.t<8e5))) return;
    RXU.media[id]={...(m||{}),busy:true,t:Date.now()};
    rxCall('lead_media',{lead_id:id}).then(r=>{ const l=LM[id]; if(l&&r.social){ l.lk=l.lk||{}; for(const k in r.social) if(!l.lk[k]) l.lk[k]=r.social[k]; } RXU.media[id]={...r,t:Date.now()}; rxDraw(); })
      .catch(e=>{ RXU.media[id]={t:Date.now()-74e4,err:1}; rxLog('error',id,{action:'lead_media',msg:String(e.message)}); });
  });
}

/* ---------- finished redesigns ---------- */
const finSeen=(f,v)=>{ const u=f['link_'+v]; return !u||!!f['seen_'+v]||(RXS.looked[u]||0)>=Date.parse(f.at); };
const finNew=f=>(!f.link_a||!finSeen(f,'a'))&&(!f.link_b||!finSeen(f,'b'));
async function finPull(force){
  if(RXU.finBusy||(!force&&Date.now()-RXU.finAt<60000)) return; RXU.finBusy=true; RXU.finAt=Date.now();
  try{
    const b=await rxCall('builds',{finished:true}), was=JSON.stringify(RXU.fin.map(f=>[f.id,f.job,f.link_a,f.link_b,f.seen_a,f.seen_b])), old=Object.fromEntries(RXU.fin.map(f=>[f.id,f])), stale=Date.now()-(RXU.picAt||0)>3e6; if(stale) RXU.picAt=Date.now();
    RXU.fin=(b.designs||[]).filter(f=>f.link_a||f.link_b).map(f=>{ const o=old[f.id]; return o&&o.job===f.job&&o.pic&&!stale?{...f,pic:o.pic}:f; }); RXU.finOk=true;
    for(const f of RXU.fin) if(!LM[f.id]){ RXU.extra[f.id]={id:f.id,name:f.name,city:f.city||'',niche:f.type||'',score:80,sk:'ok',pres:'Website',tier:'A',rev:0}; LM[f.id]=RXU.extra[f.id]; }
    rxLate();
    if(stale||was!==JSON.stringify(RXU.fin.map(f=>[f.id,f.job,f.link_a,f.link_b,f.seen_a,f.seen_b]))) rxDraw();
  }catch(e){ RXU.finOk=false; rxLog('error',null,{action:'finished',msg:String(e.message)}); rxDraw(); }
  finally{ RXU.finBusy=false; }
}
function finCard(f){
  const both=f.link_a&&f.link_b, v=f.link_a?'a':'b', st=stageOf(f.id);
  const btn=(k,t)=>'<a class="btn sm '+(finSeen(f,k)?'':'pri')+' grow" href="'+esc(rxHref(f['link_'+k]))+'" target="_blank" rel="noopener" data-look="'+esc(f['link_'+k])+'" data-lid="'+esc(f.id)+'">'+t+'</a>';
  return '<section class="card c4 fin"><a class="vp" href="'+esc(rxHref(f['link_'+v]))+'" target="_blank" rel="noopener" data-look="'+esc(f['link_'+v])+'" data-lid="'+esc(f.id)+'" aria-label="Open the new site for '+esc(f.name)+'">'+(f.pic?'<img src="'+esc(f.pic)+'" alt="" loading="lazy">':'')+(finNew(f)?'<span class="fnew">New</span>':'')+'</a>'
    +'<div class="between"><button class="grow" style="text-align:left;min-width:0" data-open="'+esc(f.id)+'"><span class="t trunc" style="display:block;color:var(--ink);font-weight:600">'+esc(f.name)+'</span><span class="xs muted trunc" style="display:block">'+esc([f.type,f.city].filter(Boolean).join(' · ')||'Your client')+' · built '+fmtD(Date.parse(f.at))+'</span></button>'+(st==='lead'?'':stagePill(st))+'</div>'
    +'<div class="row">'+(both?btn('a','Version A')+btn('b','Version B'):btn(v,'Open the site'))+'</div></section>';
}
function screenRedesigns(){
  const fin=[...RXU.fin].sort((a,b)=>finNew(b)-finNew(a)||Date.parse(b.at)-Date.parse(a.at)), fresh=fin.filter(finNew).length;
  const body=fin.length?'<div class="grid">'+fin.map(finCard).join('')+'</div>':'<div class="card empty-card"><div class="ib">'+ic('build')+'</div><h3>'+(RXU.finOk===false?'Redesigns could not be loaded':RXU.finOk?'No finished redesigns yet':'Loading your redesigns…')+'</h3><p>'+(RXU.finOk===false?'Trying again on its own.':'Every redesign Radix finishes shows up here.')+'</p></div>';
  const mine=EARLIER.length?'<div style="margin:var(--s6) 0 var(--s3)"><h2>Made earlier</h2><p class="small muted">Sites made by hand, before the build system.</p></div><div class="grid">'+EARLIER.map(r=>'<section class="card c4 fin"><a class="vp" href="'+esc(r.url)+'" target="_blank" rel="noopener" aria-label="Open the new site for '+esc(r.name)+'">'+(r.pic?'<img src="'+r.pic+'" alt="" loading="lazy">':'<span class="small muted">Open to see it</span>')+'</a><div style="min-width:0"><span class="t trunc" style="display:block;color:var(--ink);font-weight:600">'+esc(r.name)+'</span><span class="xs muted trunc" style="display:block">'+esc(r.sub)+'</span></div><div class="row"><a class="btn sm grow" href="'+esc(r.url)+'" target="_blank" rel="noopener">Open the site</a></div></section>').join('')+'</div>':'';
  return pipelineShell('redesigns', fin.length?fin.length+' finished redesign'+(fin.length===1?'':'s')+(fresh?', '+fresh+' you have not opened yet.':', all opened.'):'Every finished redesign, in one place.','',body+mine);
}

/* ---------- design references: only what Connor picked in the library, read live every time, never saved ---------- */
const REF_JSON='https://taste-library-lemon.vercel.app/references.json', REF_PAGE='https://taste-library-lemon.vercel.app/#/references';
async function refPull(force){
  const R=RXU.refs; if(R.busy||(!force&&Date.now()-R.at<30000)) return; R.busy=true; R.at=Date.now(); const was=R.state+R.list.map(x=>x.id);
  try{ const r=await fetch(REF_JSON,{cache:'no-store'}); if(!r.ok) throw new Error('HTTP '+r.status); const j=await r.json(); R.list=Array.isArray(j.references)?j.references:[]; R.state='ok'; }
  catch(e){ R.list=[]; R.state='error'; rxLog('error',null,{action:'references',msg:String(e.message||e)}); }
  R.busy=false; if(was!==R.state+R.list.map(x=>x.id)&&route().s==='settings') rxDraw();
}
function refsCard(){
  const R=RXU.refs, n=R.list.length;
  const sub=R.state==='ok'?(n?'The '+n+' design'+(n===1?'':'s')+' you picked. Radix matches the best fit to each business and uses nothing else.':'You have not picked any, so nothing can be built.'):R.state==='error'?'Your picks could not be loaded right now.':'Loading your picks…';
  return card('Design references',sub,(n?'<div class="refs">'+R.list.map(r=>'<a class="ref" href="'+esc(r.url)+'" target="_blank" rel="noopener"><span class="vp">'+(r.screenshot?'<img src="'+esc(r.screenshot)+'" alt="" loading="lazy">':'')+'</span><b class="small trunc">'+esc(r.brand_name||host(r.url))+'</b><span class="xs muted trunc">'+esc(r.search_label||r.category||'')+'</span></a>').join('')+'</div>':''),
    {c:'c12',r:'<a class="btn sm" href="'+REF_PAGE+'" target="_blank" rel="noopener">Change my picks'+ic('arrow','sm')+'</a>'});
}

/* ---------- where a design came from ---------- */
const TR={id:null,v:0,data:null};
const trNote=(ref,layer)=>{ const n=(TR.data.notes||[]).find(x=>x.ref_id===ref&&x.layer===layer); return n?n.verdict:null; };
function traceHtml(){
  const X=TR.data; if(!X) return '<p class="small muted">Loading…</p>'; if(X.err) return '<p class="small muted">This report could not be loaded. '+esc(X.err)+'</p>';
  if(!X.versions.length) return '<p class="small">This redesign was built before reports were kept. It gets one when it is rebuilt from your picks.</p>';
  const V=X.versions[Math.min(TR.v,X.versions.length-1)], T=V.trace, R=T.reference||(T.layers[0]||{}).from||{}, on=(X.picked||[]).includes(R.id), u=(X.used||{})[R.id]||0, how={'as is':'Used as it is',changed:'Changed for this business',turned:'Arranged the other way'};
  const a=(url,t)=>'<a class="link" href="'+esc(url)+'" target="_blank" rel="noopener">'+esc(t)+'</a>';
  return (X.versions.length>1?'<div class="row" style="margin-bottom:12px">'+X.versions.map((x,i)=>'<button type="button" class="btn sm '+(i===TR.v?'pri':'')+'" data-trv="'+i+'">Version '+esc(x.version.toUpperCase())+'</button>').join('')+'</div>':'')
    +'<div class="trr">'+(R.top_shot?'<img src="'+esc(R.top_shot)+'" alt="">':'')+'<div><h3>'+esc(R.name||'Your pick')+'</h3>'+(R.url?a(R.url,host(R.url)):'')+'<p class="small" style="margin-top:6px">'+esc(T.why||'')+'</p><p class="xs muted" style="margin-top:6px">'+(u?'Also used in '+u+' other redesign'+(u>1?'s':'')+'.':'Not used in any other redesign.')+'</p></div></div>'
    +(R.id?'<div class="row wrap" style="margin:12px 0"><button type="button" class="btn sm" data-trpick="'+R.id+'" data-on="'+(on?0:1)+'">'+(on?'Stop using this website':'Use this website again')+'</button></div>':'')
    +'<h3 style="margin:16px 0 8px">Part by part</h3>'+(T.layers||[]).map(x=>{ const f=x.from||{}, n=trNote(f.id,x.key); return '<div class="trl"><div class="between"><b>'+esc(x.title)+'</b><span class="xs muted">'+esc(how[x.how]||x.how||'')+'</span></div><p class="small">'+esc(x.now||'')+'</p>'+(f.url?'<p class="xs muted">From '+a(f.url,f.name||host(f.url))+(x.seen?': '+esc(x.seen.what):'')+'</p>':'')+(f.id?'<div class="row wrap"><button type="button" class="btn sm '+(n==='avoid'?'pri':'')+'" data-trn="avoid" data-ref="'+f.id+'" data-layer="'+esc(x.key)+'">'+(n==='avoid'?'Blocked. Undo':'Don’t use this again')+'</button><button type="button" class="btn sm '+(n==='love'?'pri':'')+'" data-trn="love" data-ref="'+f.id+'" data-layer="'+esc(x.key)+'">'+(n==='love'?'Loved. Undo':'Love this')+'</button></div>':'')+'</div>'; }).join('')
    +'<h3 style="margin:16px 0 8px">From the business itself</h3>'+(T.own||[]).filter(x=>x.now).map(x=>'<div class="trl"><b>'+esc(x.title)+'</b><p class="small">'+esc(x.now)+'</p></div>').join('');
}
function traceDraw(){ const b=$('#trace'); if(!b) return; const m=b.closest('.modal'), y=m?m.scrollTop:0; b.innerHTML=traceHtml(); if(m) m.scrollTop=y; }
function traceOpen(id){
  TR.id=id; TR.v=0; TR.data=null; modal('Where this design came from',esc(L(id).name),'<div id="trace">'+traceHtml()+'</div>',null,{wide:1}); rxLog('design_trace',id,{});
  rxCall('design_trace',{lead_id:id}).then(r=>{ if(TR.id===id){ TR.data=r; traceDraw(); } }).catch(e=>{ if(TR.id===id){ TR.data={err:e.message}; traceDraw(); } });
}
document.addEventListener('click',e=>{
  const q=s=>e.target.closest&&e.target.closest(s); let b;
  const look=q('[data-look]'); if(look){ RXS.looked[look.dataset.look]=Date.now(); rxLog('open_redesign',look.dataset.lid,{url:look.dataset.look}); rxKeep(); setTimeout(()=>render(true),400); }
  if((b=q('[data-trv]'))){ TR.v=+b.dataset.trv; traceDraw(); return; }
  const X=TR.data, undo=(k,old)=>()=>{ X[k]=old; traceDraw(); toast('Not saved. Check the connection and try again.'); };
  if((b=q('[data-trn]'))){ const ref=+b.dataset.ref, layer=b.dataset.layer, v=trNote(ref,layer)===b.dataset.trn?null:b.dataset.trn, old=X.notes||[]; X.notes=old.filter(n=>!(n.ref_id===ref&&n.layer===layer)).concat(v?[{ref_id:ref,layer,verdict:v}]:[]); traceDraw(); rxCall('reference_note',{ref_id:ref,layer,verdict:v,site_id:(X.versions[TR.v]||{}).site_id}).catch(undo('notes',old)); return; }
  if((b=q('[data-trpick]'))){ const ref=+b.dataset.trpick, on=b.dataset.on==='1', old=X.picked||[]; X.picked=on?old.concat(ref):old.filter(x=>x!==ref); traceDraw(); rxCall('reference_pick',{ref_id:ref,on}).then(()=>refPull(true)).catch(undo('picked',old)); }
},true);

/* ---------- targets and standard, the same on every device ---------- */
const rxSetVal=()=>({std:S.std,goal:S.goal,plan:{months:4,...(S.planx||{}),amts:S.targets.map(t=>+t.amt||0),bys:S.targets.map(t=>t.by||null)}});
const rxSetFp=()=>JSON.stringify(rxSetVal());
async function rxSettings(){
  const first=RXS.sfp===undefined, dirty=!first&&RXS.sfp!==rxSetFp(), sent=dirty?rxSetFp():null;
  const j=await rxCall('settings',dirty?{put:JSON.parse(sent),at:Math.max(Date.now(),(RXS.sat||0)+1)}:{});
  if(typeof j.builds_paused==='boolean'&&j.builds_paused!==RXU.paused){ RXU.paused=j.builds_paused; rxDraw(); }
  if(dirty&&j.taken){ RXS.sat=j.at; RXS.sfp=sent; return 0; }
  if(!j.value){ RXS.sfp=rxSetFp(); return 0; }
  if(!first&&!dirty&&j.at===RXS.sat) return 0;
  if(dirty&&!j.taken&&RXS.sfp!==undefined&&rxSetFp()!==sent) return 0;
  const v=j.value; S.std={...S.std,...v.std}; S.goal={...S.goal,...v.goal};
  if(v.plan){ S.planx=v.plan; if(Array.isArray(v.plan.amts)) S.targets=[0,1,2].map(i=>({amt:+v.plan.amts[i]||0,by:(v.plan.bys||[])[i]||''})); }
  saveLocal(); RXS.sat=j.at; RXS.sfp=rxSetFp(); return 1;
}
/* tasks, change requests and referrals, the same on every device */
const RX_LISTS=['agenda','reqs','refs'];
async function rxLists(){
  const now={}, put=[], t=Date.now(); for(const l of RX_LISTS) for(const x of S[l]) now[x.id]=JSON.stringify([l,x]);
  const K=RXS.lists; for(const id in now) if(!K[id]||K[id].j!==now[id]){ const [l,v]=JSON.parse(now[id]); K[id]={j:now[id],u:t}; put.push({id,l,u:t,v}); }
  for(const id in K) if(!now[id]&&!K[id].x){ K[id]={x:1,u:t}; put.push({id,u:t,x:1}); }
  const j=await rxCall('lists',put.length?{put}:{}); let ch=0;
  for(const it of j.items||[]){ const k=K[it.id]; if(k&&k.u>=it.u) continue; K[it.id]=it.x?{x:1,u:it.u}:{j:JSON.stringify([it.l,it.v]),u:it.u}; for(const l of RX_LISTS) S[l]=S[l].filter(x=>x.id!==it.id); if(!it.x&&RX_LISTS.includes(it.l)) S[it.l].unshift(it.v); ch++; }
  if(ch){ S.agenda.sort((a,b)=>String(a.time).localeCompare(String(b.time))); saveLocal(); } return ch;
}
/* a lead typed in on any device becomes a real lead everywhere */
async function rxNewLeads(){
  let ch=0;
  for(const l of S.custom.filter(x=>isLocalLead(x.id))){
    let j; try{ j=await rxCall('add_lead',{lead:l}); }catch(e){ if(e.status>=400&&e.status<500&&e.status!==429){ rxLog('error',l.id,{action:'add_lead',status:e.status}); continue; } throw e; }
    if(!j.lead) continue;
    const nl={...l,...j.lead}; S.custom=S.custom.filter(x=>x!==l); if(!DATA.leads.some(x=>x.id===nl.id)) S.custom.unshift(nl);
    if(S.deals[l.id]){ S.deals[nl.id]={...S.deals[l.id],id:nl.id}; delete S.deals[l.id]; } for(const n of S.notifs) if(n.dealId===l.id) n.dealId=nl.id;
    indexLeads(); if(drawerId===l.id) drawerId=nl.id; ch++;
  }
  if(ch) saveLocal(); return ch;
}

/* ---------- keeping in step ---------- */
function rxDraw(){
  if($('#mlayer').innerHTML||(document.activeElement&&/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))||drag||tDrag||$('.pop')){ clearTimeout(RXU.dt); RXU.dt=setTimeout(rxDraw,1500); return; }
  const sc=$('.drawer .db'), y=sc?sc.scrollTop:0; render(true); if(drawerId){ openDrawer(drawerId,true); const n=$('.drawer .db'); if(n) n.scrollTop=y; }
}
async function rxSync(why){
  if(RXU.busy){ RXU.again=true; return; } RXU.busy=true; RXU.n++; let ch=0; const firstTime=!RXU.ever, was=RXU.net;
  try{
    ch+=await rxNewLeads();
    if(RXS.old&&RXS.old.length){ await rxCall('move',{moves:RXS.old.slice(0,250)}); delete RXS.old; }
    /* take what the others did first, then send what was done here */
    if(firstTime){ const st=await rxCall('state',{since:RXS.cursor}); ch+=rxApply(st.rows||[]); if((st.rows||[]).length) RXS.cursor=new Date(Date.parse(st.cursor)-5000).toISOString(); }
    rxScan();
    const outs=Object.values(RXS.out);
    for(let i=0;i<outs.length;i+=150){
      const j=await rxCall('move',{moves:outs.slice(i,i+150)});
      for(const t of j.taken||[]){ const o=RXS.out[t.lead_id]; if(o&&o.at===+t.at) delete RXS.out[t.lead_id]; }
      for(const id of j.older||[]){ delete RXS.out[id]; RXS.at[id]=0; }
      for(const b of j.rejected||[]){ delete RXS.out[b.lead_id]; rxLog('move_rejected',b.lead_id,b); }
      if((j.older||[]).length){ const st=await rxCall('state',{lead_ids:j.older}); ch+=rxApply(st.rows||[]); }
    }
    for(const id of Object.keys(RXS.qb).slice(0,10)){
      let j; try{ j=await rxCall('queue_build',{lead_id:id}); }catch(e){ if(e.status>=400&&e.status<500&&e.status!==429){ delete RXS.qb[id]; rxLog('error',id,{action:'queue_build',status:e.status}); continue; } throw e; }
      delete RXS.qb[id]; rxLog('queue_build',id,{already:!!j.already,job:j.job&&j.job.id,skipped:j.skipped||null});
      if(j.job) RXU.builds[id]={...(RXU.builds[id]||{}),...j.job,error:null}; if(j.skipped==='builds_paused') RXU.paused=true; if(j.skipped==='california') toast('California businesses are not built'); ch++;
    }
    const st=await rxCall('state',{since:RXS.cursor}); ch+=rxApply(st.rows||[]); if((st.rows||[]).length) RXS.cursor=new Date(Date.parse(st.cursor)-5000).toISOString();
    ch+=await rxSettings(); ch+=await rxLists();
    const ids=Object.keys(S.deals).filter(id=>BUILD.includes(S.deals[id].stage)&&!isLocalLead(id)).concat(Object.keys(RXU.builds).filter(rxOpenJob));
    if(ids.length){ const b=await rxCall('builds',{lead_ids:[...new Set(ids)].slice(0,800)}); ch+=rxApplyBuilds(b.jobs||{});
      /* leads that waited in the queue while building was off start once it is back on, one time each */
      if(RXU.paused===false&&b.connected!==false) for(const id of ids){ const d=D(id), j=rxJob(id), au=RXS.auto=RXS.auto||{}; if(!d||d.stage!=='queued'||rxOpenJob(id)||RXS.qb[id]||au[id]===d.since||(j&&Date.parse(j.requested_at)>(d.since||0)-6e5)) continue; au[id]=d.since; RXS.qb[id]=Date.now(); }
    }
    try{ const a=await rxCall('visits',{alerts:true,limit:60}); if(Array.isArray(a.alerts)){ const k=(RXU.alerts[0]||{}).id; RXU.alerts=a.alerts.filter(x=>!x.historical&&x.kind!=='push_check'); if(k!==(RXU.alerts[0]||{}).id) ch++; } }catch(e){}
    if(RXU.n%4===1) try{ const v=await rxCall('visits',{now:true}), n=JSON.stringify(RXU.looking); RXU.looking=(Array.isArray(v.now)?v.now:[]).slice(0,8); if(n!==JSON.stringify(RXU.looking)) ch++; }catch(e){}
    if(RXS.log.length){ const evs=RXS.log.splice(0,100); try{ await rxCall('log',{events:evs}); }catch(e){ RXS.log.unshift(...evs); } }
    RXU.net='ok'; RXU.ever=true; RXU.fails=0; RXU.last=Date.now();
  }catch(e){ RXU.fails++; RXU.net=navigator.onLine===false||!e.status?'offline':'error'; rxLog('sync_error',null,{msg:String(e.message||e),status:e.status||0,why,try:RXU.fails}); }
  finally{
    RXU.busy=false; rxKeep(); if(ch||firstTime||was!==RXU.net) rxDraw();
    if(RXU.again){ RXU.again=false; setTimeout(()=>rxSync('again'),60); } else rxPlan();
  }
}
function rxPlan(){ clearTimeout(RXU.timer); const wait=Object.keys(RXS.out).length+Object.keys(RXS.qb).length; RXU.timer=setTimeout(()=>rxSync('timer'),RXU.fails?Math.min(60000,1000*2**Math.min(RXU.fails,6)):document.hidden?60000:wait?3000:20000); }
function rxSoon(){ if(!RXU.on) return; clearTimeout(RXU.soon); RXU.soon=setTimeout(()=>rxSync('change'),300); }
function rxBar(){
  if(!RXU.on) return ''; const w=Object.keys(RXS.out).length;
  if(RXU.net==='ok') return ''; if(!RXU.ever&&RXU.net==='start') return '<div class="sbar" role="status">Loading your pipeline…</div>';
  return '<div class="sbar" role="status">'+(RXU.net==='offline'?'No connection. ':'Radix is slow to answer. ')+(w?w+' change'+(w===1?'':'s')+' saved here and will send.':'Trying again.')+'</div>';
}

/* ---------- leads: open at once from the copy on this device, then take the live list ---------- */
const rxDb=()=>new Promise((ok,no)=>{ const r=indexedDB.open('radix',1); r.onupgradeneeded=()=>r.result.createObjectStore('kv'); r.onsuccess=()=>ok(r.result); r.onerror=()=>no(r.error); });
async function rxKv(k,v){ try{ const db=await rxDb(); return await new Promise((ok,no)=>{ const s=db.transaction('kv',v===undefined?'readonly':'readwrite').objectStore('kv'), r=v===undefined?s.get(k):s.put(v,k); r.onsuccess=()=>ok(r.result); r.onerror=()=>no(r.error); }); }catch(e){ return null; } }
function takeLeads(j,from){
  const rows=j&&Array.isArray(j.leads)?j.leads:[]; if(rows.length<1000) return false; const at=+j.cache_at||+j.fetchedAt||0; if(DATA.leads.length&&at<(DATA.at||0)) return false;
  for(const l of rows) if(!l.owner&&OWNERS[l.id]) l.owner=OWNERS[l.id];
  DATA.leads=rows; DATA.at=at; DATA.corpus={total:rows.length,source:from,fetchedAt:at}; DATA.loading=false; DATA.error=null;
  const have=new Set(rows.map(l=>l.id)); S.custom=S.custom.filter(l=>!have.has(l.id)); indexLeads(); rxLate(); return true;
}
async function loadLeads(){
  const get=async()=>{ const r=await fetch('./leads.json',{cache:'no-cache'}); if(!r.ok) throw new Error('HTTP '+r.status); return r.json(); };
  let shown=false; const kept=await rxKv('leads'); if(kept&&takeLeads(kept,'this device')){ shown=true; rxDraw(); }
  if(!shown) try{ if(takeLeads(await get(),'Radix')){ shown=true; rxDraw(); } }catch(e){ rxLog('error',null,{action:'leads.json',msg:String(e.message||e)}); }
  rxStart();
  try{ const j=await rxCall('leads',{}); if(takeLeads(j,'Radix')){ rxKv('leads',{leads:j.leads,cache_at:j.cache_at}); rxDraw(); } }
  catch(e){ rxLog('error',null,{action:'leads',msg:String(e.message||e)}); if(!DATA.leads.length){ DATA.loading=false; DATA.error='Check your connection, then try again.'; rxDraw(); } }
}
function rxStart(){
  if(RXU.on) return; RXU.on=true; rxLog('open',null,{w:innerWidth,path:location.hash}); rxSync('open'); finPull(true); refPull(true);
  setInterval(()=>{ if(!document.hidden){ finPull(); refPull(); } },60000);
  setInterval(()=>{ if(!document.hidden) rxCall('leads',{}).then(j=>{ if(+j.cache_at>(DATA.at||0)&&takeLeads(j,'Radix')){ rxKv('leads',{leads:j.leads,cache_at:j.cache_at}); rxDraw(); } }).catch(()=>{}); },15*60000);
}
addEventListener('online',()=>rxSync('online')); addEventListener('offline',()=>{ RXU.net='offline'; rxDraw(); });
document.addEventListener('visibilitychange',()=>{ if(!document.hidden&&RXU.on){ rxSync('back'); refPull(true); finPull(); } });
addEventListener('error',e=>{ rxLog('js_error',null,{msg:String(e.message||''),at:(e.filename||'').split('/').pop()+':'+(e.lineno||0)}); rxKeep(); });
addEventListener('unhandledrejection',e=>{ rxLog('js_error',null,{msg:'rejection: '+String(e.reason)}); rxKeep(); });

/* ---------- search text always fits its box ---------- */
const phCtx=document.createElement('canvas').getContext('2d');
function fitSearch(){ $$('input[data-ph]').forEach(i=>{ if(!i.clientWidth) return; const c=getComputedStyle(i), room=i.clientWidth-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight)-6; phCtx.font=c.font; const o=i.dataset.ph.split('|'); i.placeholder=o.find(t=>phCtx.measureText(t).width*1.03<=room)||o[o.length-1]; }); }
addEventListener('resize',fitSearch);
