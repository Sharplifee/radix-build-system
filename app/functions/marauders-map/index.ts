import "jsr:@supabase/functions-js/edge-runtime.d.ts";

// Marauder's Map: Connor's one usage-tracking intake for every website and app (Dec 21 2026).
// Public on purpose (like a pixel): write-only, no reads, no keys on the device.
// Body: {app, platform, version, visitor, session, device, os, ua, events:[{k, n, t, d}]}
// k='rr' carries replay chunks (web), k='frame' carries a masked app screenshot (Apple apps); both can be large, so up to 4 MB per request.
// Dec 21 2026 (v3): a large replay batch may arrive gzipped (content-type application/gzip); up to 40 MB once unpacked.
// On a batch with an 'open', the general area (state, city) is looked up and kept on that event; the address itself is never stored.
// Dec 29 2026 (v4): a busy database is retried with the same short backoff as radix-app.
// Dec 29 2026 (v5): HTTP 200 is returned only after marauders_map_track has saved the visit. Apple apps clear their
// local queue on HTTP 200, so a queued or failed write is answered with 503 and Retry-After instead. CORS and the
// success body {ok:true,n} stay the same.
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "content-type", "Access-Control-Max-Age": "86400" };
const SB = Deno.env.get("SUPABASE_URL")!.replace(/\/$/, "");
const KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ATTEMPT_MS = 4000;
const BUDGET_MS = 10000;

function json(body: unknown, status = 200, extra: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), { status, headers: { ...cors, "content-type": "application/json", ...extra } });
}

function unavailable() {
  return json({ ok: false, stored: false }, 503, { "Retry-After": "2" });
}

function clientIp(h: Headers): string | null {
  const x = h.get("x-forwarded-for") || h.get("x-real-ip") || h.get("cf-connecting-ip") || "";
  return x.split(",")[0].trim() || null;
}
async function area(ip: string | null): Promise<Record<string, string> | null> {
  if (!ip) return null;
  try {
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 1500);
    const r = await fetch(`https://ipwho.is/${encodeURIComponent(ip)}?fields=success,country_code,region,region_code,city`, { signal: ctl.signal });
    clearTimeout(t);
    const j = await r.json();
    if (!j || !j.success) return null;
    return { country: j.country_code || "", state: j.region_code || j.region || "", city: j.city || "" };
  } catch (_e) { return null; }
}

// Same retry shape as radix-app v22: three tries, 300 ms then 600 ms, retry 5xx and 429.
// Each attempt is aborted if it runs past ATTEMPT_MS or the remaining write budget.
async function track(p: unknown): Promise<{ ok: boolean; n: number | null; status: number; detail: string }> {
  const deadline = Date.now() + BUDGET_MS;
  let last = { ok: false, n: null as number | null, status: 0, detail: "" };
  for (let i = 0; i < 3; i++) {
    const remaining = deadline - Date.now();
    if (remaining <= 0) {
      last = { ok: false, n: null, status: 0, detail: "write budget exhausted" };
      break;
    }
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), Math.min(ATTEMPT_MS, remaining));
    try {
      const r = await fetch(`${SB}/rest/v1/rpc/marauders_map_track`, {
        method: "POST",
        headers: { apikey: KEY, Authorization: "Bearer " + KEY, "Content-Type": "application/json" },
        body: JSON.stringify({ p }),
        signal: ctl.signal,
      });
      const t = await r.text();
      let body: unknown = null; try { body = t ? JSON.parse(t) : null; } catch { body = t; }
      const n = typeof body === "number" ? body : null;
      last = { ok: r.ok, n, status: r.status, detail: r.ok ? "" : String(t).slice(0, 300) };
      if (r.ok || (r.status < 500 && r.status !== 429)) return last;
    } catch (e) {
      last = { ok: false, n: null, status: 0, detail: String(e).slice(0, 300) };
    } finally {
      clearTimeout(timer);
    }
    if (i < 2) {
      const wait = 300 * (i + 1);
      if (Date.now() + wait >= deadline) break;
      await new Promise((ok) => setTimeout(ok, wait));
    }
  }
  return last;
}

async function storeVisit(p: unknown) {
  const result = await track(p);
  if (!result.ok) console.error("marauders-map store failed", JSON.stringify({ status: result.status, detail: result.detail }));
  return result;
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (req.method !== "POST") return new Response("", { status: 405, headers: cors });
  try {
    let raw: string;
    if ((req.headers.get("content-type") || "").includes("gzip") && req.body) {
      raw = await new Response(req.body.pipeThrough(new DecompressionStream("gzip"))).text();
      if (raw.length > 40000000) return new Response("", { status: 413, headers: cors });
    } else {
      raw = await req.text();
      if (raw.length > 4000000) return new Response("", { status: 413, headers: cors });
    }
    const p = JSON.parse(raw);
    if (!p || typeof p !== "object" || !p.app || !Array.isArray(p.events)) return new Response("", { status: 400, headers: cors });
    const h = req.headers;
    if (!p.ua) p.ua = h.get("user-agent") || "";
    const openEv = p.events.find((e: any) => e && e.k === "open");
    if (openEv) {
      const a = await area(clientIp(h));
      if (a) { openEv.d = { ...(openEv.d || {}), area: a }; p.country = a.country || null; }
    }
    // Test-only: prove a store failure is not answered with 200. Gated to the sprint-test app.
    if (p.app === "radix-sprint-test" && p.sprint_force_store_fail === true) {
      console.error("marauders-map store failed", JSON.stringify({ status: 0, detail: "sprint-test forced store failure" }));
      return unavailable();
    }
    const result = await storeVisit(p);
    if (result.ok) return json({ ok: true, n: result.n });
    return unavailable();
  } catch (_e) {
    return new Response("", { status: 400, headers: cors });
  }
});
