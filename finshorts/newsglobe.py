"""News-globe style (trial, 2 Dec 2026): Kieron sent a "last 24 hours in geopolitics" reel and asked for its look
on our stories. A satellite globe that flies from place to place as the narration names them, places lit up with
pins and labels, red arcs between them, the real headline drawn as a card that gets highlighted as it is read,
a real photo / number / logo card under it, flags and a round portrait in the corners, and a one-line caption at
the top with the key words in red.

A script opts in with "format": "newsglobe" plus "intro" and a "beats" list. Each beat starts on its "at" word:
  cam        [lon, lat, zoom]   zoom 1 = whole globe, ~2 = continent, ~4 = country, ~7 = a US state
  areas      [{"name": "Nebraska", "fill": "red"|"blue"|"gold"|"flag:us"|"flag:jp"|"flag:cn"}]   (country or US state)
  pins       [{"at": word, "ll": [lon, lat], "label": "BERKSHIRE HQ", "sub": "OMAHA"}]
  arcs       [{"at": word, "from": [lon, lat], "to": [lon, lat]}]
  flags      ["us", "jp", ...]  top-right corner badges (us, jp, cn, uk)
  face       "Warren Buffett"   round portrait badge, top-left
  card       {"source": "FT", "date": "2 DEC 2026", "headline": "...", "photo": "<person>" | "logo": "<company>" |
              "number": "$160B", "number_sub": "...", "label": "WARREN BUFFETT"}
             The headline must be the real one, as published (copied from candidates.json); nothing is invented.
  question   "Will Berkshire be the same without him?"   (last beat: big pick-a-side question)

Earth imagery: Solar System Scope 8k day map (CC BY 4.0, based on NASA Blue Marble), assets/globe/earth-8k.jpg.
Borders: Natural Earth countries + US Census states (public domain, via world-atlas / us-atlas TopoJSON)."""
import json
import math
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import ambience
from .config import FONTS, H, ROOT, W

GLOBE = ROOT / "assets" / "globe"
WHITE = (255, 255, 255)
RED = (230, 36, 52)
PINK = (255, 150, 170)
BLUE = (40, 120, 230)
GOLD = (255, 196, 0)
INK = (14, 16, 22)
FILLS = {"red": RED, "blue": BLUE, "gold": GOLD, "white": WHITE}

FOCUS_X, FOCUS_Y = 540, 560        # the camera target sits here (upper half; cards live below)
TALK_Y, TALK_R = 1060, 820          # intro / view / question beats: globe lower and bigger (Kieron 2 Dec: no black
                                    # void at the bottom during the talking parts)
CAP_Y = 300                        # one-line caption (clear of the TikTok/YouTube top bar)
CARD_W = 720
CARD_Y = 820                       # headline card top
BASE_R = 500                       # globe radius in px at zoom 1
FLY = 1.1                          # seconds per camera move
CREDIT = "Earth imagery: Solar System Scope (CC BY 4.0), based on NASA Blue Marble"

STOP = set("a an the and or but of to in on at for with from by is are was were be been has have had it its it's "
           "this that these those he she his her him they them their we you your i my me so if as than then just "
           "not no do does did will would can could all one up out into over more most very also too here there "
           "what who how why when which said says say".split())


# ---------- small drawing helpers ----------

def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def back(x, s=1.7):
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def norm(w):
    return re.sub(r"[^a-z0-9]", "", (w or "").lower())


@lru_cache(maxsize=64)
def font(weight, size):
    if weight.startswith("Serif"):
        f = ImageFont.truetype(str(FONTS / "SourceSerif4.ttf"), size)
        try:
            f.set_variation_by_name(weight[5:] or "Regular")
        except Exception:
            pass
        return f
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)


@lru_cache(maxsize=1024)
def text_img(s, size, weight="Black", fill=WHITE, stroke=0, stroke_fill=INK):
    f = font(weight, size)
    l, t, r, b = f.getbbox(s, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - l, 4 - t), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return im


