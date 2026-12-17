// Serves one built site by its id from the public radix-sites storage bucket.
module.exports = async (req, res) => {
  const id = String((req.query && req.query.id) || '').toLowerCase();
  const miss = () => { res.statusCode = 404; res.setHeader('content-type', 'text/html; charset=utf-8'); res.end('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Not available</title><p style="font:16px system-ui;padding:40px">This preview is not available.</p>'); };
  if (!/^[a-z0-9][a-z0-9-]{1,90}$/.test(id)) return miss();
  try {
    const r = await fetch('https://lbvaosyfikkpvcwksiph.supabase.co/storage/v1/object/public/radix-sites/' + id + '.html?v=' + Date.now());
    if (!r.ok) return miss();
    const html = await r.text();
    res.statusCode = 200;
    res.setHeader('content-type', 'text/html; charset=utf-8');
    res.setHeader('cache-control', 'public, max-age=0, s-maxage=30, stale-while-revalidate=300');
    res.setHeader('x-robots-tag', 'noindex');
    res.end(html);
  } catch (e) { miss(); }
};
