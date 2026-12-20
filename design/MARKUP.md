# Radix page markup (job 4 → job 5)

Every style's `base.css` styles the same markup. Build to this and any style works; swap the CSS and the page changes look.
`design/preview.py` `render()` is a working reference you can import or copy.

## Head

1. `<link rel="stylesheet" href="{style.json fonts.google_css}">` (fallback font stacks are in the CSS, so the page still reads if Google Fonts is slow).
2. `<style>` = the style's `base.css`, then `design/brand.py` `brand_css(style, brand_color(facts))` right after it (empty string when the business has no usable color).
3. The theme script: honour `localStorage.rx_theme` and set `data-theme="light|dark"` on `<html>`. With no choice saved, the CSS follows the phone's own setting.

## Body (class `rx` on `<body>`)

```html
<header class="rx-header" data-sec="header"><div class="rx-wrap rx-bar">
  <a class="rx-brand" data-track="brand" href="#"><img class="rx-logo" src="..." alt=""><span>Business name</span></a>
  <nav class="rx-nav"><a href="#services">Services</a>...</nav>
  <button class="rx-theme" id="rxTheme" data-track="theme-switch" aria-label="Switch light and dark"><svg viewBox="0 0 24 24">…half-filled circle, see preview.py THEME_ICON…</svg></button>
  <a class="rx-btn rx-btn-primary" data-track="cta-top" href="tel:...">Call us</a>
</div></header>
<main>
  <section class="rx-hero rx-has-media" data-sec="hero"><div class="rx-wrap rx-hero-in">
    <div class="rx-hero-text"><p class="rx-eyebrow">City · type</p><h1>Short headline</h1><p class="rx-lead">One or two lines.</p>
      <div class="rx-actions"><a class="rx-btn rx-btn-primary" data-track="cta-hero">Call us</a><a class="rx-btn rx-btn-ghost" data-track="...">...</a></div></div>
    <figure class="rx-hero-media"><img src="..." alt=""></figure>          <!-- leave out, and drop rx-has-media, when there is no good photo -->
  </div></section>
  <section class="rx-services" id="services" data-sec="services"><div class="rx-wrap">
    <div class="rx-head"><p class="rx-eyebrow">What we do</p><h2>Services</h2></div>
    <div class="rx-svc-grid"><article class="rx-svc"><h3>Name</h3><p>Line</p><p class="rx-price">From $45</p></article>...</div>
  </div></section>
  <section class="rx-about rx-has-media" id="about" data-sec="about"><div class="rx-wrap rx-about-in">
    <div class="rx-about-text"><p class="rx-eyebrow">About</p><h2>...</h2><p>...</p></div>
    <figure class="rx-about-media"><img src="..." alt=""></figure>
  </div></section>
  <section class="rx-proof" data-sec="proof"><div class="rx-wrap rx-proof-in">
    <div class="rx-rating"><span class="rx-rating-num">4.8</span><span class="rx-stars" aria-label="4.8 out of 5 stars">★★★★★</span><span class="rx-rating-note">from 212 Google reviews</span></div>
    <div class="rx-quotes"><blockquote class="rx-quote">“Real quote from the fact sheet only.”<cite>Name</cite></blockquote></div>   <!-- only real quotes; otherwise leave out -->
  </div></section>
  <section class="rx-contact" id="contact" data-sec="contact"><div class="rx-wrap rx-contact-in">
    <div class="rx-contact-main"><p class="rx-eyebrow">Visit or call</p><h2>Get in touch</h2><a class="rx-phone" data-track="phone" href="tel:...">(801) 555-0100</a>
      <p class="rx-contact-line">Address</p><p class="rx-contact-line"><a data-track="email" href="mailto:...">email</a></p><div class="rx-actions">...</div></div>
    <div class="rx-hours"><h3>Hours</h3><table><tr><th>Mon to Fri</th><td>8:00 AM to 6:00 PM</td></tr></table></div>
  </div></section>
</main>
<footer class="rx-footer" data-sec="footer"><div class="rx-wrap rx-footer-in">
  <div class="rx-footer-name">Business name</div><nav class="rx-social"><a data-track="link-instagram" href="...">Instagram</a></nav>
  <p class="rx-credit">Site preview by Williams &amp; Co™</p>
</div></footer>
```

Rules the CSS relies on:
- Any section can be left out. Never leave an empty one.
- `rx-has-media` on hero/about only when a real photo is there. The `image-cover` hero puts the photo behind a dark scrim with white text; without a photo it falls back to a plain band.
- Proof needs a real rating and review count (lead row `rating`, `reviews`). Quotes only if real ones are in the fact sheet.
- The tracker (`tracker/tracker.js` with `data-site`) and the theme switch script go last in `<body>`. Nothing in this markup tells a visitor about tracking.
- Classes are all prefixed `rx-`. Add your own only with a different prefix, so a style update never fights them.
