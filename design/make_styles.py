#!/usr/bin/env python3
"""Job 4 (design standard): the one source of truth for every Radix style.
Run it after changing a style here; it rewrites design/index.json, design/styles/<id>/style.json and base.css.
The builder (job 5) never runs this; it only reads the files it writes.
Usage: python3 design/make_styles.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
PHONE_W, PC_W = 375, 1280

# ---------------------------------------------------------------- styles
# Colors: every text/background pair is checked by design/contrast.py (WCAG AA, 4.5:1 body text).
S = []
S.append(dict(
    id="clean-bright", name="Clean and bright", family="clean",
    mood="Airy, white, calm blue. Feels clinical in the good way: clean, safe, easy to book.",
    fits=["health care","dentist","orthodontist","chiropractor","physical therapy","optometrist","doctor","clinic",
          "pediatric","pharmacy","veterinarian","daycare","insurance agency","accountant","financial service","software development","cleaning service",
          "plumber","hvac","electrician","garage door","pest control","pool service","window cleaning","moving company","solar","med spa"],
    fonts=dict(heading=("Plus Jakarta Sans", "'Plus Jakarta Sans',Inter,system-ui,sans-serif", "700"),
               body=("Inter", "Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif", "400")),
    head=dict(weight=700, tracking="-0.02em", case="none"),
    type=dict(phone=dict(h1=36,h2=27,h3=19,body=16,small=14), pc=dict(h1=58,h2=38,h3=21,body=18,small=15)),
    space=[4,8,12,20,32,56,96], radius=dict(lg=18, sm=12, btn=999), shadow="0 1px 2px rgba(16,24,40,.05),0 8px 24px rgba(16,24,40,.07)",
    light=dict(bg="#ffffff", surface="#f4f7fb", surface2="#e8f0fb", text="#101828", muted="#475467", line="#e4e9f0",
               accent="#1d5fd6", on_accent="#ffffff", accent_ink="#1a56c2", hero_bg="#f4f7fb", hero_text="#101828", hero_muted="#475467",
               footer_bg="#f4f7fb", footer_text="#101828", footer_muted="#475467"),
    dark=dict(bg="#0b1220", surface="#111a2c", surface2="#16223a", text="#eef2f8", muted="#a3b0c2", line="#22304a",
              accent="#5b95f5", on_accent="#06101f", accent_ink="#8ab4ff", hero_bg="#111a2c", hero_text="#eef2f8", hero_muted="#a3b0c2",
              footer_bg="#0e1626", footer_text="#eef2f8", footer_muted="#a3b0c2"),
    brand=dict(strength="full"),
    patterns=dict(hero="split", services="cards", about="split-media", proof="big-number", contact="two-col", footer="simple"),
))
S.append(dict(
    id="warm-local", name="Warm and local", family="warm",
    mood="Cream paper, a friendly serif and a baked-clay accent. The corner shop everyone in town knows.",
    fits=["restaurant","bakery","cafe","coffee shop","florist","local business","ice cream","deli","pizza","food truck","bookstore",
          "gift shop","clothing boutique","farm","catering","pet grooming","quilt shop","craft store"],
    fonts=dict(heading=("Fraunces", "Fraunces,Georgia,'Times New Roman',serif", "600"),
               body=("Nunito Sans", "'Nunito Sans',system-ui,-apple-system,'Segoe UI',sans-serif", "400")),
    head=dict(weight=600, tracking="-0.01em", case="none"),
    type=dict(phone=dict(h1=38,h2=28,h3=20,body=17,small=14), pc=dict(h1=62,h2=40,h3=22,body=18,small=15)),
    space=[4,8,14,22,34,60,104], radius=dict(lg=22, sm=14, btn=14), shadow="0 2px 0 rgba(60,35,15,.06),0 12px 30px rgba(60,35,15,.08)",
    light=dict(bg="#fbf6ee", surface="#f3e9da", surface2="#ecdcc4", text="#2b1d12", muted="#5e4a3a", line="#e4d5bf",
               accent="#a8461f", on_accent="#ffffff", accent_ink="#9a3f1b", hero_bg="#fbf6ee", hero_text="#2b1d12", hero_muted="#5e4a3a",
               footer_bg="#2b1d12", footer_text="#fbf6ee", footer_muted="#d9c7b0"),
    dark=dict(bg="#1c140e", surface="#261b13", surface2="#31241a", text="#f6ecdf", muted="#c9b6a0", line="#3b2c20",
              accent="#e48a5c", on_accent="#1c0f07", accent_ink="#f0a27a", hero_bg="#1c140e", hero_text="#f6ecdf", hero_muted="#c9b6a0",
              footer_bg="#140e09", footer_text="#f6ecdf", footer_muted="#c9b6a0"),
    brand=dict(strength="full"),
    patterns=dict(hero="centered", services="list", about="narrow", proof="band", contact="card", footer="dark-bar"),
))
S.append(dict(
    id="bold-dark", name="Bold and dark", family="dark",
    mood="Heavy condensed type, hard edges, one loud color. Confident, a bit of attitude.",
    fits=["tattoo shop","barber shop","gym","auto detailing","auto body shop","boxing","martial arts","crossfit","motorcycle",
          "car audio","night club","bar","music","piercing","vape shop","skate shop","auto repair",
          "roofing contractor","contractor","concrete","excavation","welding","towing","hair salon"],
    fonts=dict(heading=("Anton", "Anton,Impact,'Arial Narrow',sans-serif", "400"),
               body=("Inter", "Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif", "400")),
    head=dict(weight=400, tracking="0.01em", case="uppercase"),
    type=dict(phone=dict(h1=48,h2=34,h3=21,body=16,small=14), pc=dict(h1=96,h2=56,h3=24,body=18,small=15)),
    space=[4,8,12,20,32,56,100], radius=dict(lg=0, sm=0, btn=0), shadow="none",
    light=dict(bg="#f2f1ee", surface="#e6e4df", surface2="#d9d6cf", text="#0d0d0d", muted="#45423d", line="#cfcbc3",
               accent="#c8102e", on_accent="#ffffff", accent_ink="#b30e29", hero_bg="#0d0d0d", hero_text="#f5f4f0", hero_muted="#c9c6bf",
               footer_bg="#0d0d0d", footer_text="#f5f4f0", footer_muted="#b9b5ad"),
    dark=dict(bg="#0b0b0b", surface="#161616", surface2="#202020", text="#f5f4f0", muted="#b9b5ad", line="#2b2b2b",
              accent="#ff3b52", on_accent="#0b0b0b", accent_ink="#ff6b7d", hero_bg="#000000", hero_text="#f5f4f0", hero_muted="#b9b5ad",
              footer_bg="#000000", footer_text="#f5f4f0", footer_muted="#b9b5ad"),
    brand=dict(strength="full"),
    patterns=dict(hero="big-type", services="tiles", about="side-label", proof="big-number", contact="band-cta", footer="dark-bar"),
))
S.append(dict(
    id="classic-trust", name="Classic and trustworthy", family="classic",
    mood="Navy, a bookish serif and careful rules. Steady, established, the firm you trust with paperwork.",
    fits=["law firm","legal service","accountant","insurance agency","financial service","real estate service","real estate agent",
          "bank","credit union","title company","mortgage","notary","tax preparation","bookkeeping","dentist","funeral home","church"],
    fonts=dict(heading=("Libre Baskerville", "'Libre Baskerville',Georgia,'Times New Roman',serif", "700"),
               body=("Source Sans 3", "'Source Sans 3','Source Sans Pro',system-ui,-apple-system,'Segoe UI',sans-serif", "400")),
    head=dict(weight=700, tracking="-0.005em", case="none"),
    type=dict(phone=dict(h1=32,h2=25,h3=19,body=17,small=14), pc=dict(h1=50,h2=34,h3=21,body=18,small=15)),
    space=[4,8,12,20,32,56,92], radius=dict(lg=4, sm=2, btn=3), shadow="0 1px 3px rgba(15,30,55,.10)",
    light=dict(bg="#ffffff", surface="#f5f3ee", surface2="#ebe7dd", text="#14213d", muted="#4a5468", line="#dcd8cd",
               accent="#1f3a68", on_accent="#ffffff", accent_ink="#1f3a68", hero_bg="#14213d", hero_text="#ffffff", hero_muted="#cfd6e4",
               footer_bg="#14213d", footer_text="#ffffff", footer_muted="#c3cbdb"),
    dark=dict(bg="#0d1526", surface="#131e33", surface2="#1a2741", text="#edf0f6", muted="#aab4c6", line="#26344f",
              accent="#c9a45c", on_accent="#141006", accent_ink="#d8b878", hero_bg="#081020", hero_text="#edf0f6", hero_muted="#aab4c6",
              footer_bg="#081020", footer_text="#edf0f6", footer_muted="#aab4c6"),
    brand=dict(strength="muted"),
    patterns=dict(hero="band", services="columns", about="side-label", proof="quote-band", contact="two-col", footer="dark-bar"),
))
S.append(dict(
    id="modern-minimal", name="Modern and minimal", family="minimal",
    mood="Black on white, huge type, lots of air, color used once. Lets the work speak.",
    fits=["software development","photographer","architect","interior design","real estate agent","marketing agency","design studio",
          "videographer","consultant","engineering","web design","printing","furniture store","art gallery","coworking"],
    fonts=dict(heading=("Inter Tight", "'Inter Tight',Inter,system-ui,sans-serif", "600"),
               body=("Inter", "Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif", "400")),
    head=dict(weight=600, tracking="-0.035em", case="none"),
    type=dict(phone=dict(h1=40,h2=28,h3=19,body=16,small=14), pc=dict(h1=76,h2=44,h3=21,body=18,small=15)),
    space=[4,8,12,20,32,64,128], radius=dict(lg=6, sm=4, btn=6), shadow="none",
    light=dict(bg="#ffffff", surface="#f6f6f6", surface2="#ececec", text="#0a0a0a", muted="#555555", line="#e3e3e3",
               accent="#0a0a0a", on_accent="#ffffff", accent_ink="#0a0a0a", hero_bg="#ffffff", hero_text="#0a0a0a", hero_muted="#555555",
               footer_bg="#ffffff", footer_text="#0a0a0a", footer_muted="#555555"),
    dark=dict(bg="#0a0a0a", surface="#141414", surface2="#1d1d1d", text="#f4f4f4", muted="#a6a6a6", line="#262626",
              accent="#f4f4f4", on_accent="#0a0a0a", accent_ink="#f4f4f4", hero_bg="#0a0a0a", hero_text="#f4f4f4", hero_muted="#a6a6a6",
              footer_bg="#0a0a0a", footer_text="#f4f4f4", footer_muted="#a6a6a6"),
    brand=dict(strength="muted"),
    patterns=dict(hero="big-type", services="list", about="narrow", proof="big-number", contact="two-col", footer="simple"),
))
S.append(dict(
    id="friendly-color", name="Friendly and colourful", family="playful",
    mood="Round shapes, cheerful color blocks, chunky rounded type. Welcoming to kids, families and pets.",
    fits=["daycare","dance studio","pet grooming","pet store","dog training","preschool","tutoring","music lessons","party rental",
          "toy store","bounce house","cleaning service","pediatric","ice cream","kids","swim school","nail salon"],
    fonts=dict(heading=("Nunito", "Nunito,'Nunito Sans',system-ui,sans-serif", "800"),
               body=("Nunito", "Nunito,'Nunito Sans',system-ui,-apple-system,'Segoe UI',sans-serif", "400")),
    head=dict(weight=800, tracking="-0.01em", case="none"),
    type=dict(phone=dict(h1=38,h2=28,h3=20,body=17,small=14), pc=dict(h1=60,h2=40,h3=22,body=18,small=15)),
    space=[4,8,14,22,34,58,96], radius=dict(lg=28, sm=18, btn=999), shadow="0 6px 0 rgba(40,20,90,.08)",
    light=dict(bg="#fffdf8", surface="#f1ecff", surface2="#e2f6f1", text="#1e1640", muted="#4f4870", line="#e6e0f5",
               accent="#6b3fd4", on_accent="#ffffff", accent_ink="#5a32ba", hero_bg="#e2f6f1", hero_text="#1e1640", hero_muted="#4f4870",
               footer_bg="#1e1640", footer_text="#fffdf8", footer_muted="#cfc8ea"),
    dark=dict(bg="#140f2b", surface="#1e1740", surface2="#15302c", text="#f6f3ff", muted="#c1b8e3", line="#2d2556",
              accent="#a98bff", on_accent="#140f2b", accent_ink="#bfa8ff", hero_bg="#15302c", hero_text="#f6f3ff", hero_muted="#c1b8e3",
              footer_bg="#0e0a20", footer_text="#f6f3ff", footer_muted="#c1b8e3"),
    brand=dict(strength="full"),
    patterns=dict(hero="split", services="tiles", about="split-media", proof="band", contact="card", footer="centered"),
))
S.append(dict(
    id="premium-quiet", name="Premium and quiet", family="luxe",
    mood="Ivory, thin elegant serif, small spaced capitals, nothing shouting. Expensive by restraint.",
    fits=["med spa","jewelry store","hair salon","beauty salon","nail salon","day spa","esthetician","massage therapy","bridal",
          "clothing boutique","wedding venue","plastic surgeon","dermatology","lash","boutique hotel","interior design","florist"],
    fonts=dict(heading=("Cormorant Garamond", "'Cormorant Garamond',Garamond,Georgia,serif", "500"),
               body=("Jost", "Jost,'Futura','Century Gothic',system-ui,sans-serif", "400")),
    head=dict(weight=500, tracking="0", case="none"),
    type=dict(phone=dict(h1=40,h2=30,h3=21,body=16,small=13), pc=dict(h1=68,h2=46,h3=24,body=17,small=14)),
    space=[4,8,12,22,36,64,120], radius=dict(lg=0, sm=0, btn=0), shadow="none",
    light=dict(bg="#faf7f2", surface="#f2ece3", surface2="#e9e0d3", text="#2a2420", muted="#62584f", line="#e2d8ca",
               accent="#6e5a45", on_accent="#ffffff", accent_ink="#6a5642", hero_bg="#f2ece3", hero_text="#2a2420", hero_muted="#62584f",
               footer_bg="#faf7f2", footer_text="#2a2420", footer_muted="#62584f"),
    dark=dict(bg="#151210", surface="#1d1916", surface2="#26211d", text="#f1ebe3", muted="#bcb1a4", line="#332c26",
              accent="#cfb79a", on_accent="#1a140e", accent_ink="#d8c3a8", hero_bg="#1d1916", hero_text="#f1ebe3", hero_muted="#bcb1a4",
              footer_bg="#151210", footer_text="#f1ebe3", footer_muted="#bcb1a4"),
    brand=dict(strength="muted"),
    patterns=dict(hero="image-cover", services="columns", about="split-media", proof="centered", contact="two-col", footer="centered"),
))
S.append(dict(
    id="hands-on-trade", name="Hands-on trade", family="trade",
    mood="Work-truck honest: condensed headings, safety orange, phone number front and center, proof up top.",
    fits=["plumber","hvac","electrician","roofing contractor","contractor","landscaping","auto repair","auto body shop","handyman",
          "garage door","pest control","concrete","fencing","painter","tree service","moving company","towing","septic","pool service",
          "flooring","window cleaning","pressure washing","welding","excavation","solar"],
    fonts=dict(heading=("Barlow Condensed", "'Barlow Condensed','Arial Narrow',system-ui,sans-serif", "700"),
               body=("Barlow", "Barlow,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif", "400")),
    head=dict(weight=700, tracking="0", case="uppercase"),
    type=dict(phone=dict(h1=42,h2=32,h3=22,body=17,small=14), pc=dict(h1=72,h2=46,h3=24,body=18,small=15)),
    space=[4,8,12,20,30,52,88], radius=dict(lg=8, sm=6, btn=6), shadow="0 2px 0 rgba(0,0,0,.08),0 10px 24px rgba(0,0,0,.08)",
    light=dict(bg="#ffffff", surface="#f3f4f6", surface2="#fff1e6", text="#111827", muted="#4b5563", line="#e5e7eb",
               accent="#c2410c", on_accent="#ffffff", accent_ink="#b23c0b", hero_bg="#111827", hero_text="#ffffff", hero_muted="#d1d5db",
               footer_bg="#111827", footer_text="#ffffff", footer_muted="#c5cad3"),
    dark=dict(bg="#0c1017", surface="#151b25", surface2="#2a1a10", text="#f3f4f6", muted="#aeb5c1", line="#252d3a",
              accent="#fb8a3c", on_accent="#120a04", accent_ink="#fd9a55", hero_bg="#070a0f", hero_text="#f3f4f6", hero_muted="#c2c8d2",
              footer_bg="#070a0f", footer_text="#f3f4f6", footer_muted="#aeb5c1"),
    brand=dict(strength="full"),
    patterns=dict(hero="split", services="cards", about="split-media", proof="big-number", contact="band-cta", footer="dark-bar"),
))
S.append(dict(
    id="fresh-natural", name="Fresh and natural", family="natural",
    mood="Sage greens, soft display serif, big photo up top. Outdoors, wellness, things that grow.",
    fits=["landscaping","massage therapy","chiropractor","physical therapy","yoga","florist","garden center","nursery","tree service",
          "health care","naturopath","acupuncture","nutrition","wellness","counseling","farm","organic","lawn care","day spa"],
    fonts=dict(heading=("DM Serif Display", "'DM Serif Display',Georgia,serif", "400"),
               body=("DM Sans", "'DM Sans',system-ui,-apple-system,'Segoe UI',sans-serif", "400")),
    head=dict(weight=400, tracking="-0.01em", case="none"),
    type=dict(phone=dict(h1=40,h2=30,h3=20,body=17,small=14), pc=dict(h1=66,h2=44,h3=22,body=18,small=15)),
    space=[4,8,12,20,32,60,104], radius=dict(lg=16, sm=10, btn=999), shadow="0 10px 30px rgba(30,50,35,.08)",
    light=dict(bg="#f7f8f3", surface="#eaefe4", surface2="#dde6d4", text="#1c2a20", muted="#4a5a4e", line="#d9e0d0",
               accent="#3d6b47", on_accent="#ffffff", accent_ink="#35603f", hero_bg="#eaefe4", hero_text="#1c2a20", hero_muted="#4a5a4e",
               footer_bg="#1c2a20", footer_text="#f7f8f3", footer_muted="#c5d0c2"),
    dark=dict(bg="#0f1611", surface="#162019", surface2="#1d2a21", text="#eef3ea", muted="#adbcab", line="#26352a",
              accent="#8fc39a", on_accent="#0b130d", accent_ink="#a3d1ad", hero_bg="#162019", hero_text="#eef3ea", hero_muted="#adbcab",
              footer_bg="#0a100c", footer_text="#eef3ea", footer_muted="#adbcab"),
    brand=dict(strength="full"),
    patterns=dict(hero="image-left", services="cards", about="split-media", proof="centered", contact="card", footer="dark-bar"),
))
S.append(dict(
    id="editorial-studio", name="Editorial studio", family="editorial",
    mood="Magazine layout: grotesk type, thin rules, numbered sections, a wide photo. Sharp and creative.",
    fits=["photographer","tattoo shop","hair salon","barber shop","restaurant","clothing boutique","software development","marketing agency",
          "videographer","architect","coffee shop","brewery","winery","art gallery","jewelry store","event venue","wedding venue","dance studio"],
    fonts=dict(heading=("Space Grotesk", "'Space Grotesk',system-ui,sans-serif", "600"),
               body=("Space Grotesk", "'Space Grotesk',system-ui,-apple-system,'Segoe UI',sans-serif", "400")),
    head=dict(weight=600, tracking="-0.03em", case="none"),
    type=dict(phone=dict(h1=42,h2=30,h3=20,body=16,small=13), pc=dict(h1=84,h2=48,h3=22,body=18,small=14)),
    space=[4,8,12,20,32,60,112], radius=dict(lg=0, sm=0, btn=0), shadow="none",
    light=dict(bg="#f4f1ea", surface="#ebe6db", surface2="#e1dacb", text="#141414", muted="#4f4b44", line="#141414",
               accent="#2a4bd7", on_accent="#ffffff", accent_ink="#2442c2", hero_bg="#f4f1ea", hero_text="#141414", hero_muted="#4f4b44",
               footer_bg="#141414", footer_text="#f4f1ea", footer_muted="#c2bcae"),
    dark=dict(bg="#121212", surface="#1b1b1b", surface2="#242424", text="#f1ede4", muted="#b3ad9f", line="#f1ede4",
              accent="#8ea2ff", on_accent="#0d0d0d", accent_ink="#a6b6ff", hero_bg="#121212", hero_text="#f1ede4", hero_muted="#b3ad9f",
              footer_bg="#000000", footer_text="#f1ede4", footer_muted="#b3ad9f"),
    brand=dict(strength="full"),
    patterns=dict(hero="big-type", services="list", about="narrow", proof="big-number", contact="two-col", footer="simple"),
))


# Extra fits so every common business type has at least three suitable looks (checked by design/test_pick.py)
MORE_FITS = {
    "clean-bright": ["auto repair", "auto body shop", "massage therapy", "real estate service", "real estate agent", "local business", "dentist"],
    "warm-local": ["daycare", "barber shop", "landscaping", "local business"],
    "bold-dark": ["restaurant", "dance studio"],
    "classic-trust": ["hvac", "plumber", "electrician", "roofing contractor", "contractor", "jewelry store", "chiropractor"],
    "modern-minimal": ["health care", "real estate service", "insurance agency", "dentist", "accountant", "local business", "gym",
                       "tattoo shop", "financial service"],
    "friendly-color": ["beauty salon", "bakery", "cleaning service"],
    "premium-quiet": ["real estate service", "real estate agent", "photographer"],
    "hands-on-trade": ["auto detailing"],
    "fresh-natural": ["dentist", "pet grooming", "beauty salon", "cleaning service", "gym"],
    "editorial-studio": ["local business", "auto detailing", "gym", "nail salon", "bakery"],
}
for _s in S:
    _s["best_for"] = list(_s["fits"])
    _s["fits"] = list(dict.fromkeys(_s["fits"] + MORE_FITS.get(_s["id"], [])))

# ---------------------------------------------------------------- css parts
CORE = r"""
*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body.rx{margin:0;background:var(--rx-bg);color:var(--rx-text);font-family:var(--rx-font-body);font-size:var(--rx-body);line-height:1.6;-webkit-font-smoothing:antialiased;overflow-x:hidden}
:where(.rx) img{max-width:100%;display:block;height:auto}
:where(.rx) a{color:inherit}
:where(.rx) p{margin:0 0 var(--rx-s3)}
.rx h1,.rx h2,.rx h3{font-family:var(--rx-font-head);font-weight:var(--rx-head-weight);letter-spacing:var(--rx-head-tracking);text-transform:var(--rx-head-case);line-height:1.08;margin:0 0 var(--rx-s3);text-wrap:balance}
.rx h1{font-size:var(--rx-h1)}.rx h2{font-size:var(--rx-h2)}.rx h3{font-size:var(--rx-h3);line-height:1.25}
.rx-wrap{width:100%;max-width:var(--rx-maxw);margin:0 auto;padding:0 var(--rx-gutter)}
.rx-eyebrow{font-size:var(--rx-small);font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--rx-accent-ink);margin:0 0 var(--rx-s2)!important}
.rx-lead{font-size:calc(var(--rx-body) * 1.15);color:var(--rx-muted);max-width:36em}
.rx-hero .rx-eyebrow{color:var(--rx-hero-muted)}
.rx section{padding:var(--rx-s6) 0}
.rx-head{max-width:40em;margin-bottom:var(--rx-s5)}
/* buttons */
.rx-btn{display:inline-flex;align-items:center;justify-content:center;gap:.5em;min-height:48px;padding:0 1.35em;border-radius:var(--rx-r-btn);font-family:var(--rx-font-body);font-weight:600;font-size:var(--rx-body);text-decoration:none;border:2px solid transparent;cursor:pointer;transition:transform .15s ease,background .15s ease,box-shadow .15s ease;white-space:nowrap}
.rx-btn:hover{transform:translateY(-1px)}
.rx-btn:focus-visible,.rx-theme:focus-visible,.rx a:focus-visible{outline:3px solid var(--rx-accent-ink);outline-offset:3px}
.rx-btn-primary{background:var(--rx-accent);color:var(--rx-on-accent)}
.rx-btn-ghost{background:transparent;color:var(--rx-text);border-color:var(--rx-line)}
.rx-actions{display:flex;flex-wrap:wrap;gap:var(--rx-s3);margin-top:var(--rx-s4)}
/* header */
.rx-header{position:sticky;top:0;z-index:20;background:var(--rx-bg);border-bottom:1px solid var(--rx-line)}
.rx-bar{display:flex;align-items:center;gap:var(--rx-s3);min-height:68px}
.rx-brand{display:flex;align-items:center;gap:.6em;margin-right:auto;font-family:var(--rx-font-head);font-weight:var(--rx-head-weight);font-size:calc(var(--rx-body) * 1.15);text-decoration:none;letter-spacing:var(--rx-head-tracking);min-width:0}
.rx-brand span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rx-logo{height:38px;width:auto;max-width:140px;object-fit:contain}
.rx-nav{display:flex;gap:var(--rx-s4)}
.rx-nav a{text-decoration:none;color:var(--rx-muted);font-size:var(--rx-small);font-weight:500}
.rx-nav a:hover{color:var(--rx-text)}
.rx-theme{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;padding:0;border-radius:var(--rx-r-btn);border:1px solid var(--rx-line);background:var(--rx-surface);color:var(--rx-text);cursor:pointer;flex:none}
.rx-theme svg{width:20px;height:20px;display:block}
.rx-header .rx-btn{min-height:44px;padding:0 1em;font-size:var(--rx-small)}
@media(max-width:820px){.rx-nav{display:none}}
@media(max-width:420px){.rx-header .rx-btn{display:none}}
/* media */
.rx-hero-media,.rx-about-media{margin:0;overflow:hidden;border-radius:var(--rx-r-lg);background:var(--rx-surface2)}
.rx-hero-media img,.rx-about-media img{width:100%;height:100%;object-fit:cover}
/* services */
.rx-svc h3{margin-bottom:var(--rx-s2)}
.rx-svc p{color:var(--rx-muted);margin:0}
.rx-price{margin-top:var(--rx-s2)!important;font-weight:600;color:var(--rx-text)!important}
/* proof */
.rx-rating{display:flex;flex-direction:column;gap:var(--rx-s1)}
.rx-rating-num{font-family:var(--rx-font-head);font-weight:var(--rx-head-weight);font-size:calc(var(--rx-h1) * 1.15);line-height:1;letter-spacing:var(--rx-head-tracking)}
.rx-stars{color:var(--rx-accent-ink);letter-spacing:.12em;font-size:calc(var(--rx-body) * 1.25)}
.rx-rating-note{color:var(--rx-muted)}
.rx-quote{margin:0;font-family:var(--rx-font-head);font-size:var(--rx-h3);line-height:1.4}
.rx-quote cite{display:block;margin-top:var(--rx-s2);font-family:var(--rx-font-body);font-style:normal;font-size:var(--rx-small);color:var(--rx-muted)}
.rx-quotes{display:grid;gap:var(--rx-s4);grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))}
/* contact */
.rx-phone{font-family:var(--rx-font-head);font-weight:var(--rx-head-weight);font-size:var(--rx-h2);text-decoration:none;color:var(--rx-accent-ink);letter-spacing:var(--rx-head-tracking);display:inline-block;margin-bottom:var(--rx-s3);line-height:1.1}
.rx-contact-line{color:var(--rx-muted)}
.rx-contact-line a{color:var(--rx-text)}
.rx-hours table{border-collapse:collapse;width:100%}
.rx-hours th,.rx-hours td{text-align:left;padding:.6em 0;border-bottom:1px solid var(--rx-line);font-weight:400;vertical-align:top}
.rx-hours th{color:var(--rx-muted);padding-right:1em;white-space:nowrap}
.rx-map{margin-top:var(--rx-s3)}
/* footer */
.rx-footer{background:var(--rx-footer-bg);color:var(--rx-footer-text);padding:var(--rx-s5) 0}
.rx-footer a{color:var(--rx-footer-text)}
.rx-footer-in{display:flex;flex-wrap:wrap;gap:var(--rx-s3) var(--rx-s5);align-items:center}
.rx-footer-name{font-family:var(--rx-font-head);font-weight:var(--rx-head-weight);letter-spacing:var(--rx-head-tracking)}
.rx-social{display:flex;flex-wrap:wrap;gap:var(--rx-s3)}
.rx-social a{font-size:var(--rx-small);text-decoration:underline;text-underline-offset:3px}
.rx-credit{color:var(--rx-footer-muted);font-size:var(--rx-small);margin:0!important}
@media(prefers-reduced-motion:reduce){.rx *{transition:none!important;scroll-behavior:auto!important}}
"""

HERO = {
"split": r"""
.rx-hero{background:var(--rx-hero-bg);color:var(--rx-hero-text);padding:var(--rx-s6) 0}
.rx-hero .rx-lead{color:var(--rx-hero-muted)}
.rx-hero-in{display:grid;gap:var(--rx-s5);align-items:center}
.rx-hero.rx-has-media .rx-hero-in{grid-template-columns:1.05fr .95fr}
.rx-hero-media{aspect-ratio:4/3.4;box-shadow:var(--rx-shadow)}
.rx-hero .rx-btn-ghost{color:var(--rx-hero-text);border-color:color-mix(in srgb,var(--rx-hero-text) 28%,transparent)}
@media(max-width:820px){.rx-hero.rx-has-media .rx-hero-in{grid-template-columns:1fr}.rx-hero-media{aspect-ratio:4/3}}
""",
"centered": r"""
.rx-hero{background:var(--rx-hero-bg);color:var(--rx-hero-text);padding:var(--rx-s6) 0 var(--rx-s5);text-align:center}
.rx-hero-text{max-width:46em;margin:0 auto}
.rx-hero .rx-lead{color:var(--rx-hero-muted);margin-left:auto;margin-right:auto}
.rx-hero .rx-actions{justify-content:center}
.rx-hero-media{margin-top:var(--rx-s5);aspect-ratio:16/7;box-shadow:var(--rx-shadow)}
.rx-hero .rx-btn-ghost{color:var(--rx-hero-text);border-color:color-mix(in srgb,var(--rx-hero-text) 30%,transparent)}
@media(max-width:820px){.rx-hero-media{aspect-ratio:4/3}}
""",
"band": r"""
.rx-hero{background:var(--rx-hero-bg);color:var(--rx-hero-text);padding:var(--rx-s6) 0}
.rx-hero .rx-eyebrow{color:var(--rx-hero-muted)}
.rx-hero .rx-lead{color:var(--rx-hero-muted)}
.rx-hero-in{display:grid;gap:var(--rx-s5);align-items:end}
.rx-hero.rx-has-media .rx-hero-in{grid-template-columns:1.2fr .8fr}
.rx-hero h1{border-left:4px solid var(--rx-hero-muted);padding-left:.5em}
.rx-hero-media{aspect-ratio:4/5}
.rx-hero .rx-btn-primary{background:var(--rx-hero-text);color:var(--rx-hero-bg)}
.rx-hero .rx-btn-ghost{color:var(--rx-hero-text);border-color:color-mix(in srgb,var(--rx-hero-text) 40%,transparent)}
@media(max-width:820px){.rx-hero.rx-has-media .rx-hero-in{grid-template-columns:1fr}.rx-hero-media{aspect-ratio:16/10}}
""",
"big-type": r"""
.rx-hero{background:var(--rx-hero-bg);color:var(--rx-hero-text);padding:var(--rx-s6) 0 var(--rx-s5)}
.rx-hero h1{font-size:var(--rx-h1);max-width:12em;line-height:.98}
.rx-hero .rx-lead{color:var(--rx-hero-muted)}
.rx-hero .rx-eyebrow{color:var(--rx-hero-muted)}
.rx-hero-media{margin-top:var(--rx-s5);aspect-ratio:21/9;border-radius:var(--rx-r-lg)}
.rx-hero .rx-btn-ghost{color:var(--rx-hero-text);border-color:color-mix(in srgb,var(--rx-hero-text) 35%,transparent)}
@media(max-width:820px){.rx-hero-media{aspect-ratio:4/3}}
""",
"image-cover": r"""
.rx-hero{background:var(--rx-hero-bg);color:var(--rx-hero-text);padding:var(--rx-s6) 0;position:relative;text-align:center}
.rx-hero-text{max-width:42em;margin:0 auto;position:relative;z-index:2}
.rx-hero .rx-lead{color:var(--rx-hero-muted);margin-left:auto;margin-right:auto}
.rx-hero .rx-actions{justify-content:center}
.rx-hero .rx-btn-ghost{color:var(--rx-hero-text);border-color:color-mix(in srgb,var(--rx-hero-text) 35%,transparent)}
.rx-hero.rx-has-media{min-height:min(88vh,760px);display:flex;align-items:center;color:#fff;background:#111}
.rx-hero.rx-has-media .rx-hero-in{width:100%}
.rx-hero.rx-has-media .rx-hero-media{position:absolute;inset:0;border-radius:0;z-index:0}
.rx-hero.rx-has-media::after{content:"";position:absolute;inset:0;z-index:1;background:linear-gradient(180deg,rgba(0,0,0,.55),rgba(0,0,0,.68))}
.rx-hero.rx-has-media .rx-lead,.rx-hero.rx-has-media .rx-eyebrow{color:#ececec}
.rx-hero.rx-has-media .rx-btn-ghost{color:#fff;border-color:rgba(255,255,255,.6)}
""",
"image-left": r"""
.rx-hero{background:var(--rx-hero-bg);color:var(--rx-hero-text);padding:var(--rx-s6) 0;position:relative}
.rx-hero-text{max-width:36em;position:relative;z-index:2}
.rx-hero .rx-lead{color:var(--rx-hero-muted)}
.rx-hero .rx-btn-ghost{color:var(--rx-hero-text);border-color:color-mix(in srgb,var(--rx-hero-text) 35%,transparent)}
.rx-hero.rx-has-media{min-height:min(80vh,700px);display:flex;align-items:flex-end;color:#fff;background:#111}
.rx-hero.rx-has-media .rx-hero-in{width:100%}
.rx-hero.rx-has-media .rx-hero-media{position:absolute;inset:0;border-radius:0;z-index:0}
.rx-hero.rx-has-media::after{content:"";position:absolute;inset:0;z-index:1;background:linear-gradient(90deg,rgba(0,0,0,.72) 0%,rgba(0,0,0,.6) 55%,rgba(0,0,0,.35) 100%)}
.rx-hero.rx-has-media .rx-lead,.rx-hero.rx-has-media .rx-eyebrow{color:#ececec}
.rx-hero.rx-has-media .rx-btn-ghost{color:#fff;border-color:rgba(255,255,255,.6)}
@media(max-width:820px){.rx-hero.rx-has-media::after{background:rgba(0,0,0,.62)}}
""",
}

SERVICES = {
"cards": r"""
.rx-services{background:var(--rx-bg)}
.rx-svc-grid{display:grid;gap:var(--rx-s4);grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr))}
.rx-svc{background:var(--rx-surface);border:1px solid var(--rx-line);border-radius:var(--rx-r-lg);padding:var(--rx-s4);box-shadow:var(--rx-shadow)}
.rx-svc::before{content:"";display:block;width:36px;height:4px;border-radius:4px;background:var(--rx-accent);margin-bottom:var(--rx-s3)}
""",
"list": r"""
.rx-services{background:var(--rx-bg)}
.rx-svc-grid{counter-reset:svc;border-top:1px solid var(--rx-line)}
.rx-svc{counter-increment:svc;display:grid;grid-template-columns:3.2em minmax(0,1fr) minmax(0,1.4fr);gap:var(--rx-s4);align-items:baseline;padding:var(--rx-s4) 0;border-bottom:1px solid var(--rx-line)}
.rx-svc::before{content:counter(svc,decimal-leading-zero);font-size:var(--rx-small);color:var(--rx-accent-ink);font-weight:600}
.rx-svc h3{margin:0}
.rx-svc .rx-price{grid-column:3}
@media(max-width:720px){.rx-svc{grid-template-columns:2.4em minmax(0,1fr)}.rx-svc p,.rx-svc .rx-price{grid-column:2}}
""",
"tiles": r"""
.rx-services{background:var(--rx-surface)}
.rx-svc-grid{display:grid;gap:var(--rx-s3);grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr))}
.rx-svc{background:var(--rx-bg);border-radius:var(--rx-r-lg);padding:var(--rx-s4);border:2px solid var(--rx-line);min-height:150px}
.rx-svc:nth-child(3n+2){background:var(--rx-surface2)}
.rx-svc:hover{border-color:var(--rx-accent)}
""",
"columns": r"""
.rx-services{background:var(--rx-surface)}
.rx-svc-grid{display:grid;gap:var(--rx-s5) var(--rx-s4);grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}
.rx-svc{border-top:1px solid var(--rx-text);padding-top:var(--rx-s3)}
""",
}

ABOUT = {
"split-media": r"""
.rx-about-in{display:grid;gap:var(--rx-s5);align-items:center}
.rx-about.rx-has-media .rx-about-in{grid-template-columns:.9fr 1.1fr}
.rx-about-media{aspect-ratio:1/1}
.rx-about-text p{color:var(--rx-muted)}
@media(max-width:820px){.rx-about.rx-has-media .rx-about-in{grid-template-columns:1fr}.rx-about-media{aspect-ratio:4/3}}
""",
"narrow": r"""
.rx-about-in{max-width:44em}
.rx-about-text p{font-size:calc(var(--rx-body) * 1.12);color:var(--rx-muted)}
.rx-about-media{margin-top:var(--rx-s5);aspect-ratio:16/9}
""",
"side-label": r"""
.rx-about{background:var(--rx-surface)}
.rx-about-text{display:flow-root}
.rx-about-text .rx-eyebrow,.rx-about-text h2{float:left;clear:left;width:calc((100% - var(--rx-s5)) / 3)}
.rx-about-text p:not(.rx-eyebrow),.rx-about-text ul{margin-left:calc((100% - var(--rx-s5)) / 3 + var(--rx-s5))}
.rx-about-text p:not(.rx-eyebrow){color:var(--rx-muted)}
.rx-about-media{margin-top:var(--rx-s4);margin-left:calc((100% - var(--rx-s5)) / 3 + var(--rx-s5));aspect-ratio:16/9}
@media(max-width:820px){.rx-about-text .rx-eyebrow,.rx-about-text h2{float:none;width:auto}.rx-about-text p:not(.rx-eyebrow),.rx-about-text ul{margin-left:0}.rx-about-media{margin-left:0}}
""",
}

PROOF = {
"big-number": r"""
.rx-proof{background:var(--rx-surface)}
.rx-proof-in{display:grid;gap:var(--rx-s5);grid-template-columns:auto 1fr;align-items:center}
@media(max-width:720px){.rx-proof-in{grid-template-columns:1fr}}
""",
"band": r"""
.rx-proof{background:var(--rx-accent);color:var(--rx-on-accent)}
.rx-proof .rx-stars,.rx-proof .rx-rating-note,.rx-proof .rx-quote cite{color:var(--rx-on-accent)}
.rx-proof-in{display:grid;gap:var(--rx-s5);grid-template-columns:auto 1fr;align-items:center}
@media(max-width:720px){.rx-proof-in{grid-template-columns:1fr}}
""",
"quote-band": r"""
.rx-proof{background:var(--rx-hero-bg);color:var(--rx-hero-text)}
.rx-proof .rx-stars,.rx-proof .rx-rating-note,.rx-proof .rx-quote cite{color:var(--rx-hero-muted)}
.rx-proof-in{display:grid;gap:var(--rx-s5);grid-template-columns:auto 1fr;align-items:center}
@media(max-width:720px){.rx-proof-in{grid-template-columns:1fr}}
""",
"centered": r"""
.rx-proof{background:var(--rx-surface);text-align:center}
.rx-proof-in{display:flex;flex-direction:column;align-items:center;gap:var(--rx-s5)}
.rx-rating{align-items:center}
.rx-quotes{max-width:60em;text-align:left}
""",
}

CONTACT = {
"two-col": r"""
.rx-contact-in{display:grid;gap:var(--rx-s5);grid-template-columns:1.1fr .9fr}
@media(max-width:820px){.rx-contact-in{grid-template-columns:1fr}}
""",
"card": r"""
.rx-contact-in{display:grid;gap:var(--rx-s5);grid-template-columns:1.1fr .9fr;background:var(--rx-surface);border-radius:var(--rx-r-lg);padding:var(--rx-s5);border:1px solid var(--rx-line)}
@media(max-width:820px){.rx-contact-in{grid-template-columns:1fr;padding:var(--rx-s4)}}
""",
"band-cta": r"""
.rx-contact{background:var(--rx-surface2)}
.rx-contact-in{display:grid;gap:var(--rx-s5);grid-template-columns:1.2fr .8fr;align-items:start}
.rx-contact-main h2{font-size:var(--rx-h1)}
@media(max-width:820px){.rx-contact-in{grid-template-columns:1fr}}
""",
}

FOOTER = {
"simple": r"""
.rx-footer{border-top:1px solid var(--rx-line)}
.rx-credit{margin-left:auto!important}
@media(max-width:720px){.rx-credit{margin-left:0!important;width:100%}}
""",
"dark-bar": r"""
.rx-credit{width:100%;border-top:1px solid color-mix(in srgb,var(--rx-footer-text) 18%,transparent);padding-top:var(--rx-s3)}
""",
"centered": r"""
.rx-footer{border-top:1px solid var(--rx-line);text-align:center}
.rx-footer-in{flex-direction:column;justify-content:center}
.rx-social{justify-content:center}
""",
}

# per-style finishing touches (kept short; anything big belongs in a pattern)
EXTRA = {
"bold-dark": ".rx-eyebrow{letter-spacing:.18em}.rx-svc h3{font-size:calc(var(--rx-h3)*1.1)}.rx-btn{text-transform:uppercase;letter-spacing:.06em}\n",
"premium-quiet": ".rx-eyebrow{letter-spacing:.24em;font-weight:500}.rx-btn{text-transform:uppercase;letter-spacing:.16em;font-size:var(--rx-small);font-weight:500}.rx-nav a{text-transform:uppercase;letter-spacing:.14em}.rx-hero h1{font-style:italic}\n",
"hands-on-trade": ".rx-btn{text-transform:uppercase;letter-spacing:.04em;font-weight:700}.rx-svc::before{width:100%;height:4px;border-radius:0}\n",
"editorial-studio": ".rx section{border-top:1px solid var(--rx-line)}.rx-hero{border-top:0!important}.rx-header{border-bottom:1px solid var(--rx-line)}.rx-svc-grid{border-top-color:var(--rx-line)}\n",
"modern-minimal": ".rx-eyebrow{color:var(--rx-muted)}\n",
"friendly-color": ".rx-svc{box-shadow:var(--rx-shadow)}\n",
"classic-trust": ".rx-eyebrow{letter-spacing:.14em}\n",
}


def clamp(p, c):
    slope = (c - p) / (PC_W - PHONE_W)
    inter = p - slope * PHONE_W
    return f"clamp({p}px, {inter:.2f}px + {slope*100:.3f}vw, {c}px)"


def vars_block(mode):
    return ";".join(f"--rx-{k.replace('_','-')}:{v}" for k, v in mode.items())


def make_css(s):
    t = s["type"]; sp = s["space"]; r = s["radius"]
    font_link = google_url(s)
    root = [
        f"--rx-font-head:{s['fonts']['heading'][1]}", f"--rx-font-body:{s['fonts']['body'][1]}",
        f"--rx-head-weight:{s['head']['weight']}", f"--rx-head-tracking:{s['head']['tracking']}", f"--rx-head-case:{s['head']['case']}",
        *[f"--rx-{k}:{clamp(t['phone'][k], t['pc'][k])}" for k in ("h1","h2","h3","body","small")],
        *[f"--rx-s{i+1}:{v}px" for i, v in enumerate(sp)],
        f"--rx-s6:{clamp(sp[5]*0.62, sp[5])}".replace("px)", "px)"),
        f"--rx-r-lg:{r['lg']}px", f"--rx-r-sm:{r['sm']}px", f"--rx-r-btn:{r['btn']}px",
        f"--rx-shadow:{s['shadow']}", "--rx-maxw:1160px", "--rx-gutter:clamp(18px, 4vw, 40px)",
    ]
    # s6 is section padding: shrink on phones
    root = [x for x in root if not x.startswith("--rx-s6:")] + [f"--rx-s6:{clamp(round(sp[5]*0.62), sp[6])}"]
    p = s["patterns"]
    out = [f"/* Radix style: {s['id']} ({s['name']}). Generated by design/make_styles.py; edit there, not here.\n   Fonts: {font_link} */",
           ":root{" + ";".join(root) + ";color-scheme:light}",
           ":root{" + vars_block(s["light"]) + "}",
           "@media(prefers-color-scheme:dark){:root:not([data-theme=light]){" + vars_block(s["dark"]) + ";color-scheme:dark}}",
           ":root[data-theme=dark]{" + vars_block(s["dark"]) + ";color-scheme:dark}",
           CORE.strip(), HERO[p["hero"]].strip(), SERVICES[p["services"]].strip(), ABOUT[p["about"]].strip(),
           PROOF[p["proof"]].strip(), CONTACT[p["contact"]].strip(), FOOTER[p["footer"]].strip(), EXTRA.get(s["id"], "").strip()]
    return "\n".join(x for x in out if x) + "\n"


def google_url(s):
    fam = {}
    for role in ("heading", "body"):
        name, _, w = s["fonts"][role]
        fam.setdefault(name, set()).update({w, "400", "600"} if role == "body" else {w})
    parts = []
    for name, ws in fam.items():
        ws = sorted(ws, key=int)
        parts.append("family=" + name.replace(" ", "+") + ":wght@" + ";".join(ws))
    return "https://fonts.googleapis.com/css2?" + "&".join(parts) + "&display=swap"


PATTERN_NOTES = {
    "hero": {"split": "text left, photo right (photo drops below on phones)", "centered": "centered text, wide rounded photo under it",
             "band": "full-width dark band, rule beside the headline, tall photo right", "big-type": "oversized headline, panoramic photo under it",
             "image-cover": "business photo fills the screen behind a dark scrim, white centered text (falls back to a plain band with no photo)",
             "image-left": "business photo fills the hero, dark fade from the left, white text bottom-left (plain band with no photo)"},
    "services": {"cards": "grid of soft cards with an accent bar", "list": "numbered rows with thin rules", "tiles": "chunky tiles on a tinted band",
                 "columns": "open columns under a thin top rule"},
    "about": {"split-media": "photo beside text", "narrow": "single readable column, optional wide photo", "side-label": "heading in a left label column, text right"},
    "proof": {"big-number": "huge star rating with review count", "band": "accent-colored band with the rating", "quote-band": "dark band with rating and any real quotes",
              "centered": "centered rating, quotes in a row"},
    "contact": {"two-col": "phone and address left, hours right", "card": "everything in one rounded card", "band-cta": "tinted band, giant call line, hours beside"},
    "footer": {"simple": "one line, credit on the right", "dark-bar": "dark bar, credit under a thin rule", "centered": "stacked and centered"},
}


def style_json(s):
    return {
        "id": s["id"], "name": s["name"], "family": s["family"], "mood": s["mood"], "fits": s["fits"], "best_for": s["best_for"],
        "fonts": {"heading": {"family": s["fonts"]["heading"][0], "stack": s["fonts"]["heading"][1], "weight": int(s["fonts"]["heading"][2])},
                  "body": {"family": s["fonts"]["body"][0], "stack": s["fonts"]["body"][1], "weight": int(s["fonts"]["body"][2])},
                  "google_css": google_url(s)},
        "headings": s["head"],
        "type_px": s["type"], "breakpoints_px": {"phone": PHONE_W, "pc": PC_W, "stack_below": 820},
        "spacing_px": s["space"], "radius_px": s["radius"], "shadow": s["shadow"],
        "colors": {"light": s["light"], "dark": s["dark"]},
        "buttons": {"primary": "background accent, text on_accent, radius radius_px.btn, min height 48px",
                    "ghost": "transparent, text color, 2px line border"},
        "brand": {"strength": s["brand"]["strength"],
                  "how": "design/brand.py: takes the fact sheet's own color, keeps its hue, and moves its lightness until button text and link text pass 4.5:1 in light and dark. "
                         + ("'muted' lowers saturation first so the style stays calm." if s["brand"]["strength"] == "muted" else "'full' keeps the saturation.")},
        "patterns": {k: {"variant": v, "looks_like": PATTERN_NOTES[k][v]} for k, v in s["patterns"].items()},
        "markup": "design/MARKUP.md",
    }


def main():
    index = []
    for s in S:
        d = os.path.join(HERE, "styles", s["id"]); os.makedirs(d, exist_ok=True)
        json.dump(style_json(s), open(os.path.join(d, "style.json"), "w"), indent=2)
        open(os.path.join(d, "base.css"), "w").write(make_css(s))
        index.append({"id": s["id"], "name": s["name"], "family": s["family"], "mood": s["mood"], "fits": s["fits"], "best_for": s["best_for"]})
    json.dump({"version": 1, "updated": "2026-12-20", "styles": index}, open(os.path.join(HERE, "index.json"), "w"), indent=2)
    print("wrote", len(index), "styles")


if __name__ == "__main__":
    main()
