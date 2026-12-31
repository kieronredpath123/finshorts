"""Render a script JSON into a 1080x1920 MP4: rotating Ken Burns backgrounds,
word-by-word captions that are measured to fit the screen, title card, callouts."""
import bisect
import json
import math
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from . import ownvoice, quotecard, sound, tts, visuals
from .config import FONTS, FPS, H, OUT, W, channel, read_json, state_dir, write_json

SAFE_W = 920            # caption max width (TikTok's right rail eats ~140px)
CAP_Y = 1130            # caption centre line
CAP_SIZE = 92
SEG_MIN, SEG_MAX = 1.8, 3.4   # seconds per background image, cut on phrase boundaries
XFADE = 0.0                   # hard cut on the word (Kieron prefers a static switch, no fade/sway)
MIN_DUR = 61.0         # TikTok Creator Rewards needs videos over 60s
SPLIT_TOP = 1040        # split-screen experiment: photo story above this line, the game below it
SPLIT_CROP = 380        # which 1040px band of the normal 1920px frame the top half shows (faces sit mid-frame)
PACE_SEG = (1.3, 2.4)   # fast pace (Kieron 2026-11-27): a new picture every ~1.3-2.4s instead of 1.8-3.4s
PACE_REFRAME = 2.0      # ...and any picture held this long or longer jump-zooms in on a word mid-shot (a creator-style punch-in)
SHORT_DUR = (34.0, 46.0)  # TikTok length test (Kieron 2026-11-19): "length": 40 scripts land in this window


# Visual styles rotate video to video so the channel never looks like one template.
STYLES = [
    {"name": "gold",  "accent": "#FFC400", "cap_y": 1130, "case": "upper", "hl": "color",     "title": "panel", "grade": "none", "weight": "Black"},
    {"name": "mint",  "accent": "#2EE59D", "cap_y": 1340, "case": "upper", "hl": "box",       "title": "bar",   "grade": "cool", "weight": "Black"},
    {"name": "coral", "accent": "#FF5A5F", "cap_y": 980,  "case": "upper", "hl": "underline", "title": "light", "grade": "warm", "weight": "Black"},
    {"name": "ice",   "accent": "#4FC3F7", "cap_y": 1180, "case": "title", "hl": "color",     "title": "bar",   "grade": "mono", "weight": "ExtraBold"},
    {"name": "lilac", "accent": "#B388FF", "cap_y": 1260, "case": "upper", "hl": "box",       "title": "panel", "grade": "none", "weight": "ExtraBold"},
]
ST = dict(STYLES[0])
NUMWORD = re.compile(r"\d|^(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
                     r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|trillion|percent|"
                     r"half|double|triple|doubled|tripled|quadrupled)$")

# ASMR experiment (Kieron, 2026-11-16): same stories and rules, but a soft close-mic voice with a breath between
# sentences, a quiet rain-like bed, slow dissolves between longer-held pictures and soft lowercase captions.
ASMR_STYLE = {"name": "asmr", "accent": "#F3D9B1", "cap_y": 1270, "case": "lower", "hl": "color", "title": "panel",
              "grade": "warm", "weight": "SemiBold", "cap_size": 74, "grow": 1.0, "stroke": 3, "bar": 4,
              "brightness": 0.55, "seg": (3.2, 5.4), "xfade": 0.7}
ASMR_VOICE = {"voice": "en-US-AvaNeural", "rate": "-6%", "pitch": "+0Hz", "volume": "-4%", "gap": 0.6}  # soft female voice (Kieron)


def asmr_taps(words, dur, path, every=7.0):
    """Soft mic taps (two light knocks) in some sentence pauses, at most one pair every ~`every` seconds."""
    sr = 24000
    track = np.zeros(int((dur + 1) * sr), np.float32)
    t = np.arange(int(0.09 * sr)) / sr
    rng = np.random.default_rng(len(words))
    noise = np.convolve(rng.standard_normal(t.size), np.ones(6) / 6, "same")  # dull the click
    tap = (0.55 * np.sin(2 * np.pi * 150 * t) + 0.45 * noise) * np.exp(-t / 0.014)
    tap /= np.abs(tap).max()
    last = 2.5  # leave the hook alone
    for i in range(len(words) - 1):
        gap_s, gap_e = words[i]["e"], words[i + 1]["s"]
        if re.search(r"[.!?]$", words[i]["w"]) and gap_e - gap_s >= 0.45 and gap_s - last >= every:
            at = gap_s + 0.12
            for k, amp in ((0, 1.0), (0.19, 0.75)):
                a = int((at + k) * sr)
                if a + tap.size < track.size:
                    track[a:a + tap.size] += amp * tap
            last = gap_s
    pcm = (np.clip(track, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(sr), "-i", "-", str(path)],
                   input=pcm.tobytes(), check=True)


def pick_style(channel_name, vid, fmt="standard"):
    """Rotate through STYLES by how many videos the channel has made, so consecutive videos always differ."""
    n = len(read_json(state_dir(channel_name) / "used.json", []))
    st = dict(ASMR_STYLE if fmt == "asmr" else STYLES[n % len(STYLES)])
    st["accent_rgb"] = hex2rgb(st["accent"])
    return st


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


@lru_cache(None)
def font(weight, size):
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)


def norm(w):
    return re.sub(r"[^a-z0-9%$£€]", "", w.lower())


# ---------- text layers ----------

def text_w(txt, f, stroke=0):
    l, _, r, _ = f.getbbox(txt, stroke_width=stroke)
    return r - l


def wrap(txt, weight, size, max_w, min_size=40):
    """Word-wrap, shrinking the font until every line fits max_w."""
    while True:
        f = font(weight, size)
        lines, cur = [], ""
        for word in txt.split():
            t = (cur + " " + word).strip()
            if text_w(t, f) <= max_w or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
        if all(text_w(ln, f) <= max_w for ln in lines) or size <= min_size:
            return lines, f, size
        size -= 4


def panel(lines_spec, pad=34, radius=28, alpha=150):
    """lines_spec: list of (text, font, fill). Returns RGBA image of a dark rounded panel."""
    gap = 14
    sizes = [(text_w(t, f, 0), f.getbbox("Ag")[3] - f.getbbox("Ag")[1]) for t, f, _ in lines_spec]
    w = max(s[0] for s in sizes) + pad * 2
    h = sum(s[1] for s in sizes) + gap * (len(sizes) - 1) + pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius, fill=(6, 8, 16, alpha))
    y = pad
    for (t, f, fill), (tw, th) in zip(lines_spec, sizes):
        top = f.getbbox("Ag")[1]
        d.text(((w - tw) / 2 - f.getbbox(t)[0], y - top), t, font=f, fill=fill)
        y += th + gap
    return im


def title_layer(text):
    lines, f, _ = wrap(text.upper(), "Black", 70, SAFE_W - 80)
    mode = ST.get("title", "panel")
    if mode == "panel":
        return panel([(ln, f, (255, 255, 255)) for ln in lines])
    im = panel([(ln, f, (12, 12, 12)) for ln in lines], alpha=0)
    bg = Image.new("RGBA", im.size, (0, 0, 0, 0))
    fill = ST["accent_rgb"] + (255,) if mode == "bar" else (250, 250, 250, 240)
    ImageDraw.Draw(bg).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 10 if mode == "bar" else 28, fill=fill)
    bg.alpha_composite(im)
    return bg


def callout_layer(big, small, accent):
    lb, fb, _ = wrap(big, "Black", 150, SAFE_W - 80, 70)
    spec = [(ln, fb, accent) for ln in lb]
    if small:
        ls, fs, _ = wrap(small.upper(), "SemiBold", 44, SAFE_W - 80, 28)
        spec += [(ln, fs, (235, 235, 235)) for ln in ls]
    return panel(spec, alpha=165)


