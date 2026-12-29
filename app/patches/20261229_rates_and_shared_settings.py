#!/usr/bin/env python3
"""Radix page (Connor, Dec 29 2026): starting rates are 50% reached, 30% of those buy, $450 average; prices run from $300 to $2,000 and up.
Devices that still hold older rates move to these once; anything changed after that is kept. The standard, goal and revenue targets are
now shared between devices through radix-app action `settings` (newest change wins; what a device had before is written to the log)."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxset*/' not in h
def rep(a,b,n=1):
    global h
    assert h.count(a)==n,(h.count(a),a[:90]); h=h.replace(a,b)
# --- rates and prices
rep("const DEFAULT_STD={sites:30,contact:80,close:60,price:375,","const DEFAULT_STD={sites:30,contact:50,close:30,price:450,")
rep("price:{t:'Average sale',min:300,max:1500,step:25,u:'$',h:'Never under $300. See the price rule.'}","price:{t:'Average sale',min:300,max:2000,step:25,u:'$',h:'Average across every sale. Sites sell from $300 to $2,000 and up.'}")
rep("'30 a day · 80% contacted · 60% close · $375'","'30 a day · 50% reached · 30% buy · $450 average'")
rep("Quote $500 to $1,000, $300 full,","Quote $500 to $2,000 or more, $300 full,")
rep("Premium is $500 to $1,000, or","Premium is $500 to $2,000 and up, or")
rep("It's yours for $500 to $1,000, or","It's yours for $500 to $2,000 depending on what you want included, or")
rep("${[300,500,750,1000].map(n=>","${[300,450,1000,2000].map(n=>")
rep("$${n}${n>=500?' premium':''}</button>","$${n.toLocaleString('en-US')}${n>=2000?'+':''}${n>=500?' premium':''}</button>")
rep("cl=uniq([40,50,s.close,70]),pr=uniq([300,375,s.price,500])","cl=uniq([20,s.close,30,40]),pr=uniq([300,s.price,450,1000,2000])")
rep("Changes you make stay in this browser.","Lead moves, targets and the standard are shared with every device.")
# --- one-time move to the new rates on devices that already have saved settings
rep("rd:{},deals,claims:[],seededAt:Date.now()};","rd:{},deals,claims:[],rates:'20261229',seededAt:Date.now()};")
rep("S=load()||seed();qState();","S=load()||seed();if(S.rates!=='20261229'){S.std={...S.std,contact:50,close:30,price:450};S.rates='20261229';if(S.plan)S.plan.sig=null;save()}qState();")
# --- shared settings
rep("async function rxSync(why){","""/*rxset*/
function rxSetVal(){return{std:S.std,goal:S.goal,plan:S.plan||null}}
function rxSetFp(){return JSON.stringify(rxSetVal())}
function rxSetPlain(){const d=S.std,P=S.plan;return Object.keys(DEFAULT_STD).every(k=>d[k]===DEFAULT_STD[k])&&S.goal.type===DEFAULT_GOAL.type&&(!P||(JSON.stringify(P.amts)==='[10000,25000,50000]'&&!(P.bys||[]).some(Boolean)&&!(P.off||[]).some(Boolean)))}
function rxSetDirty(){return!!RXS&&RXS.sfp!==undefined&&RXS.sfp!==rxSetFp()}
function rxSetApply(v,at){const was=rxSetVal();if(RXS.sfp===undefined&&!rxSetPlain())rxLog('settings_replaced',null,{was});S.std={...S.std,...v.std};S.goal={...S.goal,...v.goal};if(v.plan)S.plan=v.plan;save();RXS.sat=at;RXS.sfp=rxSetFp();rxLog('settings_taken',null,{at})}
async function rxSettings(){const first=RXS.sfp===undefined;let sent=null,body={};
 if(first?false:rxSetDirty()){sent=rxSetFp();body={put:JSON.parse(sent),at:Math.max(Date.now(),(RXS.sat||0)+1)}}
 let j=await rxCall('settings',body);
 if(first&&!j.value){if(rxSetPlain()){RXS.sfp=rxSetFp();return 0}sent=rxSetFp();j=await rxCall('settings',{put:JSON.parse(sent),at:Date.now()})}
 if(!j.value)return 0;
 if(sent&&j.taken){RXS.sat=j.at;RXS.sfp=sent;rxLog('settings_sent',null,{at:j.at});return 0}
 if(!sent&&!first&&rxSetDirty())return 0;
 if(first||j.at!==RXS.sat){if(!first&&!sent&&j.at<(RXS.sat||0))return 0;rxSetApply(j.value,j.at);rxSoftRender();return 1}return 0}
async function rxSync(why){""")
rep("  const ids=rxWatchIds();if(ids.length){const b=await rxCall('builds',{lead_ids:ids});RXU.buildsOn","  if(!RXU.noSet)try{changed+=await rxSettings()}catch(e){if(e.status===400&&/unknown action/.test(e.message))RXU.noSet=true;rxLog('error',null,{action:'settings',msg:String(e&&e.message||e)})}\n  const ids=rxWatchIds();if(ids.length){const b=await rxCall('builds',{lead_ids:ids});RXU.buildsOn")
rep("if(rxScan())rxSync(why||'change')","if(rxScan()||rxSetDirty())rxSync(why||'change')")
open(sys.argv[2],'w',encoding='utf-8').write(h);print('new rates in, settings shared')
