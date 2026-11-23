"""Quote cards: a real post or statement from a public figure, drawn as our own clean social-post card
(avatar, name, handle, platform badge, the exact words). Built from scratch rather than screenshotting a news
site, so no outlet's page, photo or branding is ever reposted. Text must be quoted exactly as a source reports it
(check.py verifies it against the candidate's headline/summary)."""
import re

from PIL import Image, ImageDraw

from .config import QUOTE_PLATFORMS

INK, GREY, CARD = (15, 20, 25), (83, 100, 113), (255, 255, 255)


def card_seconds(q):
    """How long the card stays up: long enough to read the quote, 3.6s to 7s."""
    return max(3.6, min(7.0, 1.6 + 0.32 * len(str(q.get("text", "")).split())))


def _surname(name):
    parts = re.findall(r"[a-z]+", (name or "").lower())
    return parts[-1] if parts else ""


def find_avatar(q, groups, vis):
    """The person's own photo from this video's visuals (a person/gov visual naming them), never a generic image."""
    sn = _surname(q.get("name"))
    if not sn:
        return None
    for g, v in zip(groups, vis):
        if v.get("type") in ("person", "gov") and sn in v.get("q", "").lower():
            for im in g:
                if not (im.info.get("logo") or im.info.get("video") or im.info.get("generic")):
                    return im
    return None


def _circle(img, d):
    w, h = img.size
    s = min(w, int(h * 0.8))
    x, y = (w - s) // 2, int(min(h * 0.03, h - s))  # head-and-shoulders: keep the top of the picture
    face = img.convert("RGB").crop((x, y, x + s, y + s)).resize((d, d), Image.LANCZOS)
    mask = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, d * 4 - 1, d * 4 - 1], fill=255)
    out = face.convert("RGBA")
    out.putalpha(mask.resize((d, d), Image.LANCZOS))
    return out


def _initials(name, d, col, font):
    im = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.ellipse([0, 0, d - 1, d - 1], fill=col + (255,))
    ini = "".join(p[0] for p in (name or "?").split()[:2]).upper()
    dr.text((d / 2, d / 2), ini, font=font("Black", int(d * 0.4)), fill=(255, 255, 255), anchor="mm")
    return im


def _badge(platform, d, font):
    label, col, letter = QUOTE_PLATFORMS.get(platform, QUOTE_PLATFORMS["statement"])
    im = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([0, 0, d - 1, d - 1], int(d * 0.26), fill=col + (255,))
    if platform == "x":  # two crossed strokes rather than a letter
        p = d * 0.27
        dr.line([(p, p), (d - p, d - p)], fill=(255, 255, 255), width=max(3, d // 9))
        dr.line([(d - p, p), (p, d - p)], fill=(255, 255, 255), width=max(3, d // 14))
    else:
        dr.text((d / 2, d / 2 + (d * 0.12 if letter == "“" else 0)), letter,
                font=font("Black", int(d * (0.62 if len(letter) == 1 else 0.44))), fill=(255, 255, 255), anchor="mm")
    return im, label


def quote_card(q, avatar, prog, font, wrap, text_w, width=920, max_h=760):
    """RGBA card. prog 0..1: the card pops in, then the quote's words appear in order (as if being typed)."""
    pad, av = 44, 128
    name = str(q.get("name") or "")
    handle = str(q.get("handle") or "")
    platform = q.get("platform") or "statement"
    text = str(q.get("text") or "").strip()
    if platform != "statement":
        text = text.strip("\"“”")
    else:
        text = "“" + text.strip("\"“”") + "”"
    inner = width - pad * 2
    size = 64
    while True:  # shrink the quote until the whole card fits above the captions
        lines, f, size = wrap(text, "ExtraBold", size, inner, 34)
        lh = int(size * 1.28)
        h = pad + av + 34 + lh * len(lines) + 30 + 44 + pad
        if h <= max_h or size <= 34:
            break
        size -= 4
    im = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, width - 1, h - 1], 34, fill=CARD + (248,))
    pic = _circle(avatar, av) if avatar is not None else _initials(name, av, QUOTE_PLATFORMS.get(
        platform, QUOTE_PLATFORMS["statement"])[1], font)
    im.alpha_composite(pic, (pad, pad))
    bd, label = _badge(platform, 70, font)
    im.alpha_composite(bd, (width - pad - 70, pad + (av - 70) // 2))
    fn, fh = font("Black", 50), font("SemiBold", 38)
    nx = pad + av + 26
    name_max = width - pad - 70 - 20 - nx
    nm = name
    while text_w(nm, fn) > name_max and len(nm) > 3:
        nm = nm.rstrip("…")[:-1].rstrip() + "…"
    d.text((nx, pad + 14), nm, font=fn, fill=INK)
    sub = handle if handle else ("Statement" if platform == "statement" else "")
    if sub:
        d.text((nx, pad + 76), sub, font=fh, fill=GREY)
    # the words appear in order over the first ~half of the card's time
    total = sum(len(ln.split()) for ln in lines)
    shown = total if prog >= 0.5 else max(1, int(total * prog / 0.5 + 0.999))
    y = pad + av + 34
    k = 0
    for ln in lines:
        ws = ln.split()
        vis = ws[:max(0, shown - k)]
        k += len(ws)
        if vis:
            d.text((pad, y), " ".join(vis), font=f, fill=INK)
        y += lh
    d.line([(pad, y + 14), (width - pad, y + 14)], fill=(225, 230, 235), width=2)
    foot = f"Posted on {label}" if platform != "statement" else "Public statement"
    d.text((pad, y + 30), foot, font=font("SemiBold", 34), fill=GREY)
    if prog < 0.12:  # quick pop in
        e = prog / 0.12
        s = 0.86 + 0.14 * (1 - (1 - e) ** 3)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
    return im
