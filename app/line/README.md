# The live Radix app (phone app, review and desk), since Jan 2, 2027

Design 7 with one pipeline: Leads, Queued, In Design, Review, Complete, Delivered, Engaged, then Customers.

- `line.js`, `line.css`: the pipeline, Today, Numbers tabs, delivery, the live references card.
- `build.py design7.html out.html`: takes the old separate screens and the five locked styles out of design 7 and puts these in. Needs node with acorn.
- `publish.py out.html`: saves the live page, publishes to radix-mockup, radix-review and radix-desk together, and checks all three.

To change the live page: edit `line.js` / `line.css`, build from the plain design 7 page, publish.
Plain design 7 is the radix-mockup Vercel deployment `dpl_46PPN6z9CYtvRW2PK9Zb8fq6SHYd` (file index.html, md5 1c93362a6c26737ac37cce6d0442fd9f).
Never commit a finished page here: this repo is public and the page carries the lead list.
The shared record keeps its older places. `curPlace` is what people see, `rxPlace` is what is stored.