def chunk_words(words):
    """Group words into caption chunks of <=3 that fit SAFE_W with the active word enlarged."""
    chunks, cur = [], []

    def fits(ws, size):
        fn, fa = font("Black", size), font("Black", int(size * 1.12))
        space = text_w(" ", fn) or 22
        widest = max(sum(text_w(x.upper(), fa if j == i else fn, 5) for j, x in enumerate(ws)) +
                     space * (len(ws) - 1) for i in range(len(ws)))
        return widest <= SAFE_W

    for i, w in enumerate(words):
        cand = cur + [w]
        if cur and (len(cand) > 3 or not fits([x["w"] for x in cand], CAP_SIZE)):
            chunks.append(cur)
            cand = [w]
        cur = cand
        if re.search(r"[.!?,;:]$", w["w"]) and len(cur) >= 1:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def caption_layer(ws, active, accent):
    raw = [re.sub(r"[.,;:!?\"]+$", "", w["w"]) for w in ws]
    case = ST.get("case")
    texts = ([t.upper() for t in raw] if case == "upper" else [t.lower() for t in raw] if case == "lower"
             else [t[:1].upper() + t[1:] for t in raw])
    weight, hl = ST.get("weight", "Black"), ST.get("hl", "color")
    grow = ST.get("grow", 1.12 if hl == "color" else 1.0)
    sw = ST.get("stroke", 5)
    size = ST.get("cap_size", CAP_SIZE)
    while True:
        fn, fa = font(weight, size), font(weight, int(size * grow))
        space = text_w(" ", fn) or 22
        widths = [text_w(t, fa if i == active else fn, sw) for i, t in enumerate(texts)]
        total = sum(widths) + space * (len(texts) - 1)
        if total <= SAFE_W - 30 or size < 48:
            break
        size -= 4
    hgt = int(size * 1.8)
    im = Image.new("RGBA", (W, hgt), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = (W - total) / 2
    base = hgt * 0.68
    for i, t in enumerate(texts):
        f = fa if i == active else fn
        l, tp, r, bt = f.getbbox(t, stroke_width=sw, anchor="ls")
        fill = (255, 255, 255)
        if ST.get("num_hl") and NUMWORD.search(raw[i].lower()):
            fill = accent   # fast pace: money/number words always stand out in the accent colour
        if i == active and hl == "color":
            fill = accent
        elif i == active and hl == "box":
            d.rounded_rectangle([x - 12, base + tp - 10, x + (r - l) + 12, base + bt + 8], 14, fill=accent + (255,))
            fill = (12, 12, 12)
        elif i == active and hl == "underline":
            d.rectangle([x, base + 14, x + (r - l), base + 26], fill=accent + (255,))
        stroke = 0 if (i == active and hl == "box") else sw
        d.text((x - l, base), t, font=f, fill=fill, anchor="ls", stroke_width=stroke,
               stroke_fill=(0, 0, 0) if sw >= 5 else (20, 16, 12))
        x += widths[i] + space
    return im


# ---------- data cards (charts drawn from the story's own figures) ----------

def stock_card(card, prog):
    """Animated share-price line that draws itself and ends at the story's real move (e.g. -6%)."""
    it = (card.get("items") or [{}])[0]
    chg = float(it.get("value") or 0)
    disp = str(it.get("display") or f"{chg:+.1f}%")
    down = chg < 0
    col = (255, 72, 72) if down else (50, 215, 110)
    w, h, pad = SAFE_W, 760, 46
    rnd = __import__("random").Random(card.get("title", "") + disp)
    n = 60
    pts, v = [], 0.0
    for i in range(n):  # wobbly start, then the move happens in the last third
        drift = (chg / 100) * (0 if i < n * 0.6 else 1 / (n * 0.4))
        v += drift + rnd.uniform(-0.004, 0.004)
        pts.append(v)
    err = chg / 100 - pts[-1]
    pts = [pv + err * i / (n - 1) for i, pv in enumerate(pts)]  # land exactly on the real move, smoothly
    lo, hi = min(pts + [0]), max(pts + [0])
    span = (hi - lo) or 0.01
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 28, fill=(6, 8, 16, 225))
    ft, fb = font("SemiBold", 46), font("Black", 150)
    d.text((pad, pad), (card.get("title") or "").upper(), font=ft, fill=(210, 210, 220))
    e = 1 - (1 - prog) ** 2
    shown = disp
    m = re.match(r"^([^\d]*?)(\d[\d,]*\.?\d*)(.*)$", disp)
    if m and prog < 1:
        pre, num, suf = m.groups()
        dec = len(num.split(".")[1]) if "." in num else 0
        shown = pre + f"{float(num.replace(',', '')) * e:.{dec}f}" + suf
    d.text((pad, pad + 60), shown, font=fb, fill=col)
    gx0, gx1, gy0, gy1 = pad, w - pad - 40, 330, h - pad - 70
    for k in range(4):
        yy = gy0 + (gy1 - gy0) * k / 3
        d.line([(gx0, yy), (gx1, yy)], fill=(40, 44, 58), width=2)
    upto = max(2, int(n * e))
    xy = [(gx0 + (gx1 - gx0) * i / (n - 1), gy1 - (gy1 - gy0) * (pts[i] - lo) / span) for i in range(upto)]
    d.line(xy, fill=col, width=10, joint="curve")
    x, y = xy[-1]
    d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=col)
    if prog >= 1:  # arrow at the end of the move
        a = 34
        tri = [(x - a, y + 10), (x + a, y + 10), (x, y + 10 + a * 1.4)] if down else \
              [(x - a, y - 10), (x + a, y - 10), (x, y - 10 - a * 1.4)]
        d.polygon(tri, fill=col)
    return im


def data_card(card, accent, prog):
    """card: {"kind": "bars"|"compare"|"big", "title", "items": [{"label","value","display"}]}. prog 0..1 animates bars."""
    pad, w = 46, SAFE_W
    title = (card.get("title") or "").upper()
    ft, fl, fv = font("SemiBold", 44), font("SemiBold", 44), font("Black", 74)
    items = card.get("items", [])[:4]
    kind = card.get("kind", "bars")
    if kind == "stock":
        return stock_card(card, prog)
    if kind == "big" or len(items) == 1:
        it = items[0] if items else {"display": "", "label": ""}
        disp = str(it.get("display", ""))
        col = accent
        if re.match(r"^\s*[-−]", disp) or re.search(r"\b(down|fall|fell|drop|loss|lost|cut)\b", str(it.get("label", "")).lower()):
            col = (255, 82, 82)
        elif re.match(r"^\s*\+", disp) or re.search(r"\b(up|rise|rose|gain|jump|surge)\b", str(it.get("label", "")).lower()):
            col = (60, 220, 120)
        lb_full, fb, _ = wrap(disp, "Black", 210, w - pad * 2, 80)
        m = re.match(r"^(\D*?)(\d[\d,]*\.?\d*)(.*)$", disp)
        if m and prog < 1:  # count up to the real figure, same size so the panel doesn't jump
            pre, num, suf = m.groups()
            dec = len(num.split(".")[1]) if "." in num else 0
            val = float(num.replace(",", "")) * (1 - (1 - prog) ** 3)
            txt = f"{val:,.{dec}f}" if "," in num else f"{val:.{dec}f}"
            disp = pre + txt + suf
        lb = [disp] if len(lb_full) == 1 else lb_full
        ls, fs, _ = wrap(str(it.get("label", "")).upper(), "SemiBold", 44, w - pad * 2, 28)
        spec = ([(title, ft, (200, 200, 210))] if title else []) + [(ln, fb, col) for ln in lb] + \
               [(ln, fs, (240, 240, 240)) for ln in ls]
        im = panel(spec, pad=pad, alpha=215)
        if prog < 1:
            k = 0.85 + 0.15 * (1 - (1 - prog) ** 3)
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))))
        return im
    row_h = 170
    h = pad * 2 + (70 if title else 0) + row_h * len(items)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 28, fill=(6, 8, 16, 215))
    y = pad
    if title:
        d.text((pad, y), title, font=ft, fill=(200, 200, 210))
        y += 70
    vals = [abs(float(it.get("value") or 0)) for it in items]
    vmax = max(vals) or 1
    e = 1 - (1 - prog) ** 3
    for i, it in enumerate(items):
        d.text((pad, y), str(it.get("label", ""))[:28], font=fl, fill=(240, 240, 240))
        disp = str(it.get("display", ""))
        d.text((w - pad - text_w(disp, fv), y - 12), disp, font=fv, fill=accent)
        bw = int((w - pad * 2) * (vals[i] / vmax) * e)
        top = y + 72
        d.rounded_rectangle([pad, top, pad + (w - pad * 2), top + 48], 12, fill=(40, 42, 54, 255))
        if bw > 4:
            col = accent + (255,) if vals[i] == vmax or i == len(items) - 1 else (150, 150, 165, 255)
            d.rounded_rectangle([pad, top, pad + bw, top + 48], 12, fill=col)
        y += row_h
    return im


