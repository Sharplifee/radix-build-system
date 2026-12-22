#!/usr/bin/env python3
"""Shows every decision that would be made for a business already read: design, photos, words, buttons. Builds no page, uploads and saves nothing.
Usage: dryrun.py <lead_id> [...]"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import build as B, copy_writer as W, facts as FX
from design import references as REFS
for lead in sys.argv[1:]:
    try:
        F = FX.load(lead)['facts']; b = F.get('brief'); name = F['lead']['name']
        print(f'\n===== {name}'); print('BRIEF', json.dumps(b))
        if F.get('builder_ready') is False: print('NOT READY', F.get('not_ready_reason')); continue
        for x in REFS.plan(F): print('DESIGN', json.dumps({k: x[k] for k in ('id', 'fit', 'why', 'opens', 'order', 'adapt')}))
        imgs, notes = B.gather_images(F, 'dry', False); use, info = B.choose_photos(imgs, name, b); print('PHOTOS found', len(imgs), 'notes', len(notes), json.dumps(info))
        C = FX.corpus(F); first = None
        for v in 'ab':
            c, info = W.write(F, v, C, first, None, len(use)); first = first or c; print('WORDS', v, json.dumps(info)); print(json.dumps(c, ensure_ascii=False))
            said = ' \n'.join([c['headline'], c['subhead'], *c['about'], *c['highlights'], *[f"{x['name']} {x['price'] or ''} {x['desc']}" for x in c['services'] + ((c['more'] or {}).get('items') or [])]])
            print('NOT BACKED UP', FX.check_text(said, F, C, names=False))
        acts = B.actions(F, *B.fmt_phone(F['lead'].get('phone') or next(iter(F.get('phones') or []), '')), b.get('email'), B.google_listing(F)); print('BUTTONS', json.dumps(acts[:2])); print('HOURS', B.hours_rows(F))
    except Exception as ex:
        import traceback; traceback.print_exc(); print('ERROR', name if 'name' in dir() else lead, str(ex)[:300])
