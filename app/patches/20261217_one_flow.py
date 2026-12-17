#!/usr/bin/env python3
"""Radix page: one flow bar on Leads and Pipeline (click a stage, or drop a card on it), and every card opens in place
with its details and a clear "move it" row (one step back, one step on, or any stage). Dec 17 2026.
Usage: patch4.py in.html out.html"""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*p4*/' not in h,'already patched'
JS=r'''/*p4*/
/* ---------- one flow, shown on Leads and Pipeline ---------- */
function flowCounts(){const c={lead:0,queued:0,inbuild:0,ready:0,sent:0,followup:0,offer:0,closed:0,lost:0};Object.keys(S.deals).forEach(id=>{if(LMAP[id]){const p=curPlace(id);if(p!=='lead')c[p]=(c[p]||0)+1}});try{c.lead=allLeadRows().filter(l=>curPlace(l.id)==='lead').length}catch(_){c.lead=LEADS.length}return c}
function flowBar(){const c=flowCounts(),r=route(),on=r.screen==='leads'?'lead':r.screen==='pipeline'?(ui.pipeView==='list'&&ui.pipeStage==='lost'?'lost':ui.flowFocus):null;
 return`<div class="flow" role="navigation" aria-label="Where every business stands">${PLACES.map(([k,t],i)=>`${k==='lost'?'<span class="fgap"></span>':i?'<span class="farr">'+ic('chevR')+'</span>':''}<button class="fl${on===k?' on':''}${k==='lost'?' flost':''}" data-flow="${k}" data-dropk="${k}"><span>${t}</span><b class="num">${fmtN(c[k]||0)}</b></button>`).join('')}</div>`}
/* ---------- a card opens where it sits ---------- */
function xpPanel(id){const l=LMAP[id];if(!l)return'';const cur=curPlace(id),d=S.deals[id],dm=dmOf(l),flow=PLACES.filter(p=>p[0]!=='lost'),fi=flow.findIndex(p=>p[0]===cur),prev=fi>0?flow[fi-1]:null,next=fi>=0&&fi<flow.length-1?flow[fi+1]:null;
 let na=null;try{if(d&&cur!=='lead')na=nextAction(id)}catch(_){}
 return`<div class="xp" data-xp="${id}"><div class="xph"><div><b>${esc(l.name)}</b><span>${esc(l.niche)} · ${esc(l.city)}</span></div><button class="xpx" data-xpclose aria-label="Close">${ic('x')}</button></div>
 ${l.ab?`<p class="xpab">${esc(l.ab)}</p>`:''}
 <div class="xpmv"><small>Now in <b>${PLACE_NAME[cur]}</b>. Move it:</small><div class="xpst">${prev?`<button class="xps" data-place="${prev[0]}" data-id="${id}">${ic('chevL')}<span>Back to ${prev[1]}</span></button>`:''}${next?`<button class="xps nx" data-place="${next[0]}" data-id="${id}"><span>On to ${next[1]}</span>${ic('chevR')}</button>`:''}</div>
 <div class="xpc">${PLACES.map(([k,t])=>`<button class="chip${k===cur?' on':''}" ${k===cur?'disabled':''} data-place="${k}" data-id="${id}">${t}</button>`).join('')}</div></div>
 <div class="xpm"><div><small>Owner</small>${dm.name?esc(dm.name):'<span class="muted">Not found yet</span>'}</div><div><small>Phone</small>${tel(dm.phone)}</div><div><small>Google rating</small>${l.rating?'★ '+l.rating+' · '+l.rev:'No rating yet'}</div><div><small>Website</small>${siteChip(l,true)}</div></div>
 <div class="xpd">${doorsBlock(l)}</div>
 <div class="xpa">${na?`<button class="btn sm" data-act="runNext" data-id="${id}">${esc(na.label)}</button>`:''}<button class="btn ghost sm" data-xpfull="${id}">Open full profile</button></div></div>`}
const XPSEL='#sc [data-act^="open"][data-id]';
function xpCard(id){return[...document.querySelectorAll(XPSEL)].find(el=>el.dataset.id===id&&!el.closest('.xp,.pane,.md,.pop')&&!el.classList.contains('btn'))}
function afterRender(){let r;try{r=route()}catch(_){return}
 if(ui.xp&&!document.querySelector('.xp')){const card=xpCard(ui.xp);if(card){card.classList.add('xpo');card.insertAdjacentHTML('afterend',xpPanel(ui.xp))}else ui.xp=null}
 if(ui.flowFocus&&r.screen==='pipeline'){const col=document.querySelector('#sc .board [data-dropk="'+ui.flowFocus+'"]');if(col){col.classList.add('cfocus');if(ui.flowJump){ui.flowJump=false;try{col.scrollIntoView({block:'nearest',inline:'center',behavior:'smooth'})}catch(_){}}}}}
{const _render=render;render=function(){_render.apply(this,arguments);try{afterRender()}catch(_){}}}
function xpToggle(id){const open=document.querySelector('.xp'),was=ui.xp;if(open)open.remove();document.querySelectorAll('.xpo').forEach(e=>e.classList.remove('xpo'));ui.xp=was===id&&open?null:id;afterRender()}
document.addEventListener('click',e=>{const t=e.target;if(!t.closest)return;
 const f=t.closest('[data-flow]');if(f){e.preventDefault();e.stopPropagation();const k=f.dataset.flow;ui.xp=null;let to='#/app/pipeline';
  if(k==='lead'){ui.flowFocus=null;to='#/app/leads'}else if(k==='lost'){ui.flowFocus=null;ui.pipeView='list';ui.pipeStage='lost'}else{ui.pipeView='board';ui.flowFocus=k;ui.flowJump=true}
  if(location.hash!==to)location.hash=to;else render();return}
 if(t.closest('[data-xpclose]')){e.preventDefault();e.stopPropagation();const p=document.querySelector('.xp');if(p)p.remove();document.querySelectorAll('.xpo').forEach(x=>x.classList.remove('xpo'));ui.xp=null;return}
 const full=t.closest('[data-xpfull]');if(full){e.preventDefault();e.stopPropagation();const id=full.dataset.xpfull,card=xpCard(id),act=card?card.dataset.act:(S.deals[id]&&curPlace(id)!=='lead'?'openDeal':'openLead');ui.xp=null;const fn=ACT[act];if(fn)fn({id:id},card||full,e);return}
 if(t.closest('.xp'))return;
 const card=t.closest(XPSEL);if(!card||card.classList.contains('btn')||card.closest('.pane,.md,.pop')||!LMAP[card.dataset.id])return;
 if(t.closest('[data-place],[data-movem],[data-qset],a,input,select,textarea')||(t.closest('button')&&t.closest('button')!==card))return;
 e.preventDefault();e.stopPropagation();xpToggle(card.dataset.id)},true);
'''
CSS=r'''
/* p4: one flow bar, cards that open in place */
.flow{display:flex;align-items:stretch;gap:3px;margin-bottom:16px;padding:6px;border-radius:var(--r);border:1px solid var(--line);background:var(--s1);overflow-x:auto;scrollbar-width:none}
.flow::-webkit-scrollbar{display:none}
.fl{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:1px;padding:7px 12px;border-radius:10px;flex:1 0 auto;min-width:86px;border:1px solid transparent;color:var(--muted);font-size:11.5px;text-align:left;white-space:nowrap;transition:background .16s var(--ease),border-color .16s var(--ease)}
.fl b{font-size:17px;font-weight:600;color:var(--ink);line-height:1.15}
.fl:hover{background:rgba(255,255,255,.04)}
.fl.on{background:var(--acc-t);border-color:rgba(61,123,255,.45);color:var(--ink)}
.fl.flost{flex:0 0 auto;min-width:70px}
.farr{display:flex;align-items:center;color:var(--faint);flex:none}.farr svg{width:12px;height:12px}
.fgap{flex:0 0 1px;background:var(--line);margin:4px 6px}
body.dragging .flow{position:sticky;top:0;z-index:60;box-shadow:0 14px 34px rgba(0,0,0,.55)}
body.dragging .fl{border-color:var(--line)}
.col.cfocus{outline:2px solid rgba(61,123,255,.55);outline-offset:-1px}
.xpo{border-color:rgba(61,123,255,.65)!important}
.xp{display:block;text-align:left;cursor:default;margin:6px 0 10px;padding:14px;border-radius:14px;border:1px solid rgba(61,123,255,.45);background:var(--s1);font-size:13px;color:var(--ink);animation:xpin .18s var(--ease)}
@keyframes xpin{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
.xph{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;margin-bottom:8px}
.xph b{display:block;font-size:15px;font-weight:600}.xph span{color:var(--muted);font-size:12px}
.xpx{width:28px;height:28px;border-radius:8px;display:grid;place-items:center;color:var(--muted);flex:none;border:1px solid var(--line)}.xpx svg{width:14px;height:14px}.xpx:hover{color:var(--ink)}
.xpab{color:var(--muted);margin:0 0 10px;line-height:1.45}
.xpm{display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:10px;margin-bottom:10px}
.xpm small,.xpmv small{display:block;color:var(--muted);font-size:11px;margin-bottom:3px}
.xpd{margin-bottom:12px;overflow:hidden}
.xpmv{padding:10px 0 12px;margin-bottom:12px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.xpmv small b{color:var(--ink);font-weight:600}
.xpst{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 8px}
.xps{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 12px;border-radius:10px;border:1px solid var(--line);font-size:12.5px;font-weight:500;color:var(--ink);background:rgba(255,255,255,.03)}
.xps svg{width:13px;height:13px}.xps.nx{background:var(--acc-t);border-color:rgba(61,123,255,.5)}.xps:hover{border-color:rgba(61,123,255,.7)}
.xpc{display:flex;gap:6px;flex-wrap:wrap}.xpc .chip[disabled]{opacity:1;cursor:default}
.xpa{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
'''
E=[
("<div class=\"eyebrow\">Queued → built → sent → follow-up → offer → customer</div><h1>Pipeline</h1>","<div class=\"eyebrow\">Every business, left to right. Drag a card, or tap it to move it.</div><h1>Pipeline</h1>",1),
(" <div class=\"strip\">${strip.map(([t,n,v],i)=>`<div class=\"si\"><span class=\"eyebrow\">${t}</span><b class=\"num\">${n}</b>${v?`<small class=\"num\">${v}</small>`:''}</div>${i<strip.length-1?'<span class=\"sarr\">'+ic('chevR')+'</span>':''}`).join('')}</div>"," ${flowBar()}",1),
(" <div class=\"tools\"><label class=\"sfield\">${ic('search')}<input id=\"lq\""," ${flowBar()}\n <div class=\"tools\"><label class=\"sfield\">${ic('search')}<input id=\"lq\"",1),
("/* drag and drop with a mouse or a finger (press and hold) */",JS+"/* drag and drop with a mouse or a finger (press and hold) */",1),
("</style>",CSS+"</style>",1),
]
for old,new,n in E:
    c=h.count(old);assert c==n,(c,n,old[:60]);h=h.replace(old,new)
open(sys.argv[2],'w',encoding='utf-8').write(h);print('patched',len(E),'edits;',len(h),'chars')