# ---------- background ----------

def prep_bg(img):
    """Cover-crop to 1.18x frame size and darken for caption contrast."""
    tw, th = int(W * 1.18), int(H * 1.18)
    s = max(tw / img.width, th / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((l, t, l + tw, t + th))
    img = ImageEnhance.Brightness(img).enhance(ST.get("brightness", 0.62))
    img = ImageEnhance.Contrast(img).enhance(1.08)
    g = ST.get("grade", "none")
    if g == "mono":
        img = ImageEnhance.Color(img).enhance(0.25)
    elif g in ("cool", "warm"):
        tint = Image.new("RGB", img.size, (20, 60, 110) if g == "cool" else (120, 60, 20))
        img = Image.blend(img, tint, 0.14)
    return img


def framed_bg(img):
    """Landscape photo shown whole as a framed picture over a blurred, darkened copy of itself.
    Cover-cropping a wide shot to 9:16 throws away two thirds of it (and blows up the rest); this keeps the
    whole scene sharp and bright, and mixing framed and full-screen shots breaks up the one-template look."""
    from PIL import ImageFilter
    tw, th = int(W * 1.18), int(H * 1.18)
    s = max(tw / img.width, th / img.height)
    back = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.BILINEAR)
    l, t = (back.width - tw) // 2, (back.height - th) // 2
    back = back.crop((l, t, l + tw, t + th)).resize((tw // 8, th // 8), Image.BILINEAR)
    back = back.filter(ImageFilter.GaussianBlur(6)).resize((tw, th), Image.BILINEAR)
    back = ImageEnhance.Brightness(back).enhance(0.42).convert("RGBA")
    fw = int(tw * 0.90)
    fh = min(int(fw * img.height / img.width), int(th * 0.42))
    fg = img.resize((fw, int(fw * img.height / img.width)), Image.LANCZOS)
    top_crop = (fg.height - fh) // 2
    fg = fg.crop((0, top_crop, fw, top_crop + fh))
    fg = ImageEnhance.Contrast(ImageEnhance.Brightness(fg).enhance(0.96)).enhance(1.06)
    fx, fy = (tw - fw) // 2, int(th * 0.37) - fh // 2
    shadow = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([fx + 6, fy + 18, fx + fw + 6, fy + fh + 18], 44, fill=(0, 0, 0, 170))
    back.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(22)))
    mask = Image.new("L", (fw, fh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, fw - 1, fh - 1], 40, fill=255)
    back.paste(fg.convert("RGBA"), (fx, fy), mask)
    ImageDraw.Draw(back).rounded_rectangle([fx, fy, fx + fw - 1, fy + fh - 1], 40, outline=ST["accent_rgb"] + (255,),
                                           width=6)
    return back.convert("RGB")


def frame_it(img):
    """Wide (landscape) photos get the framed look; faces, logos, maps and clips stay full screen."""
    return (img.width >= img.height * 1.15 and not any(img.info.get(k) for k in ("logo", "video", "face", "map", "ai")))


def band_bg(img, first=False):
    """Split screen: cover-crop the photo to the shape of the top band (about square) instead of 9:16, so wide
    shots lose far less and faces aren't cut off, then place it where the band is cut out of the frame."""
    tw, th = int(W * 1.18), int(H * 1.18)
    bh = int(SPLIT_TOP * 1.18)
    s = max(tw / img.width, bh / img.height)
    im = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    l = (im.width - tw) // 2
    # portraits: keep the upper part, where the face is
    t = int((im.height - bh) * (0.3 if img.height > img.width else 0.5))
    im = im.crop((l, t, l + tw, t + bh))
    im = ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(ST.get("brightness", 0.62) * (1.25 if first else 1)
                                                                   )).enhance(1.08)
    g = ST.get("grade", "none")
    if g == "mono":
        im = ImageEnhance.Color(im).enhance(0.25)
    elif g in ("cool", "warm"):
        im = Image.blend(im, Image.new("RGB", im.size, (20, 60, 110) if g == "cool" else (120, 60, 20)), 0.14)
    out = Image.new("RGB", (tw, th))
    # kb_frame zooms about the frame centre; the band is cut from SPLIT_CROP .. SPLIT_CROP + SPLIT_TOP
    out.paste(im, (0, (th - bh) // 2 + round((SPLIT_CROP + SPLIT_TOP / 2 - H / 2) * 1.18)))
    return out


def grade(img):
    img = ImageEnhance.Brightness(img).enhance(ST.get("brightness", 0.62))
    img = ImageEnhance.Contrast(img).enhance(1.08)
    g = ST.get("grade", "none")
    if g == "mono":
        img = ImageEnhance.Color(img).enhance(0.25)
    elif g in ("cool", "warm"):
        tint = Image.new("RGB", img.size, (20, 60, 110) if g == "cool" else (120, 60, 20))
        img = Image.blend(img, tint, 0.14)
    return img


class VideoBg:
    """Streams a stock clip as full-frame, graded background frames (looped if shorter than its segment)."""

    def __init__(self, path):
        self.size = W * H * 3
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "quiet", "-stream_loop", "-1", "-i", path, "-an", "-vf",
             f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.dead = False

    def next(self):
        if self.dead:
            return None
        buf = self.p.stdout.read(self.size)
        if len(buf) < self.size:
            self.dead = True
            return None
        return grade(Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1))

    def close(self):
        try:
            self.p.kill()
            self.p.wait(timeout=5)
        except Exception:
            pass


def kb_frame(img, p, mode, punch=0.0, zoom=0.06, extra=0.0, focus_y=None):
    """Ken Burns crop. p in [0,1]; punch adds a quick zoom-in settle right after a cut; extra is a held jump-zoom
    (fast pace) about focus_y (a y in the 1920px output frame, e.g. the middle of the split-screen photo band)."""
    tw, th = img.size
    z = 1.0 + zoom * (p if mode % 2 == 0 else 1 - p) + 0.07 * punch + extra
    cw, ch = int(tw / z), int(th / z)
    pan = 0.0  # no sideways drift
    cx = (tw - cw) / 2 + pan
    cy = (th - ch) / 2
    if focus_y is not None and z > 1.0:
        fy = focus_y / H * th          # keep the point at focus_y fixed on screen while zooming about it
        cy = fy - (focus_y / H) * ch
        cy = max(0, min(cy, th - ch))
    box = (int(max(0, min(cx, tw - cw))), int(cy), int(max(0, min(cx, tw - cw))) + cw, int(cy) + ch)
    return img.crop(box).resize((W, H), Image.BILINEAR)


def vignette():
    a = np.zeros((H, W), np.float32)
    y = np.linspace(0, 1, H)[:, None]
    a += np.clip((0.22 - y) / 0.22, 0, 1) * 170        # top
    a += np.clip((y - 0.70) / 0.30, 0, 1) * 200        # bottom
    a = np.broadcast_to(a, (H, W))
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 3] = a.astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


