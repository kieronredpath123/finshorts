"""Background images for each video.

Sources, in order: Pexels (PEXELS_API_KEY), Pixabay (PIXABAY_API_KEY) — both free, no attribution
required — then Openverse restricted to CC0 / public-domain images, then generated chart frames
so a render never fails for lack of pictures.
"""
import hashlib
import io
import math
import os
import random
import time

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter

from .config import CACHE, H, W

# stock sites rank glamour/model shots highly; they look off-topic and spammy behind finance news
BLOCK_TAGS = {"woman", "women", "girl", "model", "fashion", "beauty", "sexy", "lingerie", "bikini", "portrait",
              "pose", "posing", "makeup", "glamour", "young woman", "pretty", "attractive", "dress", "lady",
              "hot", "female", "smile", "smiling"}

UA = {"User-Agent": "FinShorts/1.0 (personal video tool)"}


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
    hits = [h for h in hits if not (set(t.strip() for t in h.get("tags", "").lower().split(",")) & BLOCK_TAGS)]
    return [h.get("largeImageURL") or h["webformatURL"] for h in hits]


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


def fetch_images(queries, count, seen=None):
    """Return up to `count` PIL images, spread across the queries."""
    seen = set(seen or [])
    per_query = max(1, math.ceil(count / max(len(queries), 1)))
    pools = []
    for q in queries:
        urls = []
        for src in (_pexels, _pixabay, _openverse):
            try:
                allu = src(q, per_query)
                fresh = [u for u in allu if u not in seen]
                urls = fresh if len(fresh) >= per_query else fresh + [u for u in allu if u in seen]
            except Exception as e:
                print(f"  ! {src.__name__} '{q}': {e}")
                urls = []
            if urls:
                break
        pools.append(urls)
    images, used = [], []
    # round-robin across queries so the sequence follows the script's order
    for i in range(per_query * 3 + 3):
        for urls in pools:
            if len(images) >= count:
                break
            if i < len(urls):
                try:
                    images.append(_download(urls[i]))
                    used.append(urls[i])
                except Exception as e:
                    print(f"  ! download: {e}")
                time.sleep(0.3)
    return images, used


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
