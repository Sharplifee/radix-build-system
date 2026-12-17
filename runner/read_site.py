#!/usr/bin/env python3
"""Site reader + tool detector + fact sheet (jobs 5, 6, 7).
Opens a business's own website in a real browser, reads up to 8 pages, and saves one fact sheet:
text, headings, images, logo, colours, fonts, phones, emails, address, hours, social links and the tools the site runs on.
Screenshots go to the private radix-reads bucket. Everything is logged to radix_build_log.
Usage: read_site.py <lead_id> [<lead_id> ...]   Needs SUPABASE_URL and SUPABASE_SERVICE_KEY."""
import os,sys,re,json,time,urllib.request,urllib.parse,collections
from playwright.sync_api import sync_playwright
U=os.environ['SUPABASE_URL'].rstrip('/');K=os.environ['SUPABASE_SERVICE_KEY'];H={'apikey':K,'Authorization':'Bearer '+K}
def api(path,method='GET',body=None,headers=None,raw=None):
    d=raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r=urllib.request.urlopen(urllib.request.Request(U+path,data=d,method=method,headers={**H,'Content-Type':'application/json',**(headers or {})}),timeout=60)
    t=r.read();return json.loads(t) if t and t[:1] in b'[{' else None
def log(lead,step,ok,detail=None):
    try:api('/rest/v1/radix_build_log','POST',{'lead_id':lead,'job':'read','step':step,'ok':ok,'detail':detail or {}},{'Prefer':'return=minimal'})
    except Exception as e:print('log failed',e)
