#!/usr/bin/env python3
"""Radix page: "Where this design came from" on every finished redesign. Each part of the page, the picked website it came from with the
spot on that site, what was changed for the business and why; block a part, love a part, or stop using the website. Dec 22 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxtrace*/' not in h
def rep(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a[:80]); h=h.replace(a,b)
rep("<b>Their site now</b><span>${esc(hostOf(old))}</span></a>`:''}</div></div>`}","<b>Their site now</b><span>${esc(hostOf(old))}</span></a>`:''}</div><button class=\"btn out rxtb\" data-rxtrace=\"${id}\">Where this design came from</button></div>`}")
rep("['B',d.vB,b.b_pc]].map(([v,x,shot])","['B',d.vB,b.b_pc]].filter(x=>x[1]).map(([v,x,shot])")
JS=r"""
/*rxtrace*/
const RXT={id:null,v:0,data:null};
function rxtNote(ref,layer){const n=(RXT.data.notes||[]).find(x=>x.ref_id===ref&&x.layer===layer);return n?n.verdict:null}
function rxtOn(ref){return (RXT.data.picked||[]).includes(ref)}
function rxtShot(f,seen){if(!f.full_shot)return'';return`<a class="rxtshot" href="${esc(f.full_shot)}" target="_blank" rel="noopener" aria-label="The whole ${esc(f.name)} page"><img src="${esc(f.full_shot)}" alt="${esc(seen?seen.what:f.name)}" loading="lazy" data-t="${seen?seen.top:0}" data-b="${seen?seen.bottom:.12}"></a>`}
function rxtFit(i){const p=i.parentElement,H=i.clientHeight,t=+i.dataset.t,b=+i.dataset.b;if(!H)return;const w=p.clientWidth,hh=Math.max(w*.35,Math.min((b-t)*H,w*.95));p.style.height=hh+'px';i.style.transform=`translateY(${-Math.min(t*H,Math.max(0,H-hh))}px)`}
function rxtHtml(){const D=RXT.data,l=LMAP[RXT.id];const head=`<div class="rxth"><h2>Where this design came from</h2><button class="btn sm out" data-act="closeModal">Close</button></div><p class="sub">${esc(l?l.name:'')}</p>`;
 if(!D)return head+'<p class="muted">Loading…</p>';if(D.err)return head+`<p class="muted">This report could not be loaded. ${esc(D.err)}</p>`;
 if(!D.versions.length)return head+'<p>This redesign was built before reports were kept, from the old styles that have since been removed. It gets a report when it is rebuilt from your picks.</p>';
 const V=D.versions[Math.min(RXT.v,D.versions.length-1)],T=V.trace,R=T.reference,on=rxtOn(R.id),u=D.used[R.id]||0;
 const how={'as is':'Used as it is','changed':'Changed for this business','turned':'Arranged the other way'};
 return head+(D.versions.length>1?`<div class="rxtv">${D.versions.map((x,i)=>`<button class="btn sm ${i===RXT.v?'':'out'}" data-rxtv="${i}">Version ${x.version.toUpperCase()}</button>`).join('')}</div>`:'')+
 `<div class="rxtr">${R.top_shot?`<img src="${esc(R.top_shot)}" alt="Top of ${esc(R.name)}">`:''}<div><b>${esc(R.name)}</b><a href="${esc(R.url)}" target="_blank" rel="noopener">${esc(R.url.replace(/^https?:\/\/(www\.)?/,'').replace(/\/$/,''))}</a><p>${esc(T.why||'')}</p><small>Found under "${esc(R.found_under)}". ${u?`Also used in ${u} other redesign${u>1?'s':''}.`:'Not used in any other redesign.'}</small></div></div>
 <div class="rxta"><button class="btn sm ${on?'out':''}" data-rxtpick="${R.id}" data-on="${on?0:1}">${on?'Stop using this website':'Use this website again'}</button><a class="btn sm out" href="https://taste-library-lemon.vercel.app/#/library" target="_blank" rel="noopener">Find more like it</a></div>${on?'':'<p class="rxtoff">Stopped. It will not be used in any new redesign.</p>'}
 <h3>Part by part</h3>${T.layers.map(x=>{const f=x.from,n=rxtNote(f.id,x.key),other=f.id!==R.id;return`<div class="rxtl ${n||''}"><div class="rxtlh"><b>${esc(x.title)}</b><small>${esc(how[x.how]||x.how)}</small></div><p>${esc(x.now)}</p>${x.was&&x.was!==x.now?`<p class="muted">On the reference: ${esc(x.was)}</p>`:''}${x.why?`<p class="muted">Why: ${esc(x.why)}</p>`:''}
 <div class="rxtsrc">From <a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.name)}</a>${x.seen?`: ${esc(x.seen.what)}`:'. This part could not be seen on their page, so it was judged from the overall style.'}</div>${x.seen||other?rxtShot(f,x.seen):''}
 <div class="rxta"><button class="btn sm ${n==='avoid'?'':'out'}" data-rxtnote="avoid" data-ref="${f.id}" data-layer="${x.key}">${n==='avoid'?'Blocked. Undo':"Don't use this again"}</button><button class="btn sm ${n==='love'?'':'out'}" data-rxtnote="love" data-ref="${f.id}" data-layer="${x.key}">${n==='love'?'Loved. Undo':'Love this'}</button></div></div>`}).join('')}
 <h3>From the business itself</h3>${T.own.filter(x=>x.now).map(x=>`<div class="rxtl"><div class="rxtlh"><b>${esc(x.title)}</b></div><p>${esc(x.now)}</p></div>`).join('')}`}
