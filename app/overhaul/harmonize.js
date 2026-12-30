/*rxharmonize*/
(function(){
  const PAUSED=!!window.RX_BUILDS_PAUSED;
  window.RX_LEADS={state:'idle',tries:0,error:null,total:0};

  function bar(){
    const s=window.RX_LEADS.state;
    if(s==='ready'||s==='idle')return '';
    if(s==='loading')return `<div class="rx-leadbar" role="status">Updating the lead list…</div>`;
    if(s==='error')return `<div class="rx-leadbar bad" role="alert"><span>The lead list did not load. ${esc(window.RX_LEADS.error||'Try again.')}</span><button type="button" data-rxleadretry>Retry</button></div>`;
    return '';
  }
  function paintBar(){
    const page=document.querySelector('.page');
    if(!page)return;
    const old=page.querySelector('.rx-leadbar');
    const html=bar();
    if(!html){if(old)old.remove();return}
    if(old)old.outerHTML=html; else page.insertAdjacentHTML('afterbegin',html);
  }

  const _render=render;
  render=function(){
    _render.apply(this,arguments);
    try{paintBar()}catch(_){}
  };

  if(typeof nextAction==='function'){
    const _next=nextAction;
    nextAction=function(id){
      const a=_next(id);
      if(PAUSED&&a&&/start build/i.test(a.label||''))return{label:'Waiting · builds paused',sub:'Client redesign builds are stopped.',run:()=>toast('Builds paused','Nothing new will be queued or started.')};
      return a;
    };
  }

  if(typeof screenRedesigns==='function'){
    const _rd=screenRedesigns;
    screenRedesigns=function(){
      return `<p class="rx-note">Client work stays on this roster. The sales pipeline is the one record for Found through Paid.</p>`+_rd();
    };
  }

  const _settings=screenSettings;
  screenSettings=function(){
    return `<p class="rx-note">These are the values the desk already uses: $50,000 goal top, 30 sites a day, 50% reached, 30% buy, $450 average. They are shared with every device and can be changed here.</p>`+_settings();
  };

  if(typeof bellPop==='function'){
    const _bell=bellPop;
    bellPop=function(){
      const hist=(RXU.alerts||[]).filter(a=>a.historical);
      const fresh=(RXU.alerts||[]).filter(a=>!a.historical);
      const saved=RXU.alerts;
      RXU.alerts=fresh;
      let html=_bell();
      RXU.alerts=saved;
      if(hist.length){
        const line=`<div class="muted rxbm">${hist.length} earlier alert${hist.length===1?'':'s'} kept as history. They were not sent to the phone.</div>`;
        html=html.replace('<div class="pop">','<div class="pop">'+line);
      }
      return html;
    };
  }
  if(typeof rxBellCount==='function'){
    rxBellCount=function(){
      if(!RXS)return 0;
      const seen=RXS.seenBell||0;
      return (RXU.alerts||[]).filter(a=>!a.historical&&Date.parse(a.at)>seen).length+(RXU.looking||[]).length;
    };
  }

  document.addEventListener('click',e=>{
    const b=e.target.closest&&e.target.closest('[data-rxleadretry]');
    if(b){e.preventDefault();if(window.rxLeadPull)window.rxLeadPull(true);return}
    if(!PAUSED)return;
    if(e.target.closest&&e.target.closest('.rx-card,[data-movem],[data-act="openLead"],[data-act="openDeal"]'))return;
    const t=e.target.closest&&e.target.closest('[data-place="inbuild"],[data-dropk="inbuild"],[data-act="runNext"]');
    if(!t)return;
    const label=(t.textContent||'')+(t.getAttribute('data-act')||'');
    if(t.dataset.place==='inbuild'||t.dataset.dropk==='inbuild'||/start build/i.test(label)){
      e.preventDefault();e.stopPropagation();
      toast('Builds paused','Nothing new will be queued or started.');
    }
  },true);
})();
