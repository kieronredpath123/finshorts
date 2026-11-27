"""Shared cartoon kit for the split-screen games in arcade1.py / arcade2.py / arcade3.py (Kieron 2026-11-26:
"minimum 50 games which keep people hooked").

Everything is drawn in code at 2x (playful.S) and reduced, so edges stay smooth. Faces, clouds, stars, hearts and
springy easing live here so every game shares one look: soft gradients, chunky rounded shapes, googly eyes.
Nothing is traced or copied from an existing game."""
import bisect
import math
import random

from PIL import Image, ImageDraw

from .game import schedule
from .playful import A, E, Hi, L, P, RR, S, _hsv, _lerp, _mix, _smooth, coin, gradient, sparkle  # noqa: F401

INK = (34, 28, 52, 255)
WHITE = (255, 255, 255, 255)
BLUSH = (255, 110, 150)


def back_out(u, k=1.70158):
    """Ease that overshoots a little, then settles (things that pop into place)."""
    u = min(1.0, max(0.0, u)) - 1
    return u * u * ((k + 1) * u + k) + 1


def spring(age, amp=1.0, freq=18.0, damp=7.0):
    """Damped wobble after a hit: 0 at rest."""
    if age < 0:
        return 0.0
    return amp * math.exp(-age * damp) * math.cos(age * freq)


def hop(age, h=1.0, dur=0.35):
    """One parabolic hop (0..h..0) lasting dur."""
    if not 0 <= age < dur:
        return 0.0
    u = age / dur
    return h * 4 * u * (1 - u)


def blink_times(rng, dur, lo=2.0, hi=4.5):
    out = [rng.uniform(0.8, 3.0)]
    while out[-1] < dur + 5:
        out.append(out[-1] + rng.uniform(lo, hi))
    return out


def blinking(t, times, length=0.13):
    i = bisect.bisect_right(times, t) - 1
    return i >= 0 and t - times[i] < length


def face(d, x, y, s=1.0, look=(0.0, 0.0), blink=False, mood="smile", blush=True, eye_gap=1.0, ink=INK):
    """A googly cartoon face centred on (x, y). s = scale (1.0 = eyes ~ 22px). mood: smile, grin, open, o, sleep,
    star, wow, flat. look = (-1..1, -1..1) pupil direction."""
    gx = 24 * s * eye_gap
    ey = y - 8 * s
    for sx in (-1, 1):
        ex = x + sx * gx
        if mood == "sleep" or blink:
            A(d, ex, ey + 2 * s, 11 * s, 8 * s, 200 if mood == "sleep" else 15, 340 if mood == "sleep" else 165,
              ink, max(2.5, 4 * s))
        elif mood == "star":
            pts = []
            for i in range(10):
                r = (13 if i % 2 == 0 else 5.5) * s
                a = -math.pi / 2 + i * math.pi / 5
                pts.append((ex + r * math.cos(a), ey + r * math.sin(a)))
            P(d, pts, fill=(255, 205, 40, 255))
        elif mood == "happy":
            A(d, ex, ey + 4 * s, 11 * s, 9 * s, 200, 340, ink, max(2.5, 4.5 * s))
        else:
            big = 1.18 if mood == "wow" else 1.0
            E(d, ex, ey, 13 * s * big, 15 * s * big, fill=WHITE, outline=ink, width=max(1.5, 2.5 * s))
            px, py = ex + look[0] * 5 * s, ey + look[1] * 6 * s
            E(d, px, py, 7 * s, 8 * s, fill=ink)
            E(d, px - 2.5 * s, py - 3 * s, 2.6 * s, fill=WHITE)
    if blush:
        for sx in (-1, 1):
            E(d, x + sx * (gx + 12 * s), y + 10 * s, 9 * s, 5 * s, fill=BLUSH + (150,))
    my = y + 12 * s
    if mood in ("grin", "star", "happy"):
        d.chord([(x - 15 * s) * S, (my - 9 * s) * S, (x + 15 * s) * S, (my + 13 * s) * S], 0, 180, fill=ink)
        d.chord([(x - 8 * s) * S, (my + 1 * s) * S, (x + 8 * s) * S, (my + 12 * s) * S], 0, 180,
                fill=(255, 110, 130, 255))
    elif mood in ("open", "wow"):
        E(d, x, my + 2 * s, 8 * s, 9 * s, fill=ink)
        E(d, x, my + 6 * s, 5 * s, 3.5 * s, fill=(255, 110, 130, 255))
    elif mood == "o":
        E(d, x, my + 1 * s, 5 * s, 6 * s, fill=ink)
    elif mood == "flat":
        L(d, [(x - 8 * s, my), (x + 8 * s, my)], ink, max(2.5, 3.5 * s))
    elif mood == "sleep":
        A(d, x, my - 2 * s, 7 * s, 5 * s, 20, 160, ink, max(2.5, 3.5 * s))
    else:
        A(d, x, my - 4 * s, 11 * s, 8 * s, 20, 160, ink, max(2.5, 4 * s))


