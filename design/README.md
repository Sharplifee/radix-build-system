# design/: the Radix style library (job 4)

Ten finished looks the builder picks from, two per lead, so every site looks designed on purpose and version a and b look clearly different.
Gallery: https://radix-styles.vercel.app

| File | What it is |
|---|---|
| `index.json` | Every style: `id`, `name`, `family`, `mood`, `fits` (business types), `best_for` (the types it suits most) |
| `styles/<id>/style.json` | Fonts (+ Google Fonts link), light and dark colors, type sizes for phone and PC, spacing, corners, shadow, buttons, section patterns, brand-color rule |
| `styles/<id>/base.css` | The styling, all driven by `--rx-*` CSS variables. Light and dark both inside. |
| `MARKUP.md` | The page markup every `base.css` expects. Build to this. |
| `pick.py` | `python3 design/pick.py "<business type>" [--seed <lead_id>] [--json]` → two different style ids |
| `brand.py` | `brand_color(fact_sheet)` and `brand_css(style, hex)`: uses the business's own color, fitted so text stays readable |
| `preview.py` | Builds a preview per style + the gallery; `render()` is a working reference renderer |
| `contrast.py` | Readability check (WCAG AA 4.5:1) on every text color pair, light and dark, plus 12 brand colors → `contrast-report.md` |
| `test_pick.py` | Tests `pick.py` on the 20 most common lead types and 21 more → `pick-test.md` |
| `check_previews.py` | Opens every preview in Chrome at PC and phone size, light and dark: axe-core contrast, sideways scroll, theme switch, screenshots → `preview-check.md` |
| `make_styles.py` | The one place styles are defined. Edit here, run it, commit the files it writes. |
| `references.md` | Reference sites, chosen by Claude (no approval needed) |

Adding a style: add a dict to `S` in `make_styles.py` (pick existing pattern variants or add one), run it, then run `contrast.py` and `test_pick.py`.
Push to `main` and the "Design gallery" workflow re-checks everything and republishes the gallery.
