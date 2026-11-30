"""Explainer animation style: the channel's default since 30 Nov 2026 (Kieron, after the Spain election video:
"Keep the video style like this from now on"; the split-screen game went away with it). Started as a one-off
("make a little animation of this explaining what happened and why it matters").

Motion-graphics explainer: every frame is drawn here (no stock photos), on a dark navy board, with scenes that cut on
the narration. Real face photos (Commons) are used only for the named people. A script opts in with
"format": "explainer" plus a "scenes" list; each scene has a "type", an "at" word (spoken in the script) and its own
fields. Generic scene types (any story): portrait, versus, logo, number, chart, bars, icons, list, flow, quote,
timeline, key, ripple, wobble, coins, view, fork, question, house. Election-only: seats (350-seat parliament), map
(Spain only). Sub-events inside a scene ("events": [{"at": word, ...}]) fire when their word is spoken; every scene
understands stamp / badge / label / chips events. SCRIPT_GUIDE.md "Animated explainer" documents every field.

Photos: `"person": "<full name>"` on a portrait / versus side / question / quote fetches a real free photo
(Commons); `"company": "<name>"` on a logo / versus side fetches its logo. Nothing else is a photo."""
import math
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONTS, FPS, H, W

BG0, BG1 = (9, 17, 33), (20, 36, 66)
PANEL = (27, 43, 74)
WHITE = (255, 255, 255)
MUTED = (150, 166, 194)
ACCENT = (255, 196, 0)
RED = (229, 57, 53)
BLUE = (33, 140, 232)
GREEN = (104, 192, 52)
GREY = (86, 100, 126)
INK = (12, 18, 30)

ART_TOP, ART_BOT = 300, 1290       # main art box
CAP_Y = 1480                       # kinetic captions (clear of TikTok/YouTube bottom UI)
HEAD_Y = 205


# ---------- helpers ----------

def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def back(x, s=1.70158):
    """ease-out with a small overshoot (pop-in)."""
    x = max(0.0, min(1.0, x))
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def norm(w):
    return re.sub(r"[^a-z0-9]", "", (w or "").lower())


@lru_cache(maxsize=32)
def font(weight, size):
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)


@lru_cache(maxsize=512)
def text_img(text, size, weight="Black", fill=WHITE, stroke=0, stroke_fill=INK):
    f = font(weight, size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - l, 4 - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return im


def fit_size(text, weight, size, max_w, min_size=40):
    while size > min_size and font(weight, size).getlength(text) > max_w:
        size -= 4
    return size


def paste(base, im, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    """Composite im onto base centred at (cx, cy)."""
    if alpha <= 0.01 or scale <= 0.01:
        return
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1.0:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def text(base, s, cx, cy, size, weight="Black", fill=WHITE, scale=1.0, alpha=1.0, stroke=0, max_w=980, rot=0.0):
    size = fit_size(s, weight, size, max_w)
    paste(base, text_img(s, size, weight, fill, stroke), cx, cy, scale, alpha, rot)


def pop(lt, at, dur=0.35):
    """(scale, alpha) of an element that pops in at local time `at`."""
    if lt < at:
        return 0.0, 0.0
    x = (lt - at) / dur
    return back(x), min(1.0, x * 2)


@lru_cache(maxsize=64)
def dot(r, color, ring=0):
    """Anti-aliased filled circle sprite (drawn at 4x, scaled down)."""
    S = 4
    im = Image.new("RGBA", (r * 2 * S + 4, r * 2 * S + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((2, 2, 2 + r * 2 * S, 2 + r * 2 * S), fill=color + (255,))
    if ring:
        d.ellipse((2, 2, 2 + r * 2 * S, 2 + r * 2 * S), outline=(255, 255, 255, 255), width=ring * S)
    return im.resize((r * 2 + 1, r * 2 + 1), Image.LANCZOS)


def aa_layer(draw_fn, box_w=W, box_h=H, S=2):
    """Draw with draw_fn(ImageDraw, S) on a supersampled transparent layer and scale it down (smooth edges)."""
    im = Image.new("RGBA", (box_w * S, box_h * S), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im), S)
    return im.resize((box_w, box_h), Image.LANCZOS)


def rounded(base, box, radius, fill, outline=None, width=0, alpha=255):
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle(box, radius, fill=fill + (alpha,), outline=outline, width=width)
    base.alpha_composite(lay)


@lru_cache(maxsize=1)
def background():
    y = np.linspace(0, 1, H)[:, None, None]
    g = (np.array(BG0)[None, None, :] * (1 - y) + np.array(BG1)[None, None, :] * y)
    g = np.repeat(g, W, axis=1)
    # soft spotlight behind the art
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - 800) / H) ** 2)
    g = g + (np.clip(0.55 - d, 0, 1) * 60)[:, :, None]
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")


def grid(t):
    """Slowly drifting dot grid over the background (keeps every frame moving)."""
    bg = background().copy()
    d = ImageDraw.Draw(bg)
    off = (t * 18) % 60
    for y in range(-60, H + 60, 60):
        for x in range(0, W + 60, 60):
            d.point((x - off / 2, y + off), fill=(70, 92, 130, 255))
    return bg


# ---------- photos ----------

def face_card(img, w, h):
    """Head-and-shoulders crop with rounded corners and a white frame."""
    iw, ih = img.size
    a = w / h
    ch = min(ih * 0.82, iw / a)
    cw = ch * a
    x = (iw - cw) / 2
    y = min(ih * 0.02, ih - ch)
    crop = img.crop((int(x), int(y), int(x + cw), int(y + ch))).resize((w, h), Image.LANCZOS).convert("RGBA")
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2, h * 2), 60, fill=255)
    crop.putalpha(m.resize((w, h), Image.LANCZOS))
    framed = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    fm = Image.new("L", ((w + 24) * 2, (h + 24) * 2), 0)
    ImageDraw.Draw(fm).rounded_rectangle((0, 0, (w + 24) * 2, (h + 24) * 2), 84, fill=255)
    white = Image.new("RGBA", framed.size, WHITE + (255,))
    white.putalpha(fm.resize(framed.size, Image.LANCZOS))
    framed.alpha_composite(white)
    framed.alpha_composite(crop, (12, 12))
    shadow = Image.new("RGBA", (framed.width + 80, framed.height + 80), (0, 0, 0, 0))
    sm = Image.new("L", shadow.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle((40, 50, 40 + framed.width, 50 + framed.height), 70, fill=150)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(22)))
    shadow.alpha_composite(framed, (40, 40))
    return shadow


# ---------- Spain outline (simplified mainland, lon/lat) ----------
SPAIN = [(-8.9, 43.4), (-7.7, 43.75), (-5.8, 43.6), (-3.8, 43.45), (-1.8, 43.4), (-1.4, 43.05), (0.0, 42.7),
         (1.5, 42.45), (3.2, 42.4), (3.2, 41.9), (2.2, 41.35), (0.9, 41.0), (0.6, 40.6), (-0.3, 39.5), (0.2, 38.8),
         (-0.5, 38.3), (-0.8, 37.6), (-1.6, 37.3), (-2.2, 36.75), (-4.4, 36.7), (-5.6, 36.0), (-6.3, 36.5),
         (-7.4, 37.2), (-7.5, 37.6), (-7.0, 38.2), (-7.3, 38.8), (-7.0, 39.6), (-6.9, 40.2), (-6.8, 41.0),
         (-6.2, 41.6), (-6.6, 41.95), (-8.1, 41.8), (-8.9, 41.9), (-8.9, 42.6), (-9.3, 43.0)]
MALLORCA = [(2.35, 39.6), (3.1, 39.95), (3.45, 39.7), (3.2, 39.3), (2.7, 39.4)]
MENORCA = [(3.8, 40.0), (4.3, 39.95), (4.25, 39.82), (3.85, 39.88)]
IBIZA = [(1.2, 38.98), (1.55, 39.1), (1.6, 38.9), (1.35, 38.85)]
MADRID = (-3.7, 40.42)


def _proj(lon, lat, cx=540, cy=760, s=92):
    return cx + (lon + 2.5) * s * math.cos(math.radians(40)), cy - (lat - 40.0) * s


