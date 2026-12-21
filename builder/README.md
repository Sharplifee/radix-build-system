# Builder (job 5)

One lead's fact sheet + one style -> one finished one-page site.

```
python3 builder/build.py --lead <lead_id> --version a|b --out <file.html>
```

- Exit 0 and one line saying what was built; non-zero and one line saying why on failure.
- Reads the fact sheet from `radix_fact_sheets` (`--fact-file f.json` to use a file instead).
- Style: runs `design/pick.py "<business type>" --seed <lead_id>` (first id for a, second for b), loads
  `design/styles/<id>/style.json` + `base.css` + `design/brand.py` brand colour, and writes the markup in
  `design/MARKUP.md`. Builder-only extras use the `b5-` prefix (photo grid, ticks, phone call bar).
  If `design/` is ever missing it falls back to the two marked stand-ins in `builder/standin_styles/`.
- Words: a model rewords the business's own text into headline, subhead, services, about, highlights,
  and (word-for-word only) reviews. Models in order, all free: Groq `openai/gpt-oss-120b`,
  Groq `qwen/qwen3.8-27b`, Groq `openai/gpt-oss-20b`, Cloudflare Workers AI `llama-3.3-70b`.
  Keys come from the environment, else from the saved keys list using `SUPABASE_SERVICE_KEY`.
- Facts check (`facts.py`): every phone, email, price, time and number on the page, and every name the
  model wrote, must be in the fact sheet. One retry with the problems fed back; then the next model;
  then the build fails. Phone, email, address and hours are placed directly from the fact sheet.
- Layout: sections appear only when there is something real to put in them (services, about, photos,
  reviews, visit). One main action: call (else email, else visit). Phone gets a call bar.
- Photos: the business's own, copied to bucket `radix-sites/<site_id>/` as WebP. Skips stock-named
  files, logos, badges, icons, small or odd-shaped images, near-duplicates, and photos with words or
  phone numbers in them (needs `tesseract`; without it that one check is skipped).
- Refuses fact sheets with under 300 characters of the business's own words, not-found pages,
  California addresses, and fact sheets whose status is not `ok`.
- Every page carries: `id="rxTheme"` switch, `data-sec` on every section, `data-track` on every
  button and link that matters, the tracker inlined with `data-site="<site_id>"`, and the footer line
  "Site preview by Williams & Co™". The tracker adds Radix's short disclosure line and footer link by itself; the builder adds no other notice.
- Logs one line per build to `radix_build_log` (job `build`), with seconds, model, style, images.

Needs on the runner: Python 3.10+, `pip install -r builder/requirements.txt`, and
`sudo apt-get install -y tesseract-ocr` for the words-in-photo check.

`test_pages.py <shots_dir> pages...` opens pages at PC and phone size in light and dark and reports
sideways scroll, errors, broken images, theme switch, call bar. `prove.py <work_dir> <leads...>` builds
a and b for each lead, times them and runs the page test.


## Words on the page (Connor, Dec 20, 2026)

Every word on a built page is the business's own, copied word for word from its site: nothing is written, reworded or shortened. `copy_writer.py` only chooses which of their lines goes where (headline, about, services, reviews), by line number. Models are tried in order across all saved Groq and OpenRouter keys, with the corpus's Cloudflare key last; if none answers, simple rules place the lines. Labels like "About" or "Get directions" are the only words the builder adds.