def paste(base, im, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if alpha < 0.999:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def pop(lt, at, dur=0.3):
    if at is None or lt < at:
        return 0.0, 0.0
    x = (lt - at) / dur
    return back(x), min(1.0, x * 2.5)


def chip(s, size, fg=WHITE, bg=INK, pad=(18, 10), radius=8, weight="ExtraBold"):
    t = text_img(s, size, weight, fg)
    im = Image.new("RGBA", (t.width + pad[0] * 2, t.height + pad[1] * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=bg + (235,))
    im.alpha_composite(t, (pad[0], pad[1]))
    return im


def circle_photo(img, d, ring=8):
    iw, ih = img.size
    s = min(iw, int(ih * 0.8))
    crop = img.crop(((iw - s) // 2, int(ih * 0.03), (iw - s) // 2 + s, int(ih * 0.03) + s)).resize((d, d), Image.LANCZOS)
    out = Image.new("RGBA", (d + ring * 2, d + ring * 2), (0, 0, 0, 0))
    m = Image.new("L", (out.width * 4, out.height * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, m.width - 1, m.height - 1), fill=255)
    out.paste(Image.new("RGBA", out.size, WHITE + (255,)), (0, 0), m.resize(out.size, Image.LANCZOS))
    m2 = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(m2).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    out.paste(crop.convert("RGBA"), (ring, ring), m2.resize((d, d), Image.LANCZOS))
    return out


# ---------- flags (drawn, so no image licensing) ----------

@lru_cache(maxsize=16)
def flag_img(code, w=150, h=96):
    S = 4
    im = Image.new("RGBA", (w * S, h * S), WHITE + (255,))
    d = ImageDraw.Draw(im)
    W2, H2 = w * S, h * S
    if code == "us":
        for i in range(13):
            if i % 2 == 0:
                d.rectangle((0, i * H2 / 13, W2, (i + 1) * H2 / 13), fill=(178, 34, 52))
        d.rectangle((0, 0, W2 * 0.42, H2 * 7 / 13), fill=(60, 59, 110))
        for r in range(5):
            for c in range(6):
                x, y = (c + 0.5 + 0.5 * (r % 2)) * W2 * 0.42 / 6.5, (r + 0.6) * H2 * 7 / 13 / 5.4
                d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=WHITE)
    elif code == "jp":
        r = H2 * 0.3
        d.ellipse((W2 / 2 - r, H2 / 2 - r, W2 / 2 + r, H2 / 2 + r), fill=(188, 0, 45))
    elif code == "cn":
        d.rectangle((0, 0, W2, H2), fill=(222, 41, 16))

        def star(cx, cy, R, rot=0):
            pts = []
            for k in range(10):
                a = math.radians(rot - 90 + k * 36)
                rr = R if k % 2 == 0 else R * 0.4
                pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            d.polygon(pts, fill=(255, 222, 0))
        star(W2 * 0.17, H2 * 0.27, H2 * 0.16)
        for (x, y) in ((0.33, 0.1), (0.4, 0.2), (0.4, 0.35), (0.33, 0.45)):
            star(W2 * x, H2 * y, H2 * 0.05, 20)
    elif code in ("ru", "ua"):
        bands = [WHITE, (0, 57, 166), (213, 43, 30)] if code == "ru" else [(0, 87, 183), (255, 215, 0)]
        for i, c in enumerate(bands):
            d.rectangle((0, i * H2 / len(bands), W2, (i + 1) * H2 / len(bands)), fill=c)
    elif code == "ly":
        d.rectangle((0, 0, W2, H2 / 4), fill=(231, 0, 19))
        d.rectangle((0, H2 / 4, W2, H2 * 3 / 4), fill=(0, 0, 0))
        d.rectangle((0, H2 * 3 / 4, W2, H2), fill=(35, 158, 70))
        r = H2 * 0.17
        d.ellipse((W2 / 2 - r * 1.1, H2 / 2 - r, W2 / 2 + r * 0.9, H2 / 2 + r), fill=WHITE)
        d.ellipse((W2 / 2 - r * 0.75, H2 / 2 - r * 0.8, W2 / 2 + r * 1.05, H2 / 2 + r * 0.8), fill=(0, 0, 0))
        cx, cy, R = W2 / 2 + r * 0.75, H2 / 2, r * 0.5
        pts = []
        for k in range(10):
            a = math.radians(-90 + k * 36)
            rr = R if k % 2 == 0 else R * 0.4
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=WHITE)
    elif code == "uk":
        d.rectangle((0, 0, W2, H2), fill=(1, 33, 105))
        for wdt, colr in ((H2 * 0.2, WHITE), (H2 * 0.07, (200, 16, 46))):
            d.line((0, 0, W2, H2), fill=colr, width=int(wdt))
            d.line((0, H2, W2, 0), fill=colr, width=int(wdt))
        d.rectangle((W2 / 2 - H2 * 0.17, 0, W2 / 2 + H2 * 0.17, H2), fill=WHITE)
        d.rectangle((0, H2 * 0.33, W2, H2 * 0.67), fill=WHITE)
        d.rectangle((W2 / 2 - H2 * 0.1, 0, W2 / 2 + H2 * 0.1, H2), fill=(200, 16, 46))
        d.rectangle((0, H2 * 0.4, W2, H2 * 0.6), fill=(200, 16, 46))
    im = im.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    ImageDraw.Draw(out).rounded_rectangle((0, 0, w + 7, h + 7), 8, fill=WHITE + (255,))
    out.alpha_composite(im, (4, 4))
    return out


FLAG_NAMES = {"us": "UNITED STATES", "jp": "JAPAN", "cn": "CHINA", "uk": "UNITED KINGDOM", "ru": "RUSSIA",
              "ua": "UKRAINE", "ly": "LIBYA"}


# ---------- geography ----------

def _decode(topo, obj):
    t = topo.get("transform")
    arcs = []
    for arc in topo["arcs"]:
        pts, x, y = [], 0, 0
        for p in arc:
            if t:
                x, y = x + p[0], y + p[1]
                pts.append((x * t["scale"][0] + t["translate"][0], y * t["scale"][1] + t["translate"][1]))
            else:
                pts.append((p[0], p[1]))
        arcs.append(pts)

    def ring(idx):
        out = []
        for i in idx:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += a[1:] if out else a
        return out

    shapes = {}
    for g in topo["objects"][obj]["geometries"]:
        name = (g.get("properties") or {}).get("name")
        if not name or g.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        shapes[name] = [np.array(ring(p[0])) for p in polys]
    return shapes


@lru_cache(maxsize=1)
def shapes():
    out = _decode(json.loads((GLOBE / "countries-50m.json").read_text()), "countries")
    states = _decode(json.loads((GLOBE / "states-10m.json").read_text()), "states")
    alias = {"United States": "United States of America", "USA": "United States of America", "US": "United States of America",
             "UK": "United Kingdom", "Britain": "United Kingdom"}
    return out, states, alias


def shape(name):
    countries, states, alias = shapes()
    name = alias.get(name, name)
    return countries.get(name) or states.get(name)


@lru_cache(maxsize=1)
def earth():
    return np.asarray(Image.open(GLOBE / "earth-8k.jpg").convert("RGB"))


def project(lon, lat, cam):
    """Orthographic projection -> (x, y, visible) arrays in screen px."""
    lon0, lat0, R = cam[:3]
    fy = cam[3] if len(cam) > 3 else FOCUS_Y
    lon, lat = np.radians(lon), np.radians(lat)
    l0, p0 = math.radians(lon0), math.radians(lat0)
    cosc = math.sin(p0) * np.sin(lat) + math.cos(p0) * np.cos(lat) * np.cos(lon - l0)
    x = FOCUS_X + R * np.cos(lat) * np.sin(lon - l0)
    y = fy - R * (math.cos(p0) * np.sin(lat) - math.sin(p0) * np.cos(lat) * np.cos(lon - l0))
    return x, y, cosc > 0


@lru_cache(maxsize=4)
def _grid(fy=FOCUS_Y):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return xx - FOCUS_X, fy - yy


@lru_cache(maxsize=1)
def space():
    rng = np.random.default_rng(7)
    im = Image.new("RGB", (W, H), (4, 6, 12))
    d = ImageDraw.Draw(im)
    for _ in range(260):
        x, y, b = rng.integers(0, W), rng.integers(0, H), int(rng.integers(40, 150))
        d.point((int(x), int(y)), fill=(b, b, b + 10))
    return np.asarray(im).astype(np.float32)


def render_globe(cam):
    """The satellite globe for one camera (lon, lat, radius px) as an RGB uint8 array (bilinear sampling)."""
    lon0, lat0, R = cam[:3]
    fy = cam[3] if len(cam) > 3 else FOCUS_Y
    gx, gy = _grid(int(round(fy)))
    u, v = gx / R, gy / R
    rho2 = u * u + v * v
    inside = rho2 < 1.0
    z = np.sqrt(np.clip(1.0 - rho2, 0, 1))
    p0 = math.radians(lat0)
    lat = np.arcsin(np.clip(z * math.sin(p0) + v * math.cos(p0), -1, 1))
    lon = math.radians(lon0) + np.arctan2(u, z * math.cos(p0) - v * math.sin(p0))
    tex = earth()
    th, tw = tex.shape[:2]
    fx = ((lon / (2 * math.pi) + 0.5) % 1.0) * tw - 0.5
    fy = (0.5 - lat / math.pi) * th - 0.5
    x0 = np.floor(fx).astype(np.int32)
    y0 = np.clip(np.floor(fy).astype(np.int32), 0, th - 2)
    ax = (fx - x0)[..., None]
    ay = np.clip(fy - y0, 0, 1)[..., None]
    x0 %= tw
    x1 = (x0 + 1) % tw
    c = (tex[y0, x0] * (1 - ax) + tex[y0, x1] * ax) * (1 - ay) + (tex[y0 + 1, x0] * (1 - ax) + tex[y0 + 1, x1] * ax) * ay
    # shading: darker toward the limb, a bit of contrast like a satellite render
    shade = (0.45 + 0.55 * z)[..., None]
    c = np.clip((c - 10) * 1.12, 0, 255) * shade
    out = np.where(inside[..., None], c, space())
    if R < 1600:   # atmosphere glow at the rim
        r = np.sqrt(rho2) * R
        glow = np.clip(1 - np.abs(r - R) / 38.0, 0, 1) ** 2
        out = out + glow[..., None] * np.array([60, 120, 255], np.float32) * 0.55
    return np.clip(out, 0, 255).astype(np.uint8)


@lru_cache(maxsize=1)
def shade_layer():
    """Dark gradient top and bottom so the caption and cards read on any land."""
    y = np.linspace(0, 1, H)
    a = np.clip((0.22 - y) / 0.22, 0, 1) * 170 + np.clip((y - 0.55) / 0.45, 0, 1) * 150
    im = np.zeros((H, W, 4), np.uint8)
    im[..., 3] = a[:, None].astype(np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]
    v = np.clip((np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) - 0.45) * 300, 0, 120)
    im[..., 3] = np.maximum(im[..., 3], v.astype(np.uint8))
    return Image.fromarray(im, "RGBA")


def cam_px(c, talk=False):
    lon, lat, z = c[:3]
    if talk:
        return (float(lon), float(lat), max(BASE_R * float(z), TALK_R), float(TALK_Y))
    return (float(lon), float(lat), BASE_R * float(z), float(FOCUS_Y))


def fly(a, b, k):
    """Camera between beats: ease, shortest way round, pulls back mid-flight on long hops."""
    k = ease(k)
    dl = ((b[0] - a[0] + 180) % 360) - 180
    lon = a[0] + dl * k
    lat = a[1] + (b[1] - a[1]) * k
    la, lb = math.log(a[2]), math.log(b[2])
    dist = math.hypot(dl, b[1] - a[1])
    pull = min(1.6, dist / 45.0) * math.sin(math.pi * k)
    return (lon, lat, math.exp(la + (lb - la) * k - pull), a[3] + (b[3] - a[3]) * k)


# ---------- map overlays ----------

def draw_areas(base, cam, areas, prog):
    if not areas or prog <= 0:
        return
    S = 2
    lay = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    flag_masks = []
    for a in areas:
        rings = shape(a["name"])
        if not rings:
            print(f"  ! newsglobe: no shape for '{a['name']}'")
            continue
        fill = a.get("fill", "red")
        for ring in rings:
            x, y, vis = project(ring[:, 0], ring[:, 1], cam)
            if vis.mean() < 0.5:
                continue
            P = [(float(px) * S, float(py) * S) for px, py, ok in zip(x, y, vis) if ok]
            if len(P) < 3:
                continue
            if fill.startswith("flag:"):
                flag_masks.append((fill[5:], P))
            else:
                d.polygon(P, fill=FILLS.get(fill, RED) + (int(150 * prog),))
            d.line(P + [P[0]], fill=(255, 255, 255, int(255 * prog)), width=4 * S, joint="curve")
    lay = lay.resize((W, H), Image.LANCZOS)
    for code, P in flag_masks:
        xs, ys = [p[0] / S for p in P], [p[1] / S for p in P]
        bx = (int(min(xs)), int(min(ys)), int(max(xs)) + 1, int(max(ys)) + 1)
        bw, bh = max(2, bx[2] - bx[0]), max(2, bx[3] - bx[1])
        fl = flag_img(code, 300, 190).crop((4, 4, 304, 194)).resize((bw, bh), Image.BILINEAR)
        m = Image.new("L", (bw * S, bh * S), 0)
        ImageDraw.Draw(m).polygon([(p[0] - bx[0] * S, p[1] - bx[1] * S) for p in P], fill=int(215 * prog))
        fl.putalpha(m.resize((bw, bh), Image.LANCZOS))
        base.alpha_composite(fl, (bx[0], bx[1]))
    glow = lay.filter(ImageFilter.GaussianBlur(6))
    base.alpha_composite(glow)
    base.alpha_composite(lay)


def draw_borders(base, cam, names):
    """Faint outlines of neighbouring states/countries for context when zoomed in."""
    if cam[2] < 1500:
        return
    countries, states, _ = shapes()
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for ring_set in (states.values() if names == "states" else countries.values()):
        for ring in ring_set:
            x, y, vis = project(ring[:, 0], ring[:, 1], cam)
            if not vis.any() or x.max() < -50 or x.min() > W + 50 or y.max() < -50 or y.min() > H + 50:
                continue
            P = [(float(px), float(py)) for px, py, ok in zip(x, y, vis) if ok]
            if len(P) > 2:
                d.line(P + [P[0]], fill=(255, 255, 255, 70), width=2)
    base.alpha_composite(lay)


@lru_cache(maxsize=1)
def pin_icon():
    S = 4
    w, h = 44, 60
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((2 * S, 2 * S, (w - 2) * S, (w - 2) * S), fill=WHITE + (255,))
    d.polygon([(6 * S, 30 * S), ((w - 6) * S, 30 * S), (w / 2 * S, (h - 2) * S)], fill=WHITE + (255,))
    d.ellipse((7 * S, 7 * S, (w - 7) * S, (w - 7) * S), fill=RED + (255,))
    d.ellipse((15 * S, 15 * S, (w - 15) * S, (w - 15) * S), fill=WHITE + (255,))
    return im.resize((w, h), Image.LANCZOS)


def draw_pin(base, x, y, label, sub, lt, at, side="right"):
    sc, al = pop(lt, at, 0.35)
    if not al:
        return
    p = pin_icon()
    drop = (1 - ease_out((lt - at) / 0.3)) * 60
    paste(base, p, x, y - p.height / 2 - drop, 1.0, al)
    # pulse ring
    k = ((lt - at) % 1.6) / 1.6
    ring = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    rr = 10 + 80 * k
    ImageDraw.Draw(ring).ellipse((100 - rr, 100 - rr * 0.5, 100 + rr, 100 + rr * 0.5), outline=RED + (int(220 * (1 - k)),), width=4)
    base.alpha_composite(ring, (int(x - 100), int(y - 100)))
    if label:
        c = chip(label.upper(), 30, WHITE, INK, (14, 8), 6, "Black")
        lx = x + 34 + c.width / 2
        if side == "left" or lx + c.width / 2 > W - 190:     # keep clear of the flag badges on the right
            lx = x - 34 - c.width / 2
        paste(base, c, lx, y - 48, sc, al)
        if sub:
            s2 = chip(sub.upper(), 22, INK, WHITE, (10, 5), 5, "ExtraBold")
            paste(base, s2, lx - c.width / 2 + s2.width / 2, y - 48 + c.height / 2 + s2.height / 2 + 4, sc, al)


def draw_arc(base, cam, a, b, lt, at):
    if at is None or lt < at:
        return
    k = ease_out((lt - at) / 1.0)
    n = 64
    ts = np.linspace(0, 1, n)
    # great-circle-ish: interpolate lon/lat, lift the middle on screen
    dl = ((b[0] - a[0] + 180) % 360) - 180
    lons = a[0] + dl * ts
    lats = a[1] + (b[1] - a[1]) * ts
    x, y, vis = project(lons, lats, cam)
    span = math.hypot(x[-1] - x[0], y[-1] - y[0])
    y = y - np.sin(ts * math.pi) * span * 0.22
    m = max(2, int(n * k))
    S = 2
    lay = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    P = [(float(x[i]) * S, float(y[i]) * S) for i in range(m)]
    d.line(P, fill=RED + (255,), width=6 * S, joint="curve")
    hx, hy = P[-1]
    d.ellipse((hx - 14 * S, hy - 14 * S, hx + 14 * S, hy + 14 * S), fill=(255, 90, 100, 255))
    lay = lay.resize((W, H), Image.LANCZOS)
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(8)))
    base.alpha_composite(lay)
    for (px, py) in ((x[0], y[0]),) + (((x[-1], y[-1]),) if k >= 1 else ()):
        dd = ImageDraw.Draw(base)
        dd.ellipse((px - 9, py - 9, px + 9, py + 9), fill=RED + (255,), outline=WHITE + (255,), width=3)


