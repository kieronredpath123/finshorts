"""Whiteboard style (Kieron, 20 Nov 2026): every frame is drawn live on a clean white board by a marker hand.

Bold black headings written on, hand-drawn doodle icons, pencil-sketch portraits of the people named (made from
the same free Wikimedia photos the photo style used), company logos drawn in, red/green line charts that draw
themselves, big circled numbers, and a red caption banner. No photo is ever shown as a still: everything is
revealed under the pen, then the board pans on to the next idea.

Entry point: `Board(script, words, dur, accent).frame(t)` returns a 1080x1920 RGB frame; `.cover(text)` the thumbnail.
"""
import math
import random
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import icons
from .config import FONTS, H, W

PAPER = (251, 251, 248)
INK = (24, 24, 28)
RED = (226, 52, 52)
GREEN = (30, 160, 80)
BANNER = (228, 56, 56)
HL = (255, 226, 77)

HEAD_BOX = (70, 210, 940, 600)      # heading area (x0, y0, x1, y1); right edge keeps clear of TikTok's rail
ART_BOX = (90, 620, 930, 1250)      # drawing area
CAP_Y = 1420                        # caption banner centre
PAN = 0.22                          # seconds for the board to slide on to the next idea


@lru_cache(maxsize=64)
def font(weight, size):
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ---------- the hand ----------

