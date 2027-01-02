// radix-app: the only thing the Radix app page talks to (Job 1, App connection). Dec 20, 2026.
// The page has no login and holds no key, so this function is deliberately narrow: a fixed list of named actions,
// only on the Radix tables, with size limits and a per-caller rate limit. POST { action, device?, ...args } -> JSON.
//   state       { since? }                      rows of the shared record changed since a cursor
//   move        { moves:[{lead_id,place,day,deal,at}] }   last write wins per lead (by the device's clock)
//   queue_build { lead_id, at? }                adds a 'queued' row to radix_build_jobs (one open job per lead)
//   builds      { lead_ids:[...] } | { recent:true }   build status and both links
//   lead_media  { lead_id }                     short-lived links to saved screenshots, plus the record's social links
//   visits      { site? | lead_id? | now:true | alerts:true } passes through to job 7's radix-insights (calm "not connected" if absent)
//   leads       {}                           the live list of target businesses (gzip)
//   settings    {} | { put:{std,goal,plan}, at }   the shared standard, goal and revenue targets; newest change wins
//   log         { events:[{kind,lead_id?,detail?,at?}] }  the app's own event log, into radix_events
import "jsr:@supabase/functions-js/edge-runtime.d.ts";

const SB = Deno.env.get("SUPABASE_URL")!.replace(/\/$/, "");
const KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const H = { apikey: KEY, Authorization: "Bearer " + KEY, "Content-Type": "application/json" };
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Max-Age": "86400" };
const J = (o: unknown, code = 200) => new Response(JSON.stringify(o), { status: code, headers: { ...CORS, "Content-Type": "application/json" } });

const PLACES = new Set(["lead", "queued", "inbuild", "ready", "sent", "followup", "offer", "closed", "lost"]);
const OPEN = ["queued", "reading", "building", "checking"];
const ID = /^[A-Za-z0-9_\-]{3,100}$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const MAX_BODY = 400_000, MAX_DEAL = 40_000, MAX_MOVES = 300, MAX_IDS = 800, MAX_LOG = 100;

// Rate limit per caller (per IP, per running instance): 300 calls a minute, 40 build requests a minute.
const hits = new Map<string, number[]>();
function limited(key: string, max: number) {
  const now = Date.now(), a = (hits.get(key) || []).filter((t) => now - t < 60_000);
  a.push(now); hits.set(key, a); if (hits.size > 5000) hits.clear();
  return a.length > max;
}

async function db(path: string, init: RequestInit = {}) {
  let last = { ok: false, status: 0, body: null as any };
  for (let i = 0; i < 3; i++) {
    const r = await fetch(`${SB}/rest/v1/${path}`, { ...init, headers: { ...H, ...(init.headers || {}) } });
    const t = await r.text();
    let body: unknown = null; try { body = t ? JSON.parse(t) : null; } catch { body = t; }
    last = { ok: r.ok, status: r.status, body: body as any };
    if (r.ok || (r.status < 500 && r.status !== 429)) return last;
    await new Promise((ok) => setTimeout(ok, 300 * (i + 1)));
  }
  return last;
}
const inList = (ids: string[]) => `in.(${ids.map((i) => `"${i}"`).join(",")})`;

async function event(kind: string, lead_id: string | null, detail: unknown) {
  await db("radix_events", { method: "POST", headers: { Prefer: "return=minimal" }, body: JSON.stringify({ kind, lead_id, detail }) }).catch(() => {});
}
async function buildLog(lead_id: string | null, step: string, ok: boolean, detail: unknown) {
  await db("radix_build_log", { method: "POST", headers: { Prefer: "return=minimal" }, body: JSON.stringify({ lead_id, job: "app", step, ok, detail }) }).catch(() => {});
}
async function leadsExist(ids: string[]) {
  const out = new Set<string>();
  for (let i = 0; i < ids.length; i += 150) {
    const r = await db(`lead_engine_leads?select=id&id=${inList(ids.slice(i, i + 150))}`);
    if (r.ok) for (const x of r.body) out.add(x.id);
  }
  return out;
}
const isCalifornia = (addr: string | null) => !!addr && /(,\s*CA\b(\s+\d{5})?|California)/.test(addr);

async function sign(bucket: string, path: string, secs = 900, width = 0) {
  const r = await fetch(`${SB}/storage/v1/object/sign/${bucket}/${path}`, { method: "POST", headers: H, body: JSON.stringify({ expiresIn: secs, ...(width ? { transform: { width, resize: "contain" } } : {}) }) });
  if (!r.ok) return null;
  const j = await r.json().catch(() => null);
  return j && j.signedURL ? `${SB}/storage/v1${j.signedURL}` : null;
}
async function listDir(bucket: string, prefix: string) {
  const r = await fetch(`${SB}/storage/v1/object/list/${bucket}`, { method: "POST", headers: H, body: JSON.stringify({ prefix, limit: 100 }) });
  if (!r.ok) return [] as string[];
  const j = await r.json().catch(() => []);
  return (j || []).map((o: any) => o.name as string);
}
const pickUrl = (v: any): string | null => {
  if (!v) return null;
  if (typeof v === "string") return v;
  // only text is a link: some records keep a number (a follower count) under the same name
  if (typeof v === "object") return [v.u, v.url, v.f].find((x) => typeof x === "string" && x) || null;
  return null;
};
function social(rec: any) {
  const s = (rec && rec.social) || {}, out: Record<string, string> = {};
  const fb = s.fb, ig = s.ig;
  const fbu = pickUrl(fb) || (fb && typeof fb === "object" && fb.h ? "https://www.facebook.com/" + fb.h : null);
  const igu = pickUrl(ig) || (ig && typeof ig === "object" && ig.h ? "https://www.instagram.com/" + ig.h + "/" : null);
  if (fbu) out.fb = /^https?:/.test(fbu) ? fbu : "https://www.facebook.com/" + fbu;
  if (igu) out.ig = /^https?:/.test(igu) ? igu : "https://www.instagram.com/" + igu.replace(/^@/, "") + "/";
  const w = rec && rec.website;
  if (w && /facebook\.com/i.test(w) && !out.fb) out.fb = w;
  if (w && /instagram\.com/i.test(w) && !out.ig) out.ig = w;
  return out;
}


