#!/usr/bin/env python3
"""Radix app: activity alerts in the bell, and red number badges on Pipeline and Build until opened. Dec 20 2026.
Alerts come from radix_alerts (first open of a sent link, forwarded to another device, first visit, build ready/failed)
through radix-app `visits {alerts:true}`. Usage: 20261220_alerts.py in.html out.html"""
import sys
h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxalerts*/' not in h, 'already patched'
JS = r'''
/*rxalerts*/
RXU.alerts=RXU.alerts||[];
const RX_VISIT=['first_open','forwarded','site_first_open'],RX_BUILD=['build_ready','build_failed'];
function rxSeen(){if(!RXS)return null;if(!RXS.seenTab)RXS.seenTab={pipeline:Date.now(),build:Date.now()};return RXS.seenTab}
function rxNewCount(k){const s=rxSeen();if(!s)return 0;const kinds=k==='pipeline'?RX_VISIT:k==='build'?RX_BUILD:null;if(!kinds)return 0;
 return RXU.alerts.filter(a=>kinds.includes(a.kind)&&Date.parse(a.at)>(s[k]||0)).length}
function rxNewBadge(k){const n=rxNewCount(k);return n?`<span class="rxnb" aria-label="${n} new">${n>99?'99+':n}</span>`:''}
rxBellCount=function(){if(!RXS)return 0;const seen=RXS.seenBell||0;return RXU.alerts.filter(a=>Date.parse(a.at)>seen).length+RXU.looking.length};
{const _bp2=bellPop;bellPop=function(){const base=_bp2(),seen=(RXS&&RXS.seenBell)||0,items=RXU.alerts.slice(0,8);
 const act=items.length?items.map(a=>`<a href="${esc(a.path||'#/app/pipeline')}" class="${Date.parse(a.at)>seen?'rxnew':''}"><b>${esc(a.title||'Activity')}</b><small>${esc(a.body||'')} · ${fmtD(Date.parse(a.at))} ${fmtT(Date.parse(a.at))}</small></a>`).join(''):'<div class="muted rxbm">No activity yet.</div>';
 return base.replace('<div class="pop">',`<div class="pop"><div class="poph">Activity</div>${act}`)}}
{const _rd=render;render=function(){try{const r=route(),s=rxSeen();if(s&&(r.screen==='pipeline'||r.screen==='build')&&rxNewCount(r.screen)){s[r.screen]=Date.now();rxSave()}}catch(e){}return _rd.apply(this,arguments)}}
'''
CSS = '''
/* rxalerts: red number badges */
.rxnb{position:absolute;top:3px;left:24px;min-width:17px;height:17px;padding:0 5px;border-radius:9px;background:#ff453a;color:#fff;font:600 10.5px/17px system-ui,-apple-system,sans-serif;text-align:center;box-shadow:0 0 0 2px var(--bg,#0b0b0e);pointer-events:none}
.tabbar .ib{position:relative}
.tabbar .rxnb{top:-4px;left:auto;right:6px}
.app.rail .nav .rxnb{left:auto;right:6px}
'''
E = [
    ("if(RXS.log.length){const ev=RXS.log.splice(0,100);",
     "try{const al=await rxCall('visits',{alerts:true,limit:40});if(al&&al.connected!==false&&Array.isArray(al.alerts)){const was=(RXU.alerts[0]||{}).id;RXU.alerts=al.alerts;if(was!==(al.alerts[0]||{}).id)changed++}}catch(e){}\n  if(RXS.log.length){const ev=RXS.log.splice(0,100);", 1),
    ('<span class="cnt">${badgeCount(k)}</span></a>', '<span class="cnt">${badgeCount(k)}</span>${rxNewBadge(k)}</a>', 1),
    ('<span class="ib">${ic(i)}</span>${t}</a>', '<span class="ib">${ic(i)}${rxNewBadge(k)}</span>${t}</a>', 1),
    ("{const _bell=ACT.bell;ACT.bell=function(){if(RXS){RXS.seenBell=Date.now();rxSave()}return _bell.apply(this,arguments)}}",
     "{const _bell=ACT.bell;ACT.bell=function(){if(RXS){RXS.seenBell=Date.now();rxSave()}return _bell.apply(this,arguments)}}" + JS, 1),
    ("</style>", CSS + "</style>", 1),
]
for old, new, n in E:
    c = h.count(old); assert c == n, (c, n, old[:70]); h = h.replace(old, new)
open(sys.argv[2], 'w', encoding='utf-8').write(h)
print('patched: activity in the bell, red badges on Pipeline and Build;', len(h), 'chars')
