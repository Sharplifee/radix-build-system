# Radix build system

The automatic redesign system for Radix Design. Code only: no keys, no lead data, no built sites live in this repo.

| Folder | What it is |
|---|---|
| `tracker/` | The first-party tracker inlined into every built site (opens, time, device, scrolling, pointer, taps). Never records typed text. Sends to the `radix-track` intake. |
| `template/` | Starting template: fact sheet JSON in, one self-contained page out, with light/dark switch, tracker built in (silent: no notice, banner or pop-up). |
| `runner/` | `publish.py` puts a built page live at `radix-sites.vercel.app/<site_id>` and records it. `deploy_web.py` deploys the host and the build map. |
| `web/` | The site host: one small function that serves any built page by its id. |
| `map/` | The dependency map of all jobs: radix-build-map.vercel.app |

Runs on GitHub Actions. Keys are Actions secrets: `VERCEL_TOKEN`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`.
