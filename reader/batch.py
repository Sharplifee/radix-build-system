#!/usr/bin/env python3
"""Batch reader: reads every lead with a queued build job and no fresh fact sheet, several at once.

  python3 reader/batch.py --queued [--workers 4] [--max 150] [--fresh-days 14]
  python3 reader/batch.py --leads id1 id2 ...  [--workers 4]
  python3 reader/batch.py --requests          (reads rows waiting in table radix_read_requests)

Sizing: about 30-60 seconds a site read, about 5-15 seconds a record-only read. 4 workers on one GitHub runner
covers 150 leads in roughly 30-45 minutes; one run a day or several small runs both fit.
Table radix_build_jobs belongs to job 2 (Runner). If it is not there yet, --queued says so and reads nothing."""
import os, sys, json, time, argparse, subprocess, urllib.parse, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from reader.common import api, log, READER_VERSION

HERE = os.path.dirname(os.path.abspath(__file__))
READ = os.path.join(HERE, '..', 'runner', 'read_site.py')


def queued_needing_read(fresh_days, cap):
    try:
        jobs = api('/rest/v1/radix_build_jobs?select=lead_id,requested_at&status=eq.queued&order=requested_at.asc&limit=1000') or []
    except urllib.error.HTTPError as e:
        print(f'radix_build_jobs not readable yet (HTTP {e.code}); job 2 has not created it. Nothing queued to read.')
        return []
    ids = list(dict.fromkeys(j['lead_id'] for j in jobs if j.get('lead_id')))
    if not ids:
        return []
    cutoff = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() - fresh_days * 86400))
    fresh = set()
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        q = ','.join('"' + x.replace('"', '') + '"' for x in chunk)
        rows = api('/rest/v1/radix_fact_sheets?select=lead_id,read_at,reader_version&lead_id=in.(' + urllib.parse.quote(q) + ')') or []
        fresh |= {r['lead_id'] for r in rows if r.get('read_at') and r['read_at'] >= cutoff and r.get('reader_version') == READER_VERSION}
    need = [x for x in ids if x not in fresh]
    print(f'{len(ids)} queued, {len(fresh)} already have a fresh fact sheet, {len(need)} to read (cap {cap}).')
    return need[:cap]


def take_requests(cap):
    """Rows in radix_read_requests not yet taken: lets a read be asked for without a workflow input."""
    try:
        rows = api('/rest/v1/radix_read_requests?select=id,lead_id&taken_at=is.null&order=id.asc&limit=' + str(cap)) or []
    except urllib.error.HTTPError as e:
        print(f'radix_read_requests not readable (HTTP {e.code}).')
        return [], []
    if rows:
        api('/rest/v1/radix_read_requests?id=in.(' + ','.join(str(r['id']) for r in rows) + ')', 'PATCH',
            {'taken_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, {'Prefer': 'return=minimal'})
    print(f'{len(rows)} read requests taken.')
    return [r['lead_id'] for r in rows], [r['id'] for r in rows]


def mark_done(req_ids):
    if req_ids:
        api('/rest/v1/radix_read_requests?id=in.(' + ','.join(map(str, req_ids)) + ')', 'PATCH',
            {'done_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, {'Prefer': 'return=minimal'})


def run(ids, workers):
    if not ids:
        print('Nothing to read.')
        return 0
    workers = max(1, min(workers, len(ids)))
    chunks = [ids[i::workers] for i in range(workers)]
    t0 = time.time()
    procs = [subprocess.Popen([sys.executable, READ, *c]) for c in chunks if c]
    codes = [p.wait() for p in procs]
    secs = round(time.time() - t0, 1)
    print(f'BATCH done: {len(ids)} leads, {workers} workers, {secs}s total, {round(secs / len(ids), 1)}s per lead wall-clock')
    log(None, 'batch_done', all(c == 0 for c in codes), {'leads': len(ids), 'workers': workers, 'seconds': secs})
    return 0 if all(c == 0 for c in codes) else 1


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--queued', action='store_true')
    ap.add_argument('--leads', nargs='*', default=[])
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--max', type=int, default=150)
    ap.add_argument('--fresh-days', type=int, default=14)
    ap.add_argument('--requests', action='store_true', help='also read rows waiting in radix_read_requests')
    a = ap.parse_args()
    ids = list(a.leads)
    if a.queued:
        ids += queued_needing_read(a.fresh_days, a.max)
    req_ids = []
    if a.requests:
        more, req_ids = take_requests(a.max)
        ids += more
    code = run(list(dict.fromkeys(ids)), a.workers)
    mark_done(req_ids)
    sys.exit(code)
