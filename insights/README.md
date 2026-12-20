# insights (job 7: site analytics)

Data from the tracker (`tracker/tracker.js`) lands in `radix_site_events` through the write-only `radix-track` intake.

| Piece | What it does |
|---|---|
| Disclosure | The tracker shows one short line once per device ("This preview was made for your business. We measure how it is viewed…", Details, OK) and adds a footer link "How this preview is measured" to `radix-sites.vercel.app/privacy`. Never blocks the page. |
| Links per recipient | `radix_make_link(site, name, role, channel, contact)` (service key only) or `insights/make_link.py`. Returns `radix-sites.vercel.app/<site>?r=<tag>`. Stored in `radix_recipients`. |
| Devices and forwarding | View `radix_link_devices`: every device that opened each link, in order; device 2+ on one link = forwarded. View `radix_recipient_summary`: per link, devices, phones/tablets/desktops, forwards, opens, time, scroll. |
| Alerts to Connor | Trigger on each `open`: first open of a link, a new device on a link (forwarded), first open of an untagged site → `radix_alerts`. Links tagged `desk` (Connor's own) and automated browsers are ignored. |
| radix-insights | Edge function, service key only. `{"now":true}` who is on a site in the last 60 seconds; `{"site":id}` or `{"lead_id":id}` summary, device mix, section time, recipients, heat map paths; `{"alerts":true}`. |
| Heat maps | `insights/heatmap.py` draws taps and pointer movement over the page's own screenshot, PC and phone, with a scroll band. Saved to `radix-reads/heatmaps/<site>-pc.png` / `-phone.png`. Runs hourly. |
| Tracker refresh | `insights/refresh_tracker.py` puts the current tracker into every published site. Runs on every tracker change. |

Workflow `insights.yml` runs all three; `action=link` makes a link by hand.
