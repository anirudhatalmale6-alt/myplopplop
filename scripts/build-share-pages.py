#!/usr/bin/env python3
"""Share pages for every MyPlopPlop store and product: myplopplop.com/m/<slug>/ and /m/<slug>/p/<product>/

Why (Jeffery, 16 + 22 Dec 2026): a store link shared on WhatsApp showed "Store - MyPlopPlop" with the generic logo.
WhatsApp, Facebook and Messenger build the preview from the page's HTML WITHOUT running JavaScript, and store.html
is one static page for every store - so its preview can never name the store. This script writes one small static
page per store (name, category, location, description, MsouWout delivery, a 1200x630 picture made from the store's
cover/logo) and per product (photo, name, price, store). A person who opens one is sent to the live store page,
which then shows this same pretty address in the address bar, so whatever way the customer shares (our button,
the browser's Share, copy-paste) the link is the personalised one.

Run by .github/workflows/store-share-pages.yml (every 3 h + by hand). Needs Pillow (the workflow installs it).
Writes ONLY inside m/ (+ m/pages.json, the list store.html reads) and only commits when something changed.
"""
import base64, hashlib, html, io, json, os, re, shutil, sys, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

API = 'https://myplopplop-api.onrender.com/api/stores'
SITE = 'https://myplopplop.com/'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'm')
FONTS = os.path.join(HERE, 'fonts')
DEFAULT_IMG = SITE + 'assets/og-myplopplop.jpg?v=2'
SLUG = re.compile(r'^[a-z0-9][a-z0-9-]{1,80}$')
OID = re.compile(r'^[a-f0-9]{24}$')
BLUE, RED, INK, MUT = (0, 32, 159), (210, 16, 52), (15, 23, 42), (100, 116, 139)
CAT = {'restaurant': 'Restoran', 'bakery': 'Boulanjri', 'supermarket': 'Sipèmache', 'hardware': 'Kenkayri', 'pharmacy': 'Famasi',
       'wholesale': 'Angwo', 'retail': 'Boutik', 'beauty': 'Bote', 'health': 'Sante', 'services': 'Sèvis', 'other': 'Biznis'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'myplopplop-share-pages'}), timeout=90) as r:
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

def load(src):
    src = (src or '').strip()
    try:
        if src.startswith('data:image/'):
            return Image.open(io.BytesIO(base64.b64decode(src.split(',', 1)[1]))).convert('RGB')
        if src.startswith('https://'):
            with urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': 'myplopplop-share-pages'}), timeout=60) as r:
                return Image.open(io.BytesIO(r.read(8 * 1024 * 1024))).convert('RGB')
    except Exception:
        return None
    return None

def font(w, size):
    try: return ImageFont.truetype(os.path.join(FONTS, 'Poppins-%s.ttf' % w), size)
    except Exception: return ImageFont.load_default()

def fit(draw, text, f, width):
    """cut a line to the width, with an ellipsis"""
    text = text.strip()
    if draw.textlength(text, font=f) <= width: return text
    while text and draw.textlength(text + '…', font=f) > width: text = text[:-1]
    return text.rstrip() + '…'

def wrap(draw, text, f, width, lines):
    words, out, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=f) <= width: cur = t
        else:
            if cur: out.append(cur)
            cur = w
        if len(out) == lines: break
    if cur and len(out) < lines: out.append(cur)
    if len(out) == lines and ' '.join(out) != text.strip(): out[-1] = fit(draw, out[-1] + ' …', f, width)
    return out

def cover_crop(im, w, h, top=0.3):
    iw, ih = im.size; r = w / h
    if iw / ih > r:
        nw = int(ih * r); x = (iw - nw) // 2; im = im.crop((x, 0, x + nw, ih))
    else:
        nh = int(iw / r); y = int((ih - nh) * top); im = im.crop((0, y, iw, y + nh))
    return im.resize((w, h), Image.LANCZOS)

def rounded(im, rad):
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0) + im.size, rad, fill=255)
    out = Image.new('RGBA', im.size); out.paste(im, (0, 0), m); return out

def pill(d, xy, text, f, fg, bg):
    x, y = xy; w = d.textlength(text, font=f)
    d.rounded_rectangle((x, y, x + w + 36, y + 52), 26, fill=bg); d.text((x + 18, y + 7), text, font=f, fill=fg)
    return x + w + 36

