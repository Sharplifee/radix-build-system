#!/usr/bin/env python3
"""Radix page: when only one version passed, the card still goes to Ready with that one version. Dec 21 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxone*/' not in h
def rep(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a[:80]); h=h.replace(a,b)
rep("  else if(j.status==='published'&&j.link_a&&j.link_b){","  else if(j.status==='published'&&(j.link_a||j.link_b)&&!(j.link_a&&j.link_b)){/*rxone*/\n   const u=j.link_a||j.link_b,s=j.link_a?j.site_a:j.site_b;\n   if(p==='queued'||p==='inbuild'||(p==='ready'&&!(d.vA&&d.vA.real))){d.stage='build';d.step='ready';if(S.q)delete S.q[id];d.vA={style:'slate',url:u,site:s,real:true};d.vB=null;d.builtAt=Date.parse(j.finished_at)||Date.now();addEv(id,'build','One version built, checked and published. The other was held back');ch++}}\n  else if(j.status==='published'&&j.link_a&&j.link_b){")
rep("'Both versions built, checked and published');ch++}\n   else if(real&&(d.vA.url!==j.link_a||d.vB.url!==j.link_b))","'Both versions built, checked and published');ch++}\n   else if(real&&(d.vA.url!==j.link_a||(d.vB&&d.vB.url)!==j.link_b))")
rep("d.vB={...d.vB,url:j.link_b","d.vB={style:'warm',real:true,...d.vB,url:j.link_b")
rep("const x=v==='A'?d.vA:d.vB;if(!(x&&x.real&&x.url))continue;if(!(j&&j['seen_'+v.toLowerCase()])","const x=v==='A'?d.vA:d.vB;if(!(x&&x.real&&x.url))continue;const sv=j&&j.link_b===x.url?'b':'a';if(!(j&&j['seen_'+sv])")
rep("It's finished, and there are two versions to pick from: ${esc(d.vA.url)} and ${esc(d.vB.url)}.","It's finished${d.vB?`, and there are two versions to pick from: ${esc(d.vA.url)} and ${esc(d.vB.url)}`:`. You can see it here: ${esc(d.vA.url)}`}.")
rep('Tell me which you like',"${d.vB?'Tell me which you like':'Tell me what you think'}")
open(sys.argv[2],'w',encoding='utf-8').write(h);print('one-version cards go to Ready')