# ---------- timing ----------

def plan_segments(words, dur, seg_min=SEG_MIN, seg_max=SEG_MAX):
    """Background cut times: the start of a word that follows punctuation (a natural pause),
    kept between seg_min and seg_max apart; long stretches are split on the nearest word start."""
    pauses = [words[i]["s"] for i in range(1, len(words)) if re.search(r"[.!?;:,]$", words[i - 1]["w"])]
    word_starts = [w["s"] for w in words]
    cuts = [0.0]
    for t in pauses + [dur]:
        while t - cuts[-1] > seg_max:
            gap = t - cuts[-1]
            target = cuts[-1] + gap / math.ceil(gap / seg_max)
            opts = [s for s in word_starts if cuts[-1] + seg_min <= s <= t - seg_min * 0.6]
            cuts.append(min(opts, key=lambda s: abs(s - target)) if opts else target)
        if t < dur and t - cuts[-1] >= seg_min:
            cuts.append(t)
    if len(cuts) > 1 and dur - cuts[-1] < 1.6:
        cuts.pop()
    # retention: quicker cuts in the opening (after the hook image has held ~1.5s), roughly every 1.2s to 5s
    head = [c for c in cuts if c < 5.0]
    extra = [s for s in word_starts if 1.4 <= s < 5.0]
    for s in extra:
        near = min(abs(s - c) for c in head)
        if near >= 1.1:
            head.append(s)
    return sorted(set(head + [c for c in cuts if c >= 5.0]))


def seg_progress(starts, i, t, dur):
    end = starts[i + 1] if i + 1 < len(starts) else dur
    return (t - starts[i]) / max(end - starts[i], 0.5)


def visual_anchors(vis, words, dur):
    """When each visual should first appear: at its 'at' word if given, else spread evenly in order."""
    anchors, wi = [], 0
    for i, v in enumerate(vis):
        t = None
        target = norm((v.get("at") or "").split()[0]) if v.get("at") else ""
        if target:
            for j in range(wi, len(words)):
                if norm(words[j]["w"]).startswith(target):
                    t, wi = words[j]["s"], j + 1
                    break
        if t is None:
            t = i * dur / max(len(vis), 1)
            t = max(t, anchors[-1] + 0.01) if anchors else 0.0
        anchors.append(t)
    anchors[0] = 0.0
    return anchors


# ---------- main ----------

