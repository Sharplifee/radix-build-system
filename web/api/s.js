// Serves one built site by its id from the public radix-sites storage bucket.
module.exports = async (req, res) => {
  const id = String((req.query && req.query.id) || '').toLowerCase();
  const busy = () => { res.statusCode = 503; res.setHeader('retry-after', '3'); res.setHeader('cache-control', 'no-store'); res.setHeader('content-type', 'text/html; charset=utf-8'); res.end('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="3"><title>Loading</title><p style="font:16px system-ui;padding:40px">Loading the site…</p>'); };
  const miss = () => { res.statusCode = 404; res.setHeader('content-type', 'text/html; charset=utf-8'); res.end('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Not available</title><p style="font:16px system-ui;padding:40px">This preview is not available.</p>'); };
  if (!/^[a-z0-9][a-z0-9-]{1,90}$/.test(id)) return miss();
  try {
    // The storage is shared and has busy spells. Only a clear "no such page" is a miss; anything else is tried again.
    let r = null, gone = false;
    for (let n = 0; n < 4; n++) {
      try {
        r = await fetch('https://lbvaosyfikkpvcwksiph.supabase.co/storage/v1/object/public/radix-sites/' + id + '.html?v=' + Date.now(), { signal: AbortSignal.timeout(6000) });
        if (r.ok) break;
        gone = /not.?found|NoSuchKey/i.test(await r.text());
      } catch (e) { r = null; }
      if (gone) break;
      await new Promise((f) => setTimeout(f, 400 * (n + 1)));
    }
    if (gone) return miss();
    if (!r || !r.ok) return busy();
    const html = await r.text();
    res.statusCode = 200;
    res.setHeader('content-type', 'text/html; charset=utf-8');
    res.setHeader('cache-control', 'public, max-age=0, s-maxage=30, stale-while-revalidate=86400, stale-if-error=604800');
    res.setHeader('x-robots-tag', 'noindex');
    res.end(html);
  } catch (e) { busy(); }
};
