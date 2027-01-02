# The live Radix app (phone app, review and desk), since Jan 2, 2027

Design 7 with one pipeline: Leads, Queued, In Design, Review, Complete, Delivered, Engaged, then Customers.

- `line.js`, `line.css`: the pipeline, Today, Numbers tabs, delivery, the live references card.
- `build.py design7.html out.html`: takes the old separate screens and the five locked styles out of design 7 and puts these in. Needs node with acorn.
- `publish.py out.html`: saves the live page, publishes to radix-mockup, radix-review and radix-desk together, and checks all three.

To change the live page: edit `line.js` / `line.css`, build from `design7.html.gz` (unzip it first), publish.
The shared record keeps its older places. `curPlace` is what people see, `rxPlace` is what is stored.