# ---------- hemicycle ----------

def hemicycle_seats(n=350, rows=11, cx=540, cy=980, r0=170, r1=430):
    """Seat positions of a 350-seat semicircle, ordered left to right (by angle)."""
    radii = [r0 + (r1 - r0) * i / (rows - 1) for i in range(rows)]
    tot = sum(radii)
    counts = [round(n * r / tot) for r in radii]
    counts[-1] += n - sum(counts)
    seats = []
    for r, c in zip(radii, counts):
        for k in range(c):
            a = math.pi * (1 - k / (c - 1))
            seats.append((a, cx + r * math.cos(a), cy - r * math.sin(a)))
    seats.sort(key=lambda s: -s[0])     # left (pi) to right (0)
    return [(x, y) for _, x, y in seats]


SEATS = hemicycle_seats()


# ---------- scenes ----------

class Scene:
    def __init__(self, spec, start, end, times, photos, item_times=None, raw=None):
        self.s, self.start, self.end, self.times, self.photos = spec, start, end, times, photos
        self.item_times = item_times or {}    # icons / list items that carry their own "at" word
        self.raw = raw or {}                  # uncropped photos (quote card avatars)

    def ev(self, i, default=None):
        """Local time of sub-event i (None if it has no word or the word wasn't found)."""
        t = self.times.get(i)
        return default if t is None else t - self.start


def heading(base, s, lt, color=ACCENT):
    sc, al = pop(lt, 0.0, 0.3)
    size = fit_size(s, "Black", 74, 940)
    im = text_img(s, size, "Black", INK)
    pad = 28
    chip = Image.new("RGBA", (im.width + pad * 2, im.height + 30), (0, 0, 0, 0))
    ImageDraw.Draw(chip).rounded_rectangle((0, 0, chip.width - 1, chip.height - 1), 26, fill=color + (255,))
    chip.alpha_composite(im, (pad, 15))
    paste(base, chip, W / 2, HEAD_Y, 0.85 + 0.15 * sc, al)