def render(script_path, channel_name):
    ch = channel(channel_name)
    sc = json.loads(Path(script_path).read_text())
    vid = sc["id"]
    global ST
    fmt = sc.get("format") or "standard"
    asmr = fmt == "asmr"
    ST = pick_style(channel_name, vid, fmt)
    ST["num_hl"] = fmt != "asmr" and sc.get("pace", ch.get("pace", True)) is not False
    accent = ST["accent_rgb"]
    print(f"[{vid}] format: {fmt}, style: {ST['name']}")
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / f"{vid}.mp3"
    print(f"[{vid}] tts…")
    av = {**ASMR_VOICE, **ch.get("asmr_voice", {})} if asmr else {}
    rate = av.get("rate") or ch.get("rate", "+0%")
    tkw = {"pitch": av["pitch"], "volume": av["volume"], "gap": av["gap"]} if asmr else {}
    voice = av.get("voice") or ch["voice"]
    # fast pace (Kieron 2026-11-27): a quicker voice with the dead air between sentences cut out
    pace = not asmr and sc.get("pace", ch.get("pace", True)) is not False
    if pace and not av:
        rate = ch.get("pace_rate", "+14%")

    own = ownvoice.has(vid)

    def speak(r):
        if own:
            ws = ownvoice.load(sc, work)     # Kieron's own recording (finshorts/ownvoice.py)
        else:
            ws = tts.synthesize(sc["script"], voice, r, work, **tkw)
        if pace and ws and not os.environ.get("FINSHORTS_FAKE_TTS"):
            ws = tts.tighten(ws, work)
        # retention: the voice starts on frame one, no lead-in silence (trimmed here, before the length check,
        # so a video can't slip under 61s after it passed: that left ae5493d15244 failing at 61.0s on 27 Nov)
        if ws and not asmr and ws[0]["s"] > 0.05 and not os.environ.get("FINSHORTS_FAKE_TTS"):
            lead = round(ws[0]["s"] - 0.02, 3)
            tmp = work.with_name(work.stem + "_trim.mp3")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{lead}", "-i", str(work), "-c:a", "libmp3lame",
                            "-q:a", "2", str(tmp)], check=True)
            tmp.replace(work)
            for w in ws:
                w["s"] = max(0.0, w["s"] - lead)
                w["e"] = max(0.0, w["e"] - lead)
            print(f"  trimmed {lead:.2f}s of silence before the first word")
        d = min(tts.duration(work) + 0.4, ws[-1]["e"] + 0.25) if ws else tts.duration(work) + 0.4
        return ws, d

    words, dur = speak(rate)
    short = int(sc.get("length") or 0) and int(sc.get("length")) < 60
    lo, hi = SHORT_DUR if short else (MIN_DUR, None)
    # fast pace: a long script is sped up (to about 66s) rather than left dragging past 70s
    soft_hi = None if (short or not pace) else 70.0
    for _ in range(0 if own else 2):     # a real recording keeps its own pace
        if not (dur < lo or (hi and dur > hi) or (soft_hi and dur > soft_hi)):
            break
        # re-voice just enough to land in the window: slow down (at most -12%) or speed up (at most +20%)
        cur = int(rate.rstrip("%"))
        goal = lo + 0.8 if dur < lo else (hi - 1.0 if hi else 66.0)
        need = (1 + cur / 100) * dur / goal - 1
        new = int(need * 100) + (1 if dur > goal else -1)
        new = max(-12, min(cur - 1, new)) if dur < lo else min(20, max(cur + 1, new))
        if new == cur:
            break
        rate = f"{new:+d}%"
        print(f"  audio {dur:.1f}s is outside {lo:.0f}-{hi or soft_hi or 'any'}s, re-voicing at rate {rate}")
        words, dur = speak(rate)
    # cut right after the last word so the loop back to the hook is tight
    if words:
        dur = min(dur, words[-1]["e"] + 0.25)
    if dur < lo:
        raise RuntimeError(f"video would be {dur:.1f}s, under the {lo:.0f}s minimum; script too short")
    if hi and dur > hi + 2:
        raise RuntimeError(f"40s cut would be {dur:.1f}s, over {hi:.0f}s; script too long (aim for 115-135 words)")
    if asmr and not os.environ.get("FINSHORTS_FAKE_TTS"):
        tts.soften(work)
    if fmt == "whiteboard":
        return render_whiteboard(sc, ch, channel_name, words, dur, work)
    new_script = vid not in read_json(state_dir(channel_name) / "posted.json", {}) and \
        not str(script_path).startswith("previews") and not os.environ.get("REPOST_ID")
    if fmt == "standard" and new_script:
        fmt = "explainer"   # a new script that forgot the format still gets the default style, never the old photos
    if fmt == "newsglobe" and sc.get("beats"):   # the default since 2 Dec 2026 (Kieron: "It looks much better")
        return render_explainer(sc, ch, channel_name, words, dur, work, style="newsglobe")
    if fmt == "newsglobe":
        fmt = "explainer"   # a globe script that forgot its beats still gets a drawn video (auto explainer scenes)
    if fmt == "explainer" or sc.get("scenes"):   # the default style since 2026-11-30 (Kieron: "keep it like this")
        if not sc.get("scenes"):
            from .explainer import auto_scenes
            sc["scenes"] = auto_scenes(sc)
            print(f"  script has no scenes; built {len(sc['scenes'])} from its visuals/data as a fallback")
        return render_explainer(sc, ch, channel_name, words, dur, work)

    # backgrounds: cut on phrase boundaries in the narration; each visual appears when it is mentioned
    seg_min, seg_max = ST.get("seg", PACE_SEG if pace else (SEG_MIN, SEG_MAX))
    xfade = ST.get("xfade", XFADE)
    starts = plan_segments(words, dur, seg_min, seg_max)
    nseg = len(starts)
    queries = sc.get("visuals") or [sc["headline"]]
    # hook test (Kieron, 2026-11-16): a famous face must be on screen from frame one
    if queries and isinstance(queries[0], dict) and queries[0].get("type") not in ("person", "gov"):
        face = next((i for i, v in enumerate(queries) if isinstance(v, dict) and v.get("type") == "person"), None)
        if face is not None:
            queries = [dict(queries[face], at="")] + queries[:face] + queries[face + 1:]
            print(f"  moved face visual '{queries[0].get('q')}' to frame one")
    sd = state_dir(channel_name)
    seen = read_json(sd / "images_used.json", [])
    print(f"[{vid}] {nseg} cuts timed to the narration; fetching images for {len(queries)} visuals…")
    # several famous people (e.g. a summit): frame one + cover show them all together. A real free group photo
    # if one exists, otherwise clearly separate labelled portraits side by side (never a faked meeting photo)
    lineup, lineup_urls, lineup_credits = None, [], []
    if sc.get("lineup"):
        lineup, lineup_urls, lineup_credits = visuals.lineup(sc["lineup"], seen, sc.get("lineup_labels"), accent,
                                                                    files=sc.get("lineup_files"))
        if lineup is not None:
            # hold it past 1s (TikTok's cover frame) instead of the usual fast opening cut
            starts = [0.0] + [s for s in starts[1:] if s >= 1.8]
            nseg = len(starts)
    groups, vis, used_urls, credits = visuals.fetch_groups(queries, nseg, seen + lineup_urls, per_max=6 if pace else 4)
    credits = list(dict.fromkeys(lineup_credits + credits))
    write_json(sd / "images_used.json", (seen + lineup_urls + used_urls)[-3000:])
    prepped = {}

    split = (sc.get("split") or "").lower()
    if not split and fmt == "standard" and not str(script_path).startswith("previews"):
        # every video is split screen now (Kieron 2026-11-25): a script that forgot to ask still gets a game
        from .schedule import split_default
        split = split_default(channel_name) or ""
        if split:
            sc["split"] = split
            print(f"  script has no split game; every video is split screen now, using '{split}'")
    if split:
        from .game import BANNED, GAMES
        if split in BANNED:   # e.g. dominoes (Kieron 2026-11-26): never render it, swap in the rotation's next game
            from .schedule import next_game
            split = next_game(channel_name, exclude=vid)
            sc["split"] = split
            print(f"  that split game is banned; using '{split}' instead")
        if split not in GAMES:
            raise RuntimeError(f"unknown split game '{split}' (have: {', '.join(GAMES)})")
    framed = ch.get("framed", True) and not split   # split screen has its own photo band

    def prep(im, first=False):
        if id(im) not in prepped:
            if im.info.get("logo"):
                out = im.copy()   # logos: no crop, no darkening
            elif split:
                out = band_bg(im, first)   # split screen: fit the photo to the top half, not a 9:16 crop of it
            elif framed and not first and frame_it(im):
                out = framed_bg(im)
            else:
                out = prep_bg(im)
                if first and framed:
                    out = ImageEnhance.Brightness(out).enhance(1.25)   # hook face: brighter than the rest
            if im.info.get("video"):
                out.info["video"] = im.info["video"]
            prepped[id(im)] = out
        return prepped[id(im)]

    if not any(groups):
        print("  no images found, using generated chart backgrounds")
        bgs = [prep_bg(visuals.chart_frame(f"{vid}{k}", accent)) for k in range(nseg)]
        if lineup is not None:
            bgs[0] = prep(lineup)
    else:
        anchors = visual_anchors(vis, words, dur)
        hashes = {}

        def key(im):
            # same picture can come back under different URLs (sizes/mirrors), so compare what it looks like
            if id(im) not in hashes:
                g = np.asarray(im.convert("L").resize((12, 12), Image.BILINEAR), np.float32)
                bits = (g > g.mean()).flatten()
                hashes[id(im)] = next((h for h in hashes.values()
                                       if isinstance(h, np.ndarray) and (h != bits).sum() <= 10), bits)
            h = hashes[id(im)]
            return h.tobytes()

        def uniq(imgs):
            out, ks = [], set()
            for im in imgs:
                if key(im) not in ks:
                    ks.add(key(im))
                    out.append(im)
            return out

        groups = [uniq(g) for g in groups]
        total = len({key(im) for g in groups for im in g})
        spare = []
        if total < nseg:  # top up with generic finance pictures rather than repeating any
            have = {key(im) for g in groups for im in g}
            spare = [im for im in uniq(visuals._generic_pool(nseg - total + 2, seen)) if key(im) not in have]
            print(f"  {total} unique story images for {nseg} cuts, +{len(spare)} generic")
        avail = total + len(spare)
        if avail < nseg:  # fewer pictures than cuts: spread the cuts out evenly so each picture is held longer
            idx = sorted({round(i * (nseg - 1) / max(avail - 1, 1)) for i in range(avail)})
            starts = [starts[i] for i in idx]
            print(f"  only {avail} unique pictures: reduced to {len(starts)} cuts")
        used_keys, keep_starts, bgs = set(), [], []
        for st in starts:
            vi = max([i for i, a in enumerate(anchors) if a <= st + 0.35] or [0])
            # this visual first, then the nearest visuals, then generic spares
            order = [vi] + [j for d in range(1, len(groups)) for j in (vi + d, vi - d) if 0 <= j < len(groups)]
            pick = None
            for j in order:
                pick = next((im for im in groups[j] if key(im) not in used_keys), None)
                if pick is not None:
                    break
            if pick is None:
                pick = next((im for im in spare if key(im) not in used_keys), None)
            if pick is None:
                continue  # no fresh picture left: hold the previous one longer instead of repeating
            used_keys.add(key(pick))
            keep_starts.append(st)
            bgs.append(prep(pick, first=not bgs))
        if not keep_starts or keep_starts[0] != 0.0:
            keep_starts = [0.0] + keep_starts[1:] if keep_starts else [0.0]
        starts = keep_starts
        nseg = len(starts)
        assert len(bgs) == nseg and len({id(b) for b in bgs}) == nseg, "duplicate background image in video"
        if lineup is not None:
            bgs[0] = prep(lineup)
        print("  cuts at: " + ", ".join(f"{x:.1f}" for x in starts))

    # fast pace: a held picture jump-zooms in on a word start near its middle, so the frame changes every ~1s
    reframes = {}
    if pace:
        wstarts = [w["s"] for w in words]
        for i, st in enumerate(starts):
            en = starts[i + 1] if i + 1 < len(starts) else dur
            if en - st < PACE_REFRAME:
                continue
            if bgs[i].info.get("logo") or bgs[i].info.get("video") or (i == 0 and lineup is not None):
                continue
            # one punch-in per ~1.4s held (at most 2), each on a word start, so a scarce-picture video still moves
            n = min(2, round((en - st) / 1.4) - 1)
            n = max(n, 1)
            picks = []
            for k in range(1, n + 1):
                aim = st + (en - st) * k / (n + 1)
                opts = [x for x in wstarts if st + 0.7 <= x <= en - 0.6 and all(abs(x - p) >= 0.8 for p in picks)]
                if opts:
                    picks.append(min(opts, key=lambda x: abs(x - aim)))
            if picks:
                reframes[i] = sorted(picks)

    # layers
    vig = vignette()
    # split-screen experiment (Kieron, 2026-11-25; off unless a script sets "split"): the story plays in the top
    # half, an original generated game in the bottom half finishes on the last word, captions sit on the seam
    game = None
    if split:
        from . import game as gamemod
        ST["cap_y"] = SPLIT_TOP
        game = gamemod.make(split, dur, sum(map(ord, vid)), size=(W, H - SPLIT_TOP), font_path=FONTS / "Inter-Black.otf")
        print(f"  split screen: {split} game, goal reached at {game.t_end:.1f}s of {dur:.1f}s")
    title = title_layer(sc.get("title_card") or sc["headline"])
    badge = None
    if False and sc.get("series"):  # series badge removed at Kieron's request
        bf = font("Black", 34)
        txt = sc["series"].upper()
        bw = text_w(txt, bf) + 44
        badge = Image.new("RGBA", (bw, 62), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.rounded_rectangle([0, 0, bw - 1, 61], 14, fill=accent + (255,))
        bd.text((22 - bf.getbbox(txt)[0], 31), txt, font=bf, fill=(10, 10, 10), anchor="lm")
    chunks = chunk_words(words)
    timeline = []  # (start, end, chunk_idx)
    for ci, c in enumerate(chunks):
        end = chunks[ci + 1][0]["s"] if ci + 1 < len(chunks) else c[-1]["e"] + 0.4
        timeline.append((c[0]["s"], end, ci))
    cap_cache = {}

    callouts, wi = [], 0
    for co in sc.get("callouts", []):
        target = norm(co["at"].split()[0])
        for j in range(wi, len(words)):
            if norm(words[j]["w"]).startswith(target) and target:
                callouts.append((words[j]["s"], words[j]["s"] + 2.6, callout_layer(co["big"], co.get("small", ""), accent)))
                wi = j + 1
                break
        else:
            print(f"  ! callout trigger '{co['at']}' not found in narration")
    # the opening frame doubles as the thumbnail: show the hook callout from frame one
    # opening frame = thumbnail: keep it to the striking photo + the question title, no callout on top of it
    callouts = [c for c in callouts if c[0] >= 3.4]

    cards, wi = [], 0
    for card in sc.get("data", [])[:3]:
        target = norm((card.get("at") or "").split()[0]) if card.get("at") else ""
        for j in range(wi, len(words)):
            if target and norm(words[j]["w"]).startswith(target):
                cards.append((words[j]["s"], words[j]["s"] + (4.2 if card.get("kind") == "stock" else 3.6), card, {}))
                wi = j + 1
                break
        else:
            print(f"  ! data card trigger '{card.get('at')}' not found in narration")
    # quote cards: a public figure's real post, shown on the word where the narration mentions it
    wi = 0
    for q in (sc.get("quotes") or [])[:2]:
        target = norm((q.get("at") or "").split()[0]) if q.get("at") else ""
        for j in range(wi, len(words)):
            if target and norm(words[j]["w"]).startswith(target) and words[j]["s"] >= 3.4:
                av = quotecard.find_avatar(q, groups, vis) if any(groups) else None
                cards.append((words[j]["s"], words[j]["s"] + quotecard.card_seconds(q),
                              dict(q, kind="quote", _avatar=av), {}))
                wi = j + 1
                break
        else:
            print(f"  ! quote trigger '{q.get('at')}' not found in narration (or inside the opening 3.4s)")
    cards.sort(key=lambda c: c[0])
    cards = [(cs, min(ce, cards[i + 1][0]) if i + 1 < len(cards) else ce, cd, cc)
             for i, (cs, ce, cd, cc) in enumerate(cards)]

    # kinetic punch words: a huge full-screen word slammed in for ~0.9s on a key beat (pattern break)
    punches, wi = [], 0
    for pu in sc.get("punch", [])[:3]:
        target = norm((pu.get("at") or "").split()[0]) if pu.get("at") else ""
        for j in range(wi, len(words)):
            if target and norm(words[j]["w"]).startswith(target) and words[j]["s"] >= 3.4:
                lines, f, _ = wrap(str(pu.get("text", "")).upper(), "Black", 230, SAFE_W - 40, 110)
                punches.append((words[j]["s"], words[j]["s"] + 0.9, panel([(ln, f, accent) for ln in lines], alpha=0)))
                wi = j + 1
                break
        else:
            print(f"  ! punch trigger '{pu.get('at')}' not found in narration")
    dim = Image.new("RGBA", (W, H), (0, 0, 0, 150))

    out_mp4 = OUT / f"{vid}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(work)]
    music = sorted((Path(__file__).resolve().parent.parent / "assets" / "music").glob("*.mp3"))
    if asmr:
        # quiet rain/room-tone bed: brown noise, low-passed so it sits under the voice like distant rain
        # plus soft mic taps in some of the sentence pauses
        taps = OUT / f"{vid}_taps.wav"
        asmr_taps(words, dur, taps)
        cmd += ["-f", "lavfi", "-i", f"anoisesrc=d={dur + 1:.2f}:c=brown:r=24000:a=0.5", "-i", str(taps),
                "-filter_complex",
                "[2:a]highpass=f=45,lowpass=f=650,volume=0.16,afade=t=in:d=1.5,"
                f"afade=t=out:st={max(dur - 1.2, 0):.2f}:d=1.2[b];"
                "[3:a]lowpass=f=2500,volume=0.35[t];"
                "[1:a]aresample=24000[v];[v][b][t]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.9[a]",
                "-map", "0:v", "-map", "[a]"]
    elif music:
        m = music[hash(vid) % len(music)]
        cmd += ["-stream_loop", "-1", "-i", str(m), "-filter_complex",
                "[2:a]volume=0.08[m];[1:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
                "-map", "0:v", "-map", "[a]"]
    elif ch.get("sound", True):
        # original music bed + sound effects on the edits (finshorts/sound.py); music ducks under the voice
        mpath, spath = sound.build(vid, dur, OUT, cuts=starts[1:], cards=[c[0] for c in cards],
                                   callouts=[c[0] for c in callouts], punches=[p[0] for p in punches],
                                   game_events=list(game.events) if game is not None else (),
                                   goal=game.t_end if game is not None else None)
        mv = float(ch.get("music_volume", 0.16))
        cmd += ["-i", str(mpath), "-i", str(spath), "-filter_complex",
                f"[1:a]aresample={sound.SR},asplit=2[v][sc];[2:a]volume={mv}[m0];"
                "[m0][sc]sidechaincompress=threshold=0.03:ratio=5:attack=20:release=400[m];"
                "[3:a]volume=0.8[s];[v][m][s]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    nframes = int(dur * FPS)
    print(f"[{vid}] rendering {nframes} frames ({dur:.1f}s)…")
    players = {}  # seg -> VideoBg for segments whose background is a stock clip
    ti = 0
    for fi in range(nframes):
        t = fi / FPS
        # the segment that owns this moment once a crossfade is half way through
        seg = max(0, bisect.bisect_right(starts, t + xfade / 2) - 1)
        since = t - starts[seg]
        # frame one moves: a fast zoom that settles in the first 0.4s, so the opening never looks like a still
        punch = 2.0 * max(0.0, 1 - t / 0.4) ** 2 if (framed or pace) and seg == 0 and lineup is None else 0.0
        zoom_extra = 0.0
        if pace and seg > 0 and not bgs[seg].info.get("logo"):
            punch = max(punch, 1.2 * max(0.0, 1 - since / 0.22) ** 2)   # every cut lands with a quick zoom settle
        hit_ = [x for x in reframes.get(seg, ()) if t >= x]
        if hit_:   # jump-zoom: 1.14x, then 1.26x, each snapping in with a tiny overshoot
            zoom_extra = 0.14 * len(hit_) + 0.07 * max(0.0, 1 - (t - hit_[-1]) / 0.16) ** 2
        frame = None
        if bgs[seg].info.get("video"):
            if seg not in players:
                for k in [k for k in players if k != seg]:
                    players.pop(k).close()
                players[seg] = VideoBg(bgs[seg].info["video"])
            frame = players[seg].next()
        if frame is None:
            frame = kb_frame(bgs[seg], seg_progress(starts, seg, t, dur), 0 if starts[seg] < 5.0 else seg, punch,
                             (0.10 if starts[seg] < 5.0 else 0.06) * (1.5 if pace else 1.0), zoom_extra,
                             SPLIT_CROP + SPLIT_TOP * 0.3 if (game is not None and pace) else None)
        if xfade > 0 and seg > 0 and t < starts[seg] + xfade / 2:  # eased crossfade centred on the cut word
            a = (t - (starts[seg] - xfade / 2)) / xfade
            a = a * a * (3 - 2 * a)
            prev = kb_frame(bgs[seg - 1], seg_progress(starts, seg - 1, t, dur), seg - 1)
            frame = Image.blend(prev, frame, a)
        if game is not None:
            top = frame.crop((0, SPLIT_CROP, W, SPLIT_CROP + SPLIT_TOP))
            frame = Image.new("RGB", (W, H))
            frame.paste(top, (0, 0))
        frame = frame.convert("RGBA")
        frame.alpha_composite(vig)
        d = ImageDraw.Draw(frame)
        d.rectangle([0, 0, int(W * t / dur), ST.get("bar", 12)], fill=accent + (255,))  # progress bar
        if badge is not None:
            frame.alpha_composite(badge, (W - badge.width - 50, 30))

        punch_on = next(((ps, lay) for ps, pe, lay in punches if ps <= t < pe), None)
        if punch_on:
            ps, lay = punch_on
            q = min(1.0, (t - ps) / 0.12)
            k = 1.35 - 0.35 * (1 - (1 - q) ** 3)
            l2 = lay if k <= 1.0 else lay.resize((int(lay.width * k), int(lay.height * k)))
            frame.alpha_composite(dim)
            frame.alpha_composite(l2, ((W - l2.width) // 2, max(260, ST.get("cap_y", CAP_Y) - 170 - l2.height)))
        card_on = None
        for cs, ce, card, cache_ in ([] if punch_on else cards):
            if cs <= t < ce:
                card_on = (cs, card, cache_)
                break
        if card_on:
            cs, card, cache_ = card_on
            if card.get("kind") == "quote":
                nst = 40  # words finish appearing half way through, so only the first 21 frames differ
                step = min(nst // 2, int((t - cs) / quotecard.card_seconds(card) * nst))
            else:
                nst = 25 if card.get("kind") == "stock" else 10
                step = min(nst, int((t - cs) / 0.06))
            if step not in cache_:
                cache_[step] = (quotecard.quote_card(card, card.get("_avatar"), step / nst, font, wrap, text_w,
                                                     SAFE_W, max(600, ST.get("cap_y", CAP_Y) - 300))
                                if card.get("kind") == "quote" else data_card(card, accent, step / nst))
            lay = cache_[step]
            top = max(170, min(300, ST.get("cap_y", CAP_Y) - 130 - lay.height))
            frame.alpha_composite(lay, ((W - lay.width) // 2, top))
        if t < 3.4 and not card_on:
            # fast pace: the question slams in (starts 25% big and snaps down in 0.15s) instead of just sitting there
            k = 1.0 + 0.25 * max(0.0, 1 - t / 0.15) ** 2 if pace else 1.0
            lay = title if k <= 1.0 else title.resize((int(title.width * k), int(title.height * k)))
            # split screen + fast pace: the question sits low in the photo band, just above the captions, so it no
            # longer covers the famous face's eyes in the hook (it used to sit at y=230, right across them)
            ty = SPLIT_TOP - 120 - title.height if (pace and game is not None) else 230
            frame.alpha_composite(lay, ((W - lay.width) // 2, ty - (lay.height - title.height) // 2))
        for s, e, lay in ([] if card_on else callouts):
            if s <= t < e:
                q = 1.0 if s == 0 else min(1, (t - s) / 0.15)
                sc_ = 0.7 + 0.3 * (1 - (1 - q) ** 3)
                l2 = lay if q >= 1 else lay.resize((max(1, int(lay.width * sc_)), max(1, int(lay.height * sc_))))
                y0 = min(600, ST.get("cap_y", CAP_Y) - 110 - lay.height) if t >= 3.4 else 230 + title.height + 36
                frame.alpha_composite(l2, ((W - l2.width) // 2, y0 + (lay.height - l2.height) // 2))
                break

        if game is not None:
            frame.alpha_composite(game.frame(t), (0, SPLIT_TOP))
        while ti < len(timeline) - 1 and t >= timeline[ti][1]:
            ti += 1
        s, e, ci = timeline[ti]
        if s <= t < e:
            c = chunks[ci]
            active = 0
            for j, w in enumerate(c):
                if t >= w["s"]:
                    active = j
            key = (ci, active)
            if key not in cap_cache:
                cap_cache.clear() if len(cap_cache) > 8 else None
                cap_cache[key] = caption_layer(c, active, accent)
            lay = cap_cache[key]
            age = t - c[0]["s"]
            if pace and age < 0.12:
                # fast pace: each caption chunk pops in (small -> slight overshoot -> settle) instead of appearing flat
                q = age / 0.12
                k = 0.72 + 0.28 * (1 + 2.2 * (q - 1) ** 3 + 1.2 * (q - 1) ** 2)
                lay = lay.resize((max(1, int(lay.width * k)), max(1, int(lay.height * k))))
                frame.alpha_composite(lay, ((W - lay.width) // 2, ST.get("cap_y", CAP_Y) - lay.height // 2))
            else:
                frame.alpha_composite(lay, (0, ST.get("cap_y", CAP_Y) - lay.height // 2))

        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    work.unlink(missing_ok=True)
    for tmp in ("_taps", "_music", "_sfx"):
        (OUT / f"{vid}{tmp}.wav").unlink(missing_ok=True)
    # cover / thumbnail: the striking opening photo (face/logo) with the question big, no captions over it.
    # YouTube gets this as a custom thumbnail; TikTok's cover is the frame at 1s, which shows the same photo + question.
    try:
        cov = kb_frame(bgs[0], 0.3, 0).convert("RGBA")
        if game is not None:   # split screen: the cover shows both halves, like the video's first second
            top = cov.crop((0, SPLIT_CROP, W, SPLIT_CROP + SPLIT_TOP))
            cov = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            cov.alpha_composite(top)
            cov.alpha_composite(game.frame(min(8.0, game.t_end * 0.25)), (0, SPLIT_TOP))
        cov.alpha_composite(vig)
        lines, f, _ = wrap((sc.get("cover_text") or sc.get("title_card") or sc["headline"]).upper(), "Black", 104,
                           SAFE_W - 40, 64)
        big = panel([(ln, f, (255, 255, 255)) for ln in lines], pad=40, alpha=200)
        # lower third keeps the face clear; a line-up puts it just under the portrait panels
        cov.alpha_composite(big, ((W - big.width) // 2, SPLIT_TOP - big.height - 40 if game is not None else
                                  1100 if lineup is not None else H - big.height - 380))
        cov.convert("RGB").save(OUT / f"{vid}_cover.jpg", quality=92)
    except Exception as e:
        print(f"  ! custom cover failed ({e}); using the 1s frame")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.0", "-i", str(out_mp4), "-frames:v", "1", "-q:v", "2",
                        str(OUT / f"{vid}_cover.jpg")], check=False)
    # small contact sheet committed to the repo so runs can be eyeballed without downloading the MP4
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out_mp4), "-vf",
                    f"fps={8 / dur:.4f},scale=200:-1,tile=8x1", "-frames:v", "1", "-q:v", "4",
                    str(OUT / f"{vid}_preview.jpg")], check=False)

    finish(sc, ch, channel_name, dur, credits, fmt)
    print(f"[{vid}] done -> {out_mp4}")
    return out_mp4


def finish(sc, ch, channel_name, dur, credits, fmt):
    """Write out/<id>.json (upload metadata) and mark the story used."""
    vid = sc["id"]
    sd = state_dir(channel_name)
    story = [h.lstrip("#").lower().replace(" ", "") for h in sc.get("hashtags", [])]
    base = ch.get("hashtags_base", [])
    tags = list(dict.fromkeys(story[:8] + base))[:12]   # YouTube ignores all tags past 15
    title = (sc.get("yt_title") or sc.get("title_card") or sc["headline"]).strip()
    meta = {
        "id": vid, "channel": channel_name, "source": sc.get("source"), "headline": sc["headline"],
        "url": sc.get("url"), "title_card": sc.get("title_card"), "duration": round(dur, 1),
        "caption": sc.get("caption", ""), "hashtags": tags,
        # TikTok: exactly 5 hashtags (Kieron 2026-11-17): the 4 most specific story tags + the niche tag
        "caption_full": (sc.get("caption", "") + " " + " ".join(
            "#" + h for h in list(dict.fromkeys(story[:4] + ["finance"] + story[4:]))[:5])).strip(),
        "youtube_title": re.sub(r"\s*#\w+", "", title).strip()[:100],   # no hashtags in titles; #shorts goes in the description
        "description": sc.get("description") or sc.get("caption", ""),
        "credits": credits,
        "hook_type": sc.get("hook_type"), "style": ST.get("name"), "format": fmt,
        "length": sc.get("length"), "own_voice": ownvoice.has(vid), "split": sc.get("split"),
    }
    write_json(OUT / f"{vid}.json", meta)
    used = read_json(sd / "used.json", [])
    if vid not in {u["id"] if isinstance(u, dict) else u for u in used}:
        used.append({"id": vid, "headline": sc["headline"], "rendered": True})
        write_json(sd / "used.json", used)


def render_whiteboard(sc, ch, channel_name, words, dur, work):
    """Whiteboard style: every frame drawn live by whiteboard.Board (no photo backgrounds)."""
    from . import whiteboard
    vid = sc["id"]
    print(f"[{vid}] whiteboard: planning the board…")
    board, credits = whiteboard.build(sc, words, dur)
    print(f"[{vid}] {len(board.scenes)} board scenes at: " + ", ".join(f"{s:.1f}" for s, _ in board.scenes))
    out_mp4 = OUT / f"{vid}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(work)]
    music = sorted((Path(__file__).resolve().parent.parent / "assets" / "music").glob("*.mp3"))
    if music:
        m = music[hash(vid) % len(music)]
        cmd += ["-stream_loop", "-1", "-i", str(m), "-filter_complex",
                "[2:a]volume=0.08[m];[1:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-tune", "animation",
            "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(dur * FPS)
    print(f"[{vid}] rendering {nframes} frames ({dur:.1f}s)…")
    for fi in range(nframes):
        proc.stdin.write(board.frame(fi / FPS).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    work.unlink(missing_ok=True)
    board.cover().save(OUT / f"{vid}_cover.jpg", quality=92)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out_mp4), "-vf",
                    f"fps={8 / dur:.4f},scale=200:-1,tile=8x1", "-frames:v", "1", "-q:v", "4",
                    str(OUT / f"{vid}_preview.jpg")], check=False)
    global ST
    ST = {"name": "whiteboard"}
    finish(sc, ch, channel_name, dur, credits, "whiteboard")
    print(f"[{vid}] done -> {out_mp4}")
    return out_mp4


def render_explainer(sc, ch, channel_name, words, dur, work, style="explainer"):
    """Explainer animation: every frame drawn by explainer.Explainer (motion graphics + real face photos),
    full screen (no split game), original music bed + sound effects on the scene cuts and stamps."""
    import importlib
    mod = importlib.import_module(f".{style}", __package__)
    vid = sc["id"]
    print(f"[{vid}] {style}: building scenes…")
    ex, credits = mod.build(sc, words, dur, fetch=not os.environ.get("FINSHORTS_NO_FETCH"))
    parts = getattr(ex, "scenes", None) or getattr(ex, "beats", [])
    print(f"[{vid}] {len(parts)} scenes at: " + ", ".join(f"{s.start:.1f}" for s in parts))
    out_mp4 = OUT / f"{vid}.mp4"
    cuts, pops, hits = ex.events()
    scenes, cards = ex.soundtrack() if hasattr(ex, "soundtrack") else ([("newsroom", 0.0, dur)], [])
    print(f"[{vid}] background sound: " + ", ".join(f"{name} {s:.0f}-{e:.0f}s" for name, s, e in scenes))
    mpath, spath = sound.build_scored(vid, dur, OUT, work, scenes, cards=cards, callouts=pops, punches=hits,
                                      level=float(ch.get("background_level", 0)))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(work), "-i", str(mpath), "-i", str(spath), "-filter_complex",
           f"[1:a]aresample={sound.SR}[v];"
           "[3:a]volume=0.8[s];[v][2:a][s]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[a]",
           "-map", "0:v", "-map", "[a]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-tune", "animation",
           "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(dur * FPS)
    print(f"[{vid}] rendering {nframes} frames ({dur:.1f}s)…")
    for fi in range(nframes):
        proc.stdin.write(ex.frame(fi / FPS).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    for p in (work, mpath, spath):
        p.unlink(missing_ok=True)
    ex.cover().save(OUT / f"{vid}_cover.jpg", quality=92)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out_mp4), "-vf",
                    f"fps={8 / dur:.4f},scale=200:-1,tile=8x1", "-frames:v", "1", "-q:v", "4",
                    str(OUT / f"{vid}_preview.jpg")], check=False)
    global ST
    ST = {"name": style}
    finish(sc, ch, channel_name, dur, credits, style)
    print(f"[{vid}] done -> {out_mp4}")
    return out_mp4
