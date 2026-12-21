#!/usr/bin/env python3
"""Radix app: a design can't be sent until a person has opened it (Connor, Dec 20 2026). No questions, no new buttons.
Tapping Send on a design nobody has opened yet just opens that design; once it has been opened (from any device,
by Connor or the manager), Send works as before. Opens are known from this device at once, and from other devices
through radix-app `builds` (seen_a / seen_b, from opens tagged desk). Only real built designs are gated.
Usage: 20261220_look_gate.py in.html out.html"""
import sys
h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxlook*/' not in h, 'already patched'
assert '/*rxalerts*/' in h, 'needs the alerts patch first'
JS = r'''
/*rxlook*/
function rxLookMiss(id){const d=D(id);if(!d)return[];const j=rxJob(id),L=(RXS&&RXS.looked)||{},out=[];
 for(const v of ['A','B']){const x=v==='A'?d.vA:d.vB;if(!(x&&x.real&&x.url))continue;if(!(j&&j['seen_'+v.toLowerCase()])&&!L[x.url])out.push({v,url:x.url})}return out}
function rxLooked(u){if(!RXS||!u)return;(RXS.looked=RXS.looked||{})[u]=Date.now();rxSave()}
{const _pv2=ACT.preview;ACT.preview=function(dd){try{const x=D(dd.id),v=dd.v==='A'?x.vA:x.vB;if(v&&v.real)rxLooked(v.url)}catch(e){}return _pv2.apply(this,arguments)}}
{const _sm=sendModal;sendModal=function(id){const miss=rxLookMiss(id);if(!miss.length)return _sm.apply(this,arguments);
 const m=miss[0];window.open(rxHref(m.url),'_blank','noopener');rxLooked(m.url);
 toast('Quick look first',miss.length>1?`Opened version ${m.v}. Have a look, then tap send again.`:`Opened version ${m.v}. Tap send again when you're done looking.`)}}
'''
old = "RXU.alerts=RXU.alerts||[];"
assert h.count(old) == 1, h.count(old)
h = h.replace(old, old + JS)
open(sys.argv[2], 'w', encoding='utf-8').write(h)
