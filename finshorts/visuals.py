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
import time

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

from .config import CACHE, H, W

# never show these behind news: glamour/romance/age-stereotype stock shots look spammy and off-topic
BLOCK_TAGS = {"woman", "women", "girl", "girls", "model", "fashion", "beauty", "sexy", "lingerie", "bikini",
              "portrait", "pose", "posing", "makeup", "glamour", "young woman", "pretty", "attractive", "dress",
              "lady", "hot", "female", "smile", "smiling", "couple", "kiss", "kissing", "love", "romance",
              "romantic", "wedding", "elderly", "old people", "senior", "seniors", "grandparents", "baby",
              "child", "children", "kids", "nude", "naked", "body", "breast", "erotic", "swimsuit", "beach",
              "underwear", "legs", "lips", "hug", "valentine", "heart", "map", "vintage", "retro"}
STOP = {"a", "an", "the", "of", "on", "in", "and", "with", "for", "to", "at", "by", "close", "up", "closeup",
        "photo", "picture", "image", "screen", "looking", "view", "shot"}


def _words(q):
    return {w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in STOP and len(w) > 2}


def _relevant(query, tags):
    """A stock hit must share at least one meaningful word (or its stem) with the query."""
    qw = _words(query)
    tw = _words(" ".join(tags))
    if not qw:
        return True
    return any(q[:5] == t[:5] for q in qw for t in tw)


UA = {"User-Agent": "FinShortsBot/1.0 (personal news-video tool; https://github.com/kieronredpath123/finshorts)"}


def _get(url, **kw):
    headers = {**UA, **kw.pop("headers", {})}
    for attempt in range(4):
        r = requests.get(url, timeout=25, headers=headers, **kw)
        if r.status_code == 429 and attempt < 3:
            time.sleep(4 * (attempt + 1))
            continue
        r.raise_for_status()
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
    for p in pages:
        title = p.get("title", "").lower()
        tw = _words(title)
        if any(b in title for b in ("map", "flag", "locator", "diagram", "chart", "coat of arms", "svg")):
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
        out.append((ii.get("thumburl") or ii["url"], f"{artist or 'Wikimedia Commons'} ({lic})"))
    return out


def _openverse(query, n):
    r = _get("https://api.openverse.org/v1/images/",
             params={"q": query, "license": "cc0,pdm", "page_size": max(n * 4, 12), "mature": "false",
                     "excluded_source": "wikimedia,flickr", "aspect_ratio": "tall,square"})
    out = []
    for res in r.json().get("results", []):
        if (res.get("height") or 0) >= 900 or (res.get("width") or 0) >= 1200:
            out.append(res["url"])
    return out


def _download(url):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / ("img_" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg")
    if not p.exists():
        data = _get(url).content
        img = Image.open(io.BytesIO(data)).convert("RGB")
        if min(img.size) < 600:
            raise ValueError("too small")
        img.save(p, quality=92)
    return Image.open(p).convert("RGB")


def _norm_visual(v):
    if isinstance(v, str):
        return {"q": v, "type": "thing"}
    return {"q": v.get("q") or v.get("query", ""), "type": v.get("type", "thing")}


def fetch_images(visuals, count, seen=None):
    """Return (images, used_urls, credits). Images follow the script order: each visual gets an equal share of
    the timeline, and a visual with few matches repeats its own pictures rather than borrowing unrelated ones."""
    seen = set(seen or [])
    vis = [_norm_visual(v) for v in visuals if v]
    if not vis:
        return [], [], []
    share = max(1, math.ceil(count / len(vis)))
    want = min(share, 3)  # at most 3 distinct pictures per visual
    groups, used, credits = [], [], []
    for v in vis:
        q, typ = v["q"], v["type"]
        cands = []  # (url, credit)
        if typ == "gov":
            sources = [_usgov, _wikimedia, _pixabay]
        elif typ == "person":
            sources = [_usgov, _wikimedia, _pixabay]   # public-domain official photos first, then other free ones
        elif typ in ("entity", "place"):
            sources = [_wikimedia, _pixabay, _pexels]
        else:
            sources = [_pexels, _pixabay, _wikimedia]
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
        print(f"  visual '{q}' ({typ}): {len(imgs)} image(s)")
        groups.append(imgs)
    # borrow from the nearest non-empty neighbour if a visual found nothing
    for i, g in enumerate(groups):
        if not g:
            for d in range(1, len(groups)):
                for j in (i - d, i + d):
                    if 0 <= j < len(groups) and groups[j]:
                        groups[i] = groups[j]
                        break
                if groups[i]:
                    break
    images = []
    for g in groups:
        for k in range(share):
            if g:
                images.append(g[k % len(g)])
    return images[:count], used, list(dict.fromkeys(credits))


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
