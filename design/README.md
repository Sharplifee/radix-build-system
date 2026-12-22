# How Radix pages get their look

Only from the designs Connor has picked: https://taste-library-lemon.vercel.app/references.json, read live at every build. No built-in styles, no fallback.

- `references.py`: reads the live list, matches a business type to its picks, studies how a picked design is built, chooses a and b. No pick for that type = the build stops and says which type needs one.
- `style_engine.py`: turns the study into colors, fonts, spacing and layout choices.
- `core.css`: the layouts themselves. They carry no look of their own.
- `preview.py`: made-up sample page for each pick, for looking at. Never published, never a real business.

What is taken: layout, structure, spacing, colors, feel. Never: their words, logo, photos or names. The business's own words and pictures go on the page.
