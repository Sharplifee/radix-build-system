#!/usr/bin/env python3
"""Finished designs are the first thing on Today and Build (Connor, Dec 23 2026: "why are these not clearly and very easily able to find").
Every built site, client or lead, with its picture and one button per version. Unopened ones first, counted on the Build tab.
The Redesigns board opens on Review, newest first."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxfinished*/' not in h
def rep(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a[:80]); h=h.replace(a,b)
# Today
rep("""<div class="tgrid">
 ${mathFlow()}""","""${fdToday()}<div class="tgrid">
 ${mathFlow()}""")
# Build
rep("""<div class="eyebrow">Build both versions · review · send</div><h1>Build queue</h1>""","""<div class="eyebrow">Finished designs first, then the queue</div><h1>Build</h1>""")
rep("built=todayStats().built;\n if(r.id&&D(r.id)&&D(r.id).stage!=='build')","built=Math.max(todayStats().built,FD.list.filter(d=>isToday(Date.parse(d.at))).length);s.review+=FD.list.filter(d=>{const x=S.deals[d.id];return !x||(x.stage==='build'&&!['review','ready'].includes(x.step))}).length;\n if(r.id&&D(r.id)&&D(r.id).stage!=='build')")
rep("""'built today',{r:44,sw:8})}</div></div>
 <div class="steps">""","""'built today',{r:44,sw:8})}</div></div>
 ${sel?'':fdAll()}
 ${FD.list.length&&!sel?'<h2 class="sect fdq">Build queue</h2>':''}<div class="steps">""")
rep("""'<div class="empty">Nothing in this step.</div>'}</div></div>
 <div class="paneWrap">${sel?buildPane""","""`<div class="empty">${st==='review'&&FD.list.length?'The designs to review are at the top of this page.':'Nothing in this step.'}</div>`}</div></div>
 <div class="paneWrap">${sel?buildPane""")
# count on the Build tab
rep("function rxNewBadge(k){const n=rxNewCount(k);","function rxNewBadge(k){const n=k==='build'?Math.max(fdNew().length,0):rxNewCount(k);")
# Redesigns: newest first, opens on Review
rep("const rs=list.filter(r=>r.stage===k);return`<div class=\"col\">","const rs=list.filter(r=>r.stage===k).sort((a,b)=>(b.at||0)-(a.at||0));return`<div class=\"col\" data-rdcol=\"${k}\">")
code=r'''/*rxfinished*/const FD={list:[],at:0,busy:false,ok:null};
function fdSeen(d,v){const u=d['link_'+v],L=(RXS&&RXS.looked)||{};return !u||!!d['seen_'+v]||(L[u]||0)>=Date.parse(d.at)}
const fdFresh=d=>(!d.link_a||!fdSeen(d,'a'))&&(!d.link_b||!fdSeen(d,'b'));
const fdNew=()=>FD.list.filter(fdFresh);
const fdSorted=()=>[...FD.list].sort((a,b)=>fdFresh(b)-fdFresh(a)||Date.parse(b.at)-Date.parse(a.at));
async function fdPull(force){if(FD.busy||(!force&&Date.now()-FD.at<45000))return;FD.busy=true;FD.at=Date.now();
 try{const b=await rxCall('builds',{finished:true}),k=l=>JSON.stringify(l.map(d=>[d.id,d.job,d.link_a,d.link_b,d.seen_a,d.seen_b])),was=k(FD.list),old=Object.fromEntries(FD.list.map(d=>[d.id,d]));
  const stale=Date.now()-(FD.pics||0)>3000000;if(stale)FD.pics=Date.now();
  FD.list=(b.designs||[]).map(d=>{const o=old[d.id];return o&&o.job===d.job&&o.pic&&!stale?{...d,pic:o.pic}:d});FD.ok=true;if(was!==k(FD.list)||stale)rxSoftRender()}
 catch(e){FD.ok=false;rxLog('error',null,{action:'finished_designs',msg:String(e.message||e)})}finally{FD.busy=false}}
const fdBtn=(d,v,one)=>d['link_'+v]?`<a class="btn ${v==='a'||one?'':'out'} fdb" data-fd="${esc(d.id)}" data-v="${v}" href="${esc(rxHref(d['link_'+v]))}" target="_blank" rel="noopener">${one?'Open the site':'Version '+v.toUpperCase()}${fdSeen(d,v)?ic('check'):''}</a>`:'';
function fdCard(d){const u=d.link_a||d.link_b,v=d.link_a?'a':'b',one=!(d.link_a&&d.link_b);
 return`<article class="card fdc"><a class="fdp" data-fd="${esc(d.id)}" data-v="${v}" href="${esc(rxHref(u))}" target="_blank" rel="noopener" aria-label="Open the new site for ${esc(d.name)}">${d.pic?`<img src="${esc(d.pic)}" alt="" loading="lazy">`:''}${fdFresh(d)?'<span class="fdn">New</span>':''}</a>
 <div class="fdt"><b>${esc(d.name)}</b><span>${esc([d.type,d.city].filter(Boolean).join(' · '))}</span></div><div class="fdx">${fdBtn(d,'a',one)}${fdBtn(d,'b',one)}</div></article>`}
function fdAll(){const l=fdSorted(),n=fdNew().length;if(!l.length)return FD.ok===false?'<div class="empty">Finished designs could not be loaded. Trying again.</div>':'';const all=ui.fdAll||l.length<=12;
 return`<section class="fdw" id="finished"><div class="sech"><h2 class="sect">Finished designs</h2><span class="muted">${n?n+' not opened yet':l.length+' built, all opened'}</span></div><div class="fdg">${(all?l:l.slice(0,12)).map(fdCard).join('')}</div>${all?'':`<button class="btn out fdm" data-act="fdMore">Show all ${l.length}</button>`}</section>`}
function fdToday(){const l=fdSorted().filter(fdFresh);if(!l.length)return'';
 return`<section class="card fdy"><div class="sech"><h3>${l.length} finished design${l.length===1?'':'s'} to look at</h3><a href="#/app/build" class="lnk">See all ${ic('chevR')}</a></div><div class="fds">${l.slice(0,12).map(d=>`<a class="fdi" data-fd="${esc(d.id)}" data-v="${d.link_a?'a':'b'}" href="${esc(rxHref(d.link_a||d.link_b))}" target="_blank" rel="noopener"><span>${d.pic?`<img src="${esc(d.pic)}" alt="" loading="lazy">`:''}</span><b>${esc(d.name)}</b></a>`).join('')}</div></section>`}
ACT.fdMore=function(){ui.fdAll=true;render()};
window.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('[data-fd]');if(!a)return;const d=FD.list.find(x=>x.id===a.dataset.fd);if(d){rxLooked(d['link_'+a.dataset.v]);rxLog('open_finished',d.id,{version:a.dataset.v});setTimeout(()=>render(),400)}},true);
{const _rf=render;let was='';render=function(){const o=_rf.apply(this,arguments);try{const now=route().screen;if(now==='redesigns'&&was!=='redesigns'){const b=document.querySelector('.rdboard'),c=b&&b.querySelector('[data-rdcol="review"]');if(c&&c.querySelector('.rdc')&&b.scrollWidth>b.clientWidth)b.scrollLeft=c.offsetLeft-b.offsetLeft-2}was=now}catch(e){}return o}}
setTimeout(()=>fdPull(true),300);setInterval(()=>{if(!document.hidden)fdPull()},60000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)fdPull()});
'''
rep("const RX_VISIT=['first_open'",code+"const RX_VISIT=['first_open'")
css='''/*fd*/.fdw{margin:0 0 26px}.fdw .sech{align-items:baseline}.fdw .sect,.fdq{margin:0 0 12px}.fdg{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(290px,1fr))}
.fdc{overflow:hidden;display:flex;flex-direction:column}.fdp{display:block;position:relative;aspect-ratio:16/10;background:#0e0e12;overflow:hidden;border-bottom:1px solid var(--line)}.fdp img,.fdi img{width:100%;height:100%;object-fit:cover;object-position:top;display:block}
.fdn{position:absolute;left:10px;bottom:10px;background:var(--acc);color:#fff;font-size:12px;font-weight:600;border-radius:99px;padding:3px 10px}.fdt{padding:12px 14px 0;display:grid;gap:2px}.fdt b{font-size:16px}.fdt span{color:var(--muted);font-size:13px}.fdt span::first-letter{text-transform:uppercase}
.fdx{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:8px;padding:12px 14px 14px;margin-top:auto}.fdb{justify-content:center;min-height:44px}.fdm{width:100%;margin-top:12px;min-height:44px}
.fdy{padding:14px;margin:0 0 14px}.fdy .sech{margin-bottom:10px}.fds{display:flex;gap:10px;overflow-x:auto;margin:0 -14px;padding:0 14px 2px;scrollbar-width:none}.fdi{flex:0 0 132px;width:132px;min-width:0;color:inherit;text-decoration:none}.fdi span{display:block;aspect-ratio:16/10;border-radius:9px;overflow:hidden;background:#0e0e12;border:1px solid var(--line)}.fdi b{display:block;font-size:13px;font-weight:500;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
'''
i=h.index('</style>',h.index('.rdc{background'));h=h[:i]+css+h[i:]
open(sys.argv[2],'w',encoding='utf-8').write(h);print('finished designs on Today and Build')