def store_card(s, logo, cover):
    """1200x630: left = cover photo (or the logo large on soft blue), right = name, category · city, MsouWout delivery"""
    W, H = 1200, 630
    im = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(im)
    pic = cover or logo
    if pic is not None:
        left = cover_crop(pic, 560, H, .3) if cover is not None else None
        if left is None:   # logo only: logo centered on a blurred, lightened version of itself
            bg = cover_crop(logo, 560, H, .5).filter(ImageFilter.GaussianBlur(28))
            bg = Image.blend(bg, Image.new('RGB', bg.size, (240, 244, 255)), .55)
            lg = logo.copy(); lg.thumbnail((360, 360)); lg = rounded(lg, 48)
            bg.paste(lg, ((560 - lg.width) // 2, (H - lg.height) // 2), lg); left = bg
        im.paste(left, (0, 0))
    else:
        d.rectangle((0, 0, 560, H), fill=(238, 242, 255))
        d.text((280, 315), (s.get('name') or 'M')[:1].upper(), font=font('Bold', 220), fill=BLUE, anchor='mm')
    x, w = 610, 540
    if logo is not None and cover is not None:   # small logo above the name when the left side is a photo
        lg = logo.copy(); lg.thumbnail((92, 92)); lg = rounded(lg, 20); im.paste(lg, (x, 70), lg); y = 186
    else: y = 96
    for line in wrap(d, s.get('name') or 'MyPlopPlop', font('Bold', 58), w, 2):
        d.text((x, y), line, font=font('Bold', 58), fill=INK); y += 74
    sub = ' · '.join([v for v in [CAT.get(s.get('category'), 'Biznis'), city(s)] if v])
    d.text((x, y + 6), fit(d, sub, font('Medium', 32), w), font=font('Medium', 32), fill=MUT); y += 70
    pill(d, (x, y + 10), 'Livrezon pa MsouWout', font('SemiBold', 28), (255, 255, 255), RED); y += 92
    desc = ' '.join((s.get('description') or '').split())
    for line in (wrap(d, desc, font('Medium', 27), w, 2) if desc else []):
        if y > H - 150: break
        d.text((x, y), line, font=font('Medium', 27), fill=MUT); y += 40
    d.text((x, H - 80), 'myplopplop.com', font=font('SemiBold', 30), fill=BLUE)
    return im

def product_card(p, s, photo, logo):
    """1200x630: left = product photo (square), right = name, price, store"""
    W, H = 1200, 630
    im = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(im)
    if photo is not None: im.paste(cover_crop(photo, 630, 630, .25), (0, 0))
    x, w, y = 680, 470, 90
    for line in wrap(d, p.get('name') or '', font('Bold', 56), w, 3):
        d.text((x, y), line, font=font('Bold', 56), fill=INK); y += 72
    d.text((x, y + 14), money(p.get('price')), font=font('Bold', 50), fill=RED); y += 110
    if logo is not None:
        lg = logo.copy(); lg.thumbnail((64, 64)); lg = rounded(lg, 14); im.paste(lg, (x, y), lg); tx = x + 80
    else: tx = x
    d.text((tx, y + 12), fit(d, s.get('name') or '', font('SemiBold', 32), w - (tx - x)), font=font('SemiBold', 32), fill=INK)
    d.text((x, H - 80), 'myplopplop.com', font=font('SemiBold', 30), fill=BLUE)
    return im

def money(n):
    try: return '{:,.0f} HTG'.format(float(n or 0))
    except Exception: return ''

def city(s):
    a = s.get('address') or {}
    if isinstance(a, str): return a.strip()[:40]
    street, town = (a.get('street') or '').strip(), (a.get('city') or '').strip()
    if town and town.lower() not in street.lower(): street = (street + ', ' + town) if street else town
    return street[:48]

def save_jpg(im, folder):
    b = io.BytesIO(); im.save(b, 'JPEG', quality=82, optimize=True, progressive=True); data = b.getvalue()
    name = 'og-%s.jpg' % hashlib.sha1(data).hexdigest()[:10]
    with open(os.path.join(folder, name), 'wb') as f: f.write(data)
    return name, len(data)

def clean(folder, keep):
    for old in os.listdir(folder):
        p = os.path.join(folder, old)
        if os.path.isfile(p) and old not in keep: os.remove(p)

def page(title, desc, img, url, target, kind='website', extra=''):
    e = lambda v: html.escape(str(v or ''), quote=True)
    return ('<!DOCTYPE html><html lang="ht"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><meta name="description" content="%s">'
            '<meta property="og:type" content="%s"><meta property="og:site_name" content="MyPlopPlop">'
            '<meta property="og:title" content="%s"><meta property="og:description" content="%s">'
            '<meta property="og:image" content="%s"><meta property="og:image:secure_url" content="%s">'
            '<meta property="og:image:type" content="image/jpeg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            '<meta property="og:image:alt" content="%s"><meta property="og:url" content="%s"><meta property="og:locale" content="ht_HT">%s'
            '<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="%s">'
            '<meta name="twitter:description" content="%s"><meta name="twitter:image" content="%s">'
            '<meta name="robots" content="noindex,follow"><link rel="canonical" href="%s">'
            '<meta http-equiv="refresh" content="0;url=%s">'
            '<script>location.replace(%s);</script>'
            '</head><body style="font-family:sans-serif;text-align:center;padding:40px">'
            '<p><a href="%s">%s</a></p></body></html>\n') % (
        e(title), e(desc), kind, e(title), e(desc), e(img), e(img), e(title), e(url), extra, e(title), e(desc), e(img),
        e(url), e(target), json.dumps(target), e(target), e(title))

def main():
    rows = [s for s in stores() if s.get('status', 'active') == 'active' and SLUG.match(str(s.get('slug') or ''))]
    if not rows:
        print('no stores returned - leaving m/ untouched'); return 0      # an API hiccup must never wipe the pages
    os.makedirs(OUT, exist_ok=True)
    keep, manifest, sizes = set(), {}, []
    for s0 in rows:
        slug = s0['slug']
        try: data = get(API + '/s/' + urllib.request.quote(slug))['data']
        except Exception as e:
            print('skip', slug, e); keep.add(slug); continue            # keep yesterday's page rather than lose it
        s, prods = data['store'], data.get('products') or []
        d = os.path.join(OUT, slug); os.makedirs(d, exist_ok=True); keep.add(slug)
        logo, cover = load(s.get('logo')), load(s.get('coverImage'))
        name, ext_ok = store_card(s, logo, cover), True
        fn, size = save_jpg(name, d); sizes.append(size)
        clean(d, {fn, 'index.html', 'p'})
        cat, where = CAT.get(s.get('category'), 'Biznis'), city(s)
        title = s.get('name', 'MyPlopPlop') + ' — ' + ' · '.join([v for v in [cat, where] if v])
        sd = ' '.join((s.get('description') or '').split())[:150]
        desc = (sd + ' · ' if sd else '') + \
            'Kòmande sou MyPlopPlop, livrezon pa MsouWout. Order online, delivery by MsouWout.'
        url = SITE + 'm/%s/' % slug
        with open(os.path.join(d, 'index.html'), 'w', encoding='utf-8') as f:
            f.write(page(title, desc, url + fn, url, SITE + 'store.html?slug=' + slug))
        # one page per product (photo, name, price, store)
        pd = os.path.join(d, 'p'); os.makedirs(pd, exist_ok=True); pkeep = set(); ids = []
        for p in prods:
            pid = str(p.get('_id') or '')
            if not OID.match(pid) or p.get('isActive') is False: continue
            photo = load((p.get('images') or [''])[0])
            q = os.path.join(pd, pid); os.makedirs(q, exist_ok=True)
            pf, size = save_jpg(product_card(p, s, photo, logo), q); sizes.append(size)
            clean(q, {pf, 'index.html'})
            purl = url + 'p/%s/' % pid
            ptitle = '%s — %s' % (p.get('name') or '', money(p.get('price')))
            pdesc = '%s · %s. Kòmande sou MyPlopPlop, livrezon pa MsouWout.' % (s.get('name', ''), ' · '.join([v for v in [cat, where] if v]))
            extra = '<meta property="product:price:amount" content="%s"><meta property="product:price:currency" content="HTG">' % (p.get('price') or 0)
            with open(os.path.join(q, 'index.html'), 'w', encoding='utf-8') as f:
                f.write(page(ptitle, pdesc, purl + pf, purl, SITE + 'store.html?slug=%s&p=%s' % (slug, pid), 'product', extra))
            pkeep.add(pid); ids.append(pid)
        for old in os.listdir(pd):
            if old not in pkeep: shutil.rmtree(os.path.join(pd, old), ignore_errors=True)
        manifest[slug] = {'v': fn[3:13], 'p': {pid: os.listdir(os.path.join(pd, pid)) and [x for x in os.listdir(os.path.join(pd, pid)) if x.startswith('og-')][0][3:13] for pid in ids}}
    for old in os.listdir(OUT):
        p = os.path.join(OUT, old)
        if os.path.isdir(p) and old not in keep and SLUG.match(old): shutil.rmtree(p)
    with open(os.path.join(OUT, 'pages.json'), 'w', encoding='utf-8') as f: json.dump(manifest, f, separators=(',', ':'), sort_keys=True)
    print('share pages: %d stores, %d products, biggest picture %d KB' % (len(manifest), sum(len(v['p']) for v in manifest.values()), max(sizes or [0]) // 1024))
    return 0

if __name__ == '__main__':
    sys.exit(main())
