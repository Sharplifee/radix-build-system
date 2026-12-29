import { createClient } from "jsr:@supabase/supabase-js@2";
// Saves the live Radix page as the staged copy the nightly rebuild starts from. Backs the old copy up first. Returns counts only.
// The live embed is the page copy. The desk lead list is larger because it merges the stored live list. Do not reject a save
// just because that embed is no longer inside the old 3,000 to 3,300 window.
Deno.serve(async (req) => {
  try {
    const dry = new URL(req.url).searchParams.get("dry") === "1";
    const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
    const count = (h: string) => { const k = "const DATA=JSON.parse("; const i = h.indexOf(k); if (i < 0) return -1; const j = h.indexOf("\n", i); let line = h.slice(i, j).trimEnd(); if (line.endsWith("</script>")) line = line.slice(0, -9); return JSON.parse(JSON.parse(line.slice(k.length, -2))).leads.length; };
    const live = await (await fetch("https://radix-review.vercel.app/", { headers: { "user-agent": "Mozilla/5.0" } })).text();
    const nLive = count(live);
    const cur = await sb.storage.from("lead-engine").download("deploy/radix-review.html");
    if (cur.error) throw new Error("download: " + cur.error.message);
    const old = await cur.data.text(); const nOld = count(old);
    if (nLive < 2500 || nLive > 8000) return Response.json({ ok: false, reason: "live page lead count not as expected", live: nLive, staged: nOld });
    if (dry) return Response.json({ ok: true, dry, live: nLive, staged: nOld });
    const d = new Date(); const p = (n: number) => String(n).padStart(2, "0");
    const bk = `deploy/radix-review.backup-${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}${p(d.getUTCHours())}${p(d.getUTCMinutes())}-before-new-leads.html`;
    const b = await sb.storage.from("lead-engine").upload(bk, new Blob([old], { type: "text/html" }), { upsert: true, contentType: "text/html" });
    if (b.error) throw new Error("backup: " + b.error.message);
    const u = await sb.storage.from("lead-engine").upload("deploy/radix-review.html", new Blob([live], { type: "text/html" }), { upsert: true, contentType: "text/html" });
    if (u.error) throw new Error("upload: " + u.error.message);
    await sb.from("radix_events").insert({ kind: "staged_page_saved", detail: { before: nOld, after: nLive, backup: bk } }).then(() => {}, () => {});
    return Response.json({ ok: true, dry, staged_before: nOld, staged_after: nLive, backup: bk });
  } catch (e) { return Response.json({ ok: false, error: String(e) }, { status: 500 }); }
});
