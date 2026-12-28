/* Job 6 checker: everything read from inside the built page. Called as page.evaluate(PROBE, mode).
   mode 'layout'  -> sideways scroll, too-wide elements, cut-off text, overlapping text
   mode 'contrast'-> text that is hard to read against what is behind it
   mode 'content' -> text, links, pictures, sections, tracker, footer, notices
   mode 'sig'     -> a short style signature used to tell version a from b */
(mode) => {
  const W = window, D = document, de = D.documentElement;
  const vw = de.clientWidth || W.innerWidth;
  const cs = e => getComputedStyle(e);
  const T = s => (s || '').replace(/\s+/g, ' ').trim();
  const vis = e => {
    if (!e || !e.getBoundingClientRect) return false;
    const r = e.getBoundingClientRect(), s = cs(e);
    if (r.width < 1 || r.height < 1 || s.visibility === 'hidden' || s.display === 'none') return false;
    for (let p = e; p && p !== D.body; p = p.parentElement) { const q = cs(p); if (parseFloat(q.opacity) === 0 || q.display === 'none') return false; }
    return true;
  };
  const path = e => {
    const out = [];
    for (let p = e; p && p.nodeType === 1 && out.length < 4; p = p.parentElement) {
      let s = p.tagName.toLowerCase();
      if (p.id) { s += '#' + p.id; out.unshift(s); break; }
      const c = (typeof p.className === 'string' ? p.className : '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
      if (c.length) s += '.' + c.join('.');
      const sec = p.getAttribute && p.getAttribute('data-sec'); if (sec) s += `[data-sec=${sec}]`;
      out.unshift(s);
    }
    return out.join(' > ');
  };
  const fixedish = e => { for (let p = e; p && p !== D.body; p = p.parentElement) { const q = cs(p).position; if (q === 'fixed' || q === 'sticky') return true; } return false; };
  const ownText = e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
  const hush = e => { for (let p = e; p && p !== D.body; p = p.parentElement) { const s = cs(p); if (s.clipPath === 'inset(50%)' || s.clipPath === 'inset(100%)' || /rect\((0px|1px)/.test(s.clip) || (p.clientWidth <= 2 && p.clientHeight <= 2 && s.overflow !== 'visible')) return true; } return false; };      // words meant only for screen readers
  const textLeaves = () => [...D.body.querySelectorAll('*')].filter(e => !hush(e) && !/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|SVG|PATH)$/i.test(e.tagName) && ownText(e).length > 0 && vis(e));

  if (mode === 'layout') {
    const sideways = Math.max(de.scrollWidth, D.body.scrollWidth) - vw;
    const wide = [], cut = [], over = [];
    const clipped = e => {
      for (let p = e.parentElement; p && p !== D.body && p !== de; p = p.parentElement) {
        const ox = cs(p).overflowX;
        if (ox === 'hidden' || ox === 'clip' || ox === 'auto' || ox === 'scroll') { const r = p.getBoundingClientRect(); if (r.left >= -1 && r.right <= vw + 1) return true; }
      }
      return false;
    };
    for (const e of D.body.querySelectorAll('*')) {
      if (wide.length >= 8) break;
      if (/^(SCRIPT|STYLE|NOSCRIPT)$/.test(e.tagName) || !vis(e)) continue;
      const r = e.getBoundingClientRect();
      if ((r.right > vw + 1 || r.left < -1) && r.right > 0 && r.width > 0 && !clipped(e)) wide.push({ el: path(e), left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width) });
    }
    const leaves = textLeaves();
    for (const e of leaves) {
      if (cut.length >= 8) break;
      const s = cs(e);
      const hx = (s.overflowX === 'hidden' || s.overflowX === 'clip') && e.scrollWidth > e.clientWidth + 2;
      const hy = (s.overflowY === 'hidden' || s.overflowY === 'clip') && e.scrollHeight > e.clientHeight + 2 && e.clientHeight > 0;
      const lc = parseInt(s.webkitLineClamp || '0', 10) > 0;
      if ((hx || hy) && !lc) cut.push({ el: path(e), text: T(e.innerText).slice(0, 60) });
    }
    const boxes = [];
    for (const e of leaves) {
      if (fixedish(e)) continue;
      for (const n of e.childNodes) {
        if (n.nodeType !== 3 || !n.textContent.trim()) continue;
        const rg = D.createRange(); rg.selectNodeContents(n); const q = rg.getBoundingClientRect();
        // some display fonts have a box much taller than their letters: measure the letters, not the box
        const line = (rg.getClientRects()[0] || q).height, fs_ = parseFloat(cs(e).fontSize) || line, pad = Math.max(0, (line - fs_) / 2) + (fs_ >= 40 ? fs_ * .13 : 0);      // big lettering is set tight on purpose: its letters fill about three quarters of the size
        for (const l of [...rg.getClientRects()].slice(0, 14)) {      // line by line: a phrase in another style inside a sentence is not lying on top of it
          const r = { left: l.left, right: l.right, top: l.top + pad, bottom: l.bottom - pad, width: l.width, height: l.height - 2 * pad };
          if (r.width > 1 && r.height > 1) boxes.push({ e, r, big: fs_ >= 40, t: n.textContent.trim().slice(0, 40) });
        }
      }
    }
    for (let i = 0; i < boxes.length && over.length < 8; i++) for (let j = i + 1; j < boxes.length && over.length < 8; j++) {
      const a = boxes[i], b = boxes[j]; if (a.e === b.e || (a.big && b.big)) continue;      // big lettering stacked on big lettering is composition: the art director judges it
      const w = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left), h = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (w > 3 && h > 3) over.push({ a: a.t, b: b.t, el: path(a.e) });
    }
    return { vw, sideways, wide, cut, over, docH: de.scrollHeight };
  }

  if (mode === 'contrast') {
    const rgba = c => { const m = /rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:[, /]+([\d.]+))?/.exec(c || ''); return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null; };
    const over_ = (top, bot) => { const a = top[3]; return [top[0] * a + bot[0] * (1 - a), top[1] * a + bot[1] * (1 - a), top[2] * a + bot[2] * (1 - a), 1]; };
    const bgOf = e => {
      const layers = [];
      for (let p = e; p; p = p.parentElement) {
        const s = cs(p);
        if (s.backgroundImage && s.backgroundImage !== 'none' && !/gradient/.test(s.backgroundImage)) return null; // picture behind: can't judge here, the look check covers it
        const c = rgba(s.backgroundColor); if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
      }
      let out = [255, 255, 255, 1];
      if (!layers.length || layers[layers.length - 1][3] < 1) out = rgba(cs(de).backgroundColor) && rgba(cs(de).backgroundColor)[3] > 0 ? rgba(cs(de).backgroundColor) : [255, 255, 255, 1];
      for (let i = layers.length - 1; i >= 0; i--) out = over_(layers[i], out);
      return out;
    };
    const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
    // Layered pages: the color behind the words can belong to a neighbor underneath, not to a parent. Look straight through the page at the words' own spot.
    const ratioBehind = (e, color) => {
      e.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
      const q = e.getBoundingClientRect(), stack = D.elementsFromPoint(q.left + q.width / 2, q.top + q.height / 2), at = stack.indexOf(e); if (at < 0) return 0;
      const layers = [];
      for (const p of stack.slice(at)) {
        const s = cs(p);
        if (/^(img|picture|video|canvas)$/i.test(p.tagName) || p.ownerSVGElement || (s.backgroundImage !== 'none' && !/gradient/.test(s.backgroundImage))) return 99;      // over a picture or drawing: the look check judges it
        const c = rgba(s.backgroundColor); if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
      }
      if (!layers.length) return 0;
      let out = [255, 255, 255, 1]; for (let i = layers.length - 1; i >= 0; i--) out = over_(layers[i], out);
      const fg = rgba(color); return fg ? ratio(over_(fg, out), out) : 0;
    };
    let total = 0; const bad = [];
    for (const e of textLeaves()) {
      const bg = bgOf(e); if (!bg) continue;
      let fg = rgba(cs(e).color); if (!fg) continue; fg = over_(fg, bg);
      const s = cs(e), size = parseFloat(s.fontSize), wt = parseInt(s.fontWeight, 10) || 400;
      const need = (size >= 24 || (size >= 18.6 && wt >= 700)) ? 3 : 4.5;
      const r = ratio(fg, bg); total++;
      if (/^0?\d$/.test(ownText(e)) || !/[\p{L}\p{N}]/u.test(ownText(e))) continue;      // 01, 02: faint section numbering is decoration
      if (r < need && !(ratioBehind(e, cs(e).color) >= need)) bad.push({ el: path(e), text: ownText(e).slice(0, 40), ratio: Math.round(r * 100) / 100, need });
    }
    return { theme: de.getAttribute('data-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'), bodyBg: cs(D.body).backgroundColor, total, bad: bad.sort((a, b) => a.ratio - b.ratio).slice(0, 12), badCount: bad.length };
  }

  if (mode === 'content') {
    const RX = e => e.closest('[data-rx-disclosure],[data-rx-privacy]');
    const links = [...D.querySelectorAll('a')].filter(a => !RX(a)).map(a => {
      const s = cs(a);
      return { href: a.getAttribute('href'), abs: a.href, text: T(a.innerText).slice(0, 80), track: a.getAttribute('data-track'), vis: vis(a),
        btn: (s.backgroundColor !== 'rgba(0, 0, 0, 0)' && s.backgroundColor !== 'transparent' && parseFloat(s.paddingLeft) >= 8) || /\bbtn|button|cta\b/i.test(a.className || ''), el: path(a) };
    });
    const buttons = [...D.querySelectorAll('button,[role=button],input[type=submit],input[type=button]')].filter(b => !RX(b)).map(b => ({ id: b.id, track: b.getAttribute('data-track'), text: T(b.innerText || b.value).slice(0, 60), vis: vis(b), el: path(b) }));
    const imgs = [...D.images].map(i => { const r = i.getBoundingClientRect(); return {
      src: i.currentSrc || i.src, orig: i.getAttribute('data-orig'), alt: i.alt || '', cls: (i.className || '') + ' ' + (i.id || ''), complete: i.complete, nw: i.naturalWidth, nh: i.naturalHeight,
      rw: Math.round(r.width), rh: Math.round(r.height), vis: vis(i), inHeader: !!i.closest('header,nav,[data-sec=header],[class*=logo],[id*=logo]'), el: path(i), fit: cs(i).objectFit }; });
    const secs = [...D.querySelectorAll('[data-sec]')].map(s => ({ name: s.getAttribute('data-sec'), tag: s.tagName.toLowerCase(), textLen: T(s.innerText).length, imgs: s.querySelectorAll('img,svg,video,iframe').length, vis: vis(s) }));
    const untagged = [...D.querySelectorAll('section,header,footer')].filter(s => !s.hasAttribute('data-sec') && !s.closest('[data-sec]') && vis(s)).map(path).slice(0, 8);
    const scripts = [...D.querySelectorAll('script')].map(s => ({ site: s.getAttribute('data-site'), len: (s.textContent || '').length, hasEndpoint: /functions\/v1\/radix-track/.test(s.textContent || ''), isTracker: /__rxTrack/.test(s.textContent || '') }));
    const ids = [...D.querySelectorAll('[id]')].map(e => e.id);
    const footer = D.querySelector('footer,[data-sec=footer]');
    const noticeEls = [...D.querySelectorAll('*')].filter(e => {
      const a = ((e.id || '') + ' ' + (typeof e.className === 'string' ? e.className : '') + ' ' + [...e.attributes].map(x => x.name).join(' ')).toLowerCase();
      if (e.closest('[data-rx-disclosure],[data-rx-privacy]')) return false;
      return /data-rx-notice|\bcookie|consent|gdpr|ccpa|privacy-banner|tracking-notice|rx-notice|notice-bar/.test(a);
    }).map(e => ({ el: path(e), vis: vis(e), text: T(e.innerText).slice(0, 80) })).slice(0, 8);
    const fixedBars = [...D.querySelectorAll('body *')].filter(e => { const s = cs(e); return !e.closest('[data-rx-disclosure]') && (s.position === 'fixed') && vis(e) && T(e.innerText).length > 20; }).map(e => ({ el: path(e), text: T(e.innerText).slice(0, 160) })).slice(0, 6);
    const disc = D.querySelector('[data-rx-disclosure]'), priv = D.querySelector('[data-rx-privacy]');
    let bodyText = D.body.innerText;
    for (const x of [disc, priv]) if (x && x.innerText) bodyText = bodyText.split(x.innerText).join(' ');
    const disclosure = { present: !!disc, vis: !!(disc && vis(disc)), text: disc ? T(disc.innerText) : '', hasOk: !!(disc && disc.querySelector('[data-rx-ok]')),
      hasDetails: !!(disc && disc.querySelector('a[href*="/privacy"]')), privacyLink: !!priv };
    return { title: D.title, lang: de.lang, text: bodyText, disclosure, html_len: de.outerHTML.length, links, buttons, imgs, secs, untagged, scripts, ids,
      footerText: footer ? T(footer.innerText) : '', hasTheme: !!D.getElementById('rxTheme'), trackerRan: W.__rxTrack === 1,
      h1: [...D.querySelectorAll('h1')].filter(vis).map(h => T(h.innerText)), noticeEls, fixedBars, viewportMeta: !!D.querySelector('meta[name=viewport]') };
  }

  if (mode === 'sig') {
    const h = D.querySelector('h1,h2'), cta = D.querySelector('[data-track*=cta],.btn,a[class*=button]'), hd = D.querySelector('header,[data-sec=header]');
    const s = e => e ? cs(e) : null;
    return { theme: de.getAttribute('data-theme') || '', bodyBg: cs(D.body).backgroundColor, bodyColor: cs(D.body).color, bodyFont: cs(D.body).fontFamily.split(',')[0].replace(/["']/g, '').trim().toLowerCase(),
      headFont: h ? s(h).fontFamily.split(',')[0].replace(/["']/g, '').trim().toLowerCase() : '', headSize: h ? s(h).fontSize : '', headWeight: h ? s(h).fontWeight : '',
      ctaBg: cta ? s(cta).backgroundColor : '', ctaRadius: cta ? s(cta).borderRadius : '', headerBg: hd ? s(hd).backgroundColor : '', secOrder: [...D.querySelectorAll('[data-sec]')].map(e => e.getAttribute('data-sec')).join(',') };
  }
  return null;
}
