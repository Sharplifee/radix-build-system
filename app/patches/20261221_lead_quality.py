#!/usr/bin/env python3
"""Radix page: Leads only holds real targets. Businesses whose site was graded current-looking, or that are clearly a
chain or big company, leave the list (never anything already in the pipeline). Fresh grades replace old findings, and a
site that is only plain says "Plain website" instead of "Dated website". Dec 21 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxliveleads*/' in h and '/*rxleadquality*/' not in h
def rep(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a[:80]); h=h.replace(a,b)
rep(" function merge(rows,now){let added=0,filled=0;"," function merge(rows,now,drop){let added=0,filled=0;/*rxleadquality*/\n  if(Array.isArray(drop)&&drop.length){const d=new Set(drop);for(let i=LEADS.length-1;i>=0;i--){const id=LEADS[i].id;if(d.has(id)&&!S.deals[id]&&!S.claims.some(c=>c.id===id)&&ui.sheet!==id){LEADS.splice(i,1);delete LMAP[id];filled++}}}")
rep("   if(r.upd&&(!l.upd||r.upd>l.upd)&&r.sk&&r.sk!==l.sk){l.sk=r.sk;l.upd=r.upd;ch=true}","   if(r.vd&&r.vd!==l.vd){l.vd=r.vd;ch=true}\n   if(r.upd&&(!l.upd||r.upd>l.upd)){for(const k of ['sk','why','choke','tier','score'])if(r[k]!=null&&r[k]!==l[k]){l[k]=r[k];ch=true}l.upd=r.upd}")
rep("const m=merge(r.leads,r.server_now);","const m=merge(r.leads,r.server_now,r.drop);")
rep("return['Dated website','soft','An old site that works against them',l.web||null]","if(l.vd==='maybe')return['Plain website','soft','Works, but plain and behind its competitors',l.web||null];\n  return['Dated website','soft','An old site that works against them',l.web||null]")
rep("['ok','Dated site'],['found','Site to review'],['down','Site is down'],['starter','Template site'],['social','Facebook / Instagram'],['none','No website']];","['ok','Dated or plain site'],['found','Site to review'],['down','Site is down'],['starter','Template site'],['social','Facebook / Instagram'],['none','No website']];")
open(sys.argv[2],'w',encoding='utf-8').write(h);print('lead quality rules added')