function rxtDraw(keep){const o=document.querySelector('.ov.rxto'),y=o?o.querySelector('.md').scrollTop:0;let m;if(o){m=o.querySelector('.md');m.innerHTML=rxtHtml()}else{const n=modal(rxtHtml(),true);n.classList.add('rxto');m=n.querySelector('.md')}
 m.querySelectorAll('.rxtshot img').forEach(i=>{i.onload=()=>rxtFit(i);if(i.complete)rxtFit(i)});if(keep)m.scrollTop=y;else m.scrollTop=0}
function rxtOpen(id){RXT.id=id;RXT.v=0;RXT.data=null;closeModal();rxtDraw();rxCall('design_trace',{lead_id:id}).then(r=>{if(RXT.id!==id)return;RXT.data=r;rxtDraw()}).catch(e=>{RXT.data={err:String(e.message)};rxtDraw()});rxLog('design_trace',id,{})}
document.addEventListener('click',e=>{const q=s=>e.target.closest&&e.target.closest(s);let b;
 if(b=q('[data-rxtrace]')){e.preventDefault();e.stopPropagation();rxtOpen(b.dataset.rxtrace);return}
 if(b=q('[data-rxtv]')){RXT.v=+b.dataset.rxtv;rxtDraw();return}
 if(b=q('[data-rxtnote]')){const ref=+b.dataset.ref,layer=b.dataset.layer,now=rxtNote(ref,layer),v=now===b.dataset.rxtnote?null:b.dataset.rxtnote,D=RXT.data,old=D.notes;b.disabled=true;
  D.notes=old.filter(x=>!(x.ref_id===ref&&x.layer===layer)).concat(v?[{ref_id:ref,layer,verdict:v}]:[]);rxtDraw(true);
  rxCall('reference_note',{ref_id:ref,layer,verdict:v,site_id:D.versions[RXT.v]&&D.versions[RXT.v].site_id}).catch(()=>{D.notes=old;rxtDraw(true);toast('Not saved','Check the connection and try again.')});return}
 if(b=q('[data-rxtpick]')){const ref=+b.dataset.rxtpick,on=b.dataset.on==='1',D=RXT.data,old=D.picked;D.picked=on?old.concat(ref):old.filter(x=>x!==ref);rxtDraw(true);
  rxCall('reference_pick',{ref_id:ref,on}).catch(()=>{D.picked=old;rxtDraw(true);toast('Not saved','Check the connection and try again.')});return}},true);
"""
rep("function rxVersions(id){",JS+"function rxVersions(id){")
CSS=""".rxtb{margin-top:14px;width:100%}.rxto .md{overflow-y:auto;overscroll-behavior:contain}.rxth{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}.rxto h3{margin:26px 0 4px;font-size:16px}.rxtv{display:flex;gap:8px;margin:12px 0}.rxtr{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr);gap:16px;margin-top:14px;align-items:start}.rxtr img{width:100%;border-radius:8px;border:1px solid var(--line)}.rxtr b{display:block;font-size:17px}.rxtr a{font-size:13px;overflow-wrap:anywhere}.rxtr p{margin:8px 0}.rxtr small{color:var(--mut,inherit);opacity:.8}.rxta{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.rxta a.btn{text-decoration:none}.rxtoff{margin:10px 0 0;font-weight:600}.rxtl{padding:16px 0;border-top:1px solid var(--line)}.rxtl p{margin:6px 0 0;line-height:1.45}.rxtl.avoid>p,.rxtl.avoid .rxtshot{opacity:.45}.rxtlh{display:flex;justify-content:space-between;gap:12px;align-items:baseline}.rxtlh small{opacity:.7;flex:none}.rxtsrc{margin-top:8px;font-size:14px}.rxtsrc a{font-weight:600}.rxtshot{display:block;overflow:hidden;border-radius:8px;border:1px solid var(--line);margin-top:8px;height:160px;max-width:560px}.rxtshot img{width:100%;display:block}@media(max-width:600px){.rxtr{grid-template-columns:1fr}}
"""
i=h.index('</style>'); h=h[:i]+CSS+h[i:]
open(sys.argv[2],'w',encoding='utf-8').write(h);print('design report added')