TOOLS={'square':r'squareup\.com|square\.site|squarecdn','vagaro':r'vagaro\.com','booksy':r'booksy\.com','calendly':r'calendly\.com','acuity':r'acuityscheduling\.com|as\.me','mindbody':r'mindbodyonline\.com|mindbody\.io','schedulicity':r'schedulicity\.com','glossgenius':r'glossgenius\.com','fresha':r'fresha\.com','styleseat':r'styleseat\.com','housecall pro':r'housecallpro\.com','jobber':r'getjobber\.com|jobber\.com','servicetitan':r'servicetitan\.com','toast':r'toasttab\.com','clover':r'clover\.com','doordash':r'doordash\.com','grubhub':r'grubhub\.com','ubereats':r'ubereats\.com','chownow':r'chownow\.com','opentable':r'opentable\.com','resy':r'resy\.com','shopify':r'cdn\.shopify\.com|myshopify\.com','woocommerce':r'woocommerce','stripe':r'js\.stripe\.com|buy\.stripe\.com','paypal':r'paypal\.com|paypalobjects','jotform':r'jotform\.com','typeform':r'typeform\.com','google forms':r'docs\.google\.com/forms','wufoo':r'wufoo\.com','mailchimp':r'mailchimp\.com|list-manage\.com','klaviyo':r'klaviyo\.com','constant contact':r'constantcontact\.com','google maps':r'google\.com/maps|maps\.googleapis\.com','youtube':r'youtube\.com/embed|youtube-nocookie','vimeo':r'player\.vimeo\.com','google analytics':r'googletagmanager\.com|google-analytics\.com','meta pixel':r'connect\.facebook\.net','tawk':r'tawk\.to','intercom':r'intercom\.io','podium':r'podium\.com','birdeye':r'birdeye\.com','demandforce':r'demandforce\.com','weave':r'getweave\.com','zocdoc':r'zocdoc\.com','nexhealth':r'nexhealth\.com','localmed':r'localmed\.com'}
PLATFORM={'wix':r'wixstatic\.com|wix\.com','squarespace':r'squarespace\.com|sqspcdn|squarespace-cdn','wordpress':r'wp-content|wp-includes','godaddy':r'godaddy\.com|secureserver\.net|wsimg\.com','weebly':r'weebly\.com|editmysite\.com','webflow':r'webflow\.(com|io)|website-files\.com','duda':r'dudaone|multiscreensite|dudamobile','shopify':r'cdn\.shopify\.com','google sites':r'sites\.google\.com','joomla':r'/media/jui/|joomla','drupal':r'drupal'}
SOCIAL={'facebook':r'facebook\.com/(?!sharer|share\.php|tr\b|plugins|dialog)','instagram':r'instagram\.com/(?!p/|explore)','tiktok':r'tiktok\.com/@','linkedin':r'linkedin\.com/(company|in)/','yelp':r'yelp\.com/biz','youtube':r'youtube\.com/(@|channel|c/|user/)','x':r'(twitter|x)\.com/(?!intent|share)','pinterest':r'pinterest\.com/','nextdoor':r'nextdoor\.com/','google listing':r'(g\.page|maps\.app\.goo\.gl|goo\.gl/maps|google\.com/maps/place)'}
WANT=['about','service','menu','pricing','price','contact','book','appointment','gallery','portfolio','team','staff','location','hours','faq','shop','product','review','testimonial']
JS_PAGE=r"""() => {
 const T=s=>(s||'').replace(/\s+/g,' ').trim();
 const vis=e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.display!=='none'};
 const uniq=a=>[...new Set(a)];
 const heads=[...document.querySelectorAll('h1,h2,h3')].filter(vis).map(e=>({l:e.tagName.toLowerCase(),t:T(e.innerText)})).filter(h=>h.t&&h.t.length<200).slice(0,60);
 const text=uniq([...document.querySelectorAll('p,li,blockquote,td,address,figcaption')].filter(vis).map(e=>T(e.innerText)).filter(t=>t.length>=30&&t.length<1500)).slice(0,120);
 const imgs=[...document.images].filter(i=>i.currentSrc||i.src).map(i=>({src:i.currentSrc||i.src,alt:T(i.alt),w:i.naturalWidth,h:i.naturalHeight,cls:(i.className||'')+' '+(i.id||''),inHeader:!!i.closest('header,nav,[class*=header],[class*=logo],[id*=logo]')})).filter(i=>!/^data:/.test(i.src)).slice(0,80);
 const bgs=uniq([...document.querySelectorAll('section,div,header')].slice(0,400).map(e=>{const m=/url\(["']?(.*?)["']?\)/.exec(getComputedStyle(e).backgroundImage||'');return m&&!/^data:/.test(m[1])?new URL(m[1],location.href).href:null}).filter(Boolean)).slice(0,12);
 const links=[...document.querySelectorAll('a[href]')].map(a=>({href:a.href,t:T(a.innerText).slice(0,60)})).filter(a=>/^(https?:|tel:|mailto:)/.test(a.href)).slice(0,400);
 const srcs=uniq([...document.querySelectorAll('script[src],iframe[src],link[href],form[action]')].map(e=>e.src||e.href||e.action).filter(Boolean)).slice(0,300);
 const col=(e,p)=>e?getComputedStyle(e)[p]:null;
 const btn=[...document.querySelectorAll('a,button')].filter(vis).filter(e=>{const s=getComputedStyle(e);return s.backgroundColor!=='rgba(0, 0, 0, 0)'&&parseFloat(s.paddingLeft)>=8}).slice(0,12);
 const css={bodyBg:col(document.body,'backgroundColor'),bodyColor:col(document.body,'color'),bodyFont:col(document.body,'fontFamily'),h1Font:col(document.querySelector('h1,h2'),'fontFamily'),h1Color:col(document.querySelector('h1,h2'),'color'),linkColor:col(document.querySelector('main a, p a, a'),'color'),headerBg:col(document.querySelector('header,nav,[class*=header]'),'backgroundColor'),buttons:btn.map(e=>({bg:getComputedStyle(e).backgroundColor,color:getComputedStyle(e).color,radius:getComputedStyle(e).borderRadius,t:T(e.innerText).slice(0,40)}))};
 const meta=n=>{const e=document.querySelector(`meta[name="${n}"],meta[property="${n}"]`);return e?T(e.content):null};
 const ld=[...document.querySelectorAll('script[type="application/ld+json"]')].map(s=>{try{return JSON.parse(s.textContent)}catch(e){return null}}).filter(Boolean).slice(0,8);
 const icon=(document.querySelector('link[rel~="icon"],link[rel="apple-touch-icon"]')||{}).href||null;
 return {url:location.href,title:T(document.title),desc:meta('description'),ogImage:meta('og:image'),ogSite:meta('og:site_name'),generator:meta('generator'),viewport:!!document.querySelector('meta[name=viewport]'),heads,text,imgs,bgs,links,srcs,css,ld,icon,bodyText:T(document.body.innerText).slice(0,20000),docH:document.documentElement.scrollHeight,nav:[...document.querySelectorAll('nav a, header a')].filter(vis).map(a=>T(a.innerText)).filter(t=>t&&t.length<30).slice(0,20)};
}"""
DAYS=r'(mon|tue|wed|thu|fri|sat|sun)[a-z]*'
def host(u):
    try:return urllib.parse.urlparse(u).netloc.lower().replace('www.','')
    except Exception:return ''
