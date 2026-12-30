#!/usr/bin/env python3
"""Keep pipeline drag working with a mouse, iPad touch and phone touch.
Adds touch fallbacks, stops scroll-jacking while a card is held, lets Found
cards scroll the board, and puts a Move control on phone cards. Stage drops
still go through placeDeal and the shared radix-app record. Builds stay paused."""
import sys
from pathlib import Path

h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxoverhaul*/' in h, 'overhaul patch missing'
assert '/*rxharmonize*/' in h, 'harmonize patch missing'
assert '/*rxdrag*/' not in h, 'already patched'
root = Path(__file__).resolve().parents[1] / 'overhaul'
css = (root / 'drag.css').read_text(encoding='utf-8')
js = (root / 'drag.js').read_text(encoding='utf-8')


def rep(a, b, n=1):
    global h
    assert h.count(a) == n, (h.count(a), a[:120])
    h = h.replace(a, b)


rep(
    "const b=document.querySelector('.board');",
    "const b=document.querySelector('.rx-board,.board');",
)
rep("if(b&&!st.lead){", "if(b){")
rep(
    "if(x>Math.min(innerWidth,r.right)-80&&b.scrollLeft<b.scrollWidth-b.clientWidth-1){b.scrollLeft+=16;moved=true}else if(x<r.left+70&&b.scrollLeft>0){b.scrollLeft-=16;moved=true}",
    "if(x>Math.min(innerWidth,r.right)-36&&b.scrollLeft<b.scrollWidth-b.clientWidth-1){b.scrollLeft+=16;moved=true}else if(x<r.left+36&&b.scrollLeft>0){b.scrollLeft-=16;moved=true}",
)
rep(
    "function begin(x,y){st.on=true;",
    "function begin(x,y){st.on=true;try{if(st.el.setPointerCapture&&typeof st.pid==='number')st.el.setPointerCapture(st.pid)}catch(_){}",
)
rep(
    "document.addEventListener('click',e=>{if(sup){sup=false;e.preventDefault();e.stopPropagation()}},true);\n})();",
    """document.addEventListener('click',e=>{if(sup){sup=false;e.preventDefault();e.stopPropagation()}},true);
 function tpt(e){const t=(e.changedTouches&&e.changedTouches[0])||(e.touches&&e.touches[0]);return t?{x:t.clientX,y:t.clientY,id:t.identifier}:null}
 document.addEventListener('touchstart',e=>{if(e.touches.length!==1||st)return;const el=e.target.closest&&e.target.closest(SEL);if(!el||e.target.closest('[data-place],[data-movem],input,textarea,select'))return;const p=tpt(e);if(!p)return;const r=el.getBoundingClientRect();
  st={el,id:el.dataset.drag||el.dataset.dragl,lead:!!el.dataset.dragl,x:p.x,y:p.y,ox:p.x-r.left,oy:Math.min(p.y-r.top,60),pid:'t'+p.id,touch:true,on:false,fromTouch:true};
  const x=p.x,y=p.y;timer=setTimeout(()=>{if(st&&!st.on){begin(x,y);try{navigator.vibrate&&navigator.vibrate(8)}catch(_){}}},380)},{passive:true});
 document.addEventListener('touchmove',e=>{if(!st||!st.fromTouch)return;const p=tpt(e);if(!p)return;const far=Math.hypot(p.x-st.x,p.y-st.y);
  if(!st.on){if(far>10){clearTimeout(timer);st=null}return}e.preventDefault();move(p.x,p.y)},{passive:false});
 document.addEventListener('touchend',e=>{if(!st||!st.fromTouch)return;const p=tpt(e)||{x:st.lx||st.x,y:st.ly||st.y};end(p.x,p.y)});
 document.addEventListener('touchcancel',e=>{if(st&&st.fromTouch)end(0,0,true)});
})();""",
)
old_card = """return `<button class=\"rx-card${bad?' blocked':''}\" ${drag} data-act=\"${S.deals[id]&&curPlace(id)!=='lead'?'openDeal':act}\" data-id=\"${id}\"><b>${esc(l.name)}</b><small>${esc(l.niche||'')} · ${esc(l.city||'')}</small><div class=\"rx-next\"><em>${esc(nextLabel(id))}</em><span class=\"muted\">${l.score||''}</span></div></button>`;"""
new_card = """return `<button class=\"rx-card${bad?' blocked':''}\" ${drag} data-act=\"${S.deals[id]&&curPlace(id)!=='lead'?'openDeal':act}\" data-id=\"${id}\"><b>${esc(l.name)}</b><small>${esc(l.niche||'')} · ${esc(l.city||'')}</small><div class=\"rx-next\"><em>${esc(nextLabel(id))}</em><span class=\"muted\">${l.score||''}</span></div><span class=\"rx-move\" data-movem=\"${id}\">Move</span></button>`;"""
rep(old_card, new_card)
rep(
    "Found to paid, left to right. Drag a card, or open it for the next action.",
    "Found to paid, left to right. Drag a card, tap Move, or open it for the next action.",
)
rep(
    """    const t=e.target.closest&&e.target.closest('[data-place="inbuild"],[data-dropk="inbuild"],[data-act="runNext"]');
    if(!t)return;
    const label=(t.textContent||'')+(t.getAttribute('data-act')||'');
    if(t.dataset.place==='inbuild'||t.dataset.dropk==='inbuild'||/start build/i.test(label)){""",
    """    if(e.target.closest&&e.target.closest('.rx-card,[data-movem],[data-act="openLead"],[data-act="openDeal"]'))return;
    const t=e.target.closest&&e.target.closest('[data-place="inbuild"],[data-dropk="inbuild"],[data-act="runNext"]');
    if(!t)return;
    const label=(t.textContent||'')+(t.getAttribute('data-act')||'');
    if(t.dataset.place==='inbuild'||t.dataset.dropk==='inbuild'||/start build/i.test(label)){""",
)

assert '</style>' in h and '</body>' in h
h = h.replace('</style>', css + '\n</style>', 1)
h = h.replace('</body>', '<script>' + js + '</script>\n</body>', 1)
open(sys.argv[2], 'w', encoding='utf-8').write(h)
print('pipeline drag applied', len(h))