def stamp(base, s, cx, cy, lt, at, color=RED, size=120, rot=-8):
    if lt < at:
        return 0.0
    x = (lt - at) / 0.22
    sc = 2.4 - 1.4 * ease(x)
    im = text_img(s, fit_size(s, "Black", size, 800), "Black", WHITE)
    box = Image.new("RGBA", (im.width + 70, im.height + 44), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle((0, 0, box.width - 1, box.height - 1), 22, fill=color + (255,),
                                           outline=WHITE + (255,), width=8)
    box.alpha_composite(im, (35, 22))
    paste(base, box, cx, cy, sc, min(1.0, x * 3), rot)
    return max(0.0, 1 - (lt - at - 0.22) / 0.25) if lt - at > 0.2 else 0.0   # shake amount


def draw_portrait(base, sc_, lt, t):
    s = sc_.s
    img = photo_of(sc_, s)
    zoom = 1.0 + 0.04 * lt
    y = 760
    if img is None and s.get("company"):
        img = sc_.photos.get("l:" + s["company"])
    if img is not None:
        k = (lt * 6) if lt < 0.25 else 1.0
        paste(base, img, W / 2, y + 40 * (1 - ease(k)), zoom * (0.9 + 0.1 * ease(k)), 1.0)
    else:
        text(base, s.get("name", ""), W / 2, y, 90)
    # name plate
    sc, al = pop(lt, 0.15)
    name = s.get("name", "")
    plate_y = 1205
    nim = text_img(name, fit_size(name, "Black", 70, 900), "Black", INK)
    plate = Image.new("RGBA", (nim.width + 60, nim.height + 34), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle((0, 0, plate.width - 1, plate.height - 1), 20, fill=ACCENT + (255,))
    plate.alpha_composite(nim, (30, 17))
    paste(base, plate, W / 2, plate_y, sc, al)
    if s.get("sub"):
        a2 = pop(lt, 0.3)[1]
        text(base, s["sub"], W / 2, plate_y + 82, 46, "ExtraBold", WHITE, alpha=a2)
    shake = 0.0
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is None:
            continue
        if e.get("stamp"):
            shake = max(shake, stamp(base, e["stamp"], W / 2 + e.get("dx", 0), e.get("y", 980), lt, at,
                                     col(e.get("color"), RED), rot=e.get("rot", -8)))
        if e.get("badge"):
            scb, alb = pop(lt, at)
            badge = e["badge"]
            bim = text_img(badge, 64, "Black", WHITE)
            b = Image.new("RGBA", (bim.width + 50, bim.height + 30), (0, 0, 0, 0))
            ImageDraw.Draw(b).rounded_rectangle((0, 0, b.width - 1, b.height - 1), 18,
                                                fill=col(e.get("color"), BLUE) + (255,))
            b.alpha_composite(bim, (25, 15))
            paste(base, b, W / 2 + e.get("dx", 250), e.get("y", 420), scb, alb, e.get("rot", 6))
        if e.get("label"):
            text(base, e["label"], W / 2, e.get("y", 410), 76, "Black", col(e.get("color"), ACCENT), *pop(lt, at), stroke=6)
    return shake


def draw_map(base, sc_, lt, t):
    s = sc_.s
    pts = [_proj(*p) for p in SPAIN]
    reveal = ease(lt / 0.9)
    fill_a = ease((lt - 0.6) / 0.5)

    def fn(d, S):
        P = [(x * S, y * S) for x, y in pts]
        if fill_a > 0:
            lay_fill = (200, 30, 45, int(230 * fill_a))
            d.polygon(P, fill=lay_fill)
            for isl in (MALLORCA, MENORCA, IBIZA):
                d.polygon([(x * S, y * S) for x, y in (_proj(*p) for p in isl)], fill=lay_fill)
            # yellow band across the middle third, like the flag
        n = max(2, int(len(P) * reveal) + 1)
        d.line(P[:n] + ([P[0]] if reveal >= 1 else []), fill=(255, 255, 255, 255), width=7 * S, joint="curve")
    base.alpha_composite(aa_layer(fn))
    if fill_a > 0:
        # flag-yellow band, clipped to the outline
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        band = Image.new("L", (W, H), 0)
        ys = [p[1] for p in pts]
        top, bot = min(ys), max(ys)
        ImageDraw.Draw(band).rectangle((0, top + (bot - top) * 0.3, W, top + (bot - top) * 0.68), fill=int(235 * fill_a))
        y_l = Image.fromarray(np.minimum(np.array(m), np.array(band)))
        yel = Image.new("RGBA", (W, H), (255, 196, 0, 255))
        yel.putalpha(y_l)
        base.alpha_composite(yel)
    mx, my = _proj(*MADRID)
    sc, al = pop(lt, 1.0)
    if al:
        bob = 8 * math.sin(lt * 5)
        paste(base, dot(22, WHITE), mx, my, sc, al)
        paste(base, dot(14, INK), mx, my, sc, al)
        text(base, "MADRID", mx, my - 60 + bob, 52, "Black", WHITE, sc, al, stroke=6)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("label"):
            sc2, al2 = pop(lt, at)
            text(base, e["label"], W / 2, e.get("y", 1220), 78, "Black", col(e.get("color"), ACCENT), sc2, al2,
                 stroke=6)
    return 0.0


def draw_seats(base, sc_, lt, t):
    """350-seat hemicycle. s["parties"]: [[name, seats, rgb], ...] left to right; "mode": empty|fill|bloc."""
    s = sc_.s
    mode = s.get("mode", "fill")
    parties = s.get("parties") or []
    colors = []
    for name, n, rgb in parties:
        colors += [tuple(rgb)] * int(n)
    colors += [GREY] * (len(SEATS) - len(colors))
    ev = {e.get("do"): sc_.ev(i) for i, e in enumerate(s.get("events", []))}
    grow = ease(lt / (1.1 if mode == "empty" else 0.9))
    shown = int(len(SEATS) * grow) if mode == "empty" else len(SEATS)
    bloc_from = s.get("bloc_from", 0)       # seats at index >= bloc_from glow in "bloc" mode
    vox_at = ev.get("vox")
    for i, (x, y) in enumerate(SEATS[:shown]):
        c = GREY if mode == "empty" else colors[i]
        if mode == "fill" and s.get("hold_last") and i >= len(SEATS) - s["hold_last"]:
            # the last block (Vox) waits for its word, then pops in seat by seat
            if vox_at is None or lt < vox_at + (i - (len(SEATS) - s["hold_last"])) * 0.012:
                c = GREY
        elif mode == "fill":
            k = (lt - 0.0006 * i * 0) / 0.6
            if k < 1 and (i / len(SEATS)) > ease(k):
                c = GREY
        r = 13
        if mode == "bloc" and i >= bloc_from:
            pulse = 0.5 + 0.5 * math.sin(lt * 7)
            r = 13 + int(2 * pulse)
        elif mode == "bloc":
            c = tuple(int(v * 0.45 + 20) for v in c)
        paste(base, dot(r, c), x, y)
    # majority line at seat 176 (the line from the centre, top of the arch)
    maj_at = ev.get("majority", 0.0 if mode != "empty" else None)
    if maj_at is not None and lt >= maj_at:
        k = ease((lt - maj_at) / 0.4)
        cx, cy = 540, 980
        def fn(d, S):
            d.line(((cx * S, cy * S), (cx * S, (cy - 470 * k) * S)), fill=WHITE + (255,), width=6 * S)
        base.alpha_composite(aa_layer(fn))
        sc, al = pop(lt, maj_at + 0.15)
        text(base, s.get("majority_label", "176 TO GOVERN"), 540, 440, 76, "Black", ACCENT, sc, al, stroke=6)
    # counter / labels
    if mode == "empty":
        n = int(350 * grow)
        text(base, f"{n} SEATS", 540, 1110, 96, "Black", WHITE)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is None or not e.get("label"):
            continue
        sc2, al2 = pop(lt, at)
        text(base, e["label"], e.get("x", 540), e.get("y", 1110), e.get("size", 70), "Black",
             col(e.get("color"), WHITE), sc2, al2, stroke=6)
    return 0.0


def house_icon(d, S, cx, cy, sz, color, crack=0.0):
    w = sz
    roof = [(cx - w * 0.62, cy - w * 0.05), (cx, cy - w * 0.62), (cx + w * 0.62, cy - w * 0.05)]
    d.polygon([(x * S, y * S) for x, y in roof], fill=color)
    d.rectangle(((cx - w * 0.45) * S, (cy - w * 0.08) * S, (cx + w * 0.45) * S, (cy + w * 0.55) * S), fill=color)
    d.rectangle(((cx - w * 0.1) * S, (cy + w * 0.2) * S, (cx + w * 0.1) * S, (cy + w * 0.55) * S), fill=BG0 + (255,))
    for dx in (-0.3, 0.2):
        d.rectangle(((cx + w * dx) * S, (cy + w * 0.02) * S, (cx + w * (dx + 0.12)) * S, (cy + w * 0.14) * S),
                    fill=BG0 + (255,))
    if crack > 0:
        zig = [(cx + 0.02 * w, cy - 0.6 * w), (cx - 0.08 * w, cy - 0.3 * w), (cx + 0.07 * w, cy - 0.05 * w),
               (cx - 0.05 * w, cy + 0.2 * w), (cx + 0.06 * w, cy + 0.55 * w)]
        n = max(2, int(len(zig) * crack) + 1)
        d.line([(x * S, y * S) for x, y in zig[:n]], fill=BG0 + (255,), width=int(14 * S), joint="curve")


def draw_house(base, sc_, lt, t):
    s = sc_.s
    crack_at = None
    for i, e in enumerate(s.get("events", [])):
        if e.get("do") == "crack":
            crack_at = sc_.ev(i)
    crack = ease((lt - crack_at) / 0.3) if crack_at is not None else 0.0
    sc, al = pop(lt, 0.0, 0.4)
    sz = 380 * sc
    base.alpha_composite(aa_layer(lambda d, S: house_icon(d, S, 540, 760, sz, WHITE + (int(255 * al),), crack)))
    text(base, s.get("label", ""), 540, 1180, 74, "Black", WHITE, *pop(lt, 0.25), stroke=6)
    shake = 0.0
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("stamp"):
            shake = max(shake, stamp(base, e["stamp"], 540, e.get("y", 560), lt, at, col(e.get("color"), RED)))
    return shake


def draw_bars(base, sc_, lt, t):
    """Two vertical bars: before -> after (e.g. Vox seats 33 -> 52)."""
    s = sc_.s
    a_lab, a_val, *a_disp = s["before"]
    b_lab, b_val, *b_disp = s["after"]
    color = col(s.get("color"), GREEN)
    top_v = max(a_val, b_val) * 1.1
    base_y, hmax, bw = 1150, 540, 250
    grow_b_at = sc_.ev(0, 0.6)
    ka = ease(lt / 0.5)
    kb = ease((lt - grow_b_at) / 0.7)
    for cx, val, lab, k, c_, disp in ((330, a_val, a_lab, ka, tuple(int(v * 0.6) for v in color), a_disp),
                                      (750, b_val, b_lab, kb, color, b_disp)):
        h = hmax * val / top_v * k
        rounded(base, (cx - bw / 2, base_y - h, cx + bw / 2, base_y), 24, c_)
        if k > 0:
            # "display" (third item) is the real figure as the story gives it, e.g. "$61bn"; values only set heights
            shown = (count_text(disp[0], k) if k < 1 else disp[0]) if disp else str(int(round(val * k)))
            text(base, shown, cx, base_y - h - 70, 110, "Black", WHITE, max_w=420)
        text(base, lab, cx, base_y + 60, 50, "ExtraBold", MUTED)
    if kb >= 1:
        sc, al = pop(lt, grow_b_at + 0.7)
        text(base, s.get("delta", ""), 540, 420, 92, "Black", ACCENT, sc, al, stroke=6)
    return generic_events(base, sc_, lt, skip=(0,))


def draw_timeline(base, sc_, lt, t):
    s = sc_.s
    y0, y1 = s.get("years", [2018, 2026])
    x0, x1, y = 130, 950, 800
    k = ease(lt / 1.4)
    rounded(base, (x0, y - 22, x1, y + 22), 22, PANEL)
    rounded(base, (x0, y - 22, x0 + (x1 - x0) * k + 1, y + 22), 22, col(s.get("color"), RED))
    yrs = y0 + (y1 - y0) * k
    text(base, str(y0), x0 + 40, y + 90, 54, "ExtraBold", MUTED)
    text(base, str(y1), x1 - 40, y + 90, 54, "ExtraBold", MUTED)
    text(base, f"{int(yrs - y0)} YEARS", 540, y - 170, 130, "Black", WHITE)
    text(base, s.get("label", ""), 540, y - 320, 62, "Black", MUTED)
    shake = 0.0
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("stamp"):
            shake = max(shake, stamp(base, e["stamp"], 540, 1060, lt, at, col(e.get("color"), RED)))
    return shake


def key_icon(d, S, cx, cy, sz, color, rot):
    # head ring + shaft + teeth, rotated
    def R(x, y):
        c, s_ = math.cos(rot), math.sin(rot)
        x, y = x - cx, y - cy
        return ((cx + x * c - y * s_) * S, (cy + x * s_ + y * c) * S)
    r = sz * 0.28
    hx = cx - sz * 0.45
    d.ellipse((R(hx, cy)[0] - r * S, R(hx, cy)[1] - r * S, R(hx, cy)[0] + r * S, R(hx, cy)[1] + r * S),
              outline=color, width=int(sz * 0.12 * S))
    shaft = [R(hx + r, cy - sz * 0.05), R(cx + sz * 0.55, cy - sz * 0.05), R(cx + sz * 0.55, cy + sz * 0.05),
             R(hx + r, cy + sz * 0.05)]
    d.polygon(shaft, fill=color)
    for tx in (0.3, 0.45):
        d.polygon([R(cx + sz * tx, cy + sz * 0.05), R(cx + sz * (tx + 0.08), cy + sz * 0.05),
                   R(cx + sz * (tx + 0.08), cy + sz * 0.2), R(cx + sz * tx, cy + sz * 0.2)], fill=color)


def draw_key(base, sc_, lt, t):
    s = sc_.s
    sc, al = pop(lt, 0.0, 0.45)
    rot = math.radians(-25 + 25 * ease(lt / 0.6)) + 0.04 * math.sin(lt * 3)
    color = col(s.get("color"), GREEN) + (int(255 * al),)
    base.alpha_composite(aa_layer(lambda d, S: key_icon(d, S, 540, 740, 520 * sc, color, rot)))
    text(base, s.get("label", ""), 540, 1080, 92, "Black", WHITE, *pop(lt, 0.2), stroke=6)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("label"):
            text(base, e["label"], 540, e.get("y", 1200), 64, "Black", col(e.get("color"), ACCENT), *pop(lt, at),
                 stroke=6)
    return 0.0


def draw_ripple(base, sc_, lt, t):
    """Concentric rings from a dropped stone. s["ring"] = which ring is lit (0 = just the splash),
    s["labels"] = ring labels inner to outer."""
    s = sc_.s
    lit = s.get("ring", 0)
    labels = s.get("labels", [])
    cx, cy = 540, 790
    radii = [150, 280, 410]

    def fn(d, S):
        # travelling wave rings (always moving)
        for j in range(3):
            ph = ((t * 0.55 + j / 3) % 1.0)
            r = 60 + ph * 470
            a = int(90 * (1 - ph))
            d.ellipse(((cx - r) * S, (cy - r * 0.62) * S, (cx + r) * S, (cy + r * 0.62) * S),
                      outline=(120, 170, 255, a), width=3 * S)
        for i, r in enumerate(radii):
            on = i + 1 == lit
            past = i + 1 < lit
            k = ease((lt - 0.1) / 0.4) if on else 1.0
            col = ACCENT + (255,) if on else ((180, 196, 224, 200) if past else (90, 110, 150, 160))
            wdt = 12 if on else 5
            rr = r * (0.85 + 0.15 * k) if on else r
            d.ellipse(((cx - rr) * S, (cy - rr * 0.62) * S, (cx + rr) * S, (cy + rr * 0.62) * S),
                      outline=col, width=wdt * S)
        d.ellipse(((cx - 46) * S, (cy - 30) * S, (cx + 46) * S, (cy + 30) * S), fill=GREEN + (255,))
    base.alpha_composite(aa_layer(fn))
    text(base, s.get("center", ""), cx, cy - 90, 50, "Black", WHITE, stroke=6)
    for i, lab in enumerate(labels[:max(lit, 0)]):
        on = i + 1 == lit
        y = 1120 + i * 80
        sc, al = pop(lt, 0.15) if on else (1.0, 0.7)
        text(base, f"{i + 1}. {lab}", cx, y, 64 if on else 48, "Black", ACCENT if on else WHITE, sc, al, stroke=6)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("chips"):
            for j, chip in enumerate(e["chips"]):
                scc, alc = pop(lt, at + 0.12 * j)
                cim = text_img(chip, 58, "Black", INK)
                c = Image.new("RGBA", (cim.width + 50, cim.height + 30), (0, 0, 0, 0))
                ImageDraw.Draw(c).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 20, fill=WHITE + (255,))
                c.alpha_composite(cim, (25, 15))
                paste(base, c, 300 + 480 * j, e.get("y", 400), scc, alc, (-1) ** j * 4)
    return 0.0


def draw_wobble(base, sc_, lt, t):
    """A line that wobbles nervously (no axes, no numbers: it illustrates jitter, not a real price)."""
    s = sc_.s
    x0, x1, yc = 110, 970, 780
    calm_at = sc_.ev(0)
    amp_base = 150

    def fn(d, S):
        pts = []
        n = 90
        k = ease(lt / 0.8)
        for i in range(int(n * k) + 1):
            u = i / n
            x = x0 + (x1 - x0) * u
            calm = 1.0
            if calm_at is not None and lt > calm_at:
                calm = max(0.15, 1 - (lt - calm_at) / 0.8) if u > 0.7 else 1.0
            y = yc + amp_base * calm * (0.55 * math.sin(u * 23 + t * 6) + 0.35 * math.sin(u * 51 - t * 4)) * \
                (0.4 + 0.6 * u)
            pts.append((x * S, y * S))
        if len(pts) > 1:
            d.line(pts, fill=col(s.get("color"), RED) + (255,), width=10 * S, joint="curve")
        d.line(((x0 * S, yc * S), (x1 * S, yc * S)), fill=(120, 140, 175, 120), width=3 * S)
    base.alpha_composite(aa_layer(fn))
    text(base, s.get("label", ""), 540, 470, 84, "Black", WHITE, *pop(lt, 0.1), stroke=6)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("label"):
            text(base, e["label"], 540, e.get("y", 1130), 70, "Black", col(e.get("color"), ACCENT), *pop(lt, at),
                 stroke=6)
    return 0.0


def draw_coins(base, sc_, lt, t):
    """A fund / market as a grid of coins; one coloured coin (this story's slice) lifts out."""
    s = sc_.s
    cols, rows = 4, 3
    pick = 5
    hl_at = sc_.ev(0, 0.6)
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        x, y = 240 + c * 200, 620 + r * 200
        sc, al = pop(lt, 0.04 * i)
        if i == pick:
            k = ease((lt - hl_at) / 0.4)
            y -= 90 * k
            paste(base, dot(84, col(s.get("color"), RED), ring=4), x, y, sc * (1 + 0.25 * k), al)
            paste(base, dot(40, ACCENT), x, y, sc * (1 + 0.25 * k), al)
        else:
            paste(base, dot(84, (60, 84, 130), ring=3), x, y, sc, al)
            paste(base, dot(30, (95, 120, 170)), x, y, sc, al)
    text(base, s.get("label", ""), 540, 420, 80, "Black", WHITE, *pop(lt, 0.1), stroke=6)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("label"):
            text(base, e["label"], 540, e.get("y", 1250), 70, "Black", col(e.get("color"), ACCENT), *pop(lt, at),
                 stroke=6)
    return 0.0


def draw_view(base, sc_, lt, t):
    """Two cards: the first gets crossed out, the second lights up."""
    s = sc_.s
    a, b = s["cards"]
    cross_at = sc_.ev(0)
    b_at = sc_.ev(1, 0.8)
    for idx, (lab, y, at) in enumerate(((a, 600, 0.1), (b, 950, b_at))):
        sc, al = pop(lt, at)
        if not al:
            continue
        lit = idx == 1
        w, h = 900 * sc, 230 * sc
        rounded(base, (540 - w / 2, y - h / 2, 540 + w / 2, y + h / 2), 34, ACCENT if lit else PANEL)
        text(base, lab, 540, y, 70, "Black", INK if lit else WHITE, sc, al, max_w=820)
        if idx == 0 and cross_at is not None and lt > cross_at:
            k = ease((lt - cross_at) / 0.25)
            def fn(d, S):
                d.line(((110 * S, (y + 70) * S), ((110 + 860 * k) * S, (y - 70 + 140 * (1 - k)) * S)),
                       fill=RED + (255,), width=16 * S)
            base.alpha_composite(aa_layer(fn))
    return 0.0


def draw_fork(base, sc_, lt, t):
    """Two outcomes side by side: left lights at its word, right at its word."""
    s = sc_.s
    left, right = s["left"], s["right"]
    lc, rc = col(s.get("left_color"), GREEN), col(s.get("right_color"), RED)
    l_at, r_at = sc_.ev(0, 0.0), sc_.ev(1, 1.2)

    def fn(d, S):
        d.line(((540 * S, 1150 * S), (540 * S, 900 * S)), fill=WHITE + (255,), width=10 * S)
        kl, kr = ease((lt - l_at) / 0.4), ease((lt - r_at) / 0.4)
        if kl > 0:
            d.line(((540 * S, 900 * S), ((540 - 260 * kl) * S, (900 - 250 * kl) * S)), fill=lc + (255,), width=10 * S)
        if kr > 0:
            d.line(((540 * S, 900 * S), ((540 + 260 * kr) * S, (900 - 250 * kr) * S)), fill=rc + (255,), width=10 * S)
    base.alpha_composite(aa_layer(fn))
    for (lab, sub), x, at, c_ in ((left, 280, l_at, lc), (right, 800, r_at, rc)):
        sc, al = pop(lt, at + 0.3)
        if al:
            w, h = 440 * sc, 300 * sc
            rounded(base, (x - w / 2, 520 - h / 2, x + w / 2, 520 + h / 2), 30, c_)
            text(base, lab, x, 470, 56, "Black", WHITE, sc, al, max_w=400)
            text(base, sub, x, 570, 50, "Black", INK, sc, al, max_w=400)
    return 0.0


def draw_question(base, sc_, lt, t):
    s = sc_.s
    img = photo_of(sc_, s)
    if img is not None:
        small = img.resize((int(img.width * 0.62), int(img.height * 0.62)), Image.LANCZOS)
        paste(base, small, 540, 690, *pop(lt, 0.0, 0.4))
    if img is None:
        sc, al = pop(lt, 0.0, 0.45)
        rot = math.radians(-20 + 20 * ease(lt / 0.6)) + 0.05 * math.sin(lt * 3)
        base.alpha_composite(aa_layer(lambda d, S: key_icon(d, S, 540, 700, 480 * sc, GREEN + (int(255 * al),), rot)))
    lines = s.get("lines", [])
    for i, ln in enumerate(lines):
        text(base, ln, 540, 1080 + i * 105, 88, "Black", ACCENT if i == len(lines) - 1 else WHITE, *pop(lt, 0.2 + 0.15 * i),
             stroke=6)
    for i, e in enumerate(s.get("events", [])):
        at = sc_.ev(i)
        if at is not None and e.get("label"):
            sc, al = pop(lt, at)
            text(base, e["label"], 540, e.get("y", 400), 70, "Black", INK, sc, al)
    return 0.0


# ---------- generic scenes (any story; default style since 2026-11-30) ----------

NAMED = {"red": RED, "green": GREEN, "blue": BLUE, "gold": ACCENT, "yellow": ACCENT, "grey": GREY, "gray": GREY,
         "white": WHITE, "purple": (142, 84, 233), "orange": (255, 138, 36), "teal": (0, 184, 169)}


def col(v, default=ACCENT):
    """A colour from a script: [r, g, b], or a name (red, green, blue, gold, grey, white, purple, orange, teal)."""
    if isinstance(v, (list, tuple)) and len(v) == 3:
        return tuple(int(x) for x in v)
    return NAMED.get(str(v or "").lower(), default)


def photo_of(sc_, spec):
    """The face card for a scene (or a versus side): "photo" = a hand-picked key, "person" = auto-fetched."""
    if spec.get("photo") and spec["photo"] in sc_.photos:
        return sc_.photos[spec["photo"]]
    if spec.get("person"):
        return sc_.photos.get("p:" + spec["person"])
    return None


def chip_img(s, size=58, fg=INK, bg=WHITE, pad=25):
    im = text_img(s, size, "Black", fg)
    c = Image.new("RGBA", (im.width + pad * 2, im.height + 30), (0, 0, 0, 0))
    ImageDraw.Draw(c).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 20, fill=bg + (255,))
    c.alpha_composite(im, (pad, 15))
    return c


