// radix-insights: read-only analytics for Radix sites. Called by radix-app (service key in the header) and the insights page job.
// Body: {"now": true} | {"site": "<site_id>"} | {"lead_id": "<lead_id>"} | {"alerts": true, "limit": 50} — any combination.
const URL_ = Deno.env.get("SUPABASE_URL")!;
const KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "authorization, content-type, apikey", "access-control-allow-methods": "POST, OPTIONS" };
Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const auth = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  const apikey = req.headers.get("apikey") || "";
  if (auth !== KEY && apikey !== KEY) return new Response(JSON.stringify({ error: "not allowed" }), { status: 401, headers: { ...cors, "content-type": "application/json" } });
  let p: Record<string, unknown> = {};
  try { p = await req.json(); } catch { p = {}; }
  const body: Record<string, unknown> = {};
  for (const k of ["now", "alerts", "site", "lead_id", "limit"]) if (p[k] !== undefined) body[k] = p[k];
  const r = await fetch(`${URL_}/rest/v1/rpc/radix_insights`, { method: "POST", headers: { apikey: KEY, authorization: `Bearer ${KEY}`, "content-type": "application/json" }, body: JSON.stringify({ p: body }) });
  const txt = await r.text();
  return new Response(r.ok ? txt : JSON.stringify({ error: txt.slice(0, 300) }), { status: r.ok ? 200 : 500, headers: { ...cors, "content-type": "application/json" } });
});
