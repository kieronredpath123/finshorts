"""Background images for each video.

US government photos (public domain, via Commons) for officials and agencies.
Sources, in order: Pexels (PEXELS_API_KEY), Pixabay (PIXABAY_API_KEY) — both free, no attribution
required — then Openverse restricted to CC0 / public-domain images, then generated chart frames
so a render never fails for lack of pictures.
"""
import hashlib
import io
import math
import os
import random
import re
import subprocess
import time

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

from .config import CACHE, FONTS, H, W

# never show these behind news: glamour/romance/age-stereotype stock shots look spammy and off-topic
BLOCK_TAGS = {"woman", "women", "girl", "girls", "model", "fashion", "beauty", "sexy", "lingerie", "bikini",
              "portrait", "pose", "posing", "makeup", "glamour", "young woman", "pretty", "attractive", "dress",
              "lady", "hot", "female", "smile", "smiling", "couple", "kiss", "kissing", "love", "romance",
              "romantic", "wedding", "elderly", "old people", "senior", "seniors", "grandparents", "baby",
              "child", "children", "kids", "nude", "naked", "body", "breast", "erotic", "swimsuit", "beach",
              "underwear", "legs", "lips", "hug", "valentine", "heart", "map", "vintage", "retro",
              "brick", "bricks", "brickwork", "wall", "walls", "texture", "textured", "pattern", "backdrop",
              "background", "abstract", "grunge", "concrete", "plaster", "stone wall"}
STOP = {"a", "an", "the", "of", "on", "in", "and", "with", "for", "to", "at", "by", "close", "up", "closeup",
        "photo", "picture", "image", "screen", "looking", "view", "shot"}


def _words(q):
    return {w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in STOP and len(w) > 2}


GENERIC_Q = {"official", "portrait", "logo", "sign", "headquarters", "keynote", "building", "office", "app",
             "speech", "press", "conference", "event", "photo", "group", "company", "inc", "corp"}


def _relevant(query, tags):
    """A stock hit must match the query's meaningful words: all of them for 1-2 word queries, 2+ otherwise."""
    qw = _words(query) - GENERIC_Q
    tw = _words(" ".join(tags))
    if not qw:
        return False
    hits = sum(1 for q in qw if any(q[:5] == t[:5] for t in tw))
    return hits >= min(2, len(qw))


UA = {"User-Agent": "FinShortsBot/1.0 (personal news-video tool; https://github.com/kieronredpath123/finshorts)"}


# Wikimedia reports "too busy, try again" inside a normal 200 reply. Read as a result it looks like "no photos exist",
# which is how videos went out with no opening face in December 2026.
BUSY = ("cirrussearch-too-busy-error", "ratelimited", "maxlag", "readonly", "internal_api_error")


def _get(url, **kw):
    headers = {**UA, **kw.pop("headers", {})}
    timeout = kw.pop("timeout", 25)
    for attempt in range(4):
        r = requests.get(url, timeout=timeout, headers=headers, **kw)
        api_error = r.headers.get("mediawiki-api-error", "")
        if attempt < 3 and (r.status_code in (429, 502, 503, 504) or api_error.startswith(BUSY)):
            time.sleep(4 * (attempt + 1))
            continue
        r.raise_for_status()
        if api_error:
            raise RuntimeError(f"Wikimedia: {api_error}")
        return r


def _pexels(query, n):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    r = _get("https://api.pexels.com/v1/search", headers={"Authorization": key},
             params={"query": query, "orientation": "portrait", "per_page": max(n * 2, 6)})
    return [p["src"].get("large2x") or p["src"]["original"] for p in r.json().get("photos", [])]


def _pixabay(query, n):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    r = _get("https://pixabay.com/api/", params={"key": key, "q": query[:100], "image_type": "photo",
                                                 "orientation": "vertical", "safesearch": "true",
                                                 "per_page": max(n * 4, 12)})
    hits = r.json().get("hits", [])
    if len(hits) < n:  # fall back to any orientation; cover-crop handles it
        r = _get("https://pixabay.com/api/", params={"key": key, "q": query[:100], "image_type": "photo",
                                                     "safesearch": "true", "per_page": max(n * 4, 12)})
        hits += [h for h in r.json().get("hits", []) if h not in hits]
    out = []
    for h in hits:
        tags = [t.strip() for t in h.get("tags", "").lower().split(",")]
        words = set(tags) | {w for t in tags for w in t.split()}
        if words & BLOCK_TAGS or not _relevant(query, tags):
            continue
        out.append(h.get("largeImageURL") or h["webformatURL"])
    return out


