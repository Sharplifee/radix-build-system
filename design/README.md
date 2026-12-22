# How Radix pages get their look

Only from the designs Connor has picked: https://taste-library-lemon.vercel.app/references.json, read live at every build. No built-in styles, no fallback.

- `references.py`: reads the live list, studies how each picked design is built, then looks at one business (its words, photos, trade, town) next to every pick and judges which suit it and how to adapt them. The label a design was filed under is only a hint. Empty list, or nothing suits = the build stops and says so.
- `style_engine.py`: turns the study into colors, fonts, spacing and layout choices.
- `core.css`: the layouts themselves. They carry no look of their own.
- `preview.py`: made-up sample page for each pick, for looking at. Never published, never a real business.

What is taken: layout, structure, spacing, colors, feel. Never: their words, logo, photos or names. The business's own words and pictures go on the page.
