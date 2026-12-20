#!/usr/bin/env python3
"""Job 4: pick two different styles that both suit a kind of business.

Usage: python3 design/pick.py "<business type>" [--seed <text>] [--json]
Prints:  <style_for_a> <style_for_b>      (one line, two different ids)
--seed   makes the choice repeatable (pass the lead id so a rebuild of the same lead gets the same pair).
         Without it the pair varies run to run, so the same business type does not always get the same two looks.
--json   prints {"a": id, "b": id, "type": ..., "candidates": [...]} instead.

How: each style lists the business types it `fits`. A style scores 3 for an exact match in its `best_for` list, 2.5 for an exact match in `fits`, 2 when the
words overlap (\"auto body shop\" ~ \"auto repair\"), 1 for a related word from the KIN table below.
The two picks are drawn from every style that fits, weighted by score squared, and always from two different families
so version a and b look clearly different. Unknown types fall back to the broad all-rounders."""
import argparse, hashlib, json, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = {'service', 'services', 'shop', 'store', 'company', 'agency', 'the', 'and', 'of', 'local', 'business', 'studio', 'center', 'co'}
# words that point at a style even when no `fits` entry matches
KIN = {
    'dental': 'dentist', 'dds': 'dentist', 'ortho': 'orthodontist', 'medical': 'health care', 'clinic': 'health care', 'urgent': 'health care',
    'therapy': 'physical therapy', 'rehab': 'physical therapy', 'spa': 'day spa', 'salon': 'hair salon', 'hair': 'hair salon', 'nails': 'nail salon',
    'lash': 'lash', 'brow': 'esthetician', 'skin': 'esthetician', 'cafe': 'cafe', 'coffee': 'coffee shop', 'grill': 'restaurant', 'kitchen': 'restaurant',
    'food': 'restaurant', 'diner': 'restaurant', 'sushi': 'restaurant', 'taco': 'restaurant', 'bbq': 'restaurant', 'cake': 'bakery', 'cookie': 'bakery',
    'donut': 'bakery', 'attorney': 'law firm', 'lawyer': 'law firm', 'legal': 'legal service', 'cpa': 'accountant', 'tax': 'tax preparation',
    'insurance': 'insurance agency', 'realtor': 'real estate agent', 'realty': 'real estate service', 'homes': 'real estate service', 'lending': 'mortgage',
    'plumbing': 'plumber', 'heating': 'hvac', 'cooling': 'hvac', 'air': 'hvac', 'electric': 'electrician', 'roof': 'roofing contractor',
    'roofing': 'roofing contractor', 'construction': 'contractor', 'remodel': 'contractor', 'remodeling': 'contractor', 'builder': 'contractor',
    'lawn': 'landscaping', 'yard': 'landscaping', 'garden': 'garden center', 'tree': 'tree service', 'auto': 'auto repair', 'car': 'auto repair',
    'tire': 'auto repair', 'collision': 'auto body shop', 'detail': 'auto detailing', 'detailing': 'auto detailing', 'fitness': 'gym', 'training': 'gym',
    'yoga': 'yoga', 'pilates': 'yoga', 'barber': 'barber shop', 'tattoo': 'tattoo shop', 'ink': 'tattoo shop', 'photo': 'photographer',
    'photography': 'photographer', 'wedding': 'wedding venue', 'event': 'event venue', 'software': 'software development', 'tech': 'software development',
    'app': 'software development', 'it': 'software development', 'marketing': 'marketing agency', 'design': 'design studio', 'kids': 'kids',
    'child': 'daycare', 'children': 'daycare', 'preschool': 'preschool', 'dog': 'pet grooming', 'pet': 'pet grooming', 'vet': 'veterinarian',
    'cleaning': 'cleaning service', 'maid': 'cleaning service', 'jewelry': 'jewelry store', 'jeweler': 'jewelry store', 'boutique': 'clothing boutique',
    'clothing': 'clothing boutique', 'flowers': 'florist', 'floral': 'florist', 'massage': 'massage therapy', 'chiro': 'chiropractor', 'dance': 'dance studio',
    'quilt': 'quilt shop', 'fabric': 'craft store', 'pest': 'pest control', 'paint': 'painter', 'painting': 'painter', 'moving': 'moving company',
    'storage': 'moving company', 'pool': 'pool service', 'solar': 'solar', 'church': 'church', 'funeral': 'funeral home', 'financial': 'financial service',
    'wealth': 'financial service', 'bank': 'bank', 'medspa': 'med spa', 'aesthetics': 'med spa', 'botox': 'med spa', 'dermatology': 'dermatology',
}
ALLROUND = ['clean-bright', 'warm-local', 'modern-minimal', 'classic-trust', 'editorial-studio']


def words(t): return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP]


def load():
    return json.load(open(os.path.join(HERE, 'index.json')))['styles']


def score(btype, style):
    bt = btype.lower().strip()
    bw = set(words(bt))
    kin = {KIN[w] for w in re.findall(r"[a-z0-9]+", bt) if w in KIN}
    best = 0
    if bt in style.get('best_for', []): return 3
    for f in style['fits']:
        if f == bt: best = max(best, 2.5); continue
        fw = set(words(f))
        if bw and fw and (bw & fw): best = max(best, 2)
        if f in kin: best = max(best, 2)
        if any(k in f or f in k for k in kin): best = max(best, 1)
    return best


def pick(btype, seed=None):
    styles = load()
    scored = sorted(((score(btype, s), s) for s in styles), key=lambda x: -x[0])
    good = [(sc, s) for sc, s in scored if sc > 0]
    if len(good) < 2:
        extra = [(0.5, s) for s in styles if s['id'] in ALLROUND and all(s['id'] != g[1]['id'] for g in good)]
        good += extra
    pool = [(sc * sc, s) for sc, s in good]  # exact fits weigh 9, overlaps 4, related words 1
    rnd = random.Random(int(hashlib.sha256(seed.encode()).hexdigest(), 16) if seed else None)

    def draw(cands):
        tot = sum(w for w, _ in cands); x = rnd.uniform(0, tot)
        for w, s in cands:
            x -= w
            if x <= 0: return s
        return cands[-1][1]

    a = draw(pool)
    rest = [(w, s) for w, s in pool if s['family'] != a['family']]
    b = draw(rest)
    if rnd.random() < 0.5: a, b = b, a
    return a['id'], b['id'], [s['id'] for _, s in pool]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('type'); ap.add_argument('--seed'); ap.add_argument('--json', action='store_true')
    o = ap.parse_args()
    if not o.type.strip(): print('pick.py: business type is empty', file=sys.stderr); sys.exit(2)
    a, b, pool = pick(o.type, o.seed)
    print(json.dumps({'a': a, 'b': b, 'type': o.type, 'candidates': pool}) if o.json else f'{a} {b}')
