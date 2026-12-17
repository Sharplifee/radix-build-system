/* Radix tracker v1 (Dec 17 2026). First-party, inlined into every built site.
   Records opens, time, device, scrolling, pointer movement, taps and section dwell.
   Never reads what anyone types. Sends to the radix-track intake only.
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
  /* visible notice if the page does not carry its own */
  function notice() { if (d.querySelector('[data-rx-notice]') || !d.body) return; var n = d.createElement('div'); n.setAttribute('data-rx-notice', ''); n.style.cssText = 'font:12px/1.4 system-ui,sans-serif;opacity:.7;text-align:center;padding:10px 12px'; n.textContent = 'This preview measures how the page is used (views, scrolling and taps) to improve the design. Nothing typed is recorded.'; d.body.appendChild(n); }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', notice); else notice();
})();