# ---------- cards ----------

def _wrap(s, f, max_w):
    out, cur = [], ""
    for w in s.split():
        nxt = (cur + " " + w).strip()
        if f.getlength(nxt) > max_w and cur:
            out.append(cur)
            cur = w
        else:
            cur = nxt
    if cur:
        out.append(cur)
    return out


@lru_cache(maxsize=32)
def headline_parts(source, date, headline):
    """Static pieces of a headline card: (card image without highlight, list of line boxes for the highlight)."""
    pad = 30
    hdr_h = 64
    f = font("SerifSemiBold", 44)
    lines = _wrap(headline, f, CARD_W - pad * 2)[:4]
    lh = 56
    body_h = pad + len(lines) * lh + 14 + 34 + pad // 2
    im = Image.new("RGBA", (CARD_W, hdr_h + body_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, CARD_W - 1, hdr_h + body_h - 1), 18, fill=WHITE + (255,))
    d.rounded_rectangle((0, 0, CARD_W - 1, hdr_h + 20), 18, fill=INK + (255,))
    d.rectangle((0, hdr_h, CARD_W - 1, hdr_h + 20), fill=WHITE + (255,))
    # publisher: initial in a circle + name (no logos)
    d.ellipse((pad - 4, 14, pad + 32, 50), fill=WHITE + (255,))
    ini = text_img(source[:1].upper(), 24, "Black", INK)
    im.alpha_composite(ini, (pad + 14 - ini.width // 2, 32 - ini.height // 2))
    nm = text_img(source.upper(), 28, "Black", WHITE)
    im.alpha_composite(nm, (pad + 46, 32 - nm.height // 2))
    dt = text_img(date.upper(), 22, "ExtraBold", (180, 186, 200))
    im.alpha_composite(dt, (CARD_W - pad - dt.width, 32 - dt.height // 2))
    boxes = []
    y = hdr_h + pad
    for ln in lines:
        w = f.getlength(ln)
        boxes.append((pad - 4, y - 4, pad + w + 4, y + lh - 8))
        y += lh
    foot = text_img("HEADLINE AS PUBLISHED", 20, "ExtraBold", (130, 136, 150))
    txt = Image.new("RGBA", im.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    y = hdr_h + pad
    for ln in lines:
        td.text((pad, y), ln, font=f, fill=INK + (255,))
        y += lh
    txt.alpha_composite(foot, (pad, y + 10))
    return im, txt, boxes


def headline_card(source, date, headline, prog):
    """prog 0..1 = how much of the headline is highlighted (pink marker sweep)."""
    bg, txt, boxes = headline_parts(source, date, headline)
    im = bg.copy()
    if prog > 0:
        d = ImageDraw.Draw(im)
        total = sum(b[2] - b[0] for b in boxes)
        left = total * prog
        for b in boxes:
            w = b[2] - b[0]
            if left <= 0:
                break
            d.rectangle((b[0], b[1] + 6, b[0] + min(w, left), b[3]), fill=PINK + (255,))
            left -= w
    im.alpha_composite(txt)
    return im


def media_card(kind, key, label, photo=None, sub="", focus=None):
    """Dark card under the headline: a real photo, a logo or a big number, with a small red-dot label."""
    pad = 22
    body_h = 400
    im = Image.new("RGBA", (CARD_W - 40, body_h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 16, fill=(18, 20, 28, 240))
    d.ellipse((pad, 22, pad + 14, 36), fill=RED + (255,))
    lab = text_img((label or "").upper(), 22, "Black", WHITE)
    im.alpha_composite(lab, (pad + 24, 29 - lab.height // 2))
    box = (pad, 56, im.width - pad, im.height - pad)
    bw, bh = box[2] - box[0], box[3] - box[1]
    if kind == "photo" and photo is not None:
        iw, ih = photo.size
        a = bw / bh
        if iw / ih > a:
            cw, chh = int(ih * a), ih
        else:
            cw, chh = iw, int(iw / a)
        z = float(focus[2]) if focus and len(focus) > 2 else 1.0     # optional [fx, fy, zoom] to frame one person
        cw, chh = int(cw / z), int(chh / z)
        x0 = int(focus[0] * (iw - cw)) if focus else (iw - cw) // 2
        y0 = int(focus[1] * (ih - chh)) if focus else max(0, min(int(ih * 0.08), ih - chh))
        ph = photo.convert("RGB").crop((x0, y0, x0 + cw, y0 + chh)).resize((bw, bh), Image.LANCZOS)
        m = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, bw - 1, bh - 1), 10, fill=255)
        im.paste(ph, (box[0], box[1]), m)
    elif kind == "logo" and photo is not None:
        d.rounded_rectangle(box, 10, fill=WHITE + (255,))
        lg = photo.copy()
        lg.thumbnail((int(bw * 0.7), int(bh * 0.6)), Image.LANCZOS)
        im.alpha_composite(lg.convert("RGBA"), (box[0] + (bw - lg.width) // 2, box[1] + (bh - lg.height) // 2))
    else:
        d.rounded_rectangle(box, 10, fill=(30, 34, 46, 255))
        size = 190
        while size > 80 and font("Black", size).getlength(key) > bw - 60:
            size -= 10
        n = text_img(key, size, "Black", WHITE)
        cy = box[1] + bh * (0.42 if sub else 0.5)
        im.alpha_composite(n, (box[0] + (bw - n.width) // 2, int(cy - n.height / 2)))
        if sub:
            size = 34
            while size > 16 and font("Black", size).getlength(sub.upper()) > bw - 30:     # long lines ran off the card
                size -= 1
            s = text_img(sub.upper(), size, "Black", RED)
            im.alpha_composite(s, (box[0] + (bw - s.width) // 2, int(box[1] + bh * 0.8 - s.height / 2)))
    return im


# ---------- captions ----------

def caption_groups(words, n=5):
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if len(cur) >= n or w["w"].rstrip()[-1:] in ".?!,":
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def is_key(w):
    c = norm(w)
    return bool(c) and c not in STOP and (len(c) > 3 or c.isdigit() or w[:1].isupper())


def draw_caption(base, words, groups, gstart, t):
    gi = max(0, min(len(groups) - 1, int(np.searchsorted(gstart, t, side="right")) - 1))
    g = groups[gi]
    toks = [re.sub(r"[\"“”]", "", words[i]["w"]) for i in g]
    size = 56
    f = font("ExtraBold", size)
    while size > 36 and f.getlength(" ".join(toks)) > 960:
        size -= 2
        f = font("ExtraBold", size)
    sp = f.getlength(" ")
    widths = [f.getlength(x) for x in toks]
    x = W / 2 - (sum(widths) + sp * (len(toks) - 1)) / 2
    k = min(1.0, (t - gstart[gi]) / 0.15)
    for i, tok, wd in zip(g, toks, widths):
        # words appear as they are spoken (the line builds up), key words in red
        lt = t - words[i]["s"]
        if lt >= 0:
            colr = RED if is_key(tok) else WHITE
            paste(base, text_img(tok, size, "ExtraBold", colr, 3, (0, 0, 0)), x + wd / 2,
                  CAP_Y + 10 * (1 - ease_out(lt / 0.12)), 1.0, min(1.0, lt / 0.08))
        x += wd + sp


# ---------- build ----------

def _find(words, at, after=0):
    target = norm((at or "").split()[0]) if at else ""
    if not target:
        return None, after
    for j in range(after, len(words)):
        w = norm(words[j]["w"])
        if w and (w.startswith(target) or target.startswith(w) and len(w) >= 3):
            return j, j + 1
    return None, after


class Beat:
    def __init__(self, spec, start, end):
        self.s, self.start, self.end = spec, start, end
        self.times = {}


class NewsGlobe:
    def __init__(self, sc, words, dur, photos):
        self.words, self.dur, self.photos = words, dur, photos
        self.intro = sc.get("intro") or {}
        self.title = sc.get("title_card", "")
        # TikTok first-3-seconds opening (PR #45) only on TikTok-only videos; Kieron 9 Dec: "merge only for TikTok",
        # so videos YouTube also gets keep the opening they had before.
        self.fast_open = sc.get("opener") == "statement" or sc.get("length") in (40, 60)
        specs = sc["beats"]
        live, j = [], 0
        for k, sp in enumerate(specs):
            if k == 0 and not sp.get("at"):
                live.append((sp, 0.0, 0))
                continue
            wi, nj = _find(words, sp.get("at"), j)
            if wi is None:
                print(f"  ! newsglobe beat {k}: word '{sp.get('at')}' not found; skipped")
                continue
            live.append((sp, words[wi]["s"], wi))
            j = nj
        self.beats = []
        for n, (sp, s0, wi) in enumerate(live):
            end = live[n + 1][1] if n + 1 < len(live) else dur
            b = Beat(sp, s0, end)
            jj = wi
            for kind in ("pins", "arcs"):
                for i, e in enumerate(sp.get(kind) or []):
                    ewi, jj2 = _find(words, e.get("at"), wi)
                    b.times[(kind, i)] = (words[ewi]["s"] - s0) if ewi is not None and words[ewi]["s"] < end else 0.15
            self.beats.append(b)
        self.starts = [b.start for b in self.beats]
        # seconds until the camera has landed (0 when a beat keeps the previous beat's camera)
        self.settle = [0.0] + [FLY if self.target(i) != self.target(i - 1) else 0.0
                               for i in range(1, len(self.beats))]
        self.groups = caption_groups(words)
        self.gstart = np.array([words[g[0]]["s"] for g in self.groups])
        self._globe_key, self._globe = None, None
        self._media = {}
        self.intro_end = self.beats[1].start if len(self.beats) > 1 else 2.5

    def events(self):
        cuts = self.starts[1:]
        pops = []
        for b in self.beats:
            for v in b.times.values():
                pops.append(b.start + v)
        return cuts, pops, []

    def soundtrack(self):
        """(scenes for ambience.track, seconds at which a headline card appears)."""
        texts = []
        for b in self.beats:
            said = " ".join(w["w"] for w in self.words if b.start <= w["s"] < b.end)
            card = b.s.get("card") or {}
            labels = " ".join(str(p.get("label", "")) + " " + str(p.get("sub", "")) for p in b.s.get("pins") or [])
            texts.append((b.start, f"{said} {card.get('headline', '')} {labels}"))
        return ambience.plan(texts, self.dur), [b.start for b in self.beats if b.s.get("card")]

    def cam_at(self, n, lt):
        b = self.beats[n]
        target = self.target(n)
        if n == 0:
            # intro: spin toward the first place, and punch in from further out during the first 0.7s so frame one
            # is already moving (TikTok, 3 Dec: about half the viewers are gone by second 2)
            if not self.fast_open:
                return (target[0] - 25 * (1 - ease(lt / max(0.5, b.end - b.start))),) + target[1:]
            punch = 0.8 + 0.2 * ease_out(lt / 0.7)
            return (target[0] - 25 * (1 - ease(lt / max(0.5, b.end - b.start))), target[1], target[2] * punch, target[3])
        prev = self.cam_at(n - 1, self.beats[n - 1].end - self.beats[n - 1].start)
        if lt < FLY and prev != target:
            return fly(prev, target, lt / FLY)
        return target

    def target(self, n):
        s = self.beats[n].s
        # pure talking beats only: a beat with pins/arcs/areas keeps its places up top, clear of the text
        talk = n == 0 or (bool(s.get("view") or s.get("question")) and not (s.get("pins") or s.get("arcs") or s.get("areas")))
        return cam_px(s.get("cam", [0, 20, 1]), talk=talk)

    def globe(self, cam):
        key = tuple(round(c, 3) for c in cam)
        if key != self._globe_key:
            self._globe = Image.fromarray(render_globe(cam)).convert("RGBA")
            self._globe_key = key
        return self._globe

    def frame(self, t):
        n = max(0, int(np.searchsorted(self.starts, t, side="right")) - 1)
        b = self.beats[n]
        lt = t - b.start
        cam = self.cam_at(n, lt)
        st = self.settle[n]
        moving = lt < st
        geo = self.globe(cam).copy()
        s = b.s
        if not moving:
            if cam[2] >= 1500 and s.get("borders"):
                draw_borders(geo, cam, s["borders"])
            draw_areas(geo, cam, s.get("areas"), ease((lt - max(0.0, st - 0.1)) / 0.4) if st else 1.0)
            for i, a in enumerate(s.get("arcs") or []):
                draw_arc(geo, cam, a["from"], a["to"], lt, max(b.times.get(("arcs", i), 0), st))
            for i, p in enumerate(s.get("pins") or []):
                x, y, vis = project(np.array([p["ll"][0]]), np.array([p["ll"][1]]), cam)
                if vis[0]:
                    draw_pin(geo, float(x[0]), float(y[0]), p.get("label"), p.get("sub"), lt,
                             max(b.times.get(("pins", i), 0), st if n else 0.3), p.get("side", "right"))
        # slow push-in while the camera holds (keeps every frame moving)
        hold = 0.0 if moving else (lt - st)
        z = 1.0 + 0.012 * hold
        if z > 1.0005:
            zw, zh = int(W * z), int(H * z)
            ox, oy = int(FOCUS_X * (z - 1)), int(cam[3] * (z - 1))
            geo = geo.resize((zw, zh), Image.BILINEAR).crop((ox, oy, ox + W, oy + H))
        geo.alpha_composite(shade_layer())
        base = geo
        if n == 0:
            self.draw_intro(base, t)
        else:
            self.draw_ui(base, n, lt)
        draw_caption(base, self.words, self.groups, self.gstart, t)
        return base.convert("RGB")

    def draw_intro(self, base, t):
        it = self.intro
        a = 1.0 if t < self.intro_end - 0.25 else max(0.0, (self.intro_end - t) / 0.25)
        y = 470
        if it.get("top"):
            paste(base, text_img(it["top"].upper(), 64, "Black", WHITE, 4, (0, 0, 0)), W / 2, y, 1.0, a)
        big = it.get("big") or []
        if big:
            size = 168
            while True:     # shrink until the title fits the frame
                parts = [text_img(txt.upper(), size, "Black", RED if c == "red" else WHITE, 6, (0, 0, 0)) for txt, c in big]
                tw = sum(p.width for p in parts) + 18 * (len(parts) - 1)
                if tw <= W - 80 or size <= 80:
                    break
                size -= 8
            x = W / 2 - tw / 2
            # complete on frame one (it's the frame TikTok shows while the swipe lands); it settles from slightly big
            sc = 1.0 + 0.03 * (1 - ease_out(t / 0.35)) if self.fast_open else 0.9 + 0.1 * ease_out(t / 0.4)
            for p in parts:
                paste(base, p, x + p.width / 2, y + 140, sc, a)
                x += p.width + 18
            lw = int(tw) if self.fast_open else int(tw * ease_out((t - 0.2) / 0.5))
            if lw > 4:
                d = ImageDraw.Draw(base)
                d.rectangle((W / 2 - tw / 2, y + 248, W / 2 - tw / 2 + lw, y + 254), fill=RED + (int(255 * a),))
        if it.get("sub"):
            paste(base, text_img(it["sub"].upper(), 54, "Black", WHITE, 4, (0, 0, 0)), W / 2, y + 310, 1.0,
                  a if self.fast_open else a * min(1.0, max(0.0, (t - 0.3) / 0.3)))
        face = self.photos.get("p:" + it.get("face", ""))
        if face is not None:
            if self.fast_open:
                sc, al = 1.0 + 0.05 * (1 - ease_out(t / 0.4)), 1.0     # visible on frame one, no pop-in
            else:
                sc, al = pop(t, 0.1, 0.4)
            paste(base, circle_photo(face, 380, 12), W / 2, 1230, sc, al * a)
            if it.get("face_label"):
                paste(base, chip(it["face_label"].upper(), 40, WHITE, RED, (24, 12), 10, "Black"), W / 2, 1460, sc, al * a)

    def draw_ui(self, base, n, lt):
        s = self.beats[n].s
        # corner badges
        face = self.photos.get("p:" + (s.get("face") or ""))
        if face is not None:
            sc, al = pop(lt, 0.2)
            paste(base, circle_photo(face, 150, 6), 150, 470, sc, al)
            nm = s.get("face_label") or s["face"]
            paste(base, chip(nm.upper(), 22, WHITE, INK, (10, 6), 5, "Black"), 150, 575, sc, al)
        for i, code in enumerate(s.get("flags") or []):
            sc, al = pop(lt, 0.3 + 0.12 * i)
            fx, fy = 930, 450 + i * 170
            paste(base, flag_img(code), fx, fy, sc, al)
            paste(base, chip(FLAG_NAMES.get(code, code.upper()), 18, WHITE, INK, (8, 5), 4, "Black"), fx, fy + 70, sc, al)
        card = s.get("card")
        if card:
            k = ease_out(lt / 0.35)
            dy = (1 - k) * 80
            hl = ease((lt - 0.5) / 1.6)
            hc = headline_card(card.get("source", ""), card.get("date", ""), card["headline"], hl)
            paste(base, hc, W / 2, CARD_Y + hc.height / 2 + dy, 1.0, k)
            mc = self.media(card)
            if mc is not None:
                k2 = ease_out((lt - 0.2) / 0.35)
                paste(base, mc, W / 2, CARD_Y + hc.height + 26 + mc.height / 2 + (1 - k2) * 80, 1.0, k2)
        if s.get("view"):
            k = ease_out(lt / 0.35)
            v = s["view"]
            c1 = chip(s.get("view_label", "MY VIEW"), 40, WHITE, RED, (24, 12), 10, "Black")
            paste(base, c1, W / 2, 900, back(lt / 0.35), k)
            f = font("Black", 64)
            for i, ln in enumerate(_wrap(v.upper(), f, 900)[:4]):
                paste(base, text_img(ln, 64, "Black", WHITE, 5, (0, 0, 0)), W / 2, 1010 + i * 84, 1.0,
                      ease_out((lt - 0.15 - 0.1 * i) / 0.3))
        if s.get("question"):
            k = ease_out(lt / 0.35)
            f = font("Black", 84)
            lines = _wrap(s["question"].upper(), f, 940)[:4]
            for i, ln in enumerate(lines):
                paste(base, text_img(ln, 84, "Black", RED if i == len(lines) - 1 else WHITE, 6, (0, 0, 0)),
                      W / 2, 980 + i * 108, back((lt - 0.08 * i) / 0.4), k)
            paste(base, chip("COMMENT YOUR PICK", 36, INK, WHITE, (22, 12), 10, "Black"), W / 2,
                  1040 + len(lines) * 108, 1.0, ease_out((lt - 0.6) / 0.3))

    def media(self, card):
        key = json.dumps(card, sort_keys=True)
        if key not in self._media:
            self._media[key] = self._media_card(card)
        return self._media[key]

    def _media_card(self, card):
        label = card.get("label", "")
        if card.get("photo"):
            ph = self.photos.get("p:" + card["photo"])
            if ph is None:
                return None
            return media_card("photo", card["photo"], label, ph, focus=card.get("focus"))
        if card.get("logo"):
            lg = self.photos.get("l:" + card["logo"])
            if lg is None:
                return media_card("number", card["logo"].upper(), label, None, card.get("number_sub", ""))
            return media_card("logo", card["logo"], label, lg)
        if card.get("number"):
            return media_card("number", card["number"], label, None, card.get("number_sub", ""))
        return None

    def cover(self):
        return self.frame(min(1.2, self.intro_end - 0.3))


def fetch_photos(sc):
    """Real photos for every named person (face badges, photo cards) and logos for companies. Commons only."""
    from .whiteboard import _fetch_logo, _fetch_photo
    from . import visuals
    photos, credits, used = {}, [CREDIT], set()
    people, companies = [], []
    it = sc.get("intro") or {}
    if it.get("face"):
        people.append(it["face"])
    for b in sc.get("beats") or []:
        for p in (b.get("face"), (b.get("card") or {}).get("photo")):
            if p and p not in people:
                people.append(p)
        lg = (b.get("card") or {}).get("logo")
        if lg and lg not in companies:
            companies.append(lg)
    pinned = sc.get("photos") or {}
    for name in people:
        im = None
        for fname in (pinned.get(name) or []):
            try:
                im, url, credit = visuals._commons_file(fname)
                used.add(url)
                credits.append(credit)
                break
            except Exception as e:
                print(f"  ! photo file '{fname}': {e}")
                im = None
        if im is None:
            im, credit = _fetch_photo(name, "person", used)
            if credit:
                credits.append(credit)
        if im is None:
            print(f"  ! no photo for {name}")
            if name == it.get("face"):   # still post (never leave a slot empty), but show it on the Actions run page
                print(f"::warning::{sc.get('id')}: opening face missing, no photo found for {name}")
            continue
        photos["p:" + name] = im
    for name in companies:
        lg = _fetch_logo(name, used)
        if lg is not None:
            photos["l:" + name] = lg
    return photos, list(dict.fromkeys(c for c in credits if c))


def build(sc, words, dur, fetch=True):
    photos, credits = fetch_photos(sc) if fetch else ({}, [CREDIT])
    return NewsGlobe(sc, words, dur, photos), credits
