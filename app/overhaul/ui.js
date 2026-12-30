/*rxoverhaul*/
(function(){
  const PAUSED=true;
  window.RX_BUILDS_PAUSED=PAUSED;
  const COLS=[['lead','Found'],['queued','Queued'],['inbuild','In build'],['ready','Ready'],['sent','Sent'],['followup','Follow-up'],['offer','Offer'],['closed','Paid'],['lost','Lost']];
  const pauseBanner=()=>PAUSED?`<div class="rx-pause" role="status"><div><b>Builds paused</b><span> Client redesign builds are stopped. Nothing new will be queued or started.</span></div></div>`:'';

  function blocked(id){const j=typeof rxJob==='function'?rxJob(id):null;return !!(j&&j.status==='failed')||id==='ChIJKyPkazuBTYcRpQtgKX1QaZg'}
  function nextLabel(id){
    if(blocked(id))return 'Blocked · build failed';
    const p=curPlace(id);
    if(p==='lead')return 'Queue';
    if(PAUSED&&(p==='queued'||p==='inbuild'))return 'Waiting · builds paused';
    try{const d=S.deals[id];if(d&&p!=='lead')return nextAction(id).label}catch(e){}
    return PLACE_NAME[p]||'Open';
  }
  function card(id,lead){
    const l=LMAP[id];if(!l)return'';
    const bad=blocked(id);
    const drag=lead?`data-dragl="${id}"`:`data-drag="${id}"`;
    const act=lead&&curPlace(id)==='lead'?'openLead':'openDeal';
    return `<button class="rx-card${bad?' blocked':''}" ${drag} data-act="${S.deals[id]&&curPlace(id)!=='lead'?'openDeal':act}" data-id="${id}"><b>${esc(l.name)}</b><small>${esc(l.niche||'')} · ${esc(l.city||'')}</small><div class="rx-next"><em>${esc(nextLabel(id))}</em><span class="muted">${l.score||''}</span></div><span class="rx-move" data-movem="${id}">Move</span></button>`;
  }
  function idsIn(key){
    if(key==='lead'){
      ui.leadQ=ui.pipeQ||ui.leadQ||'';
      return filterLeads().filter(l=>curPlace(l.id)==='lead').map(l=>l.id);
    }
    const q=(ui.pipeQ||'').toLowerCase();
    return Object.keys(S.deals).filter(id=>LMAP[id]&&curPlace(id)===key&&(!q||(LMAP[id].name+' '+(LMAP[id].niche||'')).toLowerCase().includes(q))).sort((a,b)=>(LMAP[b].score||0)-(LMAP[a].score||0));
  }

  const _shell=shell;
  shell=function(r,body){
    const scr=r.screen==='deal'?'pipeline':(r.screen==='numbers'||r.screen==='goals'?'revenue':r.screen);
    const items=[['today','Today','home'],['pipeline','Pipeline','pipe'],['revenue','Revenue','chart'],['redesigns','Redesigns','brush'],['settings','Settings','gear']].map(([k,t,i])=>`<a href="#/app/${k==='revenue'?'numbers':k}" class="${scr===k||r.screen===k?'on':''}" title="${t}">${ic(i)}<span class="tx">${t}</span></a>`).join('');
    const tab=[['today','Today','home'],['pipeline','Pipeline','pipe'],['numbers','Revenue','chart'],['redesigns','Work','brush']].map(([k,t,i])=>`<a href="#/app/${k}" class="${(r.screen===k||(k==='numbers'&&(r.screen==='goals'||scr==='revenue')))?'on':''}"><span class="ib">${ic(i)}</span>${t}</a>`).join('')+`<button data-act="menu" data-m="more"><span class="ib">${ic('more')}</span>More</button>`;
    const title={today:'Today',pipeline:'Pipeline',leads:'Pipeline',build:'Pipeline',customers:'Pipeline',numbers:'Revenue',goals:'Revenue',revenue:'Revenue',redesigns:'Redesigns',settings:'Settings'}[r.screen]||'Deal';
    return `<div class="app ${ui.rail?'rail':''}"><aside class="side"><div class="logo"><span class="mark">${LOGO}</span><span class="wm">radix</span><button class="iconbtn colbtn" data-act="rail" aria-label="Collapse sidebar">${ic('side')}</button></div><nav class="nav"><div class="ng">${items}</div></nav><div class="sfoot"><div class="demo"><i></i><div><b>Live data</b><small>${asOfTxt()}</small></div></div></div></aside><section class="main"><header class="top"><div class="crumb"><span class="cr">Radix</span><span class="sl">/</span><b>${esc(title)}</b></div><label class="cmd">${ic('search')}<input id="gs" placeholder="Search businesses" value="${esc(ui.leadQ)}" aria-label="Search businesses"><kbd>/</kbd></label><div class="tacts">${rxChipHTML()}<button class="iconbtn" data-act="bell" aria-label="Alerts">${ic('bell')}</button></div>${ui.bell?bellPop():''}${ui.menu==='more'?menuPop():''}</header><div class="scroll" id="sc"><div class="page pg-${scr}">${pauseBanner()}${body}</div></div></section><nav class="tabbar">${tab}</nav></div>${ui.coach?coachPanel():''}`;
  };
  menuPop=function(){return `<div class="pop">${[['leads','Lead search'],['build','Build queue'],['customers','Customers'],['goals','Goal plan'],['settings','Settings']].map(([k,t])=>`<a href="#/app/${k}"><b>${t}</b></a>`).join('')}<button data-act="coach"><b>Coach</b></button></div>`};

  const _today=screenToday;
  screenToday=function(){
    const st=todayStats(),r=realCalc(),p=goalPlan(),c=flowCounts();
    const nid=nextUp(),nl=nid&&LMAP[nid];
    const pct=p.g.amt?Math.min(1,(p.have||0)/p.g.amt):0;
    return `<div class="head"><div><div class="eyebrow">${new Date().toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric'})}</div><h1>Today</h1><p class="sub">One next action, then the pipeline.</p></div></div>
    <div class="rx-hero"><section class="rx-hero-main"><div class="rx-ghost" aria-hidden="true"></div><div class="rx-kicker">Sent today</div><b class="rx-hero-n num">${fmtN(st.sent)}</b><div class="rx-hero-s">${st.calls} call${st.calls===1?'':'s'} · ${c.ready||0} ready · ${c.offer||0} offer${(c.offer||0)===1?'':'s'} out</div>
      <div class="rx-tiles"><div class="rx-tile"><small>Found</small><b class="num">${fmtN(c.lead||0)}</b></div><div class="rx-tile"><small>In motion</small><b class="num">${fmtN((c.queued||0)+(c.inbuild||0)+(c.ready||0)+(c.sent||0)+(c.followup||0))}</b></div><div class="rx-tile"><small>Collected</small><b class="num">${money(r.revenue||0)}</b></div></div></section>
      <section class="rx-gauge-card"><div class="rx-kicker">Goal</div>${gauge(pct,money(p.have||0),'of '+money(p.g.amt))}<p class="sub">${money(p.remain||0)} still to go · ${S.std.contact}% reached · ${S.std.close}% buy · ${money(S.std.price)} average</p><a class="btn" href="#/app/numbers">Open revenue</a></section></div>
    <section class="card pad"><div class="sech"><h3>Next</h3><a class="lnk" href="#/app/pipeline">Pipeline</a></div>${nl?`<b>${esc(nl.name)}</b><p class="sub">${esc(nextLabel(nid))}</p><button class="btn" data-act="runNext" data-id="${nid}">${esc(nextLabel(nid))}</button>`:`<p class="sub">Nothing is waiting. Open the pipeline and queue the next business.</p><a class="btn" href="#/app/pipeline">Open pipeline</a>`}</section>`;
  };

  screenPipeline=function(r){
    if(r.id&&D(r.id))return dealPage(r.id);
    const cols=COLS.map(([k,t])=>{
      const all=idsIn(k),cap=(ui.pipeQ||ui.leadF&&ui.leadF!=='all')?40:(k==='lead'?12:16),show=all.slice(0,cap);
      return `<div class="rx-col" data-dropk="${k}"><h4><b>${t}</b><span>${fmtN(all.length)}</span></h4>${show.map(id=>card(id,k==='lead')).join('')}${all.length>show.length?`<div class="rx-empty">${fmtN(all.length-show.length)} more. Search to narrow.</div>`:''}${!all.length?`<div class="rx-empty">None here</div>`:''}</div>`;
    }).join('');
    const filters=[['all','All'],['none','No website'],['social','Social only'],['down','Site down'],['ok','Dated site'],['starter','Template'],['owner','Owner found']].map(([v,t])=>`<button type="button" class="${(ui.leadF||'all')===v?'on':''}" data-rxf="${v}">${t}</button>`).join('');
    return `<div class="head"><div><div class="eyebrow">Found to paid, left to right. Drag a card, tap Move, or open it for the next action.</div><h1>Pipeline</h1></div><label class="sfield">${ic('search')}<input id="pq" placeholder="Search the pipeline" value="${esc(ui.pipeQ||'')}"></label></div><div class="rx-filters">${filters}</div><div class="rx-board board">${cols}</div>`;
  };

  const _numbers=screenNumbers;
  screenNumbers=function(){
    const r=realCalc(),p=goalPlan(),fc=forecastRows(8);
    const sum=fc.reduce((a,w)=>a+w.rev,0);
    const hist=weekly(8);
    const goal=p.g.amt||0;
    return `<div class="head"><div><div class="eyebrow">Predictive model · ${S.std.sites} a day · ${S.std.contact}% reached · ${S.std.close}% buy · ${money(S.std.price)} average</div><h1>Revenue</h1><p class="sub">Prices stay at $300 and up. Missing figures say none found.</p></div><a class="btn ghost" href="#/app/goals">Goal plan</a></div>
    <div class="rx-rev"><section class="rx-hero-main"><div class="rx-ghost" aria-hidden="true"></div><div class="rx-kicker">Forecast, next 8 weeks</div><b class="rx-hero-n num">${fmtK(sum)}</b><div class="rx-hero-s">${r.customers?money(r.avg)+' average sale so far':'No sales recorded yet'}</div>
      <div class="rx-inset">${areaChart(fc.map(w=>w.rev),goal?goal/8:0,{labels:fc.map((w,i)=>i%2?fmtD(w.start):''),aria:'Forecast revenue with the goal line',stdLabel:goal?'goal pace':''})}</div></section>
      <section class="rx-gauge-card"><div class="rx-kicker">Toward the goal</div>${gauge(goal?Math.min(1,(p.have||0)/goal):0,money(p.have||0),goal?('of '+money(goal)):'No goal set')}<div class="rx-tiles"><div class="rx-tile"><small>Close rate</small><b>${r.contacted?Math.round(r.closeRate)+'%':'none found'}</b></div><div class="rx-tile"><small>In play</small><b>${money(Object.values(S.deals).filter(d=>['offer','followup'].includes(d.stage)).reduce((a,d)=>a+(d.price||(d.offer&&d.offer.amt)||0),0))}</b></div></div></section></div>
    <div class="rx-more">${_numbers()}</div>`;
  };

  const _place=placeDeal;
  placeDeal=function(id,key,day){
    if(PAUSED&&key==='inbuild'){toast('Builds paused','This business can stay queued. No build will start.');return}
    return _place(id,key,day);
  };
  const _scan=rxScan;
  rxScan=function(first){
    const n=_scan(first);
    if(PAUSED&&RXS&&RXS.qb){for(const id of Object.keys(RXS.qb))delete RXS.qb[id];rxSave()}
    return n;
  };
  document.addEventListener('click',e=>{
    const f=e.target.closest&&e.target.closest('[data-rxf]');
    if(f){e.preventDefault();ui.leadF=f.dataset.rxf;render();return}
    const b=e.target.closest&&e.target.closest('[data-rxretry]');
    if(b&&PAUSED){e.preventDefault();e.stopPropagation();toast('Builds paused','Mahalo and other failed builds stay blocked until builds are turned back on.');}
  },true);

  const _render=render;
  render=function(){
    const raw=location.hash||'';
    if(raw==='#/app/revenue'){location.hash='#/app/numbers';return}
    if(raw==='#/app/leads' || raw.indexOf('#/app/leads?')===0){ui.pipeQ=ui.leadQ||ui.pipeQ;location.hash='#/app/pipeline';return}
    _render();
  };
  if(location.hash==='#/app/revenue')location.hash='#/app/numbers';
  else render();
})();