def cloud(d, x, y, s=1.0, a=235, shade=True):
    parts = ((-60, 10, 38), (-20, -12, 52), (30, -4, 46), (70, 12, 34), (0, 18, 40))
    if shade:
        for ox, oy, r in parts:
            E(d, x + ox * s, y + (oy + 8) * s, r * s, fill=(170, 190, 225, int(a * 0.5)))
    for ox, oy, r in parts:
        E(d, x + ox * s, y + oy * s, r * s, fill=(255, 255, 255, a))


def star(d, x, y, r, col, rot=0.0, inner=0.45):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * inner
        a = -math.pi / 2 + rot + i * math.pi / 5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    P(d, pts, fill=col)


def heart(d, x, y, r, col):
    E(d, x - r * 0.5, y - r * 0.2, r * 0.55, fill=col)
    E(d, x + r * 0.5, y - r * 0.2, r * 0.55, fill=col)
    P(d, [(x - r * 1.02, y - 0.05 * r), (x + r * 1.02, y - 0.05 * r), (x, y + r * 0.95)], fill=col)


def hills(d, w, base, amp, col, phase=0.0, waves=2.0, bottom=900):
    pts = [(0, bottom)]
    for i in range(41):
        x = w * i / 40
        pts.append((x, base - amp * (0.5 + 0.5 * math.sin(phase + waves * 2 * math.pi * i / 40))))
    pts.append((w, bottom))
    P(d, pts, fill=col)


def drop_shadow(d, x, y, rx, ry=None, a=70):
    E(d, x, y, rx, ry or rx * 0.18, fill=(0, 0, 0, a))


def confetti(d, x, y, age, seed, n=40, spread=600, cols=None, sc=S):
    """Spinning paper confetti bursting from (x, y). sc = canvas scale (S on 2x canvases, 1 on the final image)."""
    prng = random.Random(seed)
    for _ in range(n):
        ang = prng.uniform(-math.pi, 0)
        sp = prng.uniform(0.3, 1.0) * spread
        px = x + math.cos(ang) * sp * age
        py = y + math.sin(ang) * sp * age + 900 * age * age
        col = cols[prng.randrange(len(cols))] if cols else _hsv(prng.random(), 0.65, 1.0)
        s = prng.uniform(5, 10)
        rot = prng.random() * 6 + age * prng.uniform(4, 12)
        c, sn = math.cos(rot), math.sin(rot) * 0.5
        pts = [(px + c * s - sn * s, py + sn * s + c * s * 0.5), (px - c * s - sn * s, py - sn * s + c * s * 0.5),
               (px - c * s + sn * s, py - sn * s - c * s * 0.5), (px + c * s + sn * s, py + sn * s - c * s * 0.5)]
        d.polygon([(a * sc, b * sc) for a, b in pts], fill=col + (255,))


class Toon(Hi):
    """Base for the new games: n hits planned backwards so the last one lands on t_end."""

    def plan(self, n, t0=1.2, slow=0.45):
        self.n = n
        self.times = schedule(n, t0, self.t_end, slow)
        self.events = list(self.times)
        self.blinks = blink_times(self.rng, self.dur)

    def k(self, t):
        """How many hits have happened by time t."""
        return bisect.bisect_right(self.times, t)

    def age(self, t):
        """Seconds since the last hit (large before the first)."""
        k = self.k(t)
        return t - self.times[k - 1] if k else 99.0

    def ended(self, t):
        return t >= self.t_end

    def counter(self, big, txt, y=232, size=92, col=(255, 255, 255), stroke_col=(40, 20, 60), bump=0.0):
        self.text(big, self.w / 2, y, txt, int(size * (1 + 0.12 * max(0.0, bump))), col, 255, 4, stroke_col)

    def float_text(self, big, x, y, txt, age, life=0.6, size=44, col=(255, 236, 140), stroke_col=(70, 30, 20)):
        if 0 <= age < life:
            self.text(big, x, y - 70 * age, txt, size, col, int(255 * (1 - (age / life) ** 2)), 3, stroke_col)

    def finish(self, d, t, label="100%", y=None):
        """Same confetti finish as the other games, but the word is sized to fit the panel (long labels)."""
        if t < self.t_end:
            return
        f = self._font(100)
        x0, _, x1, _ = f.getbbox(label)
        fit = min(1.0, 940 / max(1, (x1 - x0) * 1.9))
        age = t - self.t_end
        q = min(1.0, age / 0.18)
        size = int((130 + 60 * (1 - (1 - q) ** 3)) * fit)
        b = self.BOARD
        cx, cy = self.w // 2, y or (b[1] + b[3]) // 2
        confetti(d, cx, cy, age, self.seed, 70, 700, sc=1)
        d.text((cx, cy), label, font=self._font(size), fill=(255, 255, 255, 255), anchor="mm",
               stroke_width=max(6, int(10 * fit)), stroke_fill=(10, 10, 20, 255))

    def corner(self, big, txt, x=170, y=228, size=56, col=(255, 255, 255), stroke_col=(40, 20, 60)):
        self.text(big, x, y, txt, size, col, 255, 4, stroke_col)

    def canvas(self):
        big = self._bg.copy()
        return big, ImageDraw.Draw(big, "RGBA")

    def sprite(self, w, h):
        im = Image.new("RGBA", (int(w * S), int(h * S)), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im, "RGBA")
