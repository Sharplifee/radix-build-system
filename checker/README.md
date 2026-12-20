# Checker (job 6)

The inspector at the end of the line. Every built version goes through here before it can be published.

```
python3 checker/check.py --lead <lead_id> --version a|b --file <file.html>
```

Prints one JSON line `{"pass": true|false, "score": 0-100, "problems": [...], "site_id": "...", "seconds": n}`.
Exit 0 on pass, 1 on fail (also 1, with the reason in `problems`, if the checker itself crashes). Needs `SUPABASE_URL`
and `SUPABASE_SERVICE_KEY` and Playwright with Chromium (falls back to `/usr/bin/google-chrome` if Playwright's own browser is missing).

The site id it expects comes from `--site-id`, else `RX_SITE_ID` (the runner sets it), else it is worked out the same way as
`runner/chain.py` does: `<slug of lead name>-<first 6 of lead id>-<version>`.

Writes: one row to `radix_site_checks`, one line per check plus a `done` line to `radix_build_log` (job `check`),
and screenshots to private bucket `radix-reads/<lead_id>/built-<version>-pc.jpg` and `-phone.jpg`.
Test flags: `--no-save` writes nothing, `--no-vision` skips the look check, `--keep DIR` keeps screenshots and a full report.

## The checks (weights in `rules.py`, out of 100)

| # | Name | Weight | Hard fail | What it looks at |
|---|---|---|---|---|
| 1 | `loads` | 10 | yes | Real browser at PC 1366x900 and phone 390x844 (iPhone, 2x). Script errors or console errors fail. |
| 2 | `layout` | 12 | yes | Sideways scroll, any element wider than the screen, text cut off, text overlapping text. Both sizes, light and dark. |
| 3 | `theme` | 10 | when severe | `#rxTheme` flips the theme and back, the background changes, text contrast in both themes (WCAG 4.5:1, 3:1 for big text). Hard fail if the switch does nothing or a theme is unreadable (over 1/5 of text, or anything under 2:1). |
| 4 | `facts` | 18 | yes | Business name, every phone, email, address, zip, hours line, link, price, "since" year, "N years", %, rating and "N+ customers" on the page must be in the fact sheet. No fact sheet = fail. |
| 5 | `filler` | 10 | yes | Lorem/placeholder/sample text, `{{ }}`, `undefined`, example.com, 555 numbers, placeholder pictures, empty sections, broken pictures, links that go nowhere (`#`, empty `tel:`/`mailto:`, missing anchors, outside links that answer 404/410 or do not resolve). |
| 6 | `images` | 8 | no | Pictures sharp for their size (PC 0.9x, phone 1.4x), not stretched, logo and pictures traceable to the fact sheet. |
| 7 | `main_action` | 7 | no | A visible main button exists and works: call link dials a fact-sheet number, email link is the fact-sheet email, anchors exist. |
| 8 | `required` | 10 | yes | Tracker inlined once with the right `data-site` and it starts; footer "Site preview by Williams & Co™"; `rxTheme`; `data-sec` on every section; `data-track` on every button and call/email link; viewport tag. Radix's own disclosure line (with OK and Details) and the footer link "How this preview is measured" must show on both sizes. **Any other notice, cookie/consent banner, `data-rx-notice`, or Supabase key in the page is a hard fail.** |
| 9 | `not_chain` | 5 | yes | Chain/franchise names, the reader's own `chain`/`skip` flags, franchise wording in the fact sheet, California addresses. |
| 10 | `look` | 7 | no | PC and phone screenshots to Gemini (lite model, keys 478 then 479, 482-485 from the saved keys list; never 445, never OpenAI). Seven fixed yes/no questions. |
| 11 | `a_b_differ` | 3 | no | Once the other version has been checked: compares the first screen of both screenshots and the style signature (fonts, colours, button shape, section order). |

Pass = no hard fail and score at least 70. A check that could not run (look check with no key, a/b before the other exists) is left out of the score rather than counted as zero, and says so in `problems`.

While checking, the tracker runs but its sends to `radix-track` are answered locally, so checks never show up in Connor's visit numbers.

## For the builder (job 5)

- If you inline a picture as `data:`, put its original link in `data-orig="..."` so the checker can trace it to the fact sheet.
- Tag every button and every `tel:`/`mailto:` link with `data-track`, the main one `data-track="cta-..."`.
- Do not print an empty `mailto:` or `tel:` when the fact sheet has no email or phone (the starting template does; the checker fails it).

## Proof scripts

- `tests/run_real.py <lead ids>`: builds a and b for each lead (real builder if present, else the runner's stand-in) and checks both.
- `tests/break_copies.py --lead <id> --file <good.html>`: makes 20 broken copies of a good page and shows each fails for the right reason.
