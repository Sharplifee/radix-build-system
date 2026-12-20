# Stand-ins (job 2, Runner) — temporary

These two files exist only so the Runner can run end to end before jobs 5 and 6 land.
`runner/chain.py` switches them off by itself: it uses `builder/build.py` as soon as that file exists,
and `checker/check.py` as soon as that file exists. Nothing else needs changing. Delete this folder once both are in.

- `build.py` — STAND-IN BUILDER. Same command line as the contract builder. Turns the lead's fact sheet into
  the input of `template/make_site.py` (only facts that are in the sheet; missing facts are left out) and runs it.
  Versions a and b differ only in accent colour; the real design work is job 4/5.
- `check.py` — STAND-IN CHECKER. Same command line and JSON line as the contract checker. It does not judge
  design. It only confirms the parts the contract requires (tracker with the right site id, footer line,
  `rxTheme`, `data-sec`, `data-track`) and fails on any tracking notice. It writes nothing to the database.