@lru_cache(maxsize=1)
def hand():
    """Cartoon hand holding a marker, drawn from shapes (original art).
    Returns (RGBA, tip_xy, arm) where arm = (corner_a, corner_b, direction) for the forearm, which is drawn per
    frame as a band running off screen so it never ends inside the picture."""
    S, U = 2, 1.5                  # supersample, design units -> supersampled px
    ANG = 40                       # pen leans back to the bottom right
    cw, chh = 1500 * S // 2 * 2, 1500 * S // 2 * 2
    tx, ty = cw * 0.25, chh * 0.12  # pen tip
    im = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    skin, line, shade = (246, 205, 172, 255), (176, 120, 88, 255), (232, 182, 146, 255)
    ca, sa = math.cos(math.radians(ANG)), math.sin(math.radians(ANG))

    def T(x, y):
        # design coords (pen pointing up, hand on the +x side) -> mirrored, rotated canvas coords
        px, py = -x * U, y * U
        return (tx + px * ca + py * sa, ty - px * sa + py * ca)

    def blob(pts, fill, w=5):
        q = [T(*p) for p in pts]
        d.polygon(q, fill=fill)
        d.line(q + q[:1], fill=line, width=w * S, joint="curve")

    def cap(x0, y0, x1, y1, r, fill):
        a = math.atan2(y1 - y0, x1 - x0)
        pts = [(x0 + r * math.cos(a + math.pi / 2 + k * math.pi / 12), y0 + r * math.sin(a + math.pi / 2 + k * math.pi / 12))
               for k in range(13)]
        pts += [(x1 + r * math.cos(a - math.pi / 2 + k * math.pi / 12), y1 + r * math.sin(a - math.pi / 2 + k * math.pi / 12))
                for k in range(13)]
        blob(pts, fill)

    A, B = (470, 820), (120, 820)
    blob([(40, 300), (120, 210), (230, 230), (330, 330), A, B, (60, 520), (20, 400)], skin)
    cap(70, 330, 10, 300, 34, shade)            # curled fingers under the pen
    cap(90, 400, 30, 380, 32, shade)
    blob([(-9, 0), (9, 0), (18, 44), (-18, 44)], (28, 28, 30, 255), 3)          # felt tip
    blob([(-26, 44), (26, 44), (26, 78), (-26, 78)], (60, 60, 66, 255), 3)      # collar
    blob([(-30, 78), (30, 78), (32, 600), (-32, 600)], (238, 238, 240, 255), 4)  # barrel
    blob([(-31, 150), (31, 150), (31, 170), (-31, 170)], RED + (255,), 3)
    cap(40, 250, -18, 140, 30, skin)            # thumb
    cap(150, 250, 6, 110, 30, skin)             # index finger along the pen
    q = [T(-2, 128), T(14, 120)]
    d.line(q, fill=line, width=4 * S)
    # cover the stub's straight end with the forearm colour so the per-frame band joins seamlessly
    a2, b2 = T(A[0] - 8, A[1] - 34), T(B[0] - 8, B[1] - 34)
    a3, b3 = T(A[0] + 20, A[1] + 100), T(B[0] + 20, B[1] + 100)
    d.polygon([a2, b2, b3, a3], fill=skin)
    a3, b3 = T(A[0] + 12, A[1] + 60), T(B[0] + 12, B[1] + 60)   # the per-frame band starts here, overlapping
    d.line([a2, a3], fill=line, width=5 * S)
    d.line([b2, b3], fill=line, width=5 * S)
    out = im.resize((cw // S, chh // S), Image.LANCZOS)
    f = 1 / S
    dx, dy = T(A[0] + 12, A[1] + 60)[0] - T(*A)[0], T(A[0] + 12, A[1] + 60)[1] - T(*A)[1]
    n = math.hypot(dx, dy)
    arm = ((a3[0] * f, a3[1] * f), (b3[0] * f, b3[1] * f), (dx / n, dy / n))
    return out, (int(tx * f), int(ty * f)), arm


# ---------- strokes ----------

def resample(pts, step=6.0):
    out = [pts[0]]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        out += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(1, n + 1)]
    return out


def wobble(pts, rnd, amp=2.2):
    """Hand-drawn feel: slow perpendicular drift along the stroke."""
    pts = resample(pts)
    if len(pts) < 3:
        return pts
    ph, fr = rnd.uniform(0, 6.28), rnd.uniform(0.012, 0.03)
    out, dist = [], 0.0
    for i, (x, y) in enumerate(pts):
        if i:
            dist += math.hypot(x - pts[i - 1][0], y - pts[i - 1][1])
        j = min(len(pts) - 1, i + 1)
        k = max(0, i - 1)
        dx, dy = pts[j][0] - pts[k][0], pts[j][1] - pts[k][1]
        n = math.hypot(dx, dy) or 1
        off = amp * math.sin(ph + dist * fr) + amp * 0.4 * math.sin(ph * 2 + dist * fr * 3.1)
        out.append((x - dy / n * off, y + dx / n * off))
    return out


def draw_strokes(size, strokes, color, width, S=2):
    """Antialiased RGBA layer with the strokes drawn (supersampled)."""
    w, h = size
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = tuple(color) + (255,)
    for s in strokes:
        pts = [(x * S, y * S) for x, y in s]
        if len(pts) >= 2:
            d.line(pts, fill=col, width=int(width * S), joint="curve")
        r = width * S / 2
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    return im.resize((w, h), Image.LANCZOS)


class El:
    """One thing the hand draws: an RGBA layer at `pos`, revealed along `paths` (layer coords) with a brush of
    width `mw`. kind 'pop' appears instantly with a little scale bounce instead (dots, stamps)."""

    def __init__(self, layer, pos, paths, mw, dur, kind="draw"):
        self.layer, self.pos, self.mw, self.dur, self.kind = layer, (int(pos[0]), int(pos[1])), mw, dur, kind
        self.paths = [p for p in paths if len(p) >= 2] or [[(0, layer.height / 2), (layer.width, layer.height / 2)]]
        self.lens = [sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:])) for p in self.paths]
        self.total = sum(self.lens) or 1.0
        self.t0 = 0.0

    def start_xy(self):
        x, y = self.paths[0][0]
        return self.pos[0] + x, self.pos[1] + y

    def end_xy(self):
        x, y = self.paths[-1][-1]
        return self.pos[0] + x, self.pos[1] + y

    def partial(self, p):
        """(masked layer, tip point in canvas coords)."""
        if self.kind == "pop":
            k = 0.6 + 0.4 * (1 - (1 - min(1, p * 1.4)) ** 3) + 0.08 * math.sin(min(1, p) * math.pi)
            lay = self.layer.resize((max(1, int(self.layer.width * k)), max(1, int(self.layer.height * k))))
            return lay, (self.pos[0] + (self.layer.width - lay.width) // 2,
                         self.pos[1] + (self.layer.height - lay.height) // 2), None
        want = self.total * p
        mask = Image.new("L", self.layer.size, 0)
        d = ImageDraw.Draw(mask)
        tip = self.paths[0][0]
        for path, ln in zip(self.paths, self.lens):
            if want <= 0:
                break
            pts, acc = [path[0]], 0.0
            for a, b in zip(path, path[1:]):
                seg = math.hypot(b[0] - a[0], b[1] - a[1])
                if acc + seg >= want:
                    f = (want - acc) / (seg or 1)
                    pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                    acc = want
                    break
                pts.append(b)
                acc += seg
            want -= acc if acc < ln else ln
            if len(pts) >= 2:
                d.line(pts, fill=255, width=int(self.mw), joint="curve")
            r = self.mw / 2
            for x, y in (pts[0], pts[-1]):
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
            tip = pts[-1]
        lay = self.layer.copy()
        a = Image.fromarray(np.minimum(np.asarray(lay.split()[3]), np.asarray(mask)))
        lay.putalpha(a)
        return lay, self.pos, (self.pos[0] + tip[0], self.pos[1] + tip[1])


def stroke_el(strokes, color, width, dur, pad=None, rnd=None, amp=2.2):
    """Strokes in canvas coords -> El that draws them in order."""
    rnd = rnd or random.Random(1)
    pad = pad or int(width * 2 + amp * 2 + 4)
    ws = [wobble(s, rnd, amp) for s in strokes]
    xs = [x for s in ws for x, _ in s]
    ys = [y for s in ws for _, y in s]
    x0, y0 = int(min(xs)) - pad, int(min(ys)) - pad
    x1, y1 = int(max(xs)) + pad, int(max(ys)) + pad
    loc = [[(x - x0, y - y0) for x, y in s] for s in ws]
    lay = draw_strokes((x1 - x0, y1 - y0), loc, color, width)
    return El(lay, (x0, y0), loc, width * 2.6 + 6, dur)


def zigzag(w, h, row):
    """Scribble path covering a w x h box row by row (used to reveal images and text)."""
    pts, y, k = [], row / 2, 0
    while y < h + row / 2:
        a, b = (0, w) if k % 2 == 0 else (w, 0)
        pts += [(a, min(y, h)), (b, min(y + row * 0.35, h))]
        y += row
        k += 1
    return [pts]


def image_el(img, pos, dur, row=None):
    row = row or max(40, img.height // 7)
    return El(img, pos, zigzag(img.width, img.height, row), row * 1.7, dur)


# ---------- text ----------

def wrap(text, weight, size, max_w, max_lines=3, min_size=56):
    while True:
        f = font(weight, size)
        lines, cur = [], ""
        for w in text.split():
            cand = (cur + " " + w).strip()
            if cur and f.getlength(cand) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = cand
        if cur:
            lines.append(cur)
        if (len(lines) <= max_lines and all(f.getlength(ln) <= max_w for ln in lines)) or size <= min_size:
            return lines, f, size
        size -= 6


def is_num(tok):
    return bool(re.search(r"[\d$£€%]", tok))


def text_layer(lines, f, color=INK, num_color=RED, align="center", width=None, lh=1.08):
    """Lines of text; tokens with numbers/currency are coloured `num_color`. Returns (RGBA, line boxes)."""
    asc, desc = f.getmetrics()
    lhp = int((asc + desc) * lh)
    width = width or int(max(f.getlength(ln) for ln in lines)) + 8
    im = Image.new("RGBA", (width, lhp * len(lines) + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    boxes = []
    for i, ln in enumerate(lines):
        lw = f.getlength(ln)
        x = (width - lw) / 2 if align == "center" else 0
        y = i * lhp
        boxes.append((x, y, x + lw, y + lhp))
        for tok in ln.split(" "):
            d.text((x, y), tok, font=f, fill=(num_color if is_num(tok) else color))
            x += f.getlength(tok + " ")
    return im, boxes


def text_el(text, box, dur, weight="Black", size=118, color=INK, num_color=RED, max_lines=3, min_size=56,
            valign="center"):
    x0, y0, x1, y1 = box
    lines, f, _ = wrap(text.upper(), weight, size, x1 - x0, max_lines, min_size)
    lay, boxes = text_layer(lines, f, color, num_color, width=x1 - x0)
    y = y0 + ((y1 - y0) - lay.height) // 2 if valign == "center" else y0
    paths = []
    for bx0, by0, bx1, by1 in boxes:
        my = (by0 + by1) / 2
        n = max(2, int((bx1 - bx0) / 28))
        paths.append([(bx0 + (bx1 - bx0) * k / n, my + (8 if k % 2 else -8)) for k in range(n + 1)])
    mw = (boxes[0][3] - boxes[0][1]) * 1.25 if boxes else 80
    return El(lay, (x0, y), paths, mw, dur)


# ---------- pictures ----------

def sketch(img, size, face=False):
    """Pencil sketch of a photo: ink lines on transparent, with a faint wash of the original colour."""
    w, h = size
    src = img.convert("RGB")
    sw, sh = src.size
    a = w / h
    if face:  # head and shoulders: keep the top of the picture
        ch = min(sh * 0.8, sw / a)
        cw = ch * a
        src = src.crop((int((sw - cw) / 2), int(min(sh * 0.03, sh - ch)), int((sw + cw) / 2), int(min(sh * 0.03, sh - ch) + ch)))
    else:
        src = ImageOps.fit(src, (int(sh * a) if sw / sh > a else sw, sh if sw / sh > a else int(sw / a)))
    src = src.resize((w, h), Image.LANCZOS)
    g = np.asarray(ImageOps.autocontrast(src.convert("L"), cutoff=2), np.float32)
    inv = 255 - g
    blur = np.asarray(Image.fromarray(inv.astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(3, w // 90))), np.float32)
    dodge = np.clip(g * 255 / (255 - blur + 1), 0, 255)
    ink = np.clip((255 - dodge) * 2.1, 0, 255)                 # line darkness 0..255
    shade = np.clip((200 - g) * 0.55, 0, 110)                  # soft tone in the darks
    alpha = np.clip(np.maximum(ink, shade), 0, 255)
    col = np.asarray(src, np.float32)
    grey = col.mean(axis=2, keepdims=True)
    tint = grey + (col - grey) * 0.55
    rgb = np.clip(tint * 0.35 + np.array(INK, np.float32) * 0.65, 0, 255)
    rgba = np.dstack([rgb, alpha]).astype(np.uint8)
    out = Image.fromarray(rgba, "RGBA")
    # pale colour wash under the lines, like a quick marker fill
    wash = np.dstack([np.clip(255 - (255 - tint) * 0.9, 0, 255), np.full((h, w), 70.0)]).astype(np.uint8)
    base = Image.fromarray(wash, "RGBA")
    fade = Image.new("L", (w, h), 0)
    ImageDraw.Draw(fade).rounded_rectangle([0, 0, w - 1, h - 1], 30, fill=255)
    fade = fade.filter(ImageFilter.GaussianBlur(14))
    base.putalpha(Image.fromarray(np.minimum(np.asarray(base.split()[3]), np.asarray(fade))))
    base.alpha_composite(out)
    return base


def logo_layer(img, box_w, box_h):
    lg = img.convert("RGBA")
    bb = lg.getbbox()
    if bb:
        lg = lg.crop(bb)
    # drop a white/flat background so the logo sits on the board
    arr = np.asarray(lg).copy()
    if arr[..., 3].min() == 255:
        white = (arr[..., :3].min(axis=2) > 235)
        arr[white, 3] = 0
        lg = Image.fromarray(arr, "RGBA")
    s = min(box_w / lg.width, box_h / lg.height)
    return lg.resize((max(1, int(lg.width * s)), max(1, int(lg.height * s))), Image.LANCZOS)


# ---------- captions ----------

def caption_chunks(words, max_words=6):
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.!?,;:]$", w["w"]):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def banner(ws, active):
    """Red rounded caption banner, white words, the spoken word in yellow."""
    toks = [re.sub(r"[\"“”]", "", w["w"]) for w in ws]
    size = 62
    while True:
        f = font("ExtraBold", size)
        lines, cur = [], []
        for i, t in enumerate(toks):
            cand = cur + [(i, t)]
            if cur and f.getlength(" ".join(x for _, x in cand)) > 860:
                lines.append(cur)
                cur = [(i, t)]
            else:
                cur = cand
        lines.append(cur)
        if len(lines) <= 2 or size <= 44:
            break
        size -= 4
    asc, desc = f.getmetrics()
    lh = asc + desc + 8
    widths = [f.getlength(" ".join(x for _, x in ln)) for ln in lines]
    bw = int(max(widths)) + 64
    bh = lh * len(lines) + 30
    im = Image.new("RGBA", (bw + 16, bh + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 12, bw + 8, bh + 12], 22, fill=(0, 0, 0, 50))
    d.rounded_rectangle([4, 4, bw + 4, bh + 4], 22, fill=BANNER + (255,))
    for li, ln in enumerate(lines):
        x = 4 + (bw - widths[li]) / 2
        y = 4 + 15 + li * lh
        for i, t in ln:
            d.text((x, y), t, font=f, fill=HL if i == active else (255, 255, 255))
            x += f.getlength(t + " ")
    return im


# ---------- the board ----------

class Board:
    def __init__(self, scenes, words, dur, cover_text=""):
        """scenes: list of (start_time, [El, ...]) built by plan.py; els carry their own durations."""
        self.scenes = scenes
        self.dur = dur
        self.words = words
        self.paper = Image.new("RGBA", (W, H), PAPER + (255,))
        self.hand, self.hand_tip, self.arm = hand()
        self.chunks = caption_chunks(words)
        self.chunk_t = [(c[0]["s"], (self.chunks[i + 1][0]["s"] if i + 1 < len(self.chunks) else c[-1]["e"] + 0.5))
                        for i, c in enumerate(self.chunks)]
        self.cache = {}
        self.cap_cache = {}
        self.cover_text = cover_text
        for si, (start, els) in enumerate(scenes):
            end = scenes[si + 1][0] if si + 1 < len(scenes) else dur
            # schedule each element one after another, squeezed to fit ~75% of the scene
            total = sum(e.dur for e in els) + 0.12 * max(0, len(els) - 1)
            room = max(0.4, min(1.9, (end - start - (0 if si == 0 else PAN)) * 0.55))
            k = min(1.0, room / total) if total else 1.0
            t = 0.0 if si == 0 else PAN
            for e in els:
                e.dur = max(0.18, e.dur * k)
                e.t0 = t
                t += e.dur + 0.12 * k

    def _board(self, si, t_rel):
        """The board for scene si at t_rel seconds into it (no captions). Returns (RGBA, hand tip or None)."""
        start, els = self.scenes[si]
        done = sum(1 for e in els if t_rel >= e.t0 + e.dur)
        key = (si, done)
        if key not in self.cache:
            for k in [k for k in self.cache if k[0] < si - 1]:
                del self.cache[k]
            base = self.paper.copy()
            for e in els[:done] if done == len(els) else [e for e in els if t_rel >= e.t0 + e.dur]:
                base.alpha_composite(e.layer, e.pos)
            self.cache[key] = base
        img = self.cache[key]
        tip = None
        act = next((e for e in els if e.t0 <= t_rel < e.t0 + e.dur), None)
        if act is not None:
            img = img.copy()
            lay, pos, tip = act.partial((t_rel - act.t0) / act.dur)
            img.alpha_composite(lay, (int(pos[0]), int(pos[1])))
            if tip is None:
                tip = act.end_xy() if act.kind != "pop" else None
        else:
            # travelling between elements, or leaving the board
            prev = [e for e in els if e.t0 + e.dur <= t_rel]
            nxt = [e for e in els if e.t0 > t_rel]
            if prev and nxt:
                a, b = prev[-1], nxt[0]
                f = ease((t_rel - (a.t0 + a.dur)) / max(0.01, b.t0 - (a.t0 + a.dur)))
                (x0, y0), (x1, y1) = a.end_xy(), b.start_xy()
                tip = (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
            elif prev:
                a = prev[-1]
                f = ease((t_rel - (a.t0 + a.dur)) / 0.35)
                if f < 1:
                    x0, y0 = a.end_xy()
                    tip = (x0 + (W + 200 - x0) * f, y0 + (H + 300 - y0) * f)
            elif nxt and si > 0:
                b = nxt[0]
                f = ease((t_rel - (b.t0 - 0.25)) / 0.25)
                if f > 0:
                    x1, y1 = b.start_xy()
                    tip = (W + 200 + (x1 - W - 200) * f, H + 300 + (y1 - H - 300) * f)
        return img, tip

    def _with_hand(self, img, tip):
        if tip is None:
            return img
        img = img.copy()
        hx, hy = self.hand_tip
        ox, oy = tip[0] - hx, tip[1] - hy
        (ax, ay), (bx, by), (ux, uy) = self.arm
        L = 3000
        band = [(ox + ax, oy + ay), (ox + bx, oy + by), (ox + bx + ux * L, oy + by + uy * L), (ox + ax + ux * L, oy + ay + uy * L)]
        d = ImageDraw.Draw(img)
        d.polygon(band, fill=(246, 205, 172, 255))
        d.line(band[1:3], fill=(176, 120, 88, 255), width=5)
        d.line([band[0], band[3]], fill=(176, 120, 88, 255), width=5)
        _paste(img, self.hand, int(ox), int(oy))
        return img

    def scene_at(self, t):
        si = 0
        for i, (s, _) in enumerate(self.scenes):
            if t >= s:
                si = i
        return si

    def frame(self, t, captions=True):
        si = self.scene_at(t)
        start = self.scenes[si][0]
        img, tip = self._board(si, t - start)
        img = self._with_hand(img, tip)
        if si > 0 and t - start < PAN:  # board slides left onto the next idea
            f = ease((t - start) / PAN)
            prev_end = start - 1.0 / 30
            old, _ = self._board(si - 1, prev_end - self.scenes[si - 1][0])
            canvas = self.paper.copy()
            dx = int(W * f)
            canvas.alpha_composite(old.crop((dx, 0, W, H)), (0, 0))
            canvas.alpha_composite(img.crop((0, 0, dx, H)) if dx > 0 else Image.new("RGBA", (1, H)), (W - dx, 0)) \
                if dx > 0 else None
            img = canvas
        else:
            img = img.copy()
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, int(W * t / self.dur), 9], fill=RED + (255,))
        if captions:
            ci = next((i for i, (s, e) in enumerate(self.chunk_t) if s <= t < e), None)
            if ci is not None:
                c = self.chunks[ci]
                active = max([j for j, w in enumerate(c) if t >= w["s"]] or [0])
                key = (ci, active)
                if key not in self.cap_cache:
                    if len(self.cap_cache) > 6:
                        self.cap_cache.clear()
                    self.cap_cache[key] = banner(c, active)
                lay = self.cap_cache[key]
                img.alpha_composite(lay, ((W - lay.width) // 2, CAP_Y - lay.height // 2))
        return img.convert("RGB")

    def cover(self, heading_el=None):
        """Thumbnail: the finished opening board, no hand, no captions."""
        start, els = self.scenes[0]
        img = self.paper.copy()
        for e in els:
            if heading_el is not None and getattr(e, "role", "") == "heading":
                continue
            img.alpha_composite(e.layer, e.pos)
        if heading_el is not None:
            img.alpha_composite(heading_el.layer, heading_el.pos)
        return img.convert("RGB")


def _paste(img, lay, x, y):
    """alpha_composite that tolerates negative offsets / overflow."""
    sx, sy = max(0, -x), max(0, -y)
    if sx >= lay.width or sy >= lay.height or x >= img.width or y >= img.height:
        return
    crop = lay.crop((sx, sy, min(lay.width, img.width - x + sx), min(lay.height, img.height - y + sy)))
    img.alpha_composite(crop, (max(0, x), max(0, y)))


# ---------- planning: script JSON -> scenes ----------

def _find(words, at, after=0):
    target = norm((at or "").split()[0]) if at else ""
    if not target:
        return None, after
    for j in range(after, len(words)):
        if norm(words[j]["w"]).startswith(target):
            return words[j]["s"], j + 1
    return None, after


# hand-checked free portraits for the channel's most frequent faces (Commons search returns group shots for them)
PINNED = {
    "donald trump": "Official Presidential Portrait of President Donald J. Trump (2025) (3x4 close cropped).jpg",
}


def _fetch_photo(q, typ, used):
    """A free photo of a named person/place/building, to be turned into a sketch. Returns (img, credit) or (None, None)."""
    from . import visuals
    pin = PINNED.get(re.sub(r"\b(official|portrait)\b", "", q.lower()).strip())
    if pin and typ in ("person", "gov"):
        try:
            im, url, credit = visuals._commons_file(pin)
            if url not in used:
                used.add(url)
                return im, credit
        except Exception as e:
            print(f"  ! pinned portrait '{pin}': {e}")
    srcs = [visuals._usgov, visuals._wikimedia] if typ in ("person", "gov") else [visuals._wikimedia]
    for src in srcs:
        try:
            res = src(q, 3)
        except Exception as e:
            print(f"  ! {src.__name__} '{q}': {e}")
            continue
        for x in res:
            url, credit = x if isinstance(x, tuple) else (x, None)
            if url in used:
                continue
            try:
                im = visuals._download(url)
            except Exception as e:
                print(f"  ! download: {e}")
                continue
            used.add(url)
            return im, credit
    return None, None


def _fetch_logo(q, used):
    from . import visuals
    import hashlib
    from .config import CACHE
    try:
        hits = visuals._logo(q, 1)
    except Exception as e:
        print(f"  ! logo '{q}': {e}")
        return None
    for h in hits:
        url = h[5:]
        if url in used:
            continue
        CACHE.mkdir(parents=True, exist_ok=True)
        p = CACHE / ("logoraw_" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
        try:
            if not p.exists():
                p.write_bytes(visuals._get(url).content)
            used.add(url)
            return Image.open(p).convert("RGBA")
        except Exception as e:
            print(f"  ! logo download: {e}")
    return None


def _box(has_heading):
    return ART_BOX if has_heading else (ART_BOX[0], 330, ART_BOX[2], ART_BOX[3])


def heading_el(text, dur=None):
    e = text_el(text, HEAD_BOX, dur or min(0.8, 0.2 + 0.02 * len(text)), size=118, max_lines=3, min_size=60)
    e.role = "heading"
    return e


def photo_face(img, side):
    """The real photo, head-and-shoulders crop with rounded corners (used for the hook: a sharp face stops the
    scroll better than a sketch; the 20 Nov whiteboard test lost viewers in the first seconds)."""
    src = img.convert("RGB")
    sw, sh = src.size
    ch = min(sh * 0.8, sw)
    y = min(sh * 0.03, sh - ch)
    src = src.crop((int((sw - ch) / 2), int(y), int((sw + ch) / 2), int(y + ch))).resize((side, side), Image.LANCZOS)
    out = src.convert("RGBA")
    m = Image.new("L", (side, side), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, side - 1, side - 1], 30, fill=255)
    out.putalpha(m)
    return out


def portrait_els(img, name, box, rnd, photo=False):
    x0, y0, x1, y1 = box
    side = min(x1 - x0 - 120, y1 - y0 - 110)
    px, py = (x0 + x1 - side) // 2, y0
    if photo:
        e = El(photo_face(img, side), (px, py), [[(0, 0), (1, 0)]], 4, 0.01)
        e.instant = True
        els = [e]
    else:
        els = [image_el(sketch(img, (side, side), face=True), (px, py), 1.2)]
    m = 14
    frame = icons.rrect(px - m, py - m, px + side + m, py + side + m, 34)
    els.append(stroke_el([frame], INK, 9, 0.5, rnd=rnd, amp=3))
    if name:
        els.append(text_el(name, (x0, py + side + 22, x1, y1 + 20), 0.45, size=70, color=RED, max_lines=1,
                           min_size=40))
    return els


def icon_els(name, box, rnd, color=INK, scale=1.0):
    x0, y0, x1, y1 = box
    side = int(min(x1 - x0, y1 - y0) * 0.86 * scale)
    ox, oy = (x0 + x1 - side) / 2, (y0 + y1 - side) / 2
    strokes = [[(ox + x * side / 100, oy + y * side / 100) for x, y in s] for s in icons.strokes(name)]
    return [stroke_el(strokes, color, max(9, side // 48), 1.1, rnd=rnd, amp=side / 140)]


def logo_els(img, box, rnd):
    x0, y0, x1, y1 = box
    lg = logo_layer(img, x1 - x0 - 120, int((y1 - y0) * 0.55))
    px, py = (x0 + x1 - lg.width) // 2, (y0 + y1 - lg.height) // 2 - 30
    els = [image_el(lg, (px, py), 0.9, row=max(30, lg.height // 4))]
    uy = py + lg.height + 50
    els.append(stroke_el([[(px + 10, uy), (px + lg.width * 0.55, uy + 6), (px + lg.width - 10, uy - 4)]], RED, 12,
                         0.35, rnd=rnd, amp=3))
    return els


def num_value(disp):
    m = re.search(r"[-−+]?\d[\d,]*\.?\d*", disp or "")
    return float(m.group(0).replace(",", "").replace("−", "-")) if m else 0.0


def big_number_els(card, box, rnd):
    it = (card.get("items") or [{}])[0]
    disp = str(it.get("display", ""))
    x0, y0, x1, y1 = box
    down = disp.strip().startswith(("-", "−")) or re.search(r"\b(down|fall|fell|drop|loss|lost|cut|zero)\b",
                                                           str(it.get("label", "")).lower() + " " + disp.lower())
    col = RED if down or not re.match(r"^\s*\+", disp) else GREEN
    num = text_el(disp, (x0, y0 + 20, x1, y0 + 360), 0.7, size=260, color=col, num_color=col, max_lines=1,
                  min_size=110)
    lx0, ly0 = num.pos
    w, h = num.layer.size
    tw = max(f.getlength(disp.upper()) for f in [font("Black", 10)]) if False else w
    cx, cy = lx0 + w / 2, ly0 + h / 2
    ring = icons.arc(cx, cy, min(w / 2, 420), h * 0.62, 200, 560, 40)
    els = [num, stroke_el([ring], col, 10, 0.55, rnd=rnd, amp=6)]
    if it.get("label"):
        els.append(text_el(str(it["label"]), (x0, ly0 + h + 70, x1, y1), 0.6, weight="ExtraBold", size=64,
                           max_lines=2, min_size=40))
    return els


def stock_els(card, box, rnd):
    it = (card.get("items") or [{}])[0]
    chg = float(it.get("value") or num_value(str(it.get("display"))))
    disp = str(it.get("display") or f"{chg:+.1f}%")
    col = RED if chg < 0 else GREEN
    x0, y0, x1, y1 = box
    gx0, gx1, gy0, gy1 = x0 + 30, x1 - 120, y0 + 60, y1 - 40
    axes = stroke_el([[(gx0, gy0 - 20), (gx0, gy1), (gx1 + 60, gy1)]], INK, 8, 0.4, rnd=rnd, amp=2)
    r2 = random.Random(card.get("title", "") + disp)
    n, v, pts = 26, 0.0, []
    for i in range(n):
        v += (chg / 100) * (0 if i < n * 0.55 else 1 / (n * 0.45)) + r2.uniform(-0.012, 0.012) * abs(chg / 100 or 0.05) * 6
        pts.append(v)
    err = chg / 100 - pts[-1]
    pts = [p + err * i / (n - 1) for i, p in enumerate(pts)]
    lo, hi = min(pts + [0]), max(pts + [0])
    span = (hi - lo) or 0.01
    xy = [(gx0 + 20 + (gx1 - gx0 - 20) * i / (n - 1), gy1 - 30 - (gy1 - gy0 - 60) * (p - lo) / span) for i, p in enumerate(pts)]
    line = stroke_el([xy], col, 12, 1.5, rnd=rnd, amp=1.5)
    ex, ey = xy[-1]
    dot = Image.new("RGBA", (56, 56), (0, 0, 0, 0))
    ImageDraw.Draw(dot).ellipse([2, 2, 53, 53], fill=col + (255,))
    els = [axes, line, El(dot, (ex - 28, ey - 28), [[(28, 28), (29, 28)]], 10, 0.25, kind="pop")]
    lab, f, _ = wrap(disp.upper(), "Black", 150, 520, 1, 70)
    lay, _ = text_layer(lab, f, col, col)
    ty = ey + 40 if chg >= 0 else ey - lay.height - 50
    ty = max(y0 - 20, min(y1 - lay.height, ty))
    tx = max(x0, min(x1 - lay.width, ex - lay.width - 30))
    els.append(El(lay, (tx, ty), [[(0, lay.height / 2), (lay.width, lay.height / 2)]], lay.height * 1.3, 0.5))
    return els


def bars_els(card, box, rnd):
    items = (card.get("items") or [])[:4]
    x0, y0, x1, y1 = box
    rows = len(items) or 1
    rh = min(170, (y1 - y0) // rows)
    vals = [num_value(str(it.get("value", it.get("display", "")))) for it in items]
    vmax = max([abs(v) for v in vals] + [1e-9])
    els = []
    for i, it in enumerate(items):
        ry = y0 + i * rh
        els.append(text_el(str(it.get("label", "")), (x0, ry, x1 - 220, ry + 64), 0.4, weight="ExtraBold", size=56,
                           max_lines=1, min_size=34, valign="top"))
        els[-1].pos = (x0, els[-1].pos[1])
        v = vals[i]
        col = RED if v < 0 else GREEN if v > 0 else INK
        bw = max(40, (x1 - x0 - 240) * abs(v) / vmax)
        by0, by1 = ry + 72, ry + 72 + 56
        hatch = [[(x0 + k, by1 - 4), (x0 + k + 30, by0 + 4)] for k in range(8, int(bw) - 30, 22)]
        els.append(stroke_el([icons.rect(x0, by0, x0 + bw, by1)] + hatch, col, 7, 0.6, rnd=rnd, amp=1.5))
        d = str(it.get("display", ""))
        if d:
            els.append(text_el(d, (x0 + bw + 20, by0 - 20, x1 + 40, by1 + 10), 0.3, size=64, color=col, num_color=col,
                               max_lines=1, min_size=36))
            els[-1].pos = (int(x0 + bw + 24), els[-1].pos[1])
    return els


def punch_els(text, rnd):
    e = text_el(text, (70, 520, 940, 1150), 0.55, size=200, max_lines=3, min_size=90)
    x, y = e.pos
    w, h = e.layer.size
    lines, f, _ = wrap(text.upper(), "Black", 200, 870, 3, 90)
    lw = max(f.getlength(ln) for ln in lines)
    ux0, ux1 = x + (w - lw) / 2, x + (w + lw) / 2
    u = stroke_el([[(ux0, y + h + 20), (ux1, y + h + 8)], [(ux0 + 40, y + h + 46), (ux1 - 30, y + h + 36)]], RED, 13,
                  0.35, rnd=rnd, amp=3)
    return [e, u]


def build(sc, words, dur, fetch=True):
    """Turn a script into a Board. Returns (board, credits)."""
    rnd = random.Random(sc.get("id", "x"))
    vis = [v if isinstance(v, dict) else {"q": v, "type": "thing"} for v in (sc.get("visuals") or [])]
    # the opening face rule: first visual should be a person; pull the first person forward if not
    if vis and vis[0].get("type") not in ("person", "gov"):
        fi = next((i for i, v in enumerate(vis) if v.get("type") == "person"), None)
        if fi is not None:
            vis = [dict(vis[fi], at="")] + vis[:fi] + vis[fi + 1:]
    events = []  # (t, prio, kind, payload)
    wi = 0
    for i, v in enumerate(vis):
        t, wi2 = _find(words, v.get("at"), wi) if i else (0.0, wi)
        if t is not None:
            wi = wi2
            events.append((t if i else 0.0, 9 if i == 0 else 3, "visual", v))
    wi = 0
    for card in (sc.get("data") or [])[:3]:
        t, wi = _find(words, card.get("at"), wi)
        if t is not None:
            events.append((t, 6, "data", card))
    wi = 0
    for q in (sc.get("quotes") or [])[:2]:
        t, wi = _find(words, q.get("at"), wi)
        if t is not None and t > 3:
            events.append((t, 7, "quote", q))
    wi = 0
    for pu in (sc.get("punch") or [])[:3]:
        t, wi = _find(words, pu.get("at"), wi)
        if t is not None and t > 3:
            events.append((t, 5, "punch", pu))
    callouts, wi = [], 0
    for co in sc.get("callouts") or []:
        t, wi = _find(words, co.get("at"), wi)
        if t is not None:
            callouts.append((t, co))
            events.append((t, 1, "callout", co))
    if not events or events[0][0] > 0:
        events.insert(0, (0.0, 9, "title", {}))
    kept = []
    for ev in sorted(events, key=lambda e: (-e[1], e[0])):
        if ev[0] > dur - 1.6 and ev[0] > 0:
            continue
        if all(abs(ev[0] - k[0]) >= 1.8 for k in kept):
            kept.append(ev)
    kept.sort(key=lambda e: e[0])
    # long stretches with nothing new on the board lose viewers: split them at a sentence start with doodles
    # picked from what is being said (icon -> arrow -> icon when two things are named)
    starts = [words[i]["s"] for i in range(1, len(words)) if re.search(r"[.!?]$", words[i - 1]["w"])]
    filled = []
    for i, ev in enumerate(kept):
        filled.append(ev)
        end = kept[i + 1][0] if i + 1 < len(kept) else dur
        t = ev[0]
        while end - t > (4.2 if t > 5 else 3.2):
            opts = [s for s in starts if t + 1.8 <= s <= end - 1.8] or \
                   [w["s"] for w in words if t + 1.8 <= w["s"] <= end - 1.8]
            if not opts:
                break
            mid = min(opts, key=lambda s: abs(s - (t + min(3.0, (end - t) / 2))))
            sent = " ".join(w["w"] for w in words if mid <= w["s"] < min(end, mid + 4.0))
            filled.append((mid, 0, "doodle", {"text": sent}))
            t = mid
    kept = filled

    used, credits, scenes = set(), [], []
    logo_seen = set()
    for si, (t, _, kind, p) in enumerate(kept):
        end = kept[si + 1][0] if si + 1 < len(kept) else dur
        near = [co for ct, co in callouts if t - 0.3 <= ct < end]
        els = []
        head = None
        if si == 0:
            head = sc.get("title_card") or sc.get("headline", "")
        elif kind == "visual":
            head = p.get("text") or (near[0].get("big") if near else None)
        elif kind == "data":
            head = p.get("title")
        elif kind == "callout":
            head = p.get("big")
        elif kind == "quote":
            from .config import QUOTE_PLATFORMS
            who = (p.get("name") or "").split()[-1] if p.get("name") else ""
            plat = QUOTE_PLATFORMS.get(p.get("platform") or "statement", QUOTE_PLATFORMS["statement"])[0]
            head = f"{who} on {plat}" if p.get("platform") not in (None, "statement") else f"{who} said"
        if head:
            h = heading_el(head)
            if si == 0:
                h.instant = True
            els.append(h)
        box = _box(bool(head))
        if kind == "visual":
            typ, q = p.get("type", "thing"), p.get("q", "")
            done = False
            if typ in ("person", "gov") or (typ == "place" and not p.get("icon")):
                img, cr = _fetch_photo(q, typ, used) if fetch else (None, None)
                if img is not None:
                    label = p.get("label") or (q if typ == "person" else "")
                    label = re.sub(r"\b(official portrait|portrait|official)\b", "", label, flags=re.I).strip()
                    els += portrait_els(img, label, box, rnd, photo=(si == 0))
                    if cr:
                        credits.append(cr)
                    done = True
            elif typ in ("entity", "logo") and q.lower() not in logo_seen:
                img = _fetch_logo(q, used) if fetch else None
                if img is not None:
                    els += logo_els(img, box, rnd)
                    logo_seen.add(q.lower())
                    done = True
            if not done and typ in ("entity", "logo") and not p.get("icon"):
                # no free logo found: letter the company name big inside a hand-drawn box
                name_txt = re.sub(r"\b(headquarters|hq|logo|building|offices?)\b", "", q, flags=re.I).strip()
                x0, y0, x1, y1 = box
                te = text_el(name_txt, (x0 + 40, y0 + 60, x1 - 40, y1 - 60), 0.6, size=170, color=RED, max_lines=2,
                             min_size=80)
                tx, ty = te.pos
                lw, lh = te.layer.size
                bx = icons.rrect(tx - 10, ty - 30, tx + lw + 10, ty + lh + 20, 30)
                els += [te, stroke_el([bx], INK, 10, 0.45, rnd=rnd, amp=3)]
                done = True
            if not done:
                name = p.get("icon") if p.get("icon") in icons.ICONS else icons.pick(
                    q + " " + (p.get("at") or ""), avoid={"person"} if typ != "person" else ())
                if typ in ("person", "gov") and not p.get("icon"):
                    name = "person" if typ == "person" else "flag"
                els += icon_els(name, box, rnd)
                if typ in ("person", "entity") and not head:
                    els.append(text_el(re.sub(r"\b(headquarters|hq|official portrait)\b", "", q, flags=re.I).strip(),
                                       (ART_BOX[0], ART_BOX[3] - 10, ART_BOX[2], ART_BOX[3] + 80), 0.4, size=72,
                                       color=RED, max_lines=1, min_size=40))
        elif kind == "data":
            k = p.get("kind", "bars")
            items = p.get("items") or []
            if k == "stock":
                els += stock_els(p, box, rnd)
            elif k == "big" or len(items) == 1:
                els += big_number_els(p, box, rnd)
            else:
                els += bars_els(p, box, rnd)
        elif kind == "quote":
            # the exact words written out in marker inside big hand-drawn quote marks
            x0, y0, x1, y1 = box
            q_txt = "\u201c" + str(p.get("text", "")).strip("\"\u201c\u201d ") + "\u201d"
            els.append(text_el(q_txt, (x0 + 20, y0 + 20, x1 - 20, y1 - 20), 1.4, weight="ExtraBold", size=96,
                               max_lines=6, min_size=50))
        elif kind == "punch":
            els += punch_els(p.get("text", ""), rnd)
        elif kind == "callout":
            if p.get("small"):
                els.append(text_el(p["small"], (ART_BOX[0], ART_BOX[3] - 160, ART_BOX[2], ART_BOX[3]), 0.5,
                                   weight="ExtraBold", size=62, color=RED, max_lines=2, min_size=40))
            els = els[:1] + icon_els(icons.pick(p.get("big", "") + " " + p.get("small", "")),
                                     (ART_BOX[0], ART_BOX[1], ART_BOX[2], ART_BOX[3] - 170), rnd) + els[1:]
        if kind == "doodle":
            prev_icons = {getattr(e, "icon", None) for _, es in scenes[-2:] for e in es}
            names = icons.pick_all(p["text"], avoid=prev_icons)
            if len(names) >= 2:
                l, r = (ART_BOX[0] - 40, 520, 520, 1000), (500, 520, ART_BOX[2] + 40, 1000)
                a = icon_els(names[0], l, rnd, scale=0.78)
                b = icon_els(names[1], r, rnd, scale=0.78)
                arr = icons.arrow(462, 760, 562, 760, 30)
                els += a + [stroke_el(arr, RED, 12, 0.3, rnd=rnd, amp=2)] + b
            else:
                els += icon_els(names[0] if names else icons.pick(p["text"], avoid=prev_icons),
                                (ART_BOX[0], 380, ART_BOX[2], 1200), rnd)
            for e in els:
                e.icon = names[0] if names else None
        scenes.append((t, els))
    board = Board(scenes, words, dur)
    for e in scenes[0][1]:
        if getattr(e, "instant", False):
            e.t0, e.dur = -1.0, 0.01
    # the rest of the opening scene starts drawing on frame one and finishes by ~1s (TikTok's cover frame)
    rest = [e for e in scenes[0][1] if not getattr(e, "instant", False)]
    tt = 0.0
    for e in rest:
        e.dur = min(e.dur, 0.85 / max(1, len(rest)) * (2 if e is rest[0] else 0.6))
        e.t0 = tt
        tt += e.dur + 0.05
    return board, list(dict.fromkeys(credits))