def _pixabay_video(query, n):
    """Free Pixabay stock video (same key as photos). Returns 'video:<url>' entries; relevance + blocklist as photos."""
    key = os.environ.get("PIXABAY_API_KEY")
    if not key or os.environ.get("VIDEO_BG", "true") != "true":
        return []
    r = _get("https://pixabay.com/api/videos/", params={"key": key, "q": query[:100], "safesearch": "true",
                                                        "per_page": max(n * 4, 12)})
    out = []
    for h in r.json().get("hits", []):
        tags = [t.strip() for t in h.get("tags", "").lower().split(",")]
        words = set(tags) | {w for t in tags for w in t.split()}
        if words & BLOCK_TAGS or not _relevant(query, tags) or h.get("duration", 0) < 3:
            continue
        v = h.get("videos", {})
        pick = next((v[k] for k in ("medium", "small", "large") if v.get(k, {}).get("url")), None)
        if pick and min(pick.get("width", 0), pick.get("height", 0)) >= 540:
            out.append("video:" + pick["url"])
    return out[:n]


OK_LICENSES = ("public domain", "pd", "cc0", "cc by", "cc-by", "cc by-sa", "cc-by-sa")


def _usgov(query, n):
    """US government photos (White House, Fed, Treasury, Congress...): public domain, mirrored on Commons."""
    out = []
    for tpl in ("PD-USGov", "PD-USGov-POTUS", "PD-USGov-Federal Reserve", "PD-USGov-Congress"):
        try:
            out += [(u, None) for u, _ in _wikimedia(query, n, extra=f'hastemplate:"{tpl}"')]
        except Exception as e:
            print(f"  ! usgov {tpl}: {e}")
        if len(out) >= n:
            break
    return list(dict.fromkeys(out))


def _wikimedia(query, n, extra=""):
    """Named people, companies, buildings: Wikimedia Commons, free licences only. Returns (url, credit)."""
    r = _get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"filetype:bitmap {extra} {query}".replace("  ", " "), "gsrlimit": max(n * 4, 12),
        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1400})
    pages = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    qw = _words(query) - {"official", "portrait", "headquarters", "building", "logo", "app"}
    need = min(2, len(qw))
    # a person's name must appear as a whole phrase ("christian sewing"), not two loose words (a sewing shop)
    is_name = 2 <= len(query.split()) <= 3 and all(w[:1].isupper() for w in query.split()) and not (qw & GENERIC_Q)
    phrase = re.compile(r"\b" + r"[\s_\-]+".join(map(re.escape, query.lower().split())) + r"\b")
    for p in pages:
        title = p.get("title", "").lower()
        if is_name and not phrase.search(title):
            continue
        tw = _words(title)
        if any(b in title for b in ("map", "flag", "locator", "diagram", "chart", "coat of arms", "svg", "wall",
                                    "brick", "ruin", "arch")):
            continue
        if sum(1 for q in qw if any(q[:5] == t[:5] for t in tw)) < need:
            continue  # Commons search is fuzzy; the file name itself must name the subject
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        lic = re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", "")).strip()
        if not lic.lower().startswith(OK_LICENSES) or min(ii.get("width", 0), ii.get("height", 0)) < 700:
            continue
        if meta.get("Restrictions", {}).get("value"):
            continue
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()[:60]
        out.append((ii.get("thumburl") or ii["url"], f"{artist or 'Wikimedia Commons'} ({lic})",
                    ii.get("height", 0) >= ii.get("width", 1)))
    # portrait-shaped files first: for people that's usually the face, not a wide event shot
    out.sort(key=lambda x: not x[2])
    return [(u, c) for u, c, _ in out]


