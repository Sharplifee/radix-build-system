import "jsr:@supabase/functions-js/edge-runtime.d.ts";

// Marauder's Map: Connor's one usage-tracking intake for every website and app (Dec 21 2026).
// Public on purpose (like a pixel): write-only, no reads, no keys on the device.
// Body: {app, platform, version, visitor, session, device, os, ua, events:[{k, n, t, d}]}
// k='rr' carries replay chunks (web), k='frame' carries a masked app screenshot (Apple apps); both can be large, so up to 4 MB per request.
// Dec 21 2026 (v3): a large replay batch may arrive gzipped (content-type application/gzip); up to 40 MB once unpacked.
// On a batch with an 'open', the general area (state, city) is looked up and kept on that event; the address itself is never stored.
// Dec 29 2026 (v4): a busy database is retried with the same short backoff as radix-app. The caller is answered quickly
// with 200 {ok:true,...}; a transient write failure is logged and never returned as 500. Apple apps only clear their
// queue on HTTP 200, so queued replies stay 200.
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "content-type", "Access-Control-Max-Age": "86400" };
const SB = Deno.env.get("SUPABASE_URL")!.replace(/\/$/, "");
const KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const CALLER_MS = 1500;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { ...cors, "content-type": "application/json" } });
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

function keepAlive(task: Promise<unknown>) {
  try { (globalThis as any).EdgeRuntime?.waitUntil?.(task); } catch { /* the write still runs on this isolate */ }
}

// Same retry shape as radix-app v22: three tries, 300 ms then 600 ms, retry 5xx and 429.
async function track(p: unknown): Promise<{ ok: boolean; n: number | null; status: number; detail: string }> {
  let last = { ok: false, n: null as number | null, status: 0, detail: "" };
  for (let i = 0; i < 3; i++) {
    try {
      const r = await fetch(`${SB}/rest/v1/rpc/marauders_map_track`, {
        method: "POST",
        headers: { apikey: KEY, Authorization: "Bearer " + KEY, "Content-Type": "application/json" },
        body: JSON.stringify({ p }),
      });
      const t = await r.text();
      let body: unknown = null; try { body = t ? JSON.parse(t) : null; } catch { body = t; }
      const n = typeof body === "number" ? body : null;
      last = { ok: r.ok, n, status: r.status, detail: r.ok ? "" : String(t).slice(0, 300) };
      if (r.ok || (r.status < 500 && r.status !== 429)) return last;
    } catch (e) {
      last = { ok: false, n: null, status: 0, detail: String(e).slice(0, 300) };
    }
    if (i < 2) await new Promise((ok) => setTimeout(ok, 300 * (i + 1)));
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
    const write = storeVisit(p);
    keepAlive(write);
    const raced = await Promise.race([
      write.then((r) => ({ done: true as const, r })),
      new Promise<{ done: false }>((resolve) => setTimeout(() => resolve({ done: false }), CALLER_MS)),
    ]);
    if (!raced.done) return json({ ok: true, queued: true });
    if (raced.r.ok) return json({ ok: true, n: raced.r.n });
    return json({ ok: true, stored: false });
  } catch (_e) {
    return new Response("", { status: 400, headers: cors });
  }
});