// ---- leads (Dec 21 2026): the app loads the live lead list instead of relying only on the copy built into the page ----
// A business is listed when it is a real target: no website, a dead/down/starter site, social only, or a working site
// that was graded and has problems. Left out: not on Google Maps at all (can't confirm it is open), dormant, California.
let LEADS_CACHE: { at: number; rows: any[]; drop: string[] } | null = null;
const arr = (v: any) => (Array.isArray(v) ? v : []);
function appLead(r: any) {
  const pr = r.profile || {}, so = r.social || {}, sig = arr(r.signals);
  const lk: Record<string, string> = {};
  for (const [k, v] of Object.entries(so)) { const u = pickUrl(v); if (u && /^https?:/.test(u)) lk[k] = u; }
  const emails = arr(pr.emails).length ? arr(pr.emails) : arr(pr.card?.emails);
  const o: any = { id: r.id, name: r.name, niche: r.niche || "", city: r.city || "", phone: r.phone || undefined, web: r.website || undefined,
    rating: r.rating != null ? Number(r.rating) : undefined, rev: r.reviews || 0, tier: r.tier || "C", score: r.score || 0, sk: r.site_kind || "none",
    pres: r.presence || undefined, alive: r.alive || undefined, angle: r.angle || "", found: pr.found || "",
    why: sig.map((x: any) => (Array.isArray(x) ? x[0] : x)).filter(Boolean).join("; ") || undefined,
    choke: arr(r.choke_points).join("; ") || undefined, press: arr(r.pressure).join("; ") || undefined,
    ab: typeof pr.about === "string" ? pr.about.slice(0, 220) : undefined, upd: r.updated_at, inpipe: false, live: 1 };
  if (r.site_kind === "ok" && r.vision?.v) o.vd = r.vision.v; // redesign = dated, maybe = plain
  if (Object.keys(lk).length) o.lk = lk;
  if (emails.length) { o.email = emails[0]; o.emails = emails.slice(0, 5); }
  if (pr.owner) o.owner = pr.owner;
  for (const k of Object.keys(o)) if (o[k] === undefined) delete o[k];
  return o;
}
function isTarget(r: any) {
  const res = r.profile?.verified?.result || "";
  if (/Nothing found - not on Google Maps/i.test(res)) return false;
  if (r.alive === "dormant") return false;
  if (isCalifornia(r.address)) return false;
  if (r.profile?.chain || r.profile?.skip || r.profile?.closed) return false;
  if (["none", "dead", "social", "down", "starter"].includes(r.site_kind)) return true;
  if (r.site_kind !== "ok") return false;
  if (isModern(r)) return false;
  const v = r.vision?.v;
  if (v === "redesign" || v === "maybe") return true;
  // not graded, or the grader could not see it: only when something is plainly wrong with the site
  return arr(r.signals).some((x: any) => HARD.test(Array.isArray(x) ? x[0] : x));
}
const HARD = /Website broken|Site disabled|Parked|Not built for phones|Old site builder|Not secure|Stale|Social page only|Booking page only|free web address/i;
// Graded as current-looking, or clearly a chain / big company / government: never a lead (Dec 21 2026).
const isModern = (r: any) => r.site_kind === "ok" && (r.vision?.v === "skip" || r.vision?.size === "large");
const LEADS_CACHE_PATH = "lead-engine/radix-app/leads-cache.json";
const LEADS_FRESH_MS = 6 * 60 * 60_000;
let LEADS_BUILD: Promise<{ at: number; rows: any[]; drop: string[] }> | null = null;