def generic_events(base, sc_, lt, skip=()):
    """stamp / badge / label / chips sub-events, for scenes without their own event handling. Returns shake."""
    shake = 0.0
    for i, e in enumerate(sc_.s.get("events", [])):
        at = sc_.ev(i)
        if at is None or i in skip:
            continue
        if e.get("stamp"):
            shake = max(shake, stamp(base, e["stamp"], W / 2 + e.get("dx", 0), e.get("y", 1000), lt, at,
                                     col(e.get("color"), RED), rot=e.get("rot", -8)))
        if e.get("badge"):
            paste(base, chip_img(e["badge"], 64, WHITE, col(e.get("color"), BLUE)), W / 2 + e.get("dx", 250),
                  e.get("y", 420), *pop(lt, at), e.get("rot", 6))
        if e.get("label"):
            text(base, e["label"], e.get("x", W / 2), e.get("y", 1220), e.get("size", 72), "Black",
                 col(e.get("color"), ACCENT), *pop(lt, at), stroke=6)
        for j, c in enumerate(e.get("chips") or []):
            n = len(e["chips"])
            x = W / 2 + (j - (n - 1) / 2) * min(480, 960 / max(1, n))
            paste(base, chip_img(c), x, e.get("y", 410), *pop(lt, at + 0.12 * j), (-1) ** j * 4)
    return shake