def _logo(query, n):
    """Company logo from Wikimedia Commons (PNG render of the SVG), shown editorially on a clean card.
    Logos are trademarked, so the 'Restrictions' field is expected here; licence must still be free/PD."""
    name = re.sub(r"\b(headquarters|hq|logo|building|tower|towers|offices?|campus|official|store)\b", "",
                  query, flags=re.I).strip()
    r = _get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"intitle:logo {name}", "gsrlimit": 15,
        "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1000})
    pages = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    qw = _words(name)
    out = []
    for p in pages:
        title = p.get("title", "").lower()
        if "logo" not in title or any(b in title for b in ("old", "former", "historic", "18", "19", "map", "flag")):
            continue
        if not all(any(q[:5] == t[:5] for t in _words(title)) for q in qw):
            continue
        extra = {t for t in _words(re.sub(r"\.(svg|png|jpg)$", "", title.replace("file:", "")))
                 if not any(t[:5] == q[:5] for q in qw)} - {"logo", "svg", "png", "wordmark", "symbol", "icon",
                                                             "new", "current", "without", "with", "text", "black",
                                                             "white", "blue", "red", "horizontal", "vertical"}
        if any(not t.isdigit() for t in extra):
            continue  # e.g. "Deutsche Bank Park logo" is a stadium, not the bank
        ii = (p.get("imageinfo") or [{}])[0]
        lic = re.sub(r"<[^>]+>", "", ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")).strip()
        if not (lic.lower().startswith(OK_LICENSES) or "public domain" in lic.lower() or "textlogo" in lic.lower()):
            continue
        out.append("logo:" + (ii.get("thumburl") or ii["url"]))
        if len(out) >= n:
            break
    return out


def _download_logo(url, accent=(255, 196, 0)):
    """Logo centred on a white card over a dark gradient: never cropped or stretched."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / ("logo_" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
    if not p.exists():
        p.write_bytes(_get(url).content)
    lg = Image.open(p).convert("RGBA")
    bbox = lg.getbbox()
    if bbox:
        lg = lg.crop(bbox)
    cw, chh = int(W * 1.18), int(H * 1.18)
    y = np.linspace(0, 1, chh)[:, None, None]
    base = (np.array([12, 16, 34]) * (1 - y) + np.array([2, 3, 8]) * y).astype(np.uint8)
    canvas = Image.fromarray(np.repeat(base, cw, axis=1), "RGB")
    card_w, card_h = int(cw * 0.66), int(cw * 0.42)
    card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle([0, 0, card_w - 1, card_h - 1], 48, fill=(255, 255, 255, 255))
    s = min((card_w - 120) / lg.width, (card_h - 120) / lg.height)
    lg = lg.resize((max(1, int(lg.width * s)), max(1, int(lg.height * s))), Image.LANCZOS)
    card.alpha_composite(lg, ((card_w - lg.width) // 2, (card_h - lg.height) // 2))
    canvas.paste(card, ((cw - card_w) // 2, int(chh * 0.36) - card_h // 2), card)
    canvas.info["src"] = "logo:" + url
    canvas.info["logo"] = True
    return canvas


def _openverse(query, n):
    r = _get("https://api.openverse.org/v1/images/",
             params={"q": query, "license": "cc0,pdm", "page_size": max(n * 4, 12), "mature": "false",
                     "excluded_source": "wikimedia,flickr", "aspect_ratio": "tall,square"})
    out = []
    for res in r.json().get("results", []):
        if (res.get("height") or 0) >= 900 or (res.get("width") or 0) >= 1200:
            out.append(res["url"])
    return out


def _download_video(url):
    """Save the clip and return its first frame as a PIL image tagged with the clip path (so the renderer plays it)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    mp4, jpg = CACHE / f"vid_{h}.mp4", CACHE / f"vid_{h}.jpg"
    if not mp4.exists():
        mp4.write_bytes(_get(url, timeout=60).content)
    if not jpg.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-i", str(mp4), "-frames:v", "1", str(jpg)], check=True)
    im = Image.open(jpg).convert("RGB")
    im.info["src"] = "video:" + url
    im.info["video"] = str(mp4)
    return im


def _download(url):
    if url.startswith("logo:"):
        return _download_logo(url[5:])
    if url.startswith("video:"):
        return _download_video(url[6:])
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / ("img_" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg")
    if not p.exists():
        data = _get(url).content
        img = Image.open(io.BytesIO(data)).convert("RGB")
        if min(img.size) < 600:
            raise ValueError("too small")
        img.save(p, quality=92)
    im = Image.open(p).convert("RGB")
    im.info["src"] = url  # used to guarantee no picture appears twice in one video
    return im


def _norm_visual(v):
    if isinstance(v, str):
        return {"q": v, "type": "thing", "at": None}
    return {"q": v.get("q") or v.get("query", ""), "type": v.get("type", "thing"), "at": v.get("at")}


GENERIC_FINANCE = ["stock market trading screen", "stock exchange trading floor", "stock chart monitor",
                   "dollar bills money", "coins money stack", "financial district skyscrapers",
                   "pound sterling notes", "calculator finance documents"]


def _generic_pool(n, seen):
    imgs = []
    qs = GENERIC_FINANCE[:]
    random.shuffle(qs)
    for q in qs:
        if len(imgs) >= n:
            break
        try:
            urls = [u for u in _pixabay(q, 2) if u not in seen][:2] or _pixabay(q, 2)[:1]
        except Exception as e:
            print(f"  ! generic '{q}': {e}")
            continue
        for u in urls:
            try:
                imgs.append(_download(u))
            except Exception:
                pass
    return imgs


def fetch_groups(visuals, count, seen=None, per_max=4):
    """Return (groups, visuals, used_urls, credits): a list of images per visual, in script order.
    A visual with no usable match borrows its nearest neighbour's pictures rather than unrelated ones."""
    seen = set(seen or [])
    vis = [_norm_visual(v) for v in visuals if v]
    if not vis:
        return [], [], [], []
    share = max(1, math.ceil(count / len(vis)))
    want = min(share + 1, per_max)  # extra candidates so every cut can get a different picture
    groups, used, credits = [], [], []
    for v in vis:
        q, typ = v["q"], v["type"]
        cands = []  # (url, credit)
        # stock libraries don't have real people or brands, so named subjects only come from Commons
        if typ == "gov":
            sources = [_usgov, _wikimedia]
        elif typ == "person":
            sources = [_usgov, _wikimedia]
        elif typ == "entity":
            sources = [_wikimedia]
        elif typ == "place":
            sources = [_wikimedia, _pixabay, _pexels]
        else:
            sources = [_pexels, _pixabay, _wikimedia]
        clip = []
        if typ in ("entity", "logo"):  # name a company -> show its logo first, then photos
            try:
                clip = [(u, None) for u in _logo(q, 1)]
            except Exception as e:
                print(f"  ! logo '{q}': {e}")
            if typ == "logo":
                sources = []
        if typ in ("thing", "place"):  # moving background: one stock clip per object/scene, photos for the rest
            try:
                clip = [(u, None) for u in _pixabay_video(q, 1) if u not in seen][:1]
            except Exception as e:
                print(f"  ! pixabay video '{q}': {e}")
        for src in sources:
            try:
                res = src(q, want)
            except Exception as e:
                print(f"  ! {src.__name__} '{q}': {e}")
                continue
            res = [x if isinstance(x, tuple) else (x, None) for x in res]
            fresh = [x for x in res if x[0] not in seen]
            cands = (fresh + [x for x in res if x[0] in seen])[:want]
            if cands:
                break
        cands = (clip + cands)[:want]
        imgs = []
        for url, credit in cands:
            try:
                imgs.append(_download(url))
                used.append(url)
                if credit:
                    credits.append(credit)
            except Exception as e:
                print(f"  ! download: {e}")
            time.sleep(0.5)
        if typ == "logo" and not cands:
            cands = clip
        nv = sum(1 for im in imgs if im.info.get("video") or im.info.get("logo"))
        print(f"  visual '{q}' ({typ}): {len(imgs)} image(s)" + (f", {nv} video" if nv else ""))
        groups.append(imgs)
    # anything with no story-specific match gets generic finance footage instead of a loose match
    missing = [i for i, g in enumerate(groups) if not g]
    if missing:
        pool = _generic_pool(len(missing) * 2, seen)
        for k, i in enumerate(missing):
            groups[i] = pool[2 * k % len(pool): 2 * k % len(pool) + 2] if pool else []
            for im in groups[i]:
                im.info["generic"] = True  # never used as a person's face (quote card avatars)
            print(f"  visual '{vis[i]['q']}': no relevant match, using generic finance images")
    return groups, vis, used, list(dict.fromkeys(credits))


def chart_frame(seed, accent):
    """Fallback background: dark grid with a glowing line chart."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (int(W * 1.2), int(H * 1.2)), (8, 10, 22))
    d = ImageDraw.Draw(img)
    gw, gh = img.size
    for x in range(0, gw, 90):
        d.line([(x, 0), (x, gh)], fill=(22, 26, 44), width=2)
    for y in range(0, gh, 90):
        d.line([(0, y), (gw, y)], fill=(22, 26, 44), width=2)
    pts, y = [], gh * 0.6
    for x in range(0, gw + 10, 10):
        y += rnd.gauss(-0.4, 14)
        y = min(max(y, gh * 0.35), gh * 0.8)
        pts.append((x, y))
    glow = Image.new("RGB", img.size, (0, 0, 0))
    ImageDraw.Draw(glow).line(pts, fill=accent, width=18)
    img = Image.fromarray(np.clip(np.asarray(img, np.int16) +
                                  np.asarray(glow.filter(ImageFilter.GaussianBlur(18)), np.int16) // 2, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.polygon(pts + [(gw, gh), (0, gh)], fill=(28, 26, 10))
    d.line(pts, fill=accent, width=6)
    return img


# ---------- opening "line-up" for stories about several famous people (e.g. Trump, Xi and Putin) ----------

def _group_photo(names):
    """A real, freely licensed photo with every named person in it (file name must name them all and the event)."""
    surnames = [n.split()[-1].lower() for n in names]
    r = _get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": "filetype:bitmap " + " ".join(surnames), "gsrlimit": 20,
        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1600})
    for p in sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        title = p.get("title", "").lower()
        tw = set(re.findall(r"[a-z0-9]+", title))
        if not all(s in tw for s in surnames) or not ({"2026", "shenzhen", "apec"} & tw):
            continue
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        lic = re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", "")).strip()
        if not lic.lower().startswith(OK_LICENSES) or ii.get("width", 0) < 900:
            continue
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()[:60]
        return ii.get("thumburl") or ii["url"], f"{artist or 'Wikimedia Commons'} ({lic})"
    return None


def _face_crop(img, a):
    """Head-and-shoulders crop of a portrait to aspect a (w/h): keep the top of the picture, centred."""
    w, h = img.size
    ch = min(h * 0.80, w / a)
    cw = ch * a
    x = (w - cw) / 2
    y = min(h * 0.03, h - ch)
    return img.crop((int(x), int(y), int(x + cw), int(y + ch)))


def _commons_file(title, allow=()):
    """Exact Commons file (hand-picked portrait): returns (PIL image, url, credit). No size floor."""
    r = _get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "titles": "File:" + title.removeprefix("File:"),
        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1200})
    p = next(iter(r.json()["query"]["pages"].values()))
    ii = p["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    lic = re.sub(r"<[^>]+>", "", meta.get("LicenseShortName", {}).get("value", "")).strip()
    if not (lic.lower().startswith(OK_LICENSES + tuple(allow)) or "public domain" in lic.lower()):
        raise ValueError(f"licence not free: {lic}")
    artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()[:60]
    url = ii.get("thumburl") or ii["url"]
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / ("img_" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg")
    if not path.exists():
        Image.open(io.BytesIO(_get(url).content)).convert("RGB").save(path, quality=92)
    im = Image.open(path).convert("RGB")
    im.info["src"] = url
    return im, url, f"{artist or 'Wikimedia Commons'} ({lic})"


def _wikipedia_portrait(name):
    """The main picture of the person's Wikipedia article (free licences only): (PIL image, url, credit) or None.
    A plain page lookup, so it still works when Commons search is overloaded."""
    r = _get("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "format": "json", "titles": name, "redirects": 1,
        "prop": "pageimages|pageprops", "piprop": "name", "pilicense": "free", "ppprop": "disambiguation"})
    p = next(iter(r.json().get("query", {}).get("pages", {}).values()), {})
    fname = p.get("pageimage")
    if not fname or "disambiguation" in p.get("pageprops", {}) or fname.lower().endswith((".svg", ".gif")):
        return None
    im, url, credit = _commons_file(fname, allow=("ogl", "godl"))   # open government licences: free with a credit
    return (im, url, credit) if min(im.size) >= 250 else None


def lineup(names, seen=(), labels=None, accent=(255, 196, 0), font_path=None, files=None):
    """Opening frame / cover showing several people. Uses a real free group photo if Commons has one;
    otherwise three (or more) separate portraits side by side in clearly separate, labelled panels,
    so it reads as a composite and never as a faked meeting photo.
    Returns (image, used_urls, credits) or (None, [], [])."""
    from PIL import ImageFont
    try:
        hit = _group_photo(names)
    except Exception as e:
        print(f"  ! group photo search: {e}")
        hit = None
    if hit:
        try:
            im = _download(hit[0])
            print(f"  line-up: real group photo {hit[0]}")
            return im, [hit[0]], [hit[1]]
        except Exception as e:
            print(f"  ! group photo download: {e}")
    seen = set(seen)
    faces, urls, credits = [], [], []
    for i, n in enumerate(names):
        if files and i < len(files) and files[i]:
            try:
                im, url, credit = _commons_file(files[i])
                faces.append(im)
                urls.append(url)
                credits.append(credit)
                continue
            except Exception as e:
                print(f"  ! line-up file '{files[i]}': {e}; searching instead")
        others = [m.split()[-1].lower() for m in names if m != n]
        got, wide = None, None
        for src in (_usgov, _wikimedia):
            try:
                res = [x if isinstance(x, tuple) else (x, None) for x in src(n, 6)]
            except Exception as e:
                print(f"  ! line-up {src.__name__} '{n}': {e}")
                continue
            # one face per panel: skip files that name someone else too (a two-person photo would crop badly)
            res = [x for x in res if not any(o in x[0].lower().rsplit("/", 1)[-1] for o in others)]
            for url, credit in [x for x in res if x[0] not in seen] + [x for x in res if x[0] in seen]:
                try:
                    im = _download(url)
                except Exception as e:
                    print(f"  ! line-up download: {e}")
                    continue
                if im.width > im.height * 1.15:   # wide event shot: keep only as a last resort
                    wide = wide or (im, url, credit)
                    continue
                got = (im, url, credit)
                break
            if got:
                break
        got = got or wide
        if not got:
            print(f"  ! line-up: no photo for {n}, skipping the line-up")
            return None, [], []
        faces.append(got[0])
        urls.append(got[1])
        if got[2]:
            credits.append(got[2])
    # canvas matches the renderer's 1.18x background size; the whole canvas is visible
    cw, chh = int(W * 1.18), int(H * 1.18)
    y = np.linspace(0, 1, chh)[:, None, None]
    base = (np.array([14, 18, 30]) * (1 - y) + np.array([3, 4, 9]) * y).astype(np.uint8)
    canvas = Image.fromarray(np.repeat(base, cw, axis=1), "RGB")
    gap, margin = 16, 24
    k = len(faces)
    pw = (cw - 2 * margin - (k - 1) * gap) // k
    top, ph = int(chh * 0.27), int(chh * 0.27)   # under the title; the cover caption goes below the panels
    d = ImageDraw.Draw(canvas)
    fp = font_path or str(FONTS / "Inter-Black.otf")
    try:
        f = ImageFont.truetype(fp, 44)
    except Exception:
        f = ImageFont.load_default()
    labels = labels or [n.split()[-1].upper() for n in names]
    for i, im in enumerate(faces):
        x = margin + i * (pw + gap)
        face = _face_crop(im, pw / ph).resize((pw, ph), Image.LANCZOS)
        d.rounded_rectangle([x - 5, top - 5, x + pw + 4, top + ph + 4], 22, fill=(255, 255, 255))
        mask = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], 18, fill=255)
        canvas.paste(face, (x, top), mask)
        lb = labels[i]
        lh = 70
        d.rounded_rectangle([x + 18, top + ph - lh // 2, x + pw - 18, top + ph + lh // 2], 14, fill=accent)
        d.text((x + pw // 2, top + ph), lb, font=f, fill=(10, 10, 10), anchor="mm")
    canvas.info["src"] = "lineup:" + "|".join(urls)
    canvas.info["logo"] = True   # renderer: no crop, no darkening
    print(f"  line-up: side-by-side composite of {', '.join(names)}")
    return canvas, urls, credits