async function readStoredLeads() {
  try {
    const r = await fetch(`${SB}/storage/v1/object/${LEADS_CACHE_PATH}`, { headers: H });
    if (!r.ok) return null;
    const j = await r.json();
    if (!j || !Array.isArray(j.rows) || !Array.isArray(j.drop) || !j.at) return null;
    return j as { at: number; rows: any[]; drop: string[] };
  } catch { return null; }
}
async function writeStoredLeads(cache: { at: number; rows: any[]; drop: string[] }) {
  try {
    await fetch(`${SB}/storage/v1/object/${LEADS_CACHE_PATH}`, {
      method: "POST",
      headers: { ...H, "Content-Type": "application/json", "x-upsert": "true" },
      body: JSON.stringify(cache),
    });
  } catch { /* the desk can still use the in-memory list */ }
}
async function buildLeads() {
  const out: any[] = [], drop: string[] = [];
  const page = 500;
  // One page at a time. Six wide reads left connections idle and the desk timed out.
  for (let off = 0; off < 50_000; off += page) {
    const r = await db(`lead_engine_leads?select=id,name,niche,city,address,phone,website,rating,reviews,tier,score,site_kind,presence,alive,angle,signals,choke_points,pressure,social,profile,vision,updated_at&order=id&limit=${page}&offset=${off}`);
    if (!r.ok) throw new Error("lead list read failed " + r.status);
    out.push(...r.body.filter(isTarget).map(appLead));
    drop.push(...r.body.filter((x: any) => isModern(x) || x.profile?.closed).map((x: any) => x.id));
    if (r.body.length < page) break;
  }
  const cache = { at: Date.now(), rows: out, drop };
  LEADS_CACHE = cache;
  await writeStoredLeads(cache);
  return cache;
}
function scheduleLeadRefresh() {
  if (LEADS_BUILD) return;
  LEADS_BUILD = buildLeads().catch((e) => {
    console.error("lead refresh failed", String(e).slice(0, 200));
    throw e;
  }).finally(() => { LEADS_BUILD = null; });
  // The desk must not wait on a rebuild. Keep the isolate alive long enough to finish when the runtime allows it.
  try { (globalThis as any).EdgeRuntime?.waitUntil?.(LEADS_BUILD); } catch { /* the next read still serves the stored list */ }
}
async function allLeads() {
  if (LEADS_CACHE) return LEADS_CACHE;
  const stored = await readStoredLeads();
  if (stored) {
    LEADS_CACHE = stored;
    return stored;
  }
  // The desk never rebuilds the list. The refresh job writes the stored file.
  return { at: 0, rows: [], drop: [], refreshing: true } as { at: number; rows: any[]; drop: string[]; refreshing?: boolean };
}
// client projects made by hand before the builder existed: in the pipeline, not in the lead list
const ROSTER = new Set(["oteo", "oteopriv", "mckell", "sleepy", "moto", "summit", "bosch", "legacy"].map((x) => "roster_" + x));
async function buildsPaused() {
  const r = await db("radix_settings?select=value&key=eq.builds_paused");
  if (!r.ok) return true; // fail closed: if the stop flag cannot be read, do not start a build
  const v = r.body[0]?.value;
  if (v == null) return true; // no row means the Dec 28 stop is still in force
  if (v === false || v?.paused === false) return false;
  return true;
}
async function gz(req: Request, obj: unknown) {
  const body = JSON.stringify(obj);
  if (!(req.headers.get("accept-encoding") || "").includes("gzip")) return new Response(body, { headers: { ...CORS, "Content-Type": "application/json" } });
  const stream = new Blob([body]).stream().pipeThrough(new CompressionStream("gzip"));
  return new Response(stream, { headers: { ...CORS, "Content-Type": "application/json", "Content-Encoding": "gzip" } });
}

const LIM: Record<string, [number, number]> = { sites: [1, 10000], contact: [1, 100], close: [1, 100], price: [300, 10000], cost: [0, 10000], days: [1, 7], comm: [0, 100], ref: [0, 10000], quiet: [1, 60] };
function cleanSettings(p: any) {
  if (!p || typeof p !== "object" || JSON.stringify(p).length > 6000 || !p.std || !p.goal) return null;
  const std: Record<string, number> = {};
  for (const [k, [lo, hi]] of Object.entries(LIM)) {
    if (p.std[k] === undefined) { if (k === "comm" || k === "ref" || k === "quiet") continue; return null; }
    const n = Number(p.std[k]); if (!Number.isFinite(n) || n < lo || n > hi) return null; std[k] = n;
  }
  const amt = Number(p.goal.amt); if (!(amt > 0 && amt <= 1e9) || !["revenue", "profit"].includes(p.goal.type) || !DAY.test(String(p.goal.date))) return null;
  const goal = { amt, type: p.goal.type, date: String(p.goal.date) };
  let plan: any = null;
  if (p.plan) {
    const q = p.plan, num = (x: any) => (x == null ? null : Number.isFinite(Number(x)) ? Number(x) : null);
    if (!Array.isArray(q.amts) || q.amts.length > 5) return null;
    plan = { amts: q.amts.map((x: any) => Math.min(1e9, Math.max(0, Number(x) || 0))), by: null, months: Math.min(36, Math.max(1, Number(q.months) || 4)),
      bys: (Array.isArray(q.bys) ? q.bys : []).slice(0, 5).map((x: any) => (DAY.test(String(x)) ? String(x) : null)), syn: num(q.syn), sig: typeof q.sig === "string" ? q.sig.slice(0, 500) : null };
    while (plan.bys.length < plan.amts.length) plan.bys.push(null);
    if (Array.isArray(q.off)) plan.off = q.off.slice(0, 5).map(Boolean);
    if (num(q.base) != null) plan.base = num(q.base);
  }
  return { std, goal, plan };
}

