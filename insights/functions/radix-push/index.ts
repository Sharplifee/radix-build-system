// radix-push: phone notifications and the app-icon number for the Radix iPhone app.
// POST {action:"register", token, label?, app_version?, env?}  the app, on every open (also resets the icon count)
// POST {action:"send", alert_id}       the database, for each new alert (needs the x-radix-push header)
// POST {action:"test", title?, body?}  a test notification to every device (needs the x-radix-push header)
// APNs key: Connor's saved keys list, rows 398 (.p8) and 399 (key id). Team XF783932R2. One key covers every app on the team.
import { createClient } from "jsr:@supabase/supabase-js@2";
const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const TEAM = "XF783932R2", TOPIC = "com.connor.radix";
const J = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json" } });

let jwtCache: { tok: string; at: number } | null = null;
async function apnsJwt(): Promise<string> {
  if (jwtCache && Date.now() - jwtCache.at < 40 * 60 * 1000) return jwtCache.tok;
  const { data } = await db.from("credentials_registry").select("id,value").in("id", [398, 399]);
  const p8 = String(data?.find((r: any) => r.id === 398)?.value || "");
  let kid = String(data?.find((r: any) => r.id === 399)?.value || "").trim();
  const m = kid.match(/[A-Z0-9]{10}/); if (m) kid = m[0];
  const b64 = p8.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  const der = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("pkcs8", der, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const enc = (o: unknown) => btoa(JSON.stringify(o)).replace(/=+$/, "").replace(/\+/g, "-").replace(/\//g, "_");
  const head = enc({ alg: "ES256", kid }), body = enc({ iss: TEAM, iat: Math.floor(Date.now() / 1000) });
  const sig = new Uint8Array(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, new TextEncoder().encode(head + "." + body)));
  const s = btoa(String.fromCharCode(...sig)).replace(/=+$/, "").replace(/\+/g, "-").replace(/\//g, "_");
  jwtCache = { tok: `${head}.${body}.${s}`, at: Date.now() };
  return jwtCache.tok;
}

async function push(dev: any, payload: unknown) {
  const host = dev.env === "development" ? "api.sandbox.push.apple.com" : "api.push.apple.com";
  const r = await fetch(`https://${host}/3/device/${dev.token}`, {
    method: "POST",
    headers: { authorization: `bearer ${await apnsJwt()}`, "apns-topic": TOPIC, "apns-push-type": "alert", "apns-priority": "10", "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  const t = r.status === 200 ? "" : await r.text();
  if (r.status === 410 || /BadDeviceToken|Unregistered|DeviceTokenNotForTopic/.test(t)) {
    await db.from("radix_push_devices").update({ active: false, last_error: t.slice(0, 200) }).eq("token", dev.token);
  } else if (r.status !== 200) {
    await db.from("radix_push_devices").update({ last_error: `${r.status} ${t}`.slice(0, 200) }).eq("token", dev.token);
  }
  return { status: r.status, reason: t.slice(0, 200) };
}

async function badgeFor(dev: any) {
  const { count } = await db.from("radix_alerts").select("id", { count: "exact", head: true }).gt("at", dev.last_open).eq("historical", false);
  return count || 0;
}

async function secretOk(req: Request) {
  const { data } = await db.from("radix_push_config").select("v").eq("k", "send_secret").single();
  return !!data && req.headers.get("x-radix-push") === data.v;
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return J({ error: "POST only" }, 405);
  let a: any = {};
  try { a = await req.json(); } catch { return J({ error: "bad json" }, 400); }
  try {
    if (a.action === "register") {
      const token = String(a.token || "");
      if (!/^[0-9a-f]{64,200}$/i.test(token)) return J({ error: "bad token" }, 400);
      const row = { token, env: a.env === "development" ? "development" : "production", label: String(a.label || "").slice(0, 60) || null,
        app_version: String(a.app_version || "").slice(0, 30) || null, last_open: new Date().toISOString(), active: true, last_error: null };
      const { error } = await db.from("radix_push_devices").upsert(row, { onConflict: "token" });
      if (error) return J({ error: error.message }, 500);
      await db.from("radix_events").insert({ kind: "push.register", data: { label: row.label, env: row.env } }).then(() => {}, () => {});
      return J({ ok: true, badge: 0 });
    }
    if (a.action === "send" || a.action === "test") {
      if (!(await secretOk(req))) return J({ error: "not allowed" }, 401);
      let alert: any = { title: a.title || "Radix", body: a.body || "Notifications are working.", path: "#/app/today", id: null };
      if (a.action === "send") {
        const { data } = await db.from("radix_alerts").select("*").eq("id", a.alert_id).single();
        if (!data) return J({ error: "no such alert" }, 404);
        if (data.historical) return J({ ok: true, skipped: "historical", sent: 0 });
        alert = data;
      }
      const { data: devs } = await db.from("radix_push_devices").select("*").eq("active", true);
      const results = [];
      for (const d of devs || []) {
        const badge = a.action === "test" ? 1 : await badgeFor(d);
        const payload = { aps: { alert: { title: alert.title, body: alert.body }, sound: "default", badge, "thread-id": alert.lead_id || "radix" }, path: alert.path, alert_id: alert.id };
        results.push({ device: d.label, ...(await push(d, payload)) });
      }
      if (alert.id) await db.from("radix_alerts").update({ pushed_at: new Date().toISOString() }).eq("id", alert.id);
      return J({ ok: true, sent: results.length, results });
    }
    if (a.action === "probe") {   // checks the Apple key with a made-up device (Apple answers BadDeviceToken when the key is good)
      if (!(await secretOk(req))) return J({ error: "not allowed" }, 401);
      const r = await push({ token: "0".repeat(64), env: "production" }, { aps: { alert: "probe" } });
      return J(r);
    }
    return J({ error: "unknown action" }, 400);
  } catch (e) {
    return J({ error: String(e).slice(0, 300) }, 500);
  }
});
