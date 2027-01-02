#!/usr/bin/env python3
"""Design 7 -> design 7 with one pipeline. Usage: build.py live.html out.html
Takes out the separate Leads, Build, Redesigns and Goals screens and the five locked styles, puts line.js and line.css in.
Every replacement must match exactly once, so it stops instead of half-applying. Needs node with acorn (npm i acorn) next to it."""
import json, os, re, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); src = open(sys.argv[1], encoding='utf-8').read()
assert '/*rxsheet*/' in src and '/*rxline*/' not in src, 'this needs the design 7 page'
i = src.index('const ic=(n,'); i = src.rindex('<script', 0, i); i = src.index('>', i) + 1; j = src.index('</script>', i); js = src[i:j]
def R(a, b, n=1):
    global js
    c = js.count(a)
    if c != n: sys.exit(f'expected {n} found {c}: {a[:110]}')
    js = js.replace(a, b)
# ---------- take out what the new line replaces ----------
GONE = '''STYLES sty previewSite swatches builtModal reviewModal TASKS allChecked taskList D curPlace placeDeal pathBar flowCounts flowBar xpPanel screenToday screenPipeline screenLeads leadsBoard leadRow leadActs filterLeads
screenBuild buildPane queueCol queueWeek upNext bcard EMPTYCOL dealRow RD_STAGES RD_NAME RD_NEXT RDL rdPull rdLid rdLive rdAll rdThumb rdAct verOf ext rdLinks rdCard rdRow rdBoard rdList screenRedesigns goalCard goalLine_ coachCard
menuPop nextBuild callQueue_ requestMove badgeCount NAVG ghost rxLooking_ fdCard fdAll fdToday fdBtn fdSorted fdNew rxLinks rxLookMiss rxLabel LGROUPS route nextUp thumb sendModal STEP_NAME queuedIds spark gauge RK_DOORS odds stepCounts'''.split()
GONE = [x for x in GONE if not x.endswith('_')]
R('''builtModal=function(id){const l=LMAP[id],j=rxJob(id),d=D(id);''', '''function builtModal_old(id){const l=LMAP[id],j=rxJob(id),d=D(id);''')
GONE.append('builtModal_old')
open('/tmp/_l.js', 'w').write(js)
r = subprocess.run(['node', os.path.join(H, 'cut.js'), '/tmp/_l.js', *GONE], capture_output=True, text=True)
if r.returncode: sys.exit(r.stderr[-800:])
print(r.stderr.strip()); js = r.stdout
# ---------- names ----------
R("const STAGES=[['build','Build'],['sent','Sent'],['followup','Follow-up'],['offer','Offer'],['closed','Closed'],['live','Live']];", '')
R("const STAGE_NAME={build:'Build',sent:'Sent',followup:'Follow-up',offer:'Offer',closed:'Closed',live:'Live',lost:'Lost'};", "const STAGE_NAME={build:'In Design',sent:'Delivered',followup:'Engaged',offer:'Engaged',closed:'Customer',live:'Live',lost:'Lost'};")
R("review:['build','review'],ready:['build','ready'],sent", "review:['build','ready'],ready:['build','ready'],sent")
R("['inbuild','In build'],['ready','Ready to send'],['sent','Sent'],['followup','Follow-up'],['offer','Offer out'],['closed','Customer']", "['inbuild','In Design'],['review','Review'],['ready','Complete'],['sent','Delivered'],['engaged','Engaged'],['closed','Customer']")
R("const stLabel=d=>rxLabel(d)||(d.stage==='build'?(STEP_NAME[d.step]||'Lead'):STAGE_NAME[d.stage]);", "const stLabel=d=>{const id=d.__rxid||rxIdOf(d);return id?(d.stage==='live'?'Live':PLACE_NAME[curPlace(id)]):STAGE_NAME[d.stage]};")
R("return['Website to review','','A working website turned up for this business. Open it and judge it.',l.web||null]", "return['Dated website','soft','An old site that works against them',l.web||null]")
R("f==='ok'?l.sk==='ok':f==='starter'?l.sk==='starter':f==='found'?l.sk==='found':true", "f==='ok'?l.sk==='ok'||l.sk==='found':f==='starter'?l.sk==='starter':true")
# ---------- next steps ----------
R("""  if(d.step==='lead')return{label:'Queue for '+dLabel(qNextOpen()),sub:'Give it a quick look, then add it to a day.',run:()=>{const q=qNextOpen();queueLead(id,q);toast('Queued for '+dLabel(q),l.name);render()}};
  if(d.step==='queued')return{label:'Start build',sub:'Pick two of the five locked styles and build both versions.',run:()=>{d.step='building';addEv(id,'stage','Build started');save();toast('Build started',l.name);go('#/app/build/'+id)}};
  if(d.step==='building')return{label:'Mark both versions built',sub:'Choose two different styles and add a link for each.',run:()=>builtModal(id)};
  if(d.step==='review')return{label:'Review both versions',sub:'Check them side by side, then approve.',run:()=>reviewModal(id)};
""", '')
R("label:'Send the site to '+(ownerOf(l)?o:'the owner'),sub:'It is built and approved. Send it finished.'", "label:'Deliver',sub:'Approved and ready to go out.'")
R("sub:'Follow up on the site we sent.'", "sub:'Ask what they thought of it.'")
R("sub:'They have seen it. Quote", "sub:'Quote"); R("sub:'Put it back into follow-up.'", "sub:'Put it back into Engaged.'")
R("label:j&&RX_OPEN.includes(j.status)?'Build requested':'Start build',sub:j?rxStatusText(j):'Both versions are built on their own. No questions.'", "label:j&&RX_OPEN.includes(j.status)?'In line':'Start the design',sub:j?rxStatusText(j):'It is designed on its own. No questions.'")
R("label:j&&j.status==='failed'?'Try the build again':'Building both versions',sub:j?rxStatusText(j):'Waiting on the build system.'", "label:j&&j.status==='failed'?'Try again':'See progress',sub:j?rxStatusText(j):'Waiting for the builder.'")
R("queued:'Waiting to be picked up", "queued:'Waiting to be picked up", 0)
R("queued:'Waiting for the build system to pick it up.',reading:'Reading the business and its current site.',building:'Building version A and version B.',checking:'Checking both versions.',published:'Both versions are built, checked and live.',failed:'The build stopped'", "queued:'Waiting for the builder to pick it up.',reading:'Studying the business and its current site.',building:'Designing both versions.',checking:'Checking both versions.',published:'Designed and checked.',failed:'The design stopped'")
R('<label>Next follow-up</label>', '<label>Next contact</label>', 2); R('} Next follow-up</label>', '} Next contact</label>'); R('data-i="0">Follow-up</button>', 'data-i="0">Check in</button>')
R("['Sites sent on every channel',fullToday,s.sites]", "['Delivered on every channel',fullToday,s.sites]"); R("['Follow-ups still due',due,0]", "['Calls still due',due,0]")
R("Spend the rest of the day on follow-ups.", "Spend the rest of the day on calls."); R("${ids.length} follow-ups are overdue", "${ids.length} calls are overdue"); R("Check Leads for more to build.", "Add more from Leads.")
R("'Open a deal first and I will", "'Open a business first and I will")
R("const ids=overdue();return`<div class=\"pop\"><div class=\"poph\">Follow-ups overdue", "const ids=overdue();return`<div class=\"pop\"><div class=\"poph\">Calls overdue")
R('<div class="poph">Builds</div>', '<div class="poph">Designs</div>'); R("'<div class=\"muted rxbm\">Builds: not connected yet.</div>'", "'<div class=\"muted rxbm\">Designs: not connected yet.</div>'"); R('No finished builds this week.', 'No finished designs this week.'); R("${j.status==='published'?'Ready':'Build failed'}: ${esc(j.name)}", "${j.status==='published'?'To review':'Design stopped'}: ${esc(j.name)}")
# ---------- shell: four tabs and a gear ----------
R("const TITLES={today:'Today',leads:'Leads',redesigns:'Redesigns',goals:'Goals',build:'Build queue',pipeline:'Pipeline',customers:'Customers',numbers:'Numbers',settings:'Settings'};", """const NAV=[['today','Today','home'],['pipeline','Pipeline','pipe'],['customers','Customers','cust'],['numbers','Numbers','chart']],TITLES={today:'Today',pipeline:'Pipeline',customers:'Customers',numbers:'Numbers',settings:'Settings'};
const OLDWAY={leads:'lead',build:'queued',redesigns:'review'};
function route(){const p=(location.hash||'').replace(/^#\\/?/,'').split('/').filter(Boolean);if(!p.length)return{mode:'app',screen:'today',id:null,sec:null};
 if(p[0]==='site')return{mode:'site',screen:'site',id:null,sec:p[1]||null};const r=p[0]==='app'?p.slice(1):p,a=r[0],b=r[1]||null,at=(screen,id,st)=>({mode:'app',screen,id:id||null,st:st||null,sec:null});
 if(a in OLDWAY)return at('pipeline',b,b?null:OLDWAY[a]);if(a==='goals'){ui.numV='goal';return at('numbers')}
 if(a==='pipeline')return b&&(b==='lost'||PLACES.slice(0,7).some(x=>x[0]===b))?at('pipeline',null,b):at('pipeline',b);
 return at(a==='deal'?'deal':TITLES[a]?a:'today',b)}
const badgeCount=k=>{const m=lineMap();return k==='pipeline'?m.review.length+m.ready.length+m.sent.length+m.engaged.length||'':k==='customers'?m.closed.length||'':''};""")
a = js.index(" const items=NAVG.map("); b = js.index(" const od=overdue()", a)
js = js[:a] + """ const items=`<div class="ng">${NAV.map(([k,t,i])=>`<a href="#/app/${k}" class="${scr===k?'on':''}" title="${t}">${ic(i)}<span class="tx">${t}</span><span class="cnt">${badgeCount(k)}</span>${rxNewBadge(k)}</a>`).join('')}</div>`;
 const tab=NAV.map(([k,t,i])=>`<a href="#/app/${k}" class="${scr===k?'on':''}"><span class="ib">${ic(i)}${rxNewBadge(k)}</span>${t}</a>`).join('');
""" + js[b:]
R("""aria-label="Follow-ups due">${ic('bell')}${od?`<i class="dot">${od}</i>`:''}</button></div>""", """aria-label="Alerts">${ic('bell')}${od?`<i class="dot">${od}</i>`:''}</button><a class="iconbtn${scr==='settings'?' here':''}" href="#/app/settings" aria-label="Settings" title="Settings">${ic('gear')}</a></div>""")
R("${ui.menu==='more'?menuPop():''}", ''); R("${esc(TITLES[scr]||'Deal')}", "${esc(TITLES[scr]||'Pipeline')}"); R('placeholder="Search leads, owners, cities"', 'placeholder="Search the pipeline"'); R('aria-label="Search leads"><kbd>', 'aria-label="Search the pipeline"><kbd>')
R("else if(id==='pq'){ui.pipeQ=t.value;ui.focus='pq';render()}else if(id==='gs'){ui.leadQ=t.value;if(route().screen!=='leads'){ui.focus='gs';location.hash='#/app/leads'}else{ui.focus='gs';render()}}", "else if(id==='gs'){ui.leadQ=t.value;ui.focus='gs';if(route().screen!=='pipeline'||route().id)location.hash='#/app/pipeline';else render()}")
R("if(r.screen==='pipeline'&&r.id&&D(r.id))ui.pipeStage=D(r.id).stage;", ''); R("  if(r.screen==='build'&&r.id&&D(r.id)&&D(r.id).stage==='build')ui.buildStep=D(r.id).step;\n", '')
R("{today:screenToday,leads:()=>screenLeads(r),build:()=>screenBuild(r),pipeline:()=>screenPipeline(r),customers:()=>screenCustomers(r),numbers:screenNumbers,settings:screenSettings,redesigns:screenRedesigns,goals:screenGoals}", "{today:screenToday,pipeline:()=>screenPipeline(r),customers:()=>screenCustomers(r),numbers:screenNumbers,settings:screenSettings}")
# ---------- actions ----------
R("openLead(d){go('#/app/leads/'+d.id)},closeLead(){go('#/app/leads')},", "openLead(d){go('#/app/pipeline/'+d.id)},closeLead(){go('#/app/pipeline')},")
R("leadSort(d){ui.leadSort=d.v;render()},leadF(d){ui.leadF=d.v;render()},leadG(d){ui.leadG=d.v;ui.leadF='all';ui.leadV=null;render()},leadV(d){ui.leadV=d.v||null;render()},\n", '\n')
R("tick(d,el){const x=D(d.id);x.checks=x.checks||{};x.checks[d.k]=el.checked;save();render()},", ''); R(" openLeadFromDeal(d){go('#/app/leads/'+d.id)},\n", '')
R("moveMenu(d){moveMenu(d.id)},moveTo(d){requestMove(d.id,d.s)},", "moveMenu(d){moveMenu(d.id)},")
a = js.index(" preview(d){const l=LMAP[d.id]"); b = js.index(" rail(){ui.rail", a); js = js[:a] + " preview(d){},\n" + js[b:]
a = js.index(" buildStep(d){"); b = js.index(" custF(d){", a); js = js[:a] + js[b:]
R(" autolink(d,el){const m=el.closest('.ov'),id=m.dataset.id,s=slug(LMAP[id].name)+'-'+d.v+'.builtfirst.example';$('#u'+d.v,m).value=s},\n", ''); R("delete ACT.autolink;\n", '')
a = js.index(" rdView(d){"); b = js.index(" goalType(d){", a); js = js[:a] + js[b:]
# ---------- the business page ----------
R("const back=d.stage==='build'?['#/app/build','Build queue']:['#/app/pipeline','Pipeline'];", "const back=['#/app/pipeline','Pipeline'];")
a = js.index(" ${d.vA&&d.vA.real?rxVersions(id):d.vA?`<div class=\"card pad sec\"><div class=\"sech\"><h3>Site versions</h3>"); b = js.index(" ${rxBuildCard(id)}", a); js = js[:a] + " ${lineVisit(id)}${d.vA?rxVersions(id):''}\n" + js[b:]
R("<h3>Why they are a target</h3><p>${esc(l.why||'')}</p>${l.angle", "<h3>${l.client?'About this client':'Why they are a target'}</h3><p>${esc(l.why||'Nothing noted yet.')}</p>${l.angle")
R("<h3 style=\"margin-top:14px\">How customers find them</h3><p>${esc(l.found||'Unknown')}</p></div></div>", "${l.found?`<h3 style=\"margin-top:14px\">How customers find them</h3><p>${esc(l.found)}</p>`:''}</div></div>")
R("<div><small>Score</small><span class=\"num\">${l.score}</span></div></div></div>\n <div class=\"dval\">", "${l.score?`<div><small>Score</small><span class=\"num\">${l.score}</span></div>`:''}</div></div>\n <div class=\"dval\">")
a = js.index(" ${!d||(d.stage==='build'&&d.step==='lead')?`<div class=\"sticky-act\">"); b = js.index(' <div class="pmv">', a)
js = js[:a] + """ <div class="sticky-act"><button class="btn lg fixed" data-place="queued" data-id="${l.id}">Add to the queue${ic('chevR')}</button><div class="why">Goes in for ${dLabel(qNextOpen())}. Pick a different day below.</div></div>
 ${leadQueueBox(l)}
""" + js[b:]
R("""${curPlace(l.id)==='lead'?`<button class="pmb" data-place="inbuild" data-id="${l.id}">Start building now</button>`:''}""", """${RXU.paused?'':`<button class="pmb" data-place="inbuild" data-id="${l.id}">Start the design now</button>`}""")
R("""${ic('chevL')} Leads</button><div class="eyebrow">""", """${ic('chevL')} Pipeline</button><div class="eyebrow">""")
R("function rxVersions(id){const d=S.deals[id],l=LMAP[id]", "function rxVersions(id){const d=D(id),l=LMAP[id]"); R("${pill('Ready','p-ok')}</div><div class=\"rxvg\">", "</div><div class=\"rxvg\">"); R('<h3>The new sites</h3>', "<h3>${d.vB?'The new sites':'The new site'}</h3>")
R("""<a class="rxvc" href="${esc(rxHref(x.url))}" target""", """<a class="rxvc" data-look="${esc(x.url)}" data-id="${id}" href="${esc(x.hand?x.url:rxHref(x.url))}" target""")
R("[['A',d.vA,b.a_pc],['B',d.vB,b.b_pc]].filter(x=>x[1]).map(([v,x,shot])=>", "[['A',d.vA,b.a_pc],['B',d.vB,b.b_pc]].filter(x=>x[1]).map(([v,x,sh])=>[v,x,sh||(v==='A'&&!d.vB?picOf(id):null)]).map(([v,x,shot])=>")
R("""alt="Version ${v} of the new site" loading="lazy">`:`<span class="rxvph">Version ${v}</span>`}<b>Version ${v}</b>""", """alt="${d.vB?`Version ${v} of the new site`:'The new site'}" loading="lazy">`:`<span class="rxvph">${d.vB?'Version '+v:'New site'}</span>`}<b>${d.vB?'Version '+v:'New site'}</b>""")
R("""<button class="btn out rxtb" data-rxtrace="${id}">Where this design came from</button></div>`""", """${d.vA&&d.vA.hand?'':`<button class="btn out rxtb" data-rxtrace="${id}">Where this design came from</button>`}</div>`""")
R("function rxBuildCard(id){const d=S.deals[id];if(!d||d.stage!=='build')return'';const j=rxJob(id),p=curPlace(id);if(d.vA&&d.vA.real&&p==='ready')return'';", "function rxBuildCard(id){const d=S.deals[id],j=rxJob(id),p=curPlace(id);if(!d||(p!=='queued'&&p!=='inbuild')||HAND.has(id))return'';")
R("""<div class="sech"><h3>Build</h3>${j?pill(j.status==='failed'?'Build failed':j.status==='published'?'Ready':j.status==='queued'?'Waiting':'Building',""", """<div class="sech"><h3>Design progress</h3>${RXU.paused&&!j?pill('Building is off','p-mut'):j?pill(j.status==='failed'?'Stopped':j.status==='published'?'Finished':j.status==='queued'?'Waiting':'Designing',""")
R("[['queued','Queued'],['reading','Reading'],['building','Building'],['checking','Checking'],['published','Live']]", "[['queued','Queued'],['reading','Studying'],['building','Designing'],['checking','Checking'],['published','Done']]")
R("(RXS&&RXS.qb[id]?'Asking the build system. It goes up as soon as this device is online.':'Not sent to the build system yet.'):'Add it to the queue and both versions are built on their own.'", "(RXU.paused?'It waits here until building is turned on.':RXS&&RXS.qb[id]?'Asking the builder. It goes up as soon as this device is online.':'Not sent to the builder yet.'):'Add it to the queue and it is designed on its own.'")
R('">Try the build again</button>`:!j&&', '">Try again</button>`:!RXU.paused&&!j&&'); R('">Start the build</button>`:\'\'}</div>`}', '">Start the design</button>`:\'\'}</div>`}')
R('This redesign was built before reports were kept, from the old styles that have since been removed. It gets a report when it is rebuilt from your picks.', 'This one has no report yet. It gets one when it is redesigned from your picks.')
R("return(d&&curPlace(id)!=='lead')?dealPage(id):leadPane(l)}", "return curPlace(id)!=='lead'?dealPage(id):leadPane(l)}")
# ---------- drag: every stage is a place to drop ----------
a = js.index("el.innerHTML=`<span>Drop on a day to queue it</span>"); b = js.index("document.body.appendChild(el)}", a)
js = js[:a] + """const m=lineMap();el.innerHTML=`<div class="ddr">${[...PLACES.slice(0,7),['lost','Lost']].map(([k,t])=>`<div class="dd" data-dropk="${k}"><b>${t}</b><small class="num">${fmtN(m[k].length)}</small></div>`).join('')}</div>${lead?`<div class="ddr">${qDays().map(iso=>`<div class="dd" data-dropday="${iso}"><b>${dLabel(iso,true)}</b><small class="num">${qCount(iso)}/${S.std.sites}</small></div>`).join('')}</div>`:''}`;""" + js[b:]
a = js.index(" const f=t.closest('[data-flow]');"); b = js.index(" if(t.closest('[data-xpclose]'))", a); js = js[:a] + js[b:]
a = js.index(" if(ui.xp&&!document.querySelector('.xp'))"); b = js.index("{const _render=render;render=function(){_render.apply(this,arguments);try{afterRender()}", a); js = js[:a] + "}\n" + js[b:]
# ---------- shared record keeps its own places ----------
R("return curPlace(id)+'|'+((S.q&&S.q[id])||'')", "return rxPlace(id)+'|'+((S.q&&S.q[id])||'')"); R("const prev=old.split('|')[0],now=curPlace(id)", "const prev=old.split('|')[0],now=rxPlace(id)")
R("if((now==='queued'||now==='inbuild')&&prev!==now&&!(prev==='queued'&&now==='inbuild'))", "if((now==='queued'||now==='inbuild')&&prev!==now&&!(prev==='queued'&&now==='inbuild')&&!HAND.has(id)&&!RXU.paused)")
R("for(const id in S.deals){const p=curPlace(id);if(p==='queued'", "for(const id in S.deals){const p=rxPlace(id);if(p==='queued'")
R("const d=S.deals[id];if(!d)continue;const p=curPlace(id);", "const d=S.deals[id];if(!d)continue;const p=rxPlace(id);if(j.status==='published'&&d.redoAt&&Date.parse(j.finished_at)<d.redoAt&&p!=='ready')continue;")
R("{style:'slate',url:u,site:s,real:true}", "{url:u,site:s,real:true}"); R("{style:'slate',url:j.link_a", "{url:j.link_a"); R("d.vB={style:'warm',url:j.link_b", "d.vB={url:j.link_b"); R("d.vB={style:'warm',real:true,", "if(d.stage==='build')d.okAt=null;d.vB={real:true,")
R("'The build system started building both versions'", "'The builder started the design'"); R("'One version built, checked and published. The other was held back'", "'Designed and checked. One version passed'"); R("'Both versions built, checked and published'", "'Both versions designed and checked'")
R("let j=await rxCall('settings',body);", "let j=await rxCall('settings',body);if(typeof j.builds_paused==='boolean'&&j.builds_paused!==RXU.paused){RXU.paused=j.builds_paused;rxSoftRender()}lineAuto();")
R("RXU.alerts=al.alerts;", "RXU.alerts=al.alerts;lineEngage();"); R(":d});FD.ok=true;", ":d});FD.ok=true;fdReg();")
a = js.index("let dragId=null;"); b = js.index("window.addEventListener('hashchange'", a); js = js[:a] + js[b:]
a = js.index("setInterval(()=>{if(!document.hidden&&/redesigns/"); b = js.index('\n', a); js = js[:a] + js[b+1:]
R("{const _rf=render;let was='';", "{const _rf=render;"); a = js.index("{const _rf=render;"); b = js.index("setTimeout(()=>fdPull(true),300)", a); js = js[:a] + js[b:]
R("function rxNewBadge(k){const n=k==='build'?Math.max(fdNew().length,0):rxNewCount(k);", "function rxNewBadge(k){const n=k==='pipeline'?lineMap().review.filter(lineFresh).length+rxNewCount(k):0;")
R("if(s&&(r.screen==='pipeline'||r.screen==='build')&&rxNewCount(r.screen))", "if(s&&r.screen==='pipeline'&&rxNewCount(r.screen))")
R("ACT.fdMore=function(){ui.fdAll=true;render()};\n", '')
a = js.index("window.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('[data-fd]')"); b = js.index('\n', a); js = js[:a] + js[b+1:]
a = js.index("{const _th=thumb;thumb="); b = js.index('\n', a); js = js[:a] + js[b+1:]
a = js.index("{const _sm=sendModal;sendModal="); b = js.index("{const _", a + 5) if False else js.index("\n\n", a); js = js[:a] + js[b:]
# ---------- counts from the one list ----------
R("const built=ds.filter(d=>d.builtAt||d.stage!=='build').length,sent=ds.filter(d=>d.sentAt).length,pending=ds.filter(d=>d.stage==='build'&&d.step==='ready').length;", "const built=builtIds().size,sent=ds.filter(d=>d.sentAt).length,pending=lineMap().ready.length;")
R("let q=0;for(const id in S.deals)if(curPlace(id)==='queued')q++;CORPUS.queued=q}", "CORPUS.queued=lineMap().queued.length}")
R("[['Built',fmtN(r.built)],['Sent',fmtN(r.sent)],['Awaiting delivery',fmtN(r.pending)]", "[['Designed',fmtN(r.built)],['Delivered',fmtN(r.sent)],['Ready to deliver',fmtN(r.pending)]")
R("${fmtN(C.queued)}</b><small>Ready to build<br><span>checked, waiting in Leads</span>", "${fmtN(C.queued)}</b><small>Queued<br><span>in line to be designed</span>"); R("r.sent?'Real progress':'Nothing sent yet'", "r.sent?'Real progress':'Nothing delivered yet'")
R("[['Built',built],['Sent',sent],['Reached',talked],['Offer',offers],['Closed',closed],['Live',live]]", "[['Designed',built],['Delivered',sent],['Reached',talked],['Offer',offers],['Customer',closed],['Live',live]]")
R("${c.followup} follow-ups · ${c.offer} offers", "${lineMap().engaged.length} engaged"); R("'Nothing built yet','Built, sent, contacted, offer, closed and live fill in as sites move through the pipeline.'", "'Nothing designed yet','Fills in as sites move through the pipeline.'")
R('<th class="right">Leads</th><th class="right">Sent</th><th class="right">Closed</th>', '<th class="right">Leads</th><th class="right">Delivered</th><th class="right">Sold</th>'); R('<th class="right">Sites sent</th>', '<th class="right">Delivered</th>')
R("<span>${w.sends} sent · ${w.closes} closed</span>", "<span>${w.sends} delivered · ${w.closes} sold</span>"); R("['Dated site',l=>l.sk==='ok','ok']", "['Dated site',l=>l.sk==='ok'||l.sk==='found','ok']")
R("""<div class="head"><div><div class="eyebrow">From first build to paid customer</div><h1>Numbers</h1></div><button class="btn ghost" data-act="go" data-h="#/app/settings">${ic('chart')} Edit the standard</button></div>""", ''); R('const k={none', 'const k={none', 0)
R("""<div class="head"><div><div class="eyebrow">Worked back from your goal</div><h1>Goals</h1></div><div class="seg" role="group" aria-label="Goal type">""", """<div class="head lhead"><p class="muted">Worked back from your goal.</p><div class="seg" role="group" aria-label="Goal type">""")
R("{k:'sites',label:'Sites sent'", "{k:'sites',label:'Delivered'")
R("function planHTML(pl){", "function planHTML(pl,full){"); R("""  <div class="mp-cal" data-mfcal>${cal}</div>
  <div class="mp-f"><span class="muted">Tap a target's date to set your own, or tap a day for your largest target.</span>""", """  ${full?`<div class="mp-cal" data-mfcal>${cal}</div>`:''}
  <div class="mp-f"><span class="muted">${full?'Tap a day to set the date for your largest target.':'Tap a date to set your own.'}</span>""")