async function insightsCall(body: unknown) {
  try {
    const r = await fetch(`${SB}/functions/v1/radix-insights`, { method: "POST", headers: H, body: JSON.stringify(body) });
    if (r.status === 404) return { connected: false };
    const t = await r.text();
    if (!r.ok) return { connected: false, error: `radix-insights answered ${r.status}` };
    try { return { connected: true, ...JSON.parse(t) }; } catch { return { connected: false, error: "radix-insights gave no JSON" }; }
  } catch (e) { return { connected: false, error: String(e).slice(0, 200) }; }
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return J({ error: "POST only" }, 405);
  const ip = (req.headers.get("x-forwarded-for") || "").split(",")[0].trim() || "anon";
  const raw = await req.text();
  if (raw.length > MAX_BODY) return J({ error: "too big" }, 413);
  let a: any; try { a = JSON.parse(raw); } catch { return J({ error: "bad json" }, 400); }
  const action = String(a.action || ""), device = String(a.device || "").slice(0, 60) || null;
  if (limited(ip, 300)) return J({ error: "slow down" }, 429);
  const t0 = Date.now();
  try {
    switch (action) {
      case "state": {
        const since = typeof a.since === "string" && !isNaN(Date.parse(a.since)) ? a.since : "1970-01-01T00:00:00Z";
        const rows: any[] = [];
        if (Array.isArray(a.lead_ids)) {
          const ids = a.lead_ids.map(String).filter((x: string) => ID.test(x)).slice(0, MAX_IDS);
          for (let i = 0; i < ids.length; i += 150) {
            const r = await db(`radix_app_state?select=lead_id,place,day,deal,at,device,updated_at&lead_id=${inList(ids.slice(i, i + 150))}`);
            if (!r.ok) return J({ error: "state read failed", status: r.status }, 502);
            rows.push(...r.body);
          }
          return J({ ok: true, rows, cursor: since, server_now: new Date().toISOString() });
        }
        let off = 0;
        for (;;) {
          const r = await db(`radix_app_state?select=lead_id,place,day,deal,at,device,updated_at&updated_at=gt.${encodeURIComponent(since)}&order=updated_at.asc&limit=1000&offset=${off}`);
          if (!r.ok) return J({ error: "state read failed", status: r.status }, 502);
          rows.push(...r.body); if (r.body.length < 1000 || rows.length >= 20000) break; off += 1000;
        }
        const cursor = rows.length ? rows[rows.length - 1].updated_at : since;
        return J({ ok: true, rows, cursor, server_now: new Date().toISOString() });
      }
      case "move": {
        const moves: any[] = Array.isArray(a.moves) ? a.moves : a.lead_id ? [a] : [];
        if (!moves.length) return J({ error: "no moves" }, 400);
        if (moves.length > MAX_MOVES) return J({ error: `at most ${MAX_MOVES} moves a call` }, 400);
        const clean: any[] = [], bad: any[] = [];
        for (const m of moves) {
          const id = String(m.lead_id || ""), place = String(m.place || ""), at = Number(m.at);
          const day = m.day ? String(m.day) : null, deal = m.deal ?? null;
          if (!ID.test(id) || !PLACES.has(place) || !Number.isFinite(at) || at <= 0 || (day && !DAY.test(day))) { bad.push({ lead_id: id, why: "bad fields" }); continue; }
          if (deal !== null && (typeof deal !== "object" || JSON.stringify(deal).length > MAX_DEAL)) { bad.push({ lead_id: id, why: "deal too big" }); continue; }
          clean.push({ lead_id: id, place, day, deal, at: Math.round(at), device });
        }
        const exist = await leadsExist([...new Set(clean.map((m) => m.lead_id))]);
        ROSTER.forEach((id) => exist.add(id));
        const real = clean.filter((m) => exist.has(m.lead_id));
        clean.filter((m) => !exist.has(m.lead_id)).forEach((m) => bad.push({ lead_id: m.lead_id, why: "unknown lead" }));
        let taken: any[] = [];
        if (real.length) {
          const r = await db("rpc/radix_app_put", { method: "POST", body: JSON.stringify({ rows: real }) });
          if (!r.ok) return J({ error: "save failed", status: r.status, detail: String(JSON.stringify(r.body)).slice(0, 300) }, 502);
          taken = r.body || [];
        }
        const tk = new Set(taken.map((x: any) => x.lead_id));
        await event("app.move", real.length === 1 ? real[0].lead_id : null, { device, sent: moves.length, taken: taken.length, older: real.filter((m) => !tk.has(m.lead_id)).map((m) => m.lead_id).slice(0, 50), rejected: bad.slice(0, 50), places: real.slice(0, 50).map((m) => [m.lead_id, m.place, m.day]), ms: Date.now() - t0 });
        return J({ ok: true, taken: taken.map((x: any) => ({ lead_id: x.lead_id, at: x.at, updated_at: x.updated_at })), older: real.filter((m) => !tk.has(m.lead_id)).map((m) => m.lead_id), rejected: bad });
      }
      case "queue_build": {
        if (await buildsPaused()) {
          await event("app.queue_build", String(a.lead_id || "") || null, { device, skipped: "builds_paused" });
          return J({ ok: false, skipped: "builds_paused" });
        }
        if (limited(ip + ":qb", 40)) return J({ error: "slow down" }, 429);
        const id = String(a.lead_id || "");
        if (!ID.test(id)) return J({ error: "bad lead_id" }, 400);
        const lr = await db(`lead_engine_leads?select=id,name,address&id=eq.${encodeURIComponent(id)}`);
        if (!lr.ok || !lr.body.length) return J({ error: "unknown lead" }, 404);
        if (isCalifornia(lr.body[0].address)) {
          await buildLog(id, "queue_build", false, { skipped: "california", device });
          await event("app.queue_build", id, { device, skipped: "california" });
          return J({ ok: false, skipped: "california" });
        }
        const open = await db(`radix_build_jobs?select=id,lead_id,status,requested_at&lead_id=eq.${encodeURIComponent(id)}&status=${inList(OPEN)}&limit=1`);
        if (open.ok && open.body.length) {
          await event("app.queue_build", id, { device, already: open.body[0].id });
          return J({ ok: true, already: true, job: open.body[0] });
        }
        const ins = await db("radix_build_jobs", { method: "POST", headers: { Prefer: "return=representation" }, body: JSON.stringify({ lead_id: id, status: "queued" }) });
        if (!ins.ok) {
          // the one-open-job rule can race another device: read the open job back
          const again = await db(`radix_build_jobs?select=id,lead_id,status,requested_at&lead_id=eq.${encodeURIComponent(id)}&status=${inList(OPEN)}&limit=1`);
          if (again.ok && again.body.length) return J({ ok: true, already: true, job: again.body[0] });
          await buildLog(id, "queue_build", false, { status: ins.status, error: ins.body, device });
          await event("app.error", id, { action: "queue_build", status: ins.status, error: ins.body });
          return J({ error: "could not add the build", status: ins.status }, 502);
        }
        const job = ins.body[0];
        const kick = await db("rpc/radix_kick_build_queue", { method: "POST", body: "{}" }).catch((e) => ({ ok: false, status: 0, body: String(e) }));      // start building now; the 10-minute timer is the backup
        await buildLog(id, "queue_build", true, { job: job.id, device, started: kick.ok, ms: Date.now() - t0 });
        await event("app.queue_build", id, { device, job: job.id });
        return J({ ok: true, job });
      }
      case "leads": {
        const cache = await allLeads();
        const since = Number(a.since) || 0;
        let rows = cache.rows;
        if (since > 0) rows = rows.filter((r: any) => !r.upd || Date.parse(r.upd) > since);
        const paged = a.limit != null || a.offset != null;
        const offset = Math.max(0, Number(a.offset) || 0);
        const limit = paged ? Math.min(500, Math.max(1, Number(a.limit) || 400)) : rows.length;
        const page = paged ? rows.slice(offset, offset + limit) : rows;
        const stale = !cache.at || Date.now() - cache.at > LEADS_FRESH_MS;
        // Do not hold the desk on the event log. A slow insert was delaying the stored list.
        event("app.leads", null, { device, sent: page.length, total: rows.length, offset, ms: Date.now() - t0, stale, cache_at: cache.at || 0 }).catch(() => {});
        return await gz(req, {
          ok: true, leads: page, drop: offset === 0 ? cache.drop : [], total: rows.length, offset, limit,
          more: paged && offset + page.length < rows.length, cache_at: cache.at || 0, stale,
          refreshing: !!(cache as any).refreshing || !!LEADS_BUILD, server_now: new Date().toISOString(),
        });
      }
      case "builds": {
        let jobs: any[] = [];
        if (a.finished) { // every design that is built, for the "Finished designs" list (Connor, Dec 23 2026)
          const r = await db(`radix_build_jobs?select=id,lead_id,status,requested_at,started_at,finished_at,error,site_a,site_b,link_a,link_b,attempts,step_at&status=eq.published&order=finished_at.desc&limit=300`);
          if (!r.ok) return J({ error: "finished designs could not be read" }, 502);
          jobs = r.body;
        } else if (a.recent) {
          const since = new Date(Date.now() - 7 * 864e5).toISOString();
          const r = await db(`radix_build_jobs?select=id,lead_id,status,requested_at,started_at,finished_at,error,site_a,site_b,link_a,link_b,attempts,step_at&status=in.(published,failed)&finished_at=gt.${since}&order=finished_at.desc&limit=40`);
          if (!r.ok) return J({ ok: true, connected: false, jobs: {} });
          jobs = r.body;
        } else {
          const ids = (Array.isArray(a.lead_ids) ? a.lead_ids : []).map(String).filter((x: string) => ID.test(x)).slice(0, MAX_IDS);
          if (!ids.length) return J({ ok: true, connected: true, jobs: {} });
          for (let i = 0; i < ids.length; i += 150) {
            const r = await db(`radix_build_jobs?select=id,lead_id,status,requested_at,started_at,finished_at,error,site_a,site_b,link_a,link_b,attempts,step_at&lead_id=${inList(ids.slice(i, i + 150))}&order=requested_at.desc&limit=2000`);
            if (!r.ok) return J({ ok: true, connected: false, jobs: {}, note: `build table answered ${r.status}` });
            jobs.push(...r.body);
          }
        }
        const latest: Record<string, any> = {};
        for (const j of jobs) if (j.status !== "cancelled" && (!latest[j.lead_id] || Date.parse(j.requested_at) > Date.parse(latest[j.lead_id].requested_at))) latest[j.lead_id] = j; // a cancelled run (stopped on purpose) never hides the last real result
        // A failed rebuild never hides versions that are already live: fall back to the newest published run.
        for (const id of Object.keys(latest)) if (latest[id].status === "failed") {
          const ok = jobs.filter((j) => j.lead_id === id && j.status === "published").sort((x, y) => Date.parse(y.requested_at) - Date.parse(x.requested_at))[0];
          if (ok) latest[id] = { ...ok, rebuild_failed: latest[id].error || true };
        }
        // a version the inspector held back is not a live site: never hand out its link
        for (const j of Object.values(latest) as any[]) for (const v of ["a", "b"]) if (j.status === "published" && new RegExp("\\bversion " + v + " failed", "i").test(j.error || "")) { j["link_" + v] = null; j["site_" + v] = null; j["held_" + v] = true; }
        // links can also come from the publisher's own record
        const need = Object.values(latest).filter((j: any) => j.status === "published" && (!j.link_a || !j.link_b)).map((j: any) => j.lead_id);
        if (need.length) {
          const s = await db(`radix_sites?select=site_id,lead_id,version,url&lead_id=${inList(need)}`);
          if (s.ok) for (const x of s.body) { const j = latest[x.lead_id]; if (!j) continue; if (x.version === "a" && !j.link_a && !j.held_a) { j.link_a = x.url; j.site_a = j.site_a || x.site_id; } if (x.version === "b" && !j.link_b && !j.held_b) { j.link_b = x.url; j.site_b = j.site_b || x.site_id; } }
        }
        // Human look gate (Connor, Dec 20, 2026): a design counts as looked at once someone opened it from the app (tag desk) after it was built.
        const sites = Object.values(latest).flatMap((j: any) => [j.site_a, j.site_b]).filter(Boolean);
        if (sites.length) {
          const ev = await db(`radix_site_events?select=site,at&ua=not.ilike.*headless*&kind=eq.open&tag=eq.desk&site=${inList(sites)}&order=at.desc&limit=5000`);
          if (ev.ok) {
            const last: Record<string, string> = {};
            for (const x of ev.body) if (!last[x.site]) last[x.site] = x.at;
            for (const j of Object.values(latest) as any[]) {
              const since = Date.parse(j.finished_at || j.requested_at || 0);
              for (const v of ["a", "b"]) { const t = last[j["site_" + v]]; j["seen_" + v] = t && Date.parse(t) >= since - 60000 ? t : null; }
            }
          }
        }
        // One true, specific sentence about this business (from the reader's brief) for the message that goes with its site (Dec 22 2026).
        const done = (Object.values(latest) as any[]).filter((j) => j.status === "published").map((j) => j.lead_id);
        for (let i = 0; i < done.length; i += 150) {
          const n = await db(`radix_fact_sheets?select=lead_id,note:facts->brief->>note&lead_id=${inList(done.slice(i, i + 150))}`);
          if (n.ok) for (const x of n.body) if (x.note && latest[x.lead_id]) latest[x.lead_id].note = String(x.note).slice(0, 400);
        }
        let names: Record<string, string> = {};
        if (a.recent && Object.keys(latest).length) {
          const n = await db(`lead_engine_leads?select=id,name&id=${inList(Object.keys(latest))}`);
          if (n.ok) names = Object.fromEntries(n.body.map((x: any) => [x.id, x.name]));
        }
        if (a.finished) {
          const ids = Object.keys(latest).slice(0, 150), n = ids.length ? await db(`lead_engine_leads?select=id,name,city,niche&id=${inList(ids)}`) : { ok: true, body: [] };
          if (!n.ok) return J({ error: "finished designs could not be read" }, 502);
          const who = Object.fromEntries(n.body.map((x: any) => [x.id, x]));
          const list = ids.filter((id) => who[id]).map((id) => { const j = latest[id]; return { id, job: j.id, name: who[id].name, city: who[id].city, type: who[id].niche, link_a: j.link_a, link_b: j.link_b, seen_a: j.seen_a || null, seen_b: j.seen_b || null, at: j.finished_at, pic: null as string | null }; })
            .sort((x, y) => Date.parse(y.at) - Date.parse(x.at));
          await Promise.all(list.slice(0, 40).map(async (d) => { d.pic = await sign("radix-reads", `${d.id}/built-${d.link_a ? "a" : "b"}-pc.jpg`, 3600, 720); }));
          return J({ ok: true, designs: list });
        }
        return J({ ok: true, connected: true, jobs: latest, names });
      }
      // The report behind a redesign: which picked website every part came from, and what he wants to do about it (Dec 22 2026).
      case "design_trace": {
        const id = String(a.lead_id || "");
        if (!ID.test(id)) return J({ error: "bad lead_id" }, 400);
        const [t, n, p] = await Promise.all([db(`radix_design_traces?select=site_id,version,ref_ids,trace,built_at&lead_id=eq.${encodeURIComponent(id)}&order=version`), db("radix_reference_notes?select=ref_id,layer,verdict"), db("radix_design_references?select=*")]);
        if (!t.ok || !n.ok || !p.ok) return J({ error: "trace could not be read" }, 502);
        const used: Record<string, number> = {};
        for (const r of new Set(t.body.flatMap((x: any) => x.ref_ids))) {
          const u = await db(`radix_design_traces?select=lead_id&ref_ids=cs.{${Number(r)}}&limit=2000`);
          if (u.ok) used[String(r)] = new Set(u.body.map((x: any) => x.lead_id).filter((x: string) => x !== id)).size;
        }
        return J({ ok: true, versions: t.body, notes: n.body, picked: p.body.map((x: any) => Number(x.id ?? x.result_id)), used });
      }
      case "reference_note": {
        const ref = Number(a.ref_id), layer = String(a.layer || ""), v = a.verdict === null ? null : String(a.verdict || "");
        if (!Number.isSafeInteger(ref) || ref < 1 || !/^[a-z_]{3,12}$/.test(layer) || (v !== null && !["avoid", "love"].includes(v))) return J({ error: "bad note" }, 400);
        const r = v === null ? await db(`radix_reference_notes?ref_id=eq.${ref}&layer=eq.${layer}`, { method: "DELETE" })
          : await db("radix_reference_notes?on_conflict=ref_id,layer", { method: "POST", headers: { Prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify({ ref_id: ref, layer, verdict: v, site_id: a.site_id ? String(a.site_id).slice(0, 120) : null, at: new Date().toISOString() }) });
        await event("app.reference_note", null, { device, ref, layer, verdict: v, ok: r.ok });
        return r.ok ? J({ ok: true }) : J({ error: "note was not saved" }, 502);
      }
      case "references": {     // the designs picked on Radix.designs right now: the same live list every build reads
        const r = await fetch(`https://taste-library-lemon.vercel.app/references.json?t=${Date.now()}`, { headers: { "Cache-Control": "no-cache" } }).catch(() => null);
        const j = r && r.ok ? await r.json().catch(() => null) : null;
        if (!j || !Array.isArray(j.references)) return J({ error: "your picks could not be read" }, 502);
        return J({ ok: true, references: j.references.map((x: any) => ({ id: x.id, url: x.url, brand_name: x.brand_name, search_label: x.search_label, category: x.category, screenshot: x.screenshot })) });
      }
      case "reference_pick": {   // the same switch as in the reference library
        const ref = Number(a.ref_id);
        if (!Number.isSafeInteger(ref) || ref < 1 || typeof a.on !== "boolean") return J({ error: "bad reference" }, 400);
        const r = await db("rpc/taste_set_reference", { method: "POST", body: JSON.stringify({ p_id: ref, p_on: a.on }) });
        await event("app.reference_pick", null, { device, ref, on: a.on, ok: r.ok });
        return r.ok ? J({ ok: true }) : J({ error: "the reference switch did not answer" }, 502);
      }
      case "deliver_link": {   // one private link per business and version, so the tracker knows it was them who opened it
        const id = String(a.lead_id || "");
        if (!ID.test(id)) return J({ error: "bad lead_id" }, 400);
        if (limited(ip + ":dl", 60)) return J({ error: "slow down" }, 429);
        const want: string[] = (Array.isArray(a.sites) ? a.sites : []).map(String).filter((x: string) => ID.test(x)).slice(0, 2);
        if (!want.length) return J({ error: "no sites" }, 400);
        const sr = await db(`radix_sites?select=site_id&lead_id=eq.${encodeURIComponent(id)}&site_id=${inList(want)}`);      // only sites built for this business
        if (!sr.ok) return J({ error: "could not read the site" }, 502);
        const links: Record<string, { tag: string; link: string }> = {};
        for (const { site_id: site } of sr.body as { site_id: string }[]) {
          const had = await db(`radix_recipients?select=tag&site_id=eq.${encodeURIComponent(site)}&lead_id=eq.${encodeURIComponent(id)}&channel=eq.app&limit=1`);
          let tag = had.ok && had.body[0]?.tag;
          if (!tag && a.sent !== true) {
            const mk = await db("rpc/radix_make_link", { method: "POST", body: JSON.stringify({ p_site: site, p_lead: id, p_role: "owner", p_channel: "app", p_name: a.name ? String(a.name).slice(0, 80) : null }) });
            if (!mk.ok || !mk.body?.[0]?.tag) return J({ error: "could not make the link", status: mk.status }, 502);
            tag = mk.body[0].tag;
          }
          if (!tag) continue;
          if (a.sent === true) await db(`radix_recipients?tag=eq.${encodeURIComponent(tag)}`, { method: "PATCH", headers: { Prefer: "return=minimal" }, body: JSON.stringify({ sent_at: new Date().toISOString() }) });
          links[site] = { tag, link: `https://radix-sites.vercel.app/${site}?r=${tag}` };
        }
        await event("app.deliver_link", id, { device, sites: Object.keys(links), sent: a.sent === true });
        return J({ ok: true, links });
      }
      case "lead_media": {
        const id = String(a.lead_id || "");
        if (!ID.test(id)) return J({ error: "bad lead_id" }, 400);
        const lr = await db(`lead_engine_leads?select=id,website,social,screenshot_path&id=eq.${encodeURIComponent(id)}`);
        if (!lr.ok || !lr.body.length) return J({ error: "unknown lead" }, 404);
        const rec = lr.body[0];
        const out: any = { ok: true, lead_id: id, website: rec.website || null, social: social(rec), current: null, current_phone: null, built: {} };
        const files = await listDir("radix-reads", id + "/");
        const has = (n: string) => files.includes(n);
        if (has("home-desktop.jpg")) out.current = await sign("radix-reads", `${id}/home-desktop.jpg`);
        if (has("home-phone.jpg")) out.current_phone = await sign("radix-reads", `${id}/home-phone.jpg`);
        if (!out.current && rec.screenshot_path) out.current = await sign("lead-engine", rec.screenshot_path);
        for (const v of ["a", "b"]) for (const k of ["pc", "phone"]) if (has(`built-${v}-${k}.jpg`)) out.built[`${v}_${k}`] = await sign("radix-reads", `${id}/built-${v}-${k}.jpg`);
        out.expires_in = 900;
        return J(out);
      }
      case "visits": {
        const q: any = {};
        if (a.now) q.now = true;
        if (a.alerts) { q.alerts = true; q.limit = Math.min(Number(a.limit) || 40, 100); }
        if (typeof a.site === "string" && ID.test(a.site)) q.site = a.site;
        if (typeof a.lead_id === "string" && ID.test(a.lead_id)) q.lead_id = a.lead_id;
        if (!Object.keys(q).length) return J({ error: "say site, lead_id, now or alerts" }, 400);
        return J({ ok: true, ...(await insightsCall(q)) });
      }
      // The standard, goal and revenue targets, the same on every device (Connor, Dec 29 2026). Kept in radix_settings row app_standard.
      case "settings": {
        const cur = await db("radix_settings?select=value&key=eq.app_standard");
        if (!cur.ok) return J({ error: "settings could not be read" }, 502);
        const now = cur.body[0]?.value || null;
        const paused = await buildsPaused();
        if (!a.put) return J({ ok: true, value: now ? now.value : null, at: now ? now.at : 0, changeable: true, builds_paused: paused });
        const v = cleanSettings(a.put), at = Math.min(Number(a.at) || 0, Date.now());
        if (!v || !at) return J({ error: "bad settings" }, 400);
        if (now && now.at >= at) return J({ ok: true, taken: false, value: now.value, at: now.at, builds_paused: paused });
        const r = await db("radix_settings?on_conflict=key", { method: "POST", headers: { Prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify({ key: "app_standard", value: { value: v, at, device, changeable: true, note: "Existing desk values. Changeable from Settings." }, updated_at: new Date().toISOString() }) });
        await event("app.settings", null, { device, at, ok: r.ok, value: v, was: now ? now.value : null });
        return r.ok ? J({ ok: true, taken: true, value: v, at, builds_paused: paused }) : J({ error: "settings were not saved" }, 502);
      }
      // Tasks, change requests and referrals, the same on every device. One row in radix_settings; the newest change to each item wins.
      case "lists": {
        const cur = await db("radix_settings?select=value&key=eq.app_lists");
        if (!cur.ok) return J({ error: "lists could not be read" }, 502);
        const items: Record<string, any> = Object.fromEntries(arr(cur.body[0]?.value?.items).map((x: any) => [x.id, x]));
        const put = arr(a.put).slice(0, 200).filter((x: any) => x && /^[A-Za-z0-9_\-]{2,60}$/.test(String(x.id)) && Number(x.u) > 0 && (x.x || (["agenda", "reqs", "refs"].includes(x.l) && x.v && typeof x.v === "object" && JSON.stringify(x.v).length < 3000)));
        let n = 0;
        for (const x of put) { const u = Math.min(Number(x.u), Date.now()); if (items[x.id] && items[x.id].u >= u) continue; items[x.id] = x.x ? { id: x.id, u, x: 1 } : { id: x.id, l: x.l, u, v: x.v }; n++; }
        const all = Object.values(items).filter((x: any) => !x.x || x.u > Date.now() - 30 * 864e5).sort((p: any, q: any) => q.u - p.u).slice(0, 1000);
        if (n) {
          const r = await db("radix_settings?on_conflict=key", { method: "POST", headers: { Prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify({ key: "app_lists", value: { items: all }, updated_at: new Date().toISOString() }) });
          await event("app.lists", null, { device, changed: n, ok: r.ok });
          if (!r.ok) return J({ error: "lists were not saved" }, 502);
        }
        return J({ ok: true, items: all });
      }
      // A business typed in on any device becomes a real lead. Sending it twice never makes two.
      case "add_lead": {
        const l = a.lead || {}, t = (x: any, n: number) => String(x ?? "").trim().slice(0, n);
        const id = ("app_" + String(l.id || "").replace(/[^A-Za-z0-9_\-]/g, "")).slice(0, 80), name = t(l.name, 120);
        if (id.length < 8 || !name) return J({ error: "a name is needed" }, 400);
        if (limited(ip + ":al", 20)) return J({ error: "slow down" }, 429);
        const web = /^https?:\/\//i.test(t(l.web, 300)) ? t(l.web, 300) : null, kind = ["none", "social", "down", "starter", "ok"].includes(l.sk) ? l.sk : "none";
        const row: any = { id, name, niche: t(l.niche, 80) || null, city: t(l.city, 80) || null, phone: t(l.phone, 40) || null, website: web, site_kind: kind, presence: t(l.pres, 80) || null, tier: "A", score: Math.min(99, Math.max(1, Number(l.score) || 85)),
          reviews: 0, angle: t(l.angle, 400) || null, signals: [[t(l.why, 120) || "Added in the app", ""]], source: "added in the app", profile: { hand: true, owner: t(l.owner, 120) || undefined, emails: t(l.email, 120) ? [t(l.email, 120)] : undefined, added_by: device } };
        if (kind === "ok") row.vision = { v: "redesign", by: "added by hand" };
        const r = await db("lead_engine_leads?on_conflict=id", { method: "POST", headers: { Prefer: "resolution=ignore-duplicates,return=minimal" }, body: JSON.stringify(row) });
        await event("app.add_lead", id, { device, name, ok: r.ok, status: r.status });
        if (!r.ok) return J({ error: "the lead was not saved", status: r.status }, 502);
        const lead = { ...appLead({ ...row, updated_at: new Date().toISOString() }), owner: t(l.owner, 120) || undefined };
        const cache = await allLeads();
        if (cache.at && !cache.rows.some((x: any) => x.id === id)) { cache.rows.push(lead); await writeStoredLeads(cache); }
        return J({ ok: true, lead });
      }
      case "log": {
        const ev = (Array.isArray(a.events) ? a.events : []).slice(0, MAX_LOG).map((e: any) => ({
          kind: "app." + String(e.kind || "note").replace(/[^a-z0-9_.]/gi, "").slice(0, 40),
          lead_id: e.lead_id && ID.test(String(e.lead_id)) ? String(e.lead_id) : null,
          at: e.at && !isNaN(Date.parse(e.at)) ? e.at : new Date().toISOString(),
          detail: { ...(typeof e.detail === "object" && e.detail ? e.detail : { v: String(e.detail ?? "").slice(0, 400) }), device },
        })).filter((e: any) => JSON.stringify(e.detail).length < 4000);
        if (!ev.length) return J({ ok: true, saved: 0 });
        const r = await db("radix_events", { method: "POST", headers: { Prefer: "return=minimal" }, body: JSON.stringify(ev) });
        return J({ ok: r.ok, saved: r.ok ? ev.length : 0 });
      }
      default:
        return J({ error: "unknown action" }, 400);
    }
  } catch (e) {
    await event("app.error", null, { action, error: String(e).slice(0, 400), device });
    return J({ error: "server error" }, 500);
  }
});
