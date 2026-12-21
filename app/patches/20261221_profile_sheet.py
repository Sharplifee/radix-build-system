#!/usr/bin/env python3
"""Radix page: tapping any business card (Leads, Pipeline, Build, Today) slides up its whole profile over the
screen you are on, instead of a small panel that opened below the card (often off screen, so it looked like
nothing happened). The profile is the full lead page or full deal page: sites, owner, phone, every way to reach
them, why they are a target, moving it, Add to queue and Start build. Closing it (X, tapping outside, swiping
down, Escape, or the phone's back) leaves you exactly where you were. Dec 21 2026.
Usage: 20261221_profile_sheet.py in.html out.html"""
import sys
h = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxsheet*/' not in h, 'already patched'
assert 'function xpToggle(' in h and 'function dealPage(' in h and 'function leadPane(' in h, 'expected functions missing'

CSS = r'''
/* rxsheet: one full profile that slides up over the current screen */
.rxsh{position:fixed;inset:0;z-index:45;display:flex;justify-content:flex-end;align-items:stretch}
.rxsh-bg{position:absolute;inset:0;background:rgba(5,6,10,.55);backdrop-filter:blur(2px);animation:fade .2s var(--ease)}
.rxsh-p{position:relative;width:min(640px,100%);height:100%;background:var(--bg,#0d0e12);border-left:1px solid var(--line);display:flex;flex-direction:column;box-shadow:-30px 0 60px rgba(0,0,0,.45);animation:rxshin .26s var(--ease)}
@keyframes rxshin{from{transform:translateX(30px);opacity:.4}to{transform:none;opacity:1}}
.rxsh-h{display:flex;align-items:center;gap:10px;padding:calc(env(safe-area-inset-top) + 10px) 16px 10px;border-bottom:1px solid var(--line);flex:none}
.rxsh-h b{flex:1;min-width:0;font-size:16px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rxsh-grab{display:none}
.rxsh-x{width:36px;height:36px;border-radius:10px;display:grid;place-items:center;border:1px solid var(--line);color:var(--ink);flex:none}.rxsh-x svg{width:16px;height:16px}
.rxsh-b{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:14px 14px calc(env(safe-area-inset-bottom) + 130px)}
.rxsh-b .back,.rxsh-b .dtop .btn{display:none}
.rxsh-b .dtop{margin-bottom:8px}
.rxsh-b .pane{position:static;max-height:none;overflow:visible;margin:0;border:0;padding:4px 2px;background:none;box-shadow:none}
.rxsh-b .dcols{display:block}.rxsh-b .drail{position:static;width:auto;max-height:none;margin-top:12px}
.rxsh-b .dh1{display:block}.rxsh-b .dh1>.thumb{display:none}.rxsh-b .dh1>*{width:auto!important;max-width:none!important;flex:none!important}.rxsh-b .dval{margin-top:14px;border-left:0!important;padding-left:0!important}.rxsh-b .dn{font-size:clamp(24px,5vw,32px)!important;line-height:1.15}.rxsh-b .dfacts{display:flex;flex-wrap:wrap;gap:12px 24px}.rxsh-b .dfacts>div{min-width:0}.rxsh-b .sticky-act{position:static}
.rxsh-b .dr-a span{white-space:normal;word-break:break-word}
.dr-c:empty:not([disabled])::after{content:'Sent?';font-size:11px;color:var(--muted)}
@media(max-width:700px){
 .rxsh{align-items:flex-end}
 .rxsh-p{width:100%;height:calc(100% - env(safe-area-inset-top) - 18px);border-left:0;border-top:1px solid var(--line);border-radius:20px 20px 0 0;animation:rxshup .28s var(--ease)}
 .rxsh-h{padding-top:18px;position:relative}
 .rxsh-grab{display:block;position:absolute;top:7px;left:50%;width:40px;height:5px;margin-left:-20px;border-radius:3px;background:rgba(255,255,255,.22)}
 @keyframes rxshup{from{transform:translateY(40px);opacity:.4}to{transform:none;opacity:1}}
}
'''
JS = r'''/*rxsheet*/
function sheetBody(id){const l=LMAP[id];if(!l)return'';const d=S.deals[id];
 return(d&&curPlace(id)!=='lead')?dealPage(id):leadPane(l)}
function sheetOpen(id){ui.sheet=id;ui.xp=null;document.querySelectorAll('.xp').forEach(e=>e.remove());document.querySelectorAll('.xpo').forEach(e=>e.classList.remove('xpo'));
 let el=document.getElementById('rxsh');
 if(!el){el=document.createElement('div');el.id='rxsh';el.className='rxsh';document.body.appendChild(el);try{history.pushState({rxsh:1},'')}catch(_){}}
 const l=LMAP[id];el.innerHTML=`<div class="rxsh-bg" data-shclose></div><div class="rxsh-p" role="dialog" aria-modal="true" aria-label="${esc(l.name)}"><div class="rxsh-h"><span class="rxsh-grab"></span><b>${esc(l.name)}</b><button class="rxsh-x" data-shclose aria-label="Close">${ic('x')}</button></div><div class="rxsh-b">${sheetBody(id)}</div></div>`;
 sheetSwipe(el)}
function sheetRefresh(){const el=document.getElementById('rxsh');if(!el||!ui.sheet)return;if(!LMAP[ui.sheet])return sheetClose();
 const b=el.querySelector('.rxsh-b'),y=b?b.scrollTop:0;if(b){b.innerHTML=sheetBody(ui.sheet);b.scrollTop=y}}
function sheetClose(fromPop){const el=document.getElementById('rxsh');ui.sheet=null;if(el){el.remove();if(!fromPop){try{if(history.state&&history.state.rxsh)history.back()}catch(_){}}}}
function sheetSwipe(el){const h=el.querySelector('.rxsh-h'),p=el.querySelector('.rxsh-p');let y0=null,dy=0;
 h.addEventListener('touchstart',e=>{y0=e.touches[0].clientY;dy=0;p.style.transition='none'},{passive:true});
 h.addEventListener('touchmove',e=>{if(y0==null)return;dy=Math.max(0,e.touches[0].clientY-y0);p.style.transform=`translateY(${dy}px)`},{passive:true});
 h.addEventListener('touchend',()=>{p.style.transition='transform .2s';if(dy>90)sheetClose();else p.style.transform='';y0=null})}
xpToggle=function(id){sheetOpen(id)};
{const _r=render;render=function(){_r.apply(this,arguments);try{sheetRefresh()}catch(_){}}}
document.addEventListener('click',e=>{const t=e.target;if(!t.closest)return;const sh=t.closest('#rxsh');if(!sh)return;
 if(t.closest('[data-shclose]')){e.preventDefault();e.stopPropagation();sheetClose();return}
 const a=t.closest('[data-act]');if(a&&['go','closeLead','closeDeal','closeBuild','closeCust'].includes(a.dataset.act)){e.preventDefault();e.stopPropagation();const to=a.dataset.h;sheetClose();if(a.dataset.act==='go'&&to&&!/^#\/app\/(pipeline|build|leads)$/.test(to))location.hash=to;return}},true);
addEventListener('hashchange',()=>{if(ui.sheet)sheetClose(true);if(document.querySelector('.ov'))try{closeModal()}catch(_){}});
addEventListener('popstate',()=>{if(document.getElementById('rxsh'))sheetClose(true)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&ui.sheet)sheetClose()});
'''
# ratings: "★ 4.8 · 16 reviews", and no "· 0" when there are no reviews
RT = "(l.rating?'★ '+l.rating+(l.rev?' · '+l.rev+' review'+(l.rev==1?'':'s'):''):"
for a in ["l.rating?'★ '+l.rating+' · '+l.rev+' reviews':", "l.rating?'★ '+l.rating+' · '+l.rev:"]:
    n = h.count(a)
    h = h.replace(a, RT)
    # close the paren we opened: the original ternary ends at the next "'No rating yet'"
# re-balance: each replaced ternary needs a ')' after its else branch
h = h.replace(RT + "'No rating yet'", RT + "'No rating yet')")
# Facebook: show "Their page" instead of a long page number
h = h.replace("fb:k.fb?[k.fb,hShort(k.fb)]", "fb:k.fb?[k.fb,/^\\d{8,}$/.test(hShort(k.fb))||/^\\d/.test(hShort(k.fb))?'Their page':hShort(k.fb)]", 1)
i = h.rfind('</style>')
h = h[:i] + CSS + h[i:]
i = h.rfind('</script>')
h = h[:i] + JS + '\n' + h[i:]
open(sys.argv[2], 'w', encoding='utf-8').write(h)
print('profile sheet added')