R('<p class="sub" style="margin:-6px 0 14px">These drive Today, Goals and the forecast on Numbers.</p>', '<p class="sub" style="margin:-6px 0 14px">These drive Today and Numbers.</p>')
a = js.index(' <div class="card pad"><h3>The 5 locked styles</h3>'); b = js.index(' <div class="card pad"><h3>Data</h3>', a); js = js[:a] + js[b:]
R(""" <div class="setcol"><div class="card pad"><h3>Price rule</h3>""", """ <div class="setcol">${refsCard()}${runCard()}<div class="card pad"><h3>Price rule</h3>""")
stamp = time.strftime('%b %-d, %-I:%M %p', time.localtime(time.time())) if not os.environ.get('STAMP') else os.environ['STAMP']
R("""style="margin-top:12px">Clear local changes</button></div></div></div></div>`}""", """style="margin-top:12px">Clear local changes</button> <a class="btn ghost" style="margin-top:12px" href="#/site">Public website</a></div></div></div><p class="lver">${window.__RX_BUILD?'App build '+esc(window.__RX_BUILD)+' · ':''}Page updated """ + stamp + """</p></div>`}""")
R("""<div class="eyebrow">The standard, price rule and data</div>""", '')
R("sites:{t:'Sites sent a day'", "sites:{t:'Sites delivered a day'")
R("(tl.filter(e=>e.k==='call'||e.k==='text').slice(-1)[0]||{}).at||d.sentAt", "d.openedAt||(tl.filter(e=>e.k==='call'||e.k==='text').slice(-1)[0]||{}).at||d.sentAt")
R("${fmtN(CN.total)} businesses scored; ${fmtN(CN.embedded)} are loaded here. Lead moves", "${fmtN(CN.total)} businesses scored. Lead moves")
# ---------- put the new line in ----------
R("\nboot();try{rxStart()}", "\n" + open(os.path.join(H, 'line.js'), encoding='utf-8').read() + "\nboot();try{rxStart()}")
out = src[:i] + js + src[j:]; c = out.index('</style>'); out = out[:c] + open(os.path.join(H, 'line.css'), encoding='utf-8').read() + out[c:]
open(sys.argv[2], 'w', encoding='utf-8').write(out); open('/tmp/_new.js', 'w').write(js); print('written', len(out))
