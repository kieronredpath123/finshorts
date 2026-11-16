"""Render a script JSON into a 1080x1920 MP4: rotating Ken Burns backgrounds,
word-by-word captions that are measured to fit the screen, title card, callouts."""
import bisect
import json
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from . import tts, visuals
from .config import FONTS, FPS, H, OUT, W, channel, read_json, state_dir, write_json

SAFE_W = 920            # caption max width (TikTok's right rail eats ~140px)
CAP_Y = 1130            # caption centre line
CAP_SIZE = 92
SEG_MIN, SEG_MAX = 1.8, 3.4   # seconds per background image, cut on phrase boundaries
XFADE = 0.0                   # hard cut on the word (Kieron prefers a static switch, no fade/sway)
MIN_DUR = 61.0         # TikTok Creator Rewards needs videos over 60s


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
    return panel([(ln, f, (255, 255, 255)) for ln in lines])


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
    texts = [re.sub(r"[.,;:!?\"]+$", "", w["w"]).upper() for w in ws]
    size = CAP_SIZE
    while True:
        fn, fa = font("Black", size), font("Black", int(size * 1.12))
        space = text_w(" ", fn) or 22
        widths = [text_w(t, fa if i == active else fn, 5) for i, t in enumerate(texts)]
        total = sum(widths) + space * (len(texts) - 1)
        if total <= SAFE_W or size < 48:
            break
        size -= 4
    hgt = int(size * 1.6)
    im = Image.new("RGBA", (W, hgt), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = (W - total) / 2
    base = hgt * 0.72
    for i, t in enumerate(texts):
        f = fa if i == active else fn
        fill = accent if i == active else (255, 255, 255)
        d.text((x - f.getbbox(t, stroke_width=5)[0], base), t, font=f, fill=fill, anchor="ls",
               stroke_width=5, stroke_fill=(0, 0, 0))
        x += widths[i] + space
    return im


# ---------- background ----------

def prep_bg(img):
    """Cover-crop to 1.18x frame size and darken for caption contrast."""
    tw, th = int(W * 1.18), int(H * 1.18)
    s = max(tw / img.width, th / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((l, t, l + tw, t + th))
    img = ImageEnhance.Brightness(img).enhance(0.62)
    return ImageEnhance.Contrast(img).enhance(1.08)


def kb_frame(img, p, mode, punch=0.0):
    """Ken Burns crop. p in [0,1]; punch adds a quick zoom-in settle right after a cut."""
    tw, th = img.size
    z = 1.0 + 0.06 * (p if mode % 2 == 0 else 1 - p) + 0.07 * punch
    cw, ch = int(tw / z), int(th / z)
    pan = 0.0  # no sideways drift
    cx = (tw - cw) / 2 + pan
    cy = (th - ch) / 2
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

def plan_segments(words, dur):
    """Background cut times: the start of a word that follows punctuation (a natural pause),
    kept between SEG_MIN and SEG_MAX apart; long stretches are split on the nearest word start."""
    pauses = [words[i]["s"] for i in range(1, len(words)) if re.search(r"[.!?;:,]$", words[i - 1]["w"])]
    word_starts = [w["s"] for w in words]
    cuts = [0.0]
    for t in pauses + [dur]:
        while t - cuts[-1] > SEG_MAX:
            gap = t - cuts[-1]
            target = cuts[-1] + gap / math.ceil(gap / SEG_MAX)
            opts = [s for s in word_starts if cuts[-1] + SEG_MIN <= s <= t - SEG_MIN * 0.6]
            cuts.append(min(opts, key=lambda s: abs(s - target)) if opts else target)
        if t < dur and t - cuts[-1] >= SEG_MIN:
            cuts.append(t)
    if len(cuts) > 1 and dur - cuts[-1] < 1.6:
        cuts.pop()
    return cuts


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
    accent = hex2rgb(ch.get("accent", "#FFC400"))
    sc = json.loads(Path(script_path).read_text())
    vid = sc["id"]
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / f"{vid}.mp3"
    print(f"[{vid}] tts…")
    rate = ch.get("rate", "+0%")
    words = tts.synthesize(sc["script"], ch["voice"], rate, work)
    dur = min(tts.duration(work) + 0.4, words[-1]["e"] + 0.25) if words else tts.duration(work) + 0.4
    if dur < MIN_DUR:
        # slow the voice just enough to clear 60s (TikTok Creator Rewards minimum), at most to -12%
        cur = int(rate.rstrip("%"))
        need = (1 + cur / 100) * dur / (MIN_DUR + 0.8) - 1
        new = max(-12, min(cur - 1, int(need * 100) - 1))
        rate = f"{new:+d}%"
        print(f"  audio {dur:.1f}s is under {MIN_DUR}s, re-voicing at rate {rate}")
        words = tts.synthesize(sc["script"], ch["voice"], rate, work)
        dur = tts.duration(work) + 0.4
    # cut right after the last word so the loop back to the hook is tight
    if words:
        dur = min(dur, words[-1]["e"] + 0.25)
    if dur < MIN_DUR:
        raise RuntimeError(f"video would be {dur:.1f}s, under the {MIN_DUR}s minimum; script too short")

    # backgrounds: cut on phrase boundaries in the narration; each visual appears when it is mentioned
    starts = plan_segments(words, dur)
    nseg = len(starts)
    queries = sc.get("visuals") or [sc["headline"]]
    sd = state_dir(channel_name)
    seen = read_json(sd / "images_used.json", [])
    print(f"[{vid}] {nseg} cuts timed to the narration; fetching images for {len(queries)} visuals…")
    groups, vis, used_urls, credits = visuals.fetch_groups(queries, nseg, seen)
    write_json(sd / "images_used.json", (seen + used_urls)[-3000:])
    prepped = {}

    def prep(im):
        if id(im) not in prepped:
            prepped[id(im)] = prep_bg(im)
        return prepped[id(im)]

    if not any(groups):
        print("  no images found, using generated chart backgrounds")
        bgs = [prep_bg(visuals.chart_frame(f"{vid}{k}", accent)) for k in range(nseg)]
    else:
        anchors = visual_anchors(vis, words, dur)
        key = lambda im: im.info.get("src") or id(im)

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
            bgs.append(prep(pick))
        if not keep_starts or keep_starts[0] != 0.0:
            keep_starts = [0.0] + keep_starts[1:] if keep_starts else [0.0]
        starts = keep_starts
        nseg = len(starts)
        assert len(bgs) == nseg and len({id(b) for b in bgs}) == nseg, "duplicate background image in video"
        print("  cuts at: " + ", ".join(f"{x:.1f}" for x in starts))

    # layers
    vig = vignette()
    title = title_layer(sc.get("title_card") or sc["headline"])
    src = font("SemiBold", 34)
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
    if callouts and callouts[0][0] < 3.0:
        s0, e0, l0 = callouts[0]
        callouts[0] = (0.0, max(e0, 3.4), l0)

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
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    nframes = int(dur * FPS)
    print(f"[{vid}] rendering {nframes} frames ({dur:.1f}s)…")
    ti = 0
    for fi in range(nframes):
        t = fi / FPS
        # the segment that owns this moment once a crossfade is half way through
        seg = max(0, bisect.bisect_right(starts, t + XFADE / 2) - 1)
        since = t - starts[seg]
        punch = 0.0
        frame = kb_frame(bgs[seg], seg_progress(starts, seg, t, dur), seg, punch)
        if XFADE > 0 and seg > 0 and t < starts[seg] + XFADE / 2:  # eased crossfade centred on the cut word
            a = (t - (starts[seg] - XFADE / 2)) / XFADE
            a = a * a * (3 - 2 * a)
            prev = kb_frame(bgs[seg - 1], seg_progress(starts, seg - 1, t, dur), seg - 1)
            frame = Image.blend(prev, frame, a)
        frame = frame.convert("RGBA")
        frame.alpha_composite(vig)
        d = ImageDraw.Draw(frame)
        d.rectangle([0, 0, int(W * t / dur), 12], fill=accent + (255,))  # progress bar
        d.text((60, 40), f"via {sc.get('source', '')}".upper(), font=src, fill=(255, 255, 255, 200))
        if badge is not None:
            frame.alpha_composite(badge, (W - badge.width - 50, 30))

        if t < 3.4:
            pop = 1.0
            lay = title if pop >= 1 else title.resize((max(1, int(title.width * (0.85 + 0.15 * pop))),
                                                       max(1, int(title.height * (0.85 + 0.15 * pop)))))
            frame.alpha_composite(lay, ((W - lay.width) // 2, 230 - (lay.height - title.height) // 2))
        for s, e, lay in callouts:
            if s <= t < e:
                q = 1.0 if s == 0 else min(1, (t - s) / 0.15)
                sc_ = 0.7 + 0.3 * (1 - (1 - q) ** 3)
                l2 = lay if q >= 1 else lay.resize((max(1, int(lay.width * sc_)), max(1, int(lay.height * sc_))))
                y0 = 600 if t >= 3.4 else 230 + title.height + 36
                frame.alpha_composite(l2, ((W - l2.width) // 2, y0 + (lay.height - l2.height) // 2))
                break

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
            frame.alpha_composite(lay, (0, CAP_Y - lay.height // 2))

        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    work.unlink(missing_ok=True)
    # cover / thumbnail = the frame at 1s (title card + hook number), used for TikTok cover and YouTube thumbnail
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.0", "-i", str(out_mp4), "-frames:v", "1", "-q:v", "2",
                    str(OUT / f"{vid}_cover.jpg")], check=False)
    # small contact sheet committed to the repo so runs can be eyeballed without downloading the MP4
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out_mp4), "-vf",
                    f"fps={8 / dur:.4f},scale=200:-1,tile=8x1", "-frames:v", "1", "-q:v", "4",
                    str(OUT / f"{vid}_preview.jpg")], check=False)

    story = [h.lstrip("#").lower().replace(" ", "") for h in sc.get("hashtags", [])]
    base = ch.get("hashtags_base", [])
    tags = list(dict.fromkeys(story[:5] + base))[:8]
    title = (sc.get("yt_title") or sc.get("title_card") or sc["headline"]).strip()
    meta = {
        "id": vid, "channel": channel_name, "source": sc.get("source"), "headline": sc["headline"],
        "url": sc.get("url"), "title_card": sc.get("title_card"), "duration": round(dur, 1),
        "caption": sc.get("caption", ""), "hashtags": tags,
        "caption_full": (sc.get("caption", "") + " " + " ".join("#" + h for h in tags)).strip(),
        "youtube_title": re.sub(r"\s*#\w+", "", title).strip()[:100],   # no hashtags in titles; #shorts goes in the description
        "description": sc.get("description") or sc.get("caption", ""),
        "credits": credits,
    }
    write_json(OUT / f"{vid}.json", meta)
    used = read_json(sd / "used.json", [])
    if vid not in {u["id"] if isinstance(u, dict) else u for u in used}:
        used.append({"id": vid, "headline": sc["headline"], "rendered": True})
        write_json(sd / "used.json", used)
    print(f"[{vid}] done -> {out_mp4}")
    return out_mp4
