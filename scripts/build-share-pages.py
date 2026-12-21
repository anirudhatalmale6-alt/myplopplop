#!/usr/bin/env python3
"""Share pages for every MyPlopPlop store: myplopplop.com/m/<slug>/

Why (Jeffery, 16 Dec 2026): a store link shared on WhatsApp showed "Store - MyPlopPlop" and opened an empty page.
WhatsApp/Facebook build the link preview from the page's HTML WITHOUT running JavaScript, and store.html is one
static page for all stores - so a preview can never name the store. This script writes one tiny static page per
store with the store's own name/logo in the og: tags; a person who taps it is sent straight to store.html?slug=.

Run by .github/workflows/store-share-pages.yml (every 3 h + by hand). Standard library only.
Writes ONLY inside m/ and only commits when something changed.
"""
import hashlib, base64, html, json, os, re, shutil, sys, urllib.request

API = 'https://myplopplop-api.onrender.com/api/stores'
SITE = 'https://myplopplop.com/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'm')
DEFAULT_IMG = SITE + 'assets/og-myplopplop.jpg?v=2'
SLUG = re.compile(r'^[a-z0-9][a-z0-9-]{1,80}$')
DESC = 'Kòmande sou MyPlopPlop · Order on MyPlopPlop. Livrezon rapid an Ayiti · Fast delivery across Haiti.'

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'myplopplop-share-pages'}), timeout=60) as r:
        return json.load(r)

def stores():
    out, page = [], 1
    while page < 50:
        d = get(API + '?limit=100&page=%d' % page)
        rows = d.get('data') or []
        out += rows
        total = (d.get('pagination') or {}).get('total', 0)
        if not rows or len(out) >= total: break
        page += 1
    return out

def image_file(src):
    """a data: URI (how the app stores logos) -> (bytes, ext); a plain https URL -> (None, url)"""
    src = (src or '').strip()
    m = re.match(r'^data:image/(jpeg|jpg|png|webp);base64,(.+)$', src, re.S)
    if m:
        raw = base64.b64decode(m.group(2))
        if 1000 < len(raw) < 600 * 1024: return raw, {'jpeg': 'jpg', 'jpg': 'jpg'}.get(m.group(1), m.group(1))
        return None, None
    if src.startswith('https://'): return None, src
    return None, None

def page(s, img):
    e = lambda v: html.escape(str(v or ''), quote=True)
    name = s.get('name') or 'Store'
    target = SITE + 'store.html?slug=' + s['slug']
    desc = (s.get('description') or '').strip()[:180] or DESC
    return ('<!DOCTYPE html><html lang="ht"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s — MyPlopPlop</title>'
            '<meta name="description" content="%s">'
            '<meta property="og:type" content="website"><meta property="og:site_name" content="MyPlopPlop">'
            '<meta property="og:title" content="%s — MyPlopPlop"><meta property="og:description" content="%s">'
            '<meta property="og:image" content="%s"><meta property="og:url" content="%sm/%s/">'
            '<meta name="twitter:card" content="summary_large_image">'
            '<meta name="robots" content="noindex,follow"><link rel="canonical" href="%s">'
            '<meta http-equiv="refresh" content="0;url=%s">'
            '<script>location.replace(%s);</script>'
            '</head><body style="font-family:sans-serif;text-align:center;padding:40px">'
            '<p><a href="%s">%s — MyPlopPlop</a></p></body></html>\n') % (
        e(name), e(desc), e(name), e(desc), e(img), SITE, e(s['slug']), e(target), e(target),
        json.dumps(target), e(target), e(name))

def main():
    rows = [s for s in stores() if s.get('status', 'active') == 'active' and SLUG.match(str(s.get('slug') or ''))]
    if not rows:
        print('no stores returned - leaving m/ untouched'); return 0      # an API hiccup must never wipe the pages
    os.makedirs(OUT, exist_ok=True)
    keep = set()
    for s in rows:
        d = os.path.join(OUT, s['slug']); os.makedirs(d, exist_ok=True); keep.add(s['slug'])
        img = DEFAULT_IMG
        for src in (s.get('logo'), s.get('coverImage')):
            raw, ext = image_file(src)
            if raw:
                # 21 Dec 2026: the file name carries the image's fingerprint, so a NEW logo is a NEW image address and
                # WhatsApp/Facebook cannot keep showing the old picture from their cache
                fn = 'og-%s.%s' % (hashlib.sha1(raw).hexdigest()[:10], ext)
                for old in os.listdir(d):
                    if old.startswith('og') and old != fn and old != 'index.html': os.remove(os.path.join(d, old))
                with open(os.path.join(d, fn), 'wb') as f: f.write(raw)
                img = SITE + 'm/%s/%s' % (s['slug'], fn); break
            if ext: img = ext; break
        if img.startswith(SITE + 'm/') is False:
            for old in os.listdir(d):
                if old.startswith('og') and old != 'index.html': os.remove(os.path.join(d, old))
        with open(os.path.join(d, 'index.html'), 'w', encoding='utf-8') as f: f.write(page(s, img))
    for old in os.listdir(OUT):
        p = os.path.join(OUT, old)
        if os.path.isdir(p) and old not in keep and SLUG.match(old): shutil.rmtree(p)
    print('share pages:', len(keep))
    return 0

if __name__ == '__main__':
    sys.exit(main())
