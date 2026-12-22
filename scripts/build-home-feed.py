#!/usr/bin/env python3
"""22 Dec 2026 (Jeffery: new home page "using our existing functionality"): a small feed for myplopplop.com's home -
the real public shops and their products, with small WebP thumbnails, so the home page stays light on slow phones
(the store API sends full-size photos inside the data). Runs with the share pages (every 3 h). Unlisted (demo/test)
and suspended shops are left out because the public store list already leaves them out.
Output: assets/feed/home.json + assets/feed/img/<fingerprint>.webp (old thumbnails are removed)."""
import base64, hashlib, io, json, os, sys, urllib.request
from PIL import Image

API = 'https://myplopplop-api.onrender.com/api/stores'
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'assets', 'feed'); IMG = os.path.join(OUT, 'img')

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'myplopplop-home-feed'}), timeout=90) as r:
        return json.load(r)

def load_image(src):
    src = (src or '').strip()
    try:
        if src.startswith('data:image/'):
            return Image.open(io.BytesIO(base64.b64decode(src.split(',', 1)[1])))
        if src.startswith('https://'):
            with urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': 'myplopplop-home-feed'}), timeout=60) as r:
                return Image.open(io.BytesIO(r.read(8 * 1024 * 1024)))
    except Exception:
        return None
    return None

used = set()
def thumb(src, size, square=True):
    im = load_image(src)
    if im is None: return ''
    im = im.convert('RGB'); w, h = im.size
    if square:
        s = min(w, h); top = (h - s) // 4 if h > w else 0
        im = im.crop(((w - s) // 2, top, (w - s) // 2 + s, top + s))
    im.thumbnail((size, size))
    b = io.BytesIO(); im.save(b, 'WEBP', quality=72); data = b.getvalue()
    name = hashlib.sha1(data).hexdigest()[:14] + '.webp'
    path = os.path.join(IMG, name)
    if not os.path.exists(path):
        with open(path, 'wb') as f: f.write(data)
    used.add(name)
    return 'assets/feed/img/' + name

def main():
    os.makedirs(IMG, exist_ok=True)
    rows, page = [], 1
    while page < 20:
        d = get(API + '?limit=100&page=%d' % page)
        part = d.get('data') or []
        rows += part
        if not part or len(rows) >= (d.get('pagination') or {}).get('total', 0): break
        page += 1
    if not rows:
        print('no stores returned - leaving the feed untouched'); return 0      # an API hiccup must never empty the home page
    stores, products = [], []
    for s in rows:
        if not s.get('slug'): continue
        try: d = get(API + '/s/' + urllib.request.quote(s['slug']))['data']
        except Exception as e: print('skip', s['slug'], e); continue
        st, prods = d['store'], [p for p in d.get('products', []) if p.get('isActive', True) is not False]
        stores.append({'name': st['name'], 'slug': st['slug'], 'cat': st.get('category', 'other'),
                       'logo': thumb(st.get('logo'), 160), 'n': len(prods), 'verified': bool(st.get('trust') or st.get('isVerified'))})
        for p in prods:
            if p.get('inStock') is False: continue
            img = thumb((p.get('images') or [''])[0], 360)
            if not img: continue                                     # the home page shows photos only
            products.append({'id': p['_id'], 'name': p['name'], 'price': p.get('price', 0), 'cmp': p.get('comparePrice') or 0,
                             'sold': p.get('orderCount') or 0, 'at': p.get('createdAt') or '', 'store': st['name'], 'slug': st['slug'], 'img': img})
    stores.sort(key=lambda s: (-(1 if s['logo'] else 0), -s['n']))
    by = {}
    for p in sorted(products, key=lambda p: (-p['sold'], p['at']), reverse=False): by.setdefault(p['slug'], []).append(p)
    best = sorted([p for p in products if p['sold'] > 0], key=lambda p: -p['sold'])[:12]
    picks = list(best)
    while len(picks) < 12 and any(by.values()):                      # then one product from each shop in turn
        for k in list(by):
            if by[k]:
                p = by[k].pop(0)
                if p not in picks: picks.append(p)
            if len(picks) >= 12: break
    feed = {'stores': stores, 'best': picks, 'hasSales': bool(best),
            'offers': [p for p in products if p['cmp'] > p['price']][:12],
            'recent': sorted(products, key=lambda p: p['at'], reverse=True)[:12]}
    with open(os.path.join(OUT, 'home.json'), 'w', encoding='utf-8') as f: json.dump(feed, f, ensure_ascii=False, separators=(',', ':'))
    for old in os.listdir(IMG):
        if old.endswith('.webp') and old not in used: os.remove(os.path.join(IMG, old))
    print('home feed:', len(stores), 'shops,', len(products), 'products,', len(used), 'thumbnails')
    return 0

if __name__ == '__main__':
    sys.exit(main())
