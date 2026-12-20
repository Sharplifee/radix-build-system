/* Radix tracker v2 (Dec 20 2026). First-party, inlined into every built site.
   Records opens, time, device, scrolling, pointer movement, taps and section dwell.
   Never reads what anyone types. Sends to the radix-track intake only.
   Shows a short disclosure bar once per device (data-rx-disclosure), with a link to /privacy
   and an OK button. It never blocks the page. A small "How this preview is measured" link stays in the footer.
   Config: <script data-site="lead-id--a"> or window.RADIX_TRACK={site:'...'} before this script. */
(function () {
  'use strict';
  if (window.__rxTrack) return; window.__rxTrack = 1;
  var EP = 'https://lbvaosyfikkpvcwksiph.supabase.co/functions/v1/radix-track';
  var cfg = window.RADIX_TRACK || {}, sc = document.currentScript;
  var site = cfg.site || (sc && sc.getAttribute('data-site')) || (location.hostname + location.pathname).replace(/\/$/, '');
  var d = document, de = d.documentElement, w = window, t0 = Date.now();
  function rid() { return (Date.now().toString(36) + Math.random().toString(36).slice(2, 10)); }
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  var visitor = ls('rx_v') || rid(); ls('rx_v', visitor);
  var session = rid();
  var tag = null;
  try { tag = new URLSearchParams(location.search).get('r'); } catch (e) {}
  if (tag) ls('rx_t_' + site, tag); else tag = ls('rx_t_' + site);
  var visits = (parseInt(ls('rx_n_' + site) || '0', 10) || 0) + 1; ls('rx_n_' + site, String(visits));
  var touch = ('ontouchstart' in w) || (navigator.maxTouchPoints > 0);
  function vw() { return w.innerWidth || de.clientWidth || 0; }
  function vh() { return w.innerHeight || de.clientHeight || 0; }
  function docH() { return Math.max(d.body ? d.body.scrollHeight : 0, de.scrollHeight, 1); }
  function device() { var x = vw(); return touch && x < 768 ? 'phone' : touch && x < 1100 ? 'tablet' : 'desktop'; }
  function theme() { return de.getAttribute('data-theme') || (w.matchMedia && w.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
  var q = [];
  function ev(k, data) { q.push({ k: k, t: Date.now() - t0, d: data || {} }); if (q.length >= 120) flush(); }
  function payload(batch) {
    return JSON.stringify({ site: site, tag: tag, visitor: visitor, session: session, device: device(), vw: vw(), vh: vh(), ua: navigator.userAgent, ref: d.referrer || '', events: batch });
  }
  function flush(last) {
    if (!q.length) return;
    var body = payload(q.splice(0, q.length));
    try {
      if (last && navigator.sendBeacon && navigator.sendBeacon(EP, body)) return;
      fetch(EP, { method: 'POST', body: body, keepalive: true, headers: { 'content-type': 'text/plain' } }).catch(function () {});
    } catch (e) {}
  }
  /* which section a point or element belongs to */
  function secOf(el) {
    while (el && el !== d.body && el.nodeType === 1) {
      if (el.getAttribute('data-sec')) return el.getAttribute('data-sec');
      if (/^(SECTION|HEADER|FOOTER|NAV)$/.test(el.tagName)) return el.id || el.tagName.toLowerCase();
      el = el.parentNode;
    }
    return null;
  }
  function desc(el) {
    if (!el || el.nodeType !== 1) return {};
    var a = el.closest ? (el.closest('a,button,[data-track],[role=button]') || el) : el;
    var o = { tag: a.tagName.toLowerCase() };
    if (a.id) o.id = a.id.slice(0, 40);
    if (a.getAttribute('data-track')) o.name = a.getAttribute('data-track').slice(0, 40);
    var form = /^(INPUT|TEXTAREA|SELECT|OPTION)$/.test(a.tagName) || a.isContentEditable;
    if (form) { o.field = (a.getAttribute('name') || a.getAttribute('type') || a.tagName).slice(0, 30).toLowerCase(); }
    else {
      var tx = (a.innerText || a.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim(); if (tx) o.text = tx.slice(0, 40);
      var href = a.getAttribute && a.getAttribute('href');
      if (href) o.href = /^tel:/i.test(href) ? 'tel:' : /^mailto:/i.test(href) ? 'mailto:' : href.slice(0, 120);
    }
    return o;
  }

  /* disclosure: one short line, once per device, never blocks the page */
  var PRIV = 'https://radix-sites.vercel.app/privacy';
  function disclose() {
    if (!d.body || d.querySelector('[data-rx-disclosure]')) return;
    var dark = theme() === 'dark';
    var fg = dark ? '#e8e8ea' : '#1b1b1f', bg = dark ? 'rgba(28,28,32,.96)' : 'rgba(255,255,255,.97)', ln = dark ? 'rgba(255,255,255,.14)' : 'rgba(0,0,0,.12)';
    var foot = d.querySelector('footer,[data-sec=footer]');
    if (foot && !foot.querySelector('[data-rx-privacy]')) {
      var a = d.createElement('a'); a.setAttribute('data-rx-privacy', ''); a.href = PRIV; a.target = '_blank'; a.rel = 'noopener';
      a.textContent = 'How this preview is measured'; a.style.cssText = 'display:block;margin-top:6px;font-size:12px;opacity:.7;color:inherit';
      var line = [].slice.call(foot.querySelectorAll('*')).filter(function (e) { return !e.children.length && /Site preview by/.test(e.textContent || ''); })[0];
      (line && line.parentNode ? line.parentNode : foot).appendChild(a);
    }
    if (ls('rx_ok')) return;
    var b = d.createElement('div'); b.setAttribute('data-rx-disclosure', ''); b.setAttribute('role', 'note');
    b.style.cssText = 'position:fixed;left:12px;right:12px;bottom:12px;z-index:2147483000;max-width:560px;margin:0 auto;display:flex;gap:12px;align-items:center;padding:10px 12px 10px 14px;border-radius:12px;font:13px/1.4 system-ui,-apple-system,Segoe UI,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.18);color:' + fg + ';background:' + bg + ';border:1px solid ' + ln;
    var p = d.createElement('span'); p.style.flex = '1';
    p.appendChild(d.createTextNode('This preview was made for your business. We measure how it is viewed (opens, device, scrolling and taps) to tailor it. Nothing you type is recorded. '));
    var m = d.createElement('a'); m.href = PRIV; m.target = '_blank'; m.rel = 'noopener'; m.textContent = 'Details'; m.style.color = 'inherit'; p.appendChild(m);
    var ok = d.createElement('button'); ok.type = 'button'; ok.textContent = 'OK'; ok.setAttribute('data-rx-ok', '');
    ok.style.cssText = 'flex:none;min-height:36px;padding:0 14px;border-radius:9px;border:1px solid ' + ln + ';background:transparent;color:inherit;font:inherit;font-weight:600;cursor:pointer';
    ok.addEventListener('click', function (e) { e.stopPropagation(); ls('rx_ok', '1'); ev('disclosure_ok', {}); if (b.parentNode) b.parentNode.removeChild(b); });
    b.appendChild(p); b.appendChild(ok); d.body.appendChild(b);
    ev('disclosure_shown', {});
  }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', disclose); else disclose();
  /* open */
  ev('open', { path: location.pathname, title: (d.title || '').slice(0, 80), visit: visits, lang: navigator.language || '', tz: (function () { try { return Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (e) { return ''; } })(), sw: screen.width, sh: screen.height, dpr: w.devicePixelRatio || 1, touch: touch, theme: theme(), doc_h: docH(), auto: !!navigator.webdriver });
  /* active time and scroll depth */
  var activeMs = 0, lastTick = Date.now(), visible = !d.hidden, maxDepth = 0, lastScrollSent = 0, lastY = -1;
  function tick() { var n = Date.now(); if (visible) activeMs += n - lastTick; lastTick = n; }
  function depth() { var p = Math.min(100, Math.round(((w.scrollY || de.scrollTop || 0) + vh()) / docH() * 100)); if (p > maxDepth) maxDepth = p; return p; }
  w.addEventListener('scroll', function () {
    var n = Date.now(), y = Math.round(w.scrollY || de.scrollTop || 0); depth();
    if (n - lastScrollSent > 500 && y !== lastY) { lastScrollSent = n; lastY = y; ev('scroll', { y: y, pct: Math.min(100, Math.round((y + vh()) / docH() * 100)), depth: maxDepth }); }
  }, { passive: true });
  /* section dwell */
  var secMs = {}, secOn = {}, secEls = [].slice.call(d.querySelectorAll('[data-sec],section,header,footer'));
  if ('IntersectionObserver' in w && secEls.length) {
    var io = new IntersectionObserver(function (es) {
      var n = Date.now();
      es.forEach(function (e) { var name = secOf(e.target); if (!name) return; if (e.isIntersecting && e.intersectionRatio >= 0.4) { if (!secOn[name]) secOn[name] = n; } else if (secOn[name]) { secMs[name] = (secMs[name] || 0) + (n - secOn[name]); secOn[name] = 0; } });
    }, { threshold: [0, 0.4, 0.8] });
    secEls.forEach(function (el) { io.observe(el); });
  }
  function secSnap() { var n = Date.now(), o = {}, k; for (k in secOn) if (secOn[k] && visible) { secMs[k] = (secMs[k] || 0) + (n - secOn[k]); secOn[k] = n; } for (k in secMs) o[k] = Math.round(secMs[k] / 100) / 10; return o; }
  function beat(kind) { tick(); depth(); ev(kind || 'beat', { active_s: Math.round(activeMs / 1000), depth: maxDepth, doc_h: docH(), secs: secSnap(), theme: theme() }); }
  /* pointer movement (mouse only), sampled */
  var pts = [], lastMove = 0;
  w.addEventListener('pointermove', function (e) {
    if (e.pointerType && e.pointerType !== 'mouse') return;
    var n = Date.now(); if (n - lastMove < 250) return; lastMove = n;
    pts.push([n - t0, Math.round(e.clientX / Math.max(vw(), 1) * 1000), Math.round(e.clientY + (w.scrollY || 0))]);
    if (pts.length >= 60) { ev('move', { pts: pts.splice(0, pts.length) }); }
  }, { passive: true });
  /* taps and clicks */
  d.addEventListener('click', function (e) {
    var o = desc(e.target); o.xp = Math.round(e.clientX / Math.max(vw(), 1) * 1000); o.y = Math.round(e.clientY + (w.scrollY || 0)); o.sec = secOf(e.target); o.pt = e.pointerType || (touch ? 'touch' : 'mouse');
    ev('tap', o);
  }, true);
  /* form fields: which one was touched, never the value */
  d.addEventListener('focusin', function (e) { var el = e.target; if (el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) ev('field', { field: (el.getAttribute('name') || el.getAttribute('type') || el.tagName).slice(0, 30).toLowerCase(), sec: secOf(el) }); });
  /* theme switch */
  if ('MutationObserver' in w) new MutationObserver(function () { ev('theme', { theme: theme() }); }).observe(de, { attributes: true, attributeFilter: ['data-theme'] });
  /* lifecycle */
  d.addEventListener('visibilitychange', function () { tick(); visible = !d.hidden; if (!visible) { if (pts.length) ev('move', { pts: pts.splice(0, pts.length) }); beat('beat'); flush(true); } });
  w.addEventListener('pagehide', function () { if (pts.length) ev('move', { pts: pts.splice(0, pts.length) }); beat('leave'); flush(true); });
  setInterval(function () { if (visible) { if (pts.length) ev('move', { pts: pts.splice(0, pts.length) }); beat('beat'); } flush(); }, 10000);
  setTimeout(function () { flush(); }, 1200);
})();