def walk_ld(o,out):
    if isinstance(o,list):
        for x in o:walk_ld(x,out)
    elif isinstance(o,dict):
        if any(k in o for k in ('telephone','address','openingHours','openingHoursSpecification','sameAs')):out.append(o)
        for v in o.values():
            if isinstance(v,(dict,list)):walk_ld(v,out)
def read(lead_id,pw):
    rows=api('/rest/v1/lead_engine_leads?select=id,name,niche,city,address,phone,website,social,profile&id=eq.'+urllib.parse.quote(lead_id))
    if not rows:log(lead_id,'lookup',False,{'error':'lead not found'});print(lead_id,'not found');return
    L=rows[0];site=(L.get('website') or '').strip();t0=time.time()
    base={'lead':{k:L.get(k) for k in ('id','name','niche','city','address','phone','website')},'known_social':L.get('social')}
    if not site.startswith('http') or re.search(r'facebook\.com|instagram\.com|linktr\.ee',site,re.I):
        api('/rest/v1/radix_fact_sheets?on_conflict=lead_id','POST',{'lead_id':lead_id,'source_url':site or None,'status':'no_own_site','pages':0,'facts':base},{'Prefer':'resolution=merge-duplicates,return=minimal'})
        log(lead_id,'done',True,{'status':'no_own_site'});print(lead_id,'no own site');return
    log(lead_id,'start',True,{'url':site})
    b=pw.chromium.launch();pages=[];shots={}
    try:
        cx=b.new_context(viewport={'width':1366,'height':900},user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',ignore_https_errors=True)
        p=cx.new_page();p.set_default_timeout(25000)
        def grab(u):
            p.goto(u,wait_until='domcontentloaded');p.wait_for_timeout(1800)
            try:p.evaluate('()=>window.scrollTo(0,document.body.scrollHeight)');p.wait_for_timeout(500);p.evaluate('()=>window.scrollTo(0,0)');p.wait_for_timeout(200)
            except Exception:pass
            return p.evaluate(JS_PAGE)
        home=grab(site);pages.append(home);h0=host(home['url'])
        try:shots['desktop']=p.screenshot(type='jpeg',quality=70)
        except Exception:pass
        seen={home['url'].split('#')[0].rstrip('/')};cand=[]
        for a in home['links']:
            u=a['href'].split('#')[0].rstrip('/')
            if not u.startswith('http') or host(u)!=h0 or u in seen or re.search(r'\.(pdf|jpg|jpeg|png|gif|zip|mp4)(\?|$)',u,re.I):continue
            s=(u+' '+a['t']).lower();score=max([len(WANT)-i for i,w in enumerate(WANT) if w in s] or [0])
            seen.add(u);cand.append((score,u))
        for _,u in sorted(cand,key=lambda x:-x[0])[:7]:
            try:pages.append(grab(u))
            except Exception as e:log(lead_id,'page_failed',False,{'url':u,'error':str(e)[:160]})
        try:
            ph=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True,user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',ignore_https_errors=True)
            q=ph.new_page();q.set_default_timeout(25000);q.goto(site,wait_until='domcontentloaded');q.wait_for_timeout(1800);shots['phone']=q.screenshot(type='jpeg',quality=70)
            base['phone_sideways_scroll']=q.evaluate('()=>document.documentElement.scrollWidth>document.documentElement.clientWidth+2')
        except Exception as e:log(lead_id,'phone_shot_failed',False,{'error':str(e)[:160]})
    except Exception as e:
        b.close();api('/rest/v1/radix_fact_sheets?on_conflict=lead_id','POST',{'lead_id':lead_id,'source_url':site,'status':'failed','pages':len(pages),'facts':{**base,'error':str(e)[:300]}},{'Prefer':'resolution=merge-duplicates,return=minimal'})
        log(lead_id,'done',False,{'status':'failed','error':str(e)[:300]});print(lead_id,'FAILED',str(e)[:120]);return
    b.close()
    alltext=' \n '.join(pg['bodyText'] for pg in pages);allsrc=' '.join(s for pg in pages for s in pg['srcs'])+' '+' '.join(a['href'] for pg in pages for a in pg['links'])
    phones=collections.Counter(re.sub(r'\D','',m)[-10:] for m in re.findall(r'(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}',alltext));phones.update(re.sub(r'\D','',a['href'])[-10:] for pg in pages for a in pg['links'] if a['href'].startswith('tel:'))
    emails=collections.Counter(e.lower() for e in re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+',alltext) if not re.search(r'\.(png|jpg|gif|svg|webp)$|sentry|wixpress|example\.',e,re.I));emails.update(a['href'][7:].split('?')[0].lower() for pg in pages for a in pg['links'] if a['href'].startswith('mailto:'))
    hours=[];
    for pg in pages:
        for m in re.finditer(r'((?:'+DAYS+r')(?:\s*(?:-|–|to|through|&|,)\s*'+DAYS+r')?\s*:?\s*(?:closed|by appointment|\d{1,2}(?::\d{2})?\s*(?:am|pm)?\s*(?:-|–|to)\s*\d{1,2}(?::\d{2})?\s*(?:am|pm)?))',pg['bodyText'],re.I):
            s=re.sub(r'\s+',' ',m.group(1)).strip()
            if s.lower() not in [x.lower() for x in hours]:hours.append(s)
    ld=[];[walk_ld(pg['ld'],ld) for pg in pages]
    social={}
    for pg in pages:
        for a in pg['links']:
            for k,rx in SOCIAL.items():
                if k not in social and re.search(rx,a['href'],re.I):social[k]=a['href']
    tools={};
    for k,rx in TOOLS.items():
        m=re.search(rx,allsrc,re.I)
        if m:
            hit=[a for pg in pages for a in pg['links'] if re.search(rx,a['href'],re.I)]
            tools[k]={'links':sorted({a['href'] for a in hit})[:5],'labels':sorted({a['t'] for a in hit if a['t']})[:5]}
    platform=[k for k,rx in PLATFORM.items() if re.search(rx,allsrc+' '+(home.get('generator') or ''),re.I)]
    imgs={}
    for pg in pages:
        for i in pg['imgs']:
            if i['src'] not in imgs and (i['w'] or 0)>=120:imgs[i['src']]=i
    logo=next((i['src'] for i in home['imgs'] if re.search('logo',(i['src']+' '+i['alt']+' '+i['cls']),re.I)),None) or next((i['src'] for i in home['imgs'] if i['inHeader']),None)
    years=[int(y) for y in re.findall(r'(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})',alltext,re.I)]
    facts={**base,'read_seconds':round(time.time()-t0,1),'final_url':home['url'],'title':home['title'],'description':home['desc'],'site_name':home['ogSite'],'nav':home['nav'],'platform':platform,'generator':home['generator'],'has_phone_layout_tag':home['viewport'],'copyright_year':max(years) if years else None,
      'logo':logo,'icon':home['icon'],'og_image':home['ogImage'],'brand':home['css'],
      'phones':[p for p,_ in phones.most_common(4) if len(p)==10],'emails':[e for e,_ in emails.most_common(4)],'hours_found':hours[:14],'structured_data':ld[:4],'social':social,'tools':tools,
      'pages':[{'url':pg['url'],'title':pg['title'],'headings':pg['heads'],'text':pg['text'][:60]} for pg in pages],
      'images':sorted(imgs.values(),key=lambda i:-(i['w'] or 0)*(i['h'] or 0))[:40],'background_images':sorted({b for pg in pages for b in pg['bgs']})[:12],'shots':{}}
    for k,img in shots.items():
        path=f'{lead_id}/home-{k}.jpg'
        try:api('/storage/v1/object/radix-reads/'+urllib.parse.quote(path),'POST',raw=img,headers={'Content-Type':'image/jpeg','x-upsert':'true'});facts['shots'][k]=path
        except Exception as e:log(lead_id,'shot_upload_failed',False,{'error':str(e)[:160]})
    api('/rest/v1/radix_fact_sheets?on_conflict=lead_id','POST',{'lead_id':lead_id,'source_url':site,'status':'ok','pages':len(pages),'facts':facts},{'Prefer':'resolution=merge-duplicates,return=minimal'})
    summary={'status':'ok','pages':len(pages),'text_blocks':sum(len(pg['text']) for pg in pages),'images':len(facts['images']),'logo':bool(logo),'phones':len(facts['phones']),'emails':len(facts['emails']),'hours':len(hours),'social':sorted(social),'tools':sorted(tools),'platform':platform,'seconds':facts['read_seconds']}
    log(lead_id,'done',True,summary);print(lead_id,L.get('name'),json.dumps(summary))
if __name__=='__main__':
    with sync_playwright() as pw:
        for lid in sys.argv[1:]:
            try:read(lid,pw)
            except Exception as e:log(lid,'crash',False,{'error':str(e)[:300]});print(lid,'CRASH',str(e)[:200])