def logo_card(img, w=760, h=420):
    """A company logo centred on a white rounded card with a soft shadow (never cropped or stretched)."""
    lg = img.convert("RGBA")
    bb = lg.getbbox()
    if bb:
        lg = lg.crop(bb)
    card = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    sm = Image.new("L", card.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle((40, 52, 40 + w, 52 + h), 50, fill=140)
    card.putalpha(sm.filter(ImageFilter.GaussianBlur(20)))
    face = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(face).rounded_rectangle((0, 0, w - 1, h - 1), 50, fill=WHITE + (255,))
    k = min((w - 120) / lg.width, (h - 110) / lg.height)
    lg = lg.resize((max(1, int(lg.width * k)), max(1, int(lg.height * k))), Image.LANCZOS)
    face.alpha_composite(lg, ((w - lg.width) // 2, (h - lg.height) // 2))
    card.alpha_composite(face, (40, 40))
    return card


def name_card(name, w=760, h=420, color=PANEL):
    """Stand-in when no logo/photo is found: the name, big, on a coloured card."""
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, w - 1, h - 1), 50, fill=color + (255,), outline=WHITE + (255,),
                                           width=8)
    paste(card, text_img(name, fit_size(name, "Black", 110, w - 100), "Black", WHITE), w / 2, h / 2)
    return card


def draw_logo(base, sc_, lt, t):
    """A company: its logo on a white card that pops in and slowly drifts, the name/sub line underneath."""
    s = sc_.s
    lg = sc_.photos.get("l:" + s.get("company", ""))
    card = lg if lg is not None else name_card(s.get("name") or s.get("company", "").upper())
    sc, al = pop(lt, 0.0, 0.4)
    paste(base, card, W / 2, 720 - 10 * math.sin(lt * 2), sc * (1 + 0.02 * lt), al)
    y = 1010
    if s.get("name") and lg is not None:
        text(base, s["name"], W / 2, y, 84, "Black", WHITE, *pop(lt, 0.2), stroke=6)
        y += 100
    if s.get("sub"):
        text(base, s["sub"], W / 2, y, 52, "ExtraBold", MUTED, alpha=pop(lt, 0.35)[1])
    if s.get("ticker"):
        paste(base, chip_img(s["ticker"], 54, INK, ACCENT), W / 2 + 300, 470, *pop(lt, 0.45), 6)
    return generic_events(base, sc_, lt)


def side_card(sc_, side, w_photo=0.62):
    img = photo_of(sc_, side)
    if img is not None:
        return img, w_photo
    lg = sc_.photos.get("l:" + side.get("company", "")) if side.get("company") else None
    if lg is not None:
        return lg, 0.55
    return name_card(side.get("name", "?"), 400, 500, col(side.get("color"), PANEL)), 1.0


def draw_versus(base, sc_, lt, t):
    """Two sides face off: cards slide in from the edges, VS slams in between, name plates underneath."""
    s = sc_.s
    left, right = s.get("left", {}), s.get("right", {})
    shake = 0.0
    for side, x0, x1, d in ((left, -300, 290, -1), (right, W + 300, 790, 1)):
        im, k = side_card(sc_, side)
        e = back(lt / 0.45)
        x = x0 + (x1 - x0) * e
        paste(base, im, x, 760 + 8 * math.sin(lt * 2 + d), k * (1 + 0.015 * lt), 1.0, d * -3)
        if side.get("name"):
            nm = side["name"]
            plate = chip_img(nm, fit_size(nm, "Black", 56, 420), INK, col(side.get("color"), ACCENT), 22)
            paste(base, plate, x1, 1130, *pop(lt, 0.35))
    if lt >= 0.4:
        x = (lt - 0.4) / 0.2
        sc = 2.2 - 1.2 * ease(x)
        vs = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(vs).ellipse((0, 0, 199, 199), fill=RED + (255,), outline=WHITE + (255,), width=10)
        paste(vs, text_img("VS", 96, "Black", WHITE), 100, 100)
        paste(base, vs, W / 2, 760, sc * (1 + 0.04 * math.sin(lt * 6)), min(1.0, x * 3))
        if 0.6 < lt < 0.85:
            shake = 1 - (lt - 0.6) / 0.25
    return max(shake, generic_events(base, sc_, lt))


NUM = re.compile(r"^([^\d]*?)(\d[\d,]*\.?\d*)(.*)$")


def count_text(value, k):
    """'$4.2T' at progress k -> '$2.1T' (counts up, keeping prefix, suffix and decimals)."""
    m = NUM.match(str(value).strip())
    if not m:
        return str(value)
    pre, num, suf = m.groups()
    dec = len(num.split(".")[1]) if "." in num else 0
    v = float(num.replace(",", "")) * k
    body = f"{v:,.{dec}f}" if "," in num else f"{v:.{dec}f}"
    return pre + body + suf


def draw_number(base, sc_, lt, t):
    """One big figure from the story: counts up, a burst of rings behind it, label above, sub line below."""
    s = sc_.s
    value = str(s.get("value", ""))
    neg = value.strip().startswith(("-", "−"))
    c = col(s.get("color"), RED if neg else (GREEN if value.strip().startswith("+") else ACCENT))
    k = ease(lt / 0.9)

    def fn(d, S):
        for j in range(3):
            ph = ((lt * 0.7 + j / 3) % 1.0)
            r = 120 + ph * 380
            d.ellipse(((540 - r) * S, (760 - r) * S, (540 + r) * S, (760 + r) * S), outline=c + (int(110 * (1 - ph)),),
                      width=5 * S)
    base.alpha_composite(aa_layer(fn))
    paste(base, dot(230, PANEL), 540, 760, *pop(lt, 0.0, 0.4))
    shown = count_text(value, k) if k < 1 else value
    size = fit_size(value, "Black", 230, 940)
    pulse = 1 + (0.06 * math.sin((lt - 0.9) * 9) * max(0, 1 - (lt - 0.9) / 0.6) if lt > 0.9 else 0)
    paste(base, text_img(shown, size, "Black", WHITE if k < 1 else c, 10), 540, 760, pulse)
    if s.get("label"):
        text(base, s["label"], 540, 440, 76, "Black", WHITE, *pop(lt, 0.1), stroke=6)
    if s.get("sub"):
        text(base, s["sub"], 540, 1080, 56, "ExtraBold", MUTED, alpha=pop(lt, 0.6)[1])
    return generic_events(base, sc_, lt)


def draw_chart(base, sc_, lt, t):
    """A share price / index line that draws itself and ends on the move (red down, green up). Shape only: the
    one real number is the `move` badge (e.g. "-5%"); no axes, so nothing on screen is invented."""
    s = sc_.s
    move = str(s.get("move", ""))
    up = s.get("dir", "down" if move.strip().startswith(("-", "−")) else "up") == "up"
    c = GREEN if up else RED
    x0, x1, ytop, ybot = 120, 960, 470, 1130
    rnd = np.random.default_rng(sum(map(ord, s.get("label", "") + move)))
    n = 60
    noise = np.cumsum(rnd.normal(0, 0.05, n))
    noise -= np.linspace(noise[0], noise[-1], n)
    trend = np.linspace(0, 1, n) ** 1.6
    ys = 0.5 + (-0.38 if up else 0.38) * trend * (1 if s.get("shape") != "spike" else 1.2) + noise * 0.6
    if s.get("flat_first"):
        ys[: n // 2] = 0.5 + noise[: n // 2] * 0.3
    ys = np.clip(ys, 0.04, 0.96)
    pts = [(x0 + (x1 - x0) * i / (n - 1), ytop + (ybot - ytop) * y) for i, y in enumerate(ys)]
    k = ease(lt / 1.3)
    m = max(2, int(n * k))
    vis = pts[:m]

    def fn(d, S):
        for gy in range(ytop, ybot + 1, 110):
            d.line(((x0 * S, gy * S), (x1 * S, gy * S)), fill=(80, 100, 140, 90), width=2 * S)
        poly = [(x * S, y * S) for x, y in vis] + [(vis[-1][0] * S, ybot * S), (vis[0][0] * S, ybot * S)]
        d.polygon(poly, fill=c + (55,))
        d.line([(x * S, y * S) for x, y in vis], fill=c + (255,), width=11 * S, joint="curve")
    base.alpha_composite(aa_layer(fn))
    ex, ey = vis[-1]
    paste(base, dot(26, c, ring=4), ex, ey, 1 + 0.15 * math.sin(lt * 8))
    if s.get("label"):
        text(base, s["label"], 540, 400, 72, "Black", WHITE, *pop(lt, 0.1), stroke=6)
    if move and k >= 1:
        arrow = "▲ " if up else "▼ "
        paste(base, chip_img(arrow + move if re.search(r"\d", move) else move, 92, WHITE, c, 34), 540, 1230,
              *pop(lt, 1.3))
    return generic_events(base, sc_, lt)


def icon_sprite(name, size, color=WHITE, prog=1.0, width=None):
    """An ICONS doodle (0..100 strokes) drawn clean, revealed stroke by stroke up to prog (0..1)."""
    from .icons import strokes
    st = strokes(name)
    lens = [sum(math.dist(a, b) for a, b in zip(s_, s_[1:])) for s_ in st]
    total = sum(lens) or 1
    budget = total * max(0.0, min(1.0, prog))
    S = 3
    im = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    wd = int((width or max(6, size // 14)) * S)
    sc = size * S / 100 * 0.84
    off = size * S * 0.08
    for s_, L in zip(st, lens):
        if budget <= 0:
            break
        pts, used = [s_[0]], 0.0
        for a, b in zip(s_, s_[1:]):
            seg = math.dist(a, b)
            if used + seg > budget:
                f = (budget - used) / seg if seg else 0
                pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                used = budget
                break
            pts.append(b)
            used += seg
        budget -= L
        P = [(off + x * sc, off + y * sc) for x, y in pts]
        if len(P) > 1:
            d.line(P, fill=color + (255,), width=wd, joint="curve")
            r = wd / 2
            for x, y in (P[0], P[-1]):
                d.ellipse((x - r, y - r, x + r, y + r), fill=color + (255,))
    return im.resize((size, size), Image.LANCZOS)


def _icon_items(s):
    out = []
    for it in s.get("items") or []:
        if isinstance(it, (list, tuple)):
            it = {"icon": it[0], "label": it[1] if len(it) > 1 else ""}
        out.append(it)
    return out[:3]


def draw_icons(base, sc_, lt, t):
    """1-3 concepts as clean line icons in glowing circles, each drawn on its own word (or one after another)."""
    s = sc_.s
    items = _icon_items(s)
    n = max(1, len(items))
    size = {1: 460, 2: 340, 3: 270}[n]
    xs = {1: [540], 2: [300, 780], 3: [200, 540, 880]}[n]
    times = []
    for i, it in enumerate(items):
        at = sc_.item_times.get(i)
        times.append(at - sc_.start if at is not None else 0.15 + 0.45 * i)
    for i, (it, x) in enumerate(zip(items, xs)):
        at = times[i]
        sc, al = pop(lt, at, 0.4)
        if not al:
            continue
        c = col(it.get("color"), ACCENT)
        y = 760 + 10 * math.sin(lt * 2.2 + i)
        paste(base, dot(size // 2 + 30, PANEL, ring=0), x, y, sc, al)
        ring = aa_layer(lambda d, S: d.ellipse((4 * S, 4 * S, (size + 52) * S, (size + 52) * S),
                                               outline=c + (255,), width=8 * S), size + 60, size + 60)
        paste(base, ring, x, y, sc, al)
        paste(base, icon_sprite(it.get("icon", "coin"), int(size * 0.78), WHITE, (lt - at) / 0.8), x, y, sc, al)
        if it.get("label"):
            text(base, it["label"], x, y + size / 2 + 95, 64 if n < 3 else 50, "Black", WHITE, sc, al,
                 max_w=1000 / n - 20, stroke=6)
    return generic_events(base, sc_, lt)


def draw_list(base, sc_, lt, t):
    """2-4 numbered points stacking up, each on its own word; the newest one is lit."""
    s = sc_.s
    items = [it if isinstance(it, dict) else {"text": it} for it in (s.get("items") or [])][:4]
    n = len(items)
    gap = 200 if n <= 3 else 175
    y0 = 760 - gap * (n - 1) / 2
    times = [(sc_.item_times.get(i) - sc_.start) if sc_.item_times.get(i) is not None else 0.15 + 0.6 * i
             for i in range(n)]
    lit = max([i for i in range(n) if lt >= times[i]] or [0])
    for i, it in enumerate(items):
        sc, al = pop(lt, times[i])
        if not al:
            continue
        y = y0 + gap * i
        on = i == lit
        w, h = 940 * sc, 160 * sc
        rounded(base, (540 - w / 2, y - h / 2, 540 + w / 2, y + h / 2), 32, ACCENT if on else PANEL)
        paste(base, dot(50, INK if on else ACCENT), 540 - w / 2 + 85, y, sc, al)
        text(base, str(i + 1), 540 - w / 2 + 85, y, 60, "Black", ACCENT if on else INK, sc, al)
        text(base, it.get("text", ""), 590, y, 62, "Black", INK if on else WHITE, sc, al, max_w=740)
    return generic_events(base, sc_, lt)


def draw_flow(base, sc_, lt, t):
    """Money moving from one side to another: two nodes, an arrow, coins travelling along it, the amount on top."""
    from .icons import pick
    s = sc_.s
    a, b = s.get("from", ""), s.get("to", "")
    ai, bi = s.get("from_icon") or pick(a), s.get("to_icon") or pick(b, avoid=(s.get("from_icon") or pick(a),))
    for x, lab, ic, at in ((210, a, ai, 0.0), (870, b, bi, 0.35)):
        sc, al = pop(lt, at, 0.4)
        paste(base, dot(150, PANEL), x, 800, sc, al)
        ring = aa_layer(lambda d, S: d.ellipse((4 * S, 4 * S, 308 * S, 308 * S), outline=ACCENT + (255,), width=7 * S),
                        316, 316)
        paste(base, ring, x, 800, sc, al)
        paste(base, icon_sprite(ic, 210, WHITE, (lt - at) / 0.7), x, 800, sc, al)
        text(base, lab, x, 1035, 54, "Black", WHITE, sc, al, max_w=400, stroke=6)
    k = ease((lt - 0.5) / 0.5)
    if k > 0:
        def fn(d, S):
            xa, xb = 380, 380 + (700 - 380) * k
            d.line(((xa * S, 800 * S), (xb * S, 800 * S)), fill=WHITE + (255,), width=12 * S)
            if k >= 1:
                d.polygon([((xb + 10) * S, 800 * S), ((xb - 34) * S, 770 * S), ((xb - 34) * S, 830 * S)],
                          fill=WHITE + (255,))
        base.alpha_composite(aa_layer(fn))
    if lt > 0.9:
        for j in range(4):
            ph = ((lt - 0.9) * 0.8 + j / 4) % 1.0
            paste(base, dot(24, ACCENT, ring=3), 390 + 290 * ph, 800 - 70 * math.sin(math.pi * ph), 1.0,
                  min(1.0, (1 - ph) * 4, ph * 6))
    if s.get("amount"):
        paste(base, chip_img(s["amount"], 92, INK, ACCENT, 34), 540, 560, *pop(lt, 0.8))
    return generic_events(base, sc_, lt)


def draw_quote(base, sc_, lt, t):
    """A real post or statement from a big name, drawn as our own clean social card (quotecard.py); the words appear
    in order. The text must be word for word from the headline/summary (check.py verifies it)."""
    from . import quotecard
    from .render import font as rfont, text_w, wrap
    s = sc_.s
    img = sc_.raw.get("p:" + (s.get("person") or s.get("name", "")))
    dur = max(1.0, sc_.end - sc_.start)
    card = quotecard.quote_card(s, img, min(1.0, lt / dur * 1.15), rfont, wrap, text_w, width=940, max_h=860)
    paste(base, card, 540, 800 - 6 * math.sin(lt * 2))
    return generic_events(base, sc_, lt)


DRAW = {"portrait": draw_portrait, "map": draw_map, "seats": draw_seats, "house": draw_house, "bars": draw_bars,
        "timeline": draw_timeline, "key": draw_key, "ripple": draw_ripple, "wobble": draw_wobble,
        "coins": draw_coins, "view": draw_view, "fork": draw_fork, "question": draw_question,
        "logo": draw_logo, "versus": draw_versus, "number": draw_number, "chart": draw_chart, "icons": draw_icons,
        "list": draw_list, "flow": draw_flow, "quote": draw_quote}


# ---------- captions ----------

def caption_groups(words, n=3):
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if len(cur) >= n or w["w"].rstrip()[-1:] in ".?!,":
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def draw_captions(base, words, groups, gstart, t):
    gi = max(0, min(len(groups) - 1, np.searchsorted(gstart, t, side="right") - 1))
    g = groups[gi]
    toks = [re.sub(r"[\"“”]", "", words[i]["w"]).upper() for i in g]
    size = 86
    f = font("Black", size)
    sp = f.getlength(" ")
    while size > 50 and sum(f.getlength(x) for x in toks) + sp * (len(toks) - 1) > 960:
        size -= 4
        f = font("Black", size)
        sp = f.getlength(" ")
    act = [words[i]["s"] <= t < (words[i + 1]["s"] if i + 1 < len(words) else 1e9) for i in g]
    widths = [f.getlength(x) * (1.1 if a else 1.0) for x, a in zip(toks, act)]
    sp = sp * 1.35
    total = sum(widths) + sp * (len(toks) - 1)
    x = W / 2 - total / 2
    k = min(1.0, (t - gstart[gi]) / 0.12)
    for tok, a, wd in zip(toks, act, widths):
        im = text_img(tok, size, "Black", ACCENT if a else WHITE, 8)
        paste(base, im, x + wd / 2, CAP_Y, (1.1 if a else 1.0) * (0.92 + 0.08 * k))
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


class Explainer:
    def __init__(self, sc, words, dur, photos, raw=None):
        self.words, self.dur, self.photos = words, dur, photos
        raw = raw or {}
        self.scenes = []
        specs = sc["scenes"]
        starts, j = [], 0
        idx_list = []
        for k, sp in enumerate(specs):
            if k == 0:
                starts.append(0.0)
                idx_list.append(0)
                continue
            wi, nj = _find(words, sp.get("at"), j)
            if wi is None:
                print(f"  ! explainer scene {k} ({sp.get('type')}): word '{sp.get('at')}' not found; skipped")
                starts.append(None)
                idx_list.append(None)
                continue
            starts.append(words[wi]["s"])
            idx_list.append(wi)
            j = nj
        live = [(sp, s0, wi) for sp, s0, wi in zip(specs, starts, idx_list) if s0 is not None]
        for n, (sp, s0, wi) in enumerate(live):
            end = live[n + 1][1] if n + 1 < len(live) else dur
            times, jj = {}, wi or 0
            for i, e in enumerate(sp.get("events", [])):
                ewi, jj2 = _find(words, e.get("at"), jj)
                if ewi is not None and words[ewi]["s"] < end + 0.01:
                    times[i] = words[ewi]["s"]
                    jj = jj2
                elif e.get("at"):
                    print(f"  ! explainer scene {n} event '{e.get('at')}' not found inside the scene")
            items, jj = {}, wi or 0
            for i, it in enumerate(sp.get("items") or []):
                if isinstance(it, dict) and it.get("at"):
                    iwi, jj2 = _find(words, it["at"], jj)
                    if iwi is not None and words[iwi]["s"] < end + 0.01:
                        items[i] = words[iwi]["s"]
                        jj = jj2
            self.scenes.append(Scene(sp, s0, end, times, photos, items, raw))
        self.starts = [s.start for s in self.scenes]
        self.groups = caption_groups(words)
        self.gstart = np.array([words[g[0]]["s"] for g in self.groups])
        self.title = sc.get("title_card", "")

    def events(self):
        """(cut times, pop times, stamp times) for the sound effects."""
        cuts = self.starts[1:]
        pops, hits = [], []
        for s in self.scenes:
            for i, e in enumerate(s.s.get("events", [])):
                if i in s.times:
                    (hits if e.get("stamp") else pops).append(s.times[i])
        return cuts, pops, hits

    def frame(self, t):
        n = max(0, int(np.searchsorted(self.starts, t, side="right")) - 1)
        sc_ = self.scenes[n]
        lt = t - sc_.start
        base = grid(t)
        art = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shake = DRAW[sc_.s["type"]](art, sc_, lt, t) or 0.0
        if sc_.s.get("heading"):
            heading(art, sc_.s["heading"], lt, col(sc_.s.get("heading_color"), ACCENT))
        # each cut lands with a quick zoom settle; stamps shake the frame
        z = 1.0 + 0.06 * max(0.0, 1 - lt / 0.25) ** 2
        dx = int(18 * shake * math.sin(t * 90))
        dy = int(12 * shake * math.cos(t * 77))
        if z != 1.0:
            zw, zh = int(W * z), int(H * z)
            art = art.resize((zw, zh), Image.BILINEAR).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W,
                                                              (zh - H) // 2 + H))
        base.alpha_composite(art, (dx, dy))
        # payoff question on top during the opening seconds (the hook frame doubles as the thumbnail)
        if t < 3.2 and self.title:
            a = 1.0 if t < 2.9 else (3.2 - t) / 0.3
            size = 74
            lines = _wrap(self.title, size, 960)
            while len(lines) > 2 and size > 50:
                size -= 4
                lines = _wrap(self.title, size, 960)
            for i, ln in enumerate(lines):
                text(base, ln, W / 2, 120 + i * (size + 14), size, "Black", WHITE, alpha=a, stroke=8)
        draw_captions(base, self.words, self.groups, self.gstart, t)
        return base.convert("RGB")

    def cover(self):
        """Thumbnail: the hook frame once the stamp has landed, with the title."""
        t = 1.4
        for i in self.scenes[0].times.values():
            t = min(self.scenes[0].end - 0.05, i + 0.6)
            break
        return self.frame(min(t, 3.0))


def _wrap(s, size, max_w):
    f = font("Black", size)
    words, lines, cur = s.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if f.getlength(nxt) > max_w and cur:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    return lines[:3]


def _people_and_companies(sc):
    """Every "person" / "company" named on a scene (or a versus side), in order."""
    people, companies = [], []
    for sp in sc.get("scenes") or []:
        for part in (sp, sp.get("left"), sp.get("right")):
            if not isinstance(part, dict):
                continue
            if part.get("person") and part["person"] not in people:
                people.append(part["person"])
            if part.get("company") and part["company"] not in companies:
                companies.append(part["company"])
    return people, companies


def fetch_photos(sc):
    """Real photos for the named people only (hand-picked Commons files in "photos", else a search on the scene's
    "person"), plus company logos for "company". Returns (face cards + logo cards, credits, raw photos)."""
    from . import visuals
    from .whiteboard import _fetch_logo, _fetch_photo
    photos, credits, used, raw = {}, [], set(), {}
    wanted = dict(sc.get("photos") or {})
    people, companies = _people_and_companies(sc)
    for name in people:
        wanted.setdefault("p:" + name, {"q": name})
    for key, p in wanted.items():
        im = None
        for fname in p.get("files", []):
            try:
                # hand-picked files may also carry Commons' plain {{Attribution}} licence (free with credit,
                # e.g. official Spanish government portraits)
                im, url, credit = visuals._commons_file(fname, allow=("attribution",))
                used.add(url)
                credits.append(credit)
                break
            except Exception as e:
                print(f"  ! photo file '{fname}': {e}")
                im = None
        if im is None and p.get("q"):
            im, credit = _fetch_photo(p["q"], "person", used)
            if credit:
                credits.append(credit)
        if im is None:
            print(f"  ! no photo for {key}; that scene shows the name only")
            continue
        w, h = p.get("size", [640, 800])
        photos[key] = face_card(im, w, h)
        raw[key] = im
        if not key.startswith("p:"):      # hand-picked key: also reachable by the person's name
            raw.setdefault("p:" + p.get("q", key), im)
    for name in companies:
        lg = _fetch_logo(name, used)
        if lg is None:
            print(f"  ! no logo for {name}; that scene shows the name on a card")
            continue
        photos["l:" + name] = logo_card(lg)
    return photos, list(dict.fromkeys(credits)), raw


def auto_scenes(sc):
    """Safety net for a script with no "scenes": a plain explainer built from its visuals, data cards and quotes,
    in the order the narration mentions them, ending on the title question. The scheduled runs write real scenes;
    this only stops a forgotten field from posting the retired photo style."""
    from .icons import pick
    words = [norm(w) for w in sc.get("script", "").split()]

    def where(at, after=0):
        t = norm((at or "").split()[0]) if (at or "").split() else ""
        for j in range(after, len(words)):
            if t and words[j] and (words[j].startswith(t) or t.startswith(words[j]) and len(words[j]) >= 3):
                return j
        return None

    items = []
    vis = [v for v in sc.get("visuals") or [] if isinstance(v, dict)]
    face = next((v for v in vis if v.get("type") in ("person", "gov") and len(v.get("q", "").split()) <= 4), None)
    first = None
    if face:
        name = re.sub(r"\b(official|portrait|photo)\b", "", face["q"], flags=re.I).strip()
        first = {"type": "portrait", "person": name, "name": name.upper(), "events": []}
    used_icons = []
    for v in vis:
        if v is face:
            continue
        q = re.sub(r"\b(official|portrait|photo|headquarters|hq|logo|building)\b", "", v.get("q", ""), flags=re.I).strip()
        typ = v.get("type")
        if typ == "person":
            spec = {"type": "portrait", "person": q, "name": q.upper()}
        elif typ in ("entity", "logo"):
            spec = {"type": "logo", "company": q, "name": q.upper()}
        else:
            ic = pick(q, avoid=used_icons[-2:])
            used_icons.append(ic)
            spec = {"type": "icons", "items": [[ic, q.upper()[:22]]]}
        items.append((v.get("at"), spec))
    for d in sc.get("data") or []:
        it = (d.get("items") or [{}])
        if d.get("kind") == "big":
            spec = {"type": "number", "value": it[0].get("display", ""), "label": d.get("title", "").upper()}
        elif d.get("kind") == "stock":
            spec = {"type": "chart", "label": d.get("title", "").upper(), "move": it[0].get("display", ""),
                    "dir": "up" if float(it[0].get("value", 1)) >= 0 else "down"}
        elif len(it) >= 2:
            spec = {"type": "bars", "heading": d.get("title", "").upper(),
                    "before": [it[0].get("label", "").upper(), it[0].get("value", 1), it[0].get("display", "")],
                    "after": [it[1].get("label", "").upper(), it[1].get("value", 1), it[1].get("display", "")]}
        else:
            continue
        items.append((d.get("at"), spec))
    for q in sc.get("quotes") or []:
        items.append((q.get("at"), dict(q, type="quote", person=q.get("name"))))
    placed = []
    for at, spec in items:
        j = where(at)
        if j is not None and j > 3:
            placed.append((j, dict(spec, at=sc["script"].split()[j])))
    placed.sort(key=lambda x: x[0])
    out, last = ([first] if first else []), -10
    for j, spec in placed:
        if j - last >= 6:       # at least ~2s per scene
            out.append(spec)
            last = j
    title = sc.get("title_card", "")
    tail = len(words) - 12
    if tail > last + 4:
        out.append({"type": "question", "at": sc["script"].split()[tail], "lines": _wrap(title.upper(), 80, 960)[:2],
                    **({"person": first["person"]} if first else {})})
    return out


def build(sc, words, dur, fetch=True):
    photos, credits, raw = fetch_photos(sc) if fetch else ({}, [], {})
    return Explainer(sc, words, dur, photos, raw), credits
