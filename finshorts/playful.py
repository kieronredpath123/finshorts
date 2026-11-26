"""Playful split-screen games (Kieron, 2026-11-26: "come up with other quirky games ... be as playful as you want").

Added when the dominoes game was dropped for not looking good enough. These four are cartoon scenes with
characters, drawn at twice the size and scaled down so every edge is smooth:
- moon:    a little rocket blasts off from a launch pad, weaves up through clouds and into space collecting coins,
           and bumps into a sleepy moon (which wakes up and smiles) on the last word
- piggy:   coins fly in from both sides into a chubby piggy bank that wobbles, grins and gets fatter with every coin;
           the counter reaches $1,000,000 on the last word
- gumball: gumballs drop from a chute into a glass jar with a face (its eyes follow each ball); the jar fills to the
           brim and the lid pops on at the end
- jelly:   a googly-eyed jelly blob hops across floating islands eating fruit, growing a little each time, and lands
           on the last island to win a crown

Like game.py, each is planned backwards from the video's length (goal on the last word) and exposes
.t_end, .events (small hits, for the sound track) and frame(t). All original: no characters, art or levels from
any existing game."""
import colorsys
import math
import random

import numpy as np
from PIL import Image, ImageDraw

from .game import Panel, _ease, schedule

S = 2          # draw at 2x, then reduce: smooth edges


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _lerp(a, b, u):
    return a + (b - a) * u


def _mix(c1, c2, u):
    return tuple(int(_lerp(a, b, u)) for a, b in zip(c1, c2))


def _hsv(h, s, v):
    return tuple(int(255 * x) for x in colorsys.hsv_to_rgb(h % 1.0, s, v))


def E(d, x, y, rx, ry=None, fill=None, outline=None, width=0):
    ry = rx if ry is None else ry
    d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=outline,
              width=int(width * S))


def P(d, pts, fill=None, outline=None, width=0):
    d.polygon([(x * S, y * S) for x, y in pts], fill=fill)
    if outline:
        d.line([(x * S, y * S) for x, y in list(pts) + [pts[0]]], fill=outline, width=int(width * S), joint="curve")


def RR(d, x0, y0, x1, y1, r, fill=None, outline=None, width=0):
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], int(r * S), fill=fill, outline=outline,
                        width=int(width * S))


def L(d, pts, fill, width):
    d.line([(x * S, y * S) for x, y in pts], fill=fill, width=int(width * S), joint="curve")


def A(d, x, y, rx, ry, a0, a1, fill, width):
    d.arc([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], a0, a1, fill=fill, width=int(width * S))


def gradient(w, h, stops):
    """Vertical gradient image (RGB, already at 2x). stops = [(pos 0..1, (r,g,b)), ...]."""
    ys = np.linspace(0, 1, h * S)
    pos = [p for p, _ in stops]
    cols = np.stack([np.interp(ys, pos, [c[i] for _, c in stops]) for i in range(3)], axis=1).astype(np.uint8)
    col = Image.fromarray(cols[:, None, :].repeat(1, axis=1), "RGB")
    return col.resize((w * S, h * S), Image.NEAREST)


def coin(d, x, y, r, spin=0.0, font=None):
    """A gold coin seen edge-on as it spins (spin in radians)."""
    k = max(0.18, abs(math.cos(spin)))
    E(d, x, y + r * 0.12, r * k, r, fill=(170, 105, 0, 255))
    E(d, x, y, r * k, r, fill=(255, 196, 30, 255))
    E(d, x, y, r * k * 0.74, r * 0.74, fill=(255, 220, 90, 255))
    if k > 0.6 and font is not None:
        d.text((x * S, y * S + 1), "$", font=font, fill=(200, 130, 0, 255), anchor="mm")
    E(d, x - r * k * 0.35, y - r * 0.45, r * k * 0.18, r * 0.12, fill=(255, 255, 230, 200))


def sparkle(d, x, y, age, life=0.5, col=(255, 230, 120), n=8, reach=60):
    if not 0 <= age < life:
        return
    u = age / life
    a = int(255 * (1 - u))
    E(d, x, y, 12 + reach * _ease(u), outline=col + (a,), width=4 * (1 - u) + 1)
    for i in range(n):
        ang = 2 * math.pi * i / n + 0.4
        r0, r1 = 14 + reach * u, 24 + reach * 1.25 * u
        L(d, [(x + math.cos(ang) * r0, y + math.sin(ang) * r0), (x + math.cos(ang) * r1, y + math.sin(ang) * r1)],
          col + (a,), 4)


class Hi(Panel):
    """Panel drawn at 2x on an RGB canvas (alpha fills blend), then reduced and handed back as RGBA."""

    def big_font(self, size):
        return self._font(int(size * S))

    def text(self, big, x, y, txt, size, col=(255, 255, 255), a=255, stroke=0, stroke_col=(0, 0, 0)):
        """Text centred on 1x point (x, y), blended with alpha a (ImageDraw can't blend text on its own)."""
        if a <= 0:
            return
        f = self.big_font(size)
        sw = int(stroke * S)
        x0, y0, x1, y1 = f.getbbox(txt, stroke_width=sw)
        im = Image.new("RGBA", (x1 - x0 + 4, y1 - y0 + 4), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((2 - x0, 2 - y0), txt, font=f, fill=col + (255,), stroke_width=sw,
                                stroke_fill=stroke_col + (255,))
        if a < 255:
            im.putalpha(im.getchannel("A").point(lambda v: v * a // 255))
        cx, cy = f.getbbox(txt, anchor="mm", stroke_width=sw)[:2]
        big.paste(im, (int(x * S + cx - 2), int(y * S + cy - 2)), im)

    def faint2(self, big, txt, size=170, y=None, a=26):
        self.text(big, self.w / 2, y or 470, txt, size, a=a)

    def done(self, big, t, label, y=None):
        im = big.reduce(S).convert("RGBA")
        self.finish(ImageDraw.Draw(im), t, label, y=y)
        return im

    def paste(self, big, sprite, x, y):
        """Paste an RGBA sprite (2x) centred on 1x point (x, y)."""
        big.paste(sprite, (int(x * S - sprite.width / 2), int(y * S - sprite.height / 2)), sprite)


# ------------------------------------------------------------------------------------------------ moon
class Rocket(Hi):
    """A little rocket launches, weaves up through clouds into space collecting coins, and boops a sleepy moon."""

    RY = 600          # rocket centre, screen y
    NOSE = 125        # nose tip above the rocket centre (sprite drawn at 1.35x)
    ZOOM = 1.35

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.t0 = 1.0
        self.H = 16000.0
        n = max(22, int(self.t_end / 2.1))
        self.times = schedule(n, 2.2, self.t_end - 1.6, 0.35)
        self.events = list(self.times)
        xs = [540.0]
        for _ in range(n):
            nx = xs[-1] + rng.choice((-1, 1)) * rng.uniform(110, 300)
            if nx < 190 or nx > 890:
                nx = xs[-1] - (nx - xs[-1])
            xs.append(min(890.0, max(190.0, nx)))
        self.xs = xs
        self.coin_a = [self.alt(t) + self.NOSE - 20 for t in self.times]
        self.moon_r = 330
        self.moon_a = self.H + self.NOSE + self.moon_r
        self.clouds = [(rng.uniform(500, 5200), rng.uniform(-80, 1160), rng.uniform(0.6, 1.4), rng.choice((-1, 1)))
                       for _ in range(30)]
        self.stars = [(rng.uniform(0, self.w), rng.uniform(0, self.h + 40), rng.uniform(1.2, 3.2), rng.random())
                      for _ in range(200)]
        side = rng.choice((-1, 1))
        self.planets = [(0.58 * self.H, 540 + side * 330, 60, _hsv(rng.random(), 0.5, 0.9), True),
                        (0.8 * self.H, 540 - side * 360, 38, _hsv(rng.random(), 0.45, 0.85), False)]
        self.skyline = []
        x = -20
        while x < self.w + 20:
            bw = rng.uniform(40, 90)
            self.skyline.append((x, bw, rng.uniform(40, 150)))
            x += bw + rng.uniform(0, 8)
        self.sky_stops = [(0.0, (120, 200, 255)), (0.18, (70, 130, 235)), (0.38, (70, 50, 170)),
                          (0.55, (30, 14, 70)), (0.75, (8, 8, 26)), (1.0, (6, 6, 18))]
        self.coin_font = self.big_font(30)

    def alt(self, t):
        u = min(1.0, max(0.0, (t - self.t0) / (self.t_end - self.t0)))
        launch = min(1.0, u / 0.06)
        f = 0.55 * u + 0.45 * (u * u * (3 - 2 * u))
        return self.H * f * (0.3 + 0.7 * launch)

    def x_at(self, t):
        ts = self.times
        if t <= ts[0]:
            prev_t, prev_x, nxt_t, nxt_x = self.t0, 540.0, ts[0], self.xs[1]
        elif t >= ts[-1]:
            prev_t, prev_x, nxt_t, nxt_x = ts[-1], self.xs[-1], self.t_end, 540.0
        else:
            i = next(k for k in range(1, len(ts)) if ts[k] > t)
            prev_t, prev_x, nxt_t, nxt_x = ts[i - 1], self.xs[i], ts[i], self.xs[i + 1]
        return _lerp(prev_x, nxt_x, _smooth((t - prev_t) / max(1e-6, nxt_t - prev_t)))

    def sky(self, alt):
        rows = alt + (self.RY - np.arange(self.h))          # world altitude of every screen row
        p = np.clip(rows / self.H, 0, 1)
        pos = [s for s, _ in self.sky_stops]
        cols = np.stack([np.interp(p, pos, [c[i] for _, c in self.sky_stops]) for i in range(3)], 1).astype(np.uint8)
        return Image.fromarray(cols[:, None, :], "RGB").resize((self.w * S, self.h * S), Image.BILINEAR)

    def rocket_sprite(self, t, flame):
        W_, H_ = 150, 300
        im = Image.new("RGBA", (W_ * S, H_ * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        cx, cy = W_ / 2, 130                                   # rocket centre in the sprite
        if flame > 0:
            fl = (55 + 25 * math.sin(t * 37) + 12 * math.sin(t * 61)) * flame
            for wid, col, ln in ((20, (255, 120, 30, 235), 1.0), (13, (255, 210, 60, 245), 0.68),
                                 (6, (255, 255, 220, 255), 0.38)):
                pts = []
                for i in range(13):
                    s = i / 12
                    pts.append((cx - wid * (1 - s) ** 0.6, cy + 64 + fl * ln * s))
                pts += [(2 * cx - x, y) for x, y in reversed(pts)]
                P(d, pts, fill=col)
        red, red_d = (238, 58, 72, 255), (190, 34, 52, 255)
        for sd in (-1, 1):                                       # fins
            P(d, [(cx + sd * 22, cy + 10), (cx + sd * 50, cy + 52), (cx + sd * 50, cy + 70), (cx + sd * 20, cy + 56)],
              fill=red_d if sd > 0 else red)
        RR(d, cx - 16, cy + 54, cx + 16, cy + 70, 5, fill=(120, 128, 150, 255))         # nozzle
        E(d, cx, cy - 10, 33, 84, fill=(205, 212, 228, 255))                            # body shade
        E(d, cx - 4, cy - 12, 28, 80, fill=(250, 251, 255, 255))                        # body
        d.chord([(cx - 33) * S, (cy - 94) * S, (cx + 33) * S, (cy + 74) * S], 228, 312, fill=red)   # nose cone
        RR(d, cx - 4, cy + 20, cx + 4, cy + 74, 3, fill=red_d)                           # middle fin
        E(d, cx, cy - 20, 19, fill=(110, 118, 140, 255))                                 # porthole
        E(d, cx, cy - 20, 13, fill=(70, 170, 255, 255))
        E(d, cx - 5, cy - 25, 4.5, fill=(230, 245, 255, 255))
        return im

    def frame(self, t):
        alt = self.alt(t)
        big = self.sky(alt)
        d = ImageDraw.Draw(big, "RGBA")
        p = alt / self.H
        ry = self.RY

        def sy(a):
            return ry + (alt - a)

        # stars fade in as the sky darkens, scroll slowly
        sa = _smooth((p - 0.28) / 0.3)
        if sa > 0:
            for x, y0, r, ph in self.stars:
                y = (y0 + alt * 0.08) % (self.h + 40) - 20
                tw = 0.6 + 0.4 * math.sin(t * 3 + ph * 20)
                E(d, x, y, r, fill=(255, 255, 255, int(220 * sa * tw)))
        # planets
        for a, x, r, col, ring in self.planets:
            y = sy(a)
            if -150 < y < self.h + 150:
                if ring:
                    A(d, x, y, r * 1.9, r * 0.5, 160, 380, (230, 220, 200, 170), 7)
                E(d, x, y, r, fill=col + (255,))
                E(d, x - r * 0.25, y - r * 0.25, r * 0.7, fill=_mix(col, (255, 255, 255), 0.25) + (255,))
                if ring:
                    A(d, x, y, r * 1.9, r * 0.5, 0, 180, (240, 230, 210, 220), 7)
        # moon (sleepy, then wakes up and smiles on the boop)
        my = sy(self.moon_a)
        if my - self.moon_r < self.h:
            R = self.moon_r
            E(d, 540, my, R + 40, fill=(255, 255, 230, 30))
            E(d, 540, my, R, fill=(226, 228, 238, 255))
            E(d, 520, my - 12, R - 14, fill=(240, 241, 248, 255))
            for cx, cy, cr in ((-180, -80, 46), (150, 60, 34), (-60, 170, 28), (210, -150, 40), (-230, 120, 22),
                               (80, -230, 30), (260, 170, 18)):
                E(d, 540 + cx, my + cy, cr, fill=(200, 202, 216, 255))
                E(d, 540 + cx + cr * 0.15, my + cy + cr * 0.15, cr * 0.8, fill=(214, 216, 228, 255))
            awake = _smooth((t - (self.t_end - 0.15)) / 0.3)
            for ex in (-90, 90):
                if awake < 0.5:
                    A(d, 540 + ex, my + 150, 30, 18, 20, 160, (70, 70, 95, 255), 7)
                else:
                    E(d, 540 + ex, my + 150, 22, 26, fill=(50, 50, 75, 255))
                    E(d, 540 + ex - 7, my + 140, 7, fill=(255, 255, 255, 255))
                E(d, 540 + ex * 1.7, my + 200, 26, 14, fill=(255, 150, 170, int(80 + 120 * awake)))
            if awake < 0.5:
                A(d, 540, my + 205, 30, 14, 20, 160, (70, 70, 95, 255), 6)
            else:
                d.chord([(540 - 55) * S, (my + 170) * S, (540 + 55) * S, (my + 260) * S], 0, 180,
                        fill=(90, 40, 60, 255))
            if awake < 0.5 and p > 0.85:                 # snoring z's
                for i in range(3):
                    ph = (t * 0.6 + i / 3) % 1
                    self.text(big, 700 + 60 * ph, my + 120 - 150 * ph, "z", 30 + 20 * i, a=int(200 * (1 - ph)))
        # clouds (behind the rocket)
        for a, x, sc, dr in self.clouds:
            y = sy(a)
            if -120 < y < self.h + 120:
                cx = x + dr * 12 * t
                for ox, oy, r in ((-60, 10, 38), (-20, -12, 52), (30, -4, 46), (70, 12, 34), (0, 18, 40)):
                    E(d, cx + ox * sc, y + oy * sc + 8, r * sc, fill=(170, 190, 225, 120))
                for ox, oy, r in ((-60, 10, 38), (-20, -12, 52), (30, -4, 46), (70, 12, 34), (0, 18, 40)):
                    E(d, cx + ox * sc, y + oy * sc, r * sc, fill=(255, 255, 255, 235))
        # the ground: city skyline, hill and launch pad
        gy = sy(-78)
        if gy < self.h + 200:
            for x, bw, bh in self.skyline:
                RR(d, x, gy - bh + 30, x + bw, gy + 40, 4, fill=(60, 90, 160, 255))
                for wy in range(int(gy - bh + 44), int(gy + 20), 22):
                    for wx in range(int(x + 8), int(x + bw - 10), 18):
                        if (wx * 7 + wy * 3) % 5:
                            RR(d, wx, wy, wx + 8, wy + 10, 2, fill=(255, 220, 120, 150))
            E(d, 540, gy + 240, 900, 250, fill=(70, 180, 110, 255))
            E(d, 540, gy + 250, 880, 240, fill=(90, 200, 120, 255))
            RR(d, 470, gy - 4, 610, gy + 18, 6, fill=(110, 118, 140, 255))
            RR(d, 450, gy + 14, 630, gy + 30, 6, fill=(80, 86, 110, 255))
        # smoke puffs left behind in the world
        if alt > 0 or t > self.t0 - 0.4:
            step = 46.0
            base = math.floor(alt / step) * step
            for j in range(1, 16):
                a = base - j * step
                if a < -60:
                    break
                y = sy(a) + 95
                age = (alt - a) / 400.0
                x = self.x_at(max(self.t0, t - j * 0.05))
                r = 16 + 70 * min(1.0, age)
                E(d, x + math.sin(j * 1.7) * 18 * age, y, r, fill=(255, 255, 255, int(170 * max(0.0, 1 - age * 0.9))))
        # coins
        k_got = sum(1 for x in self.times if x <= t)
        for i, (a, tc) in enumerate(zip(self.coin_a, self.times)):
            y = sy(a)
            x = self.xs[i + 1]
            if t < tc and -60 < y < self.h + 60:
                E(d, x, y, 46, fill=(255, 220, 90, 40))
                coin(d, x, y, 28, t * 4 + i, self.coin_font)
            elif 0 <= t - tc < 0.6:
                age = t - tc
                sparkle(d, x, y, age)
                self.text(big, x, y - 40 - 80 * age, "+$", 46, (255, 230, 120), int(255 * (1 - age / 0.6)), 3,
                          (60, 30, 0))
        km = int(384400 * min(1.0, alt / self.H))
        self.faint2(big, f"{km:,} km", 84, 826, a=70)
        # the rocket
        x = self.x_at(t)
        vx = (self.x_at(t + 0.05) - self.x_at(t - 0.05)) / 0.1
        tilt = max(-24.0, min(24.0, -vx * 0.05))
        shake = 3 * math.sin(t * 70) if t < self.t0 + 0.4 else 0.0
        if t >= self.t_end:                                     # boop: a little bounce off the moon
            age = t - self.t_end
            shake = 26 * math.exp(-age * 5) * abs(math.sin(age * 9))
            tilt = 0.0
        flame = 0.25 if t < self.t0 - 0.5 else (0.6 if t < self.t0 else 1.0)
        spr = self.rocket_sprite(t, flame)
        spr = spr.resize((int(spr.width * self.ZOOM), int(spr.height * self.ZOOM)), Image.BICUBIC)
        if abs(tilt) > 0.5:
            spr = spr.rotate(tilt, resample=Image.BICUBIC, expand=True)
        self.paste(big, spr, x + (shake if t < self.t0 + 0.4 else 0), ry + 20 * self.ZOOM + (shake if t >= self.t_end else 0))
        d = ImageDraw.Draw(big, "RGBA")
        if t >= self.t_end:
            sparkle(d, 540, ry - self.NOSE, t - self.t_end, life=0.8, col=(255, 255, 255), n=12, reach=120)
        return self.done(big, t, "MOON!", y=790)


# ------------------------------------------------------------------------------------------------ piggy
class Piggy(Hi):
    """Coins arc in from both sides into a piggy bank that wobbles, grins and gets chubbier; $1,000,000 at the end."""

    PX, PY = 520, 640

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(40, int(self.t_end / 1.1))
        self.times = schedule(n, 1.6, self.t_end, 0.5)
        self.events = list(self.times)
        self.n = n
        # coin values that grow and add up to exactly $1,000,000
        w = [1.0 + 6.0 * (i / n) ** 2 for i in range(n)]
        tot = sum(w)
        vals = [int(round(1_000_000 * x / tot / 100.0)) * 100 for x in w]
        vals[-1] += 1_000_000 - sum(vals)
        self.cum = np.cumsum(vals)
        self.src = [(-60 if rng.random() < 0.5 else self.w + 60, rng.uniform(260, 560)) for _ in range(n)]
        self.fly = 0.95
        self.hue = rng.choice([0.93, 0.95, 0.97])
        self.blinks = [rng.uniform(1.5, 4.0)]
        while self.blinks[-1] < dur:
            self.blinks.append(self.blinks[-1] + rng.uniform(2.2, 4.5))
        self._bg = gradient(self.w, self.h, [(0, (36, 22, 70)), (0.65, (70, 34, 96)), (1, (40, 20, 60))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for r, a in ((430, 18), (340, 22), (250, 26)):
            E(bd, self.PX, self.PY - 40, r, fill=(255, 180, 230, a))
        RR(bd, 0, 800, self.w, self.h, 0, fill=(28, 14, 46, 255))
        for i in range(60):
            x, y = rng.uniform(0, self.w), rng.uniform(150, 740)
            E(bd, x, y, rng.uniform(1.5, 3.5), fill=(255, 220, 255, rng.randint(40, 120)))
        self.coin_font = self.big_font(26)

    def frame(self, t):
        big = self._bg.copy()
        d = ImageDraw.Draw(big, "RGBA")
        k = sum(1 for x in self.times if x <= t)
        money = int(self.cum[k - 1]) if k else 0
        self.text(big, 540, 236, f"${money:,}", 104, (255, 226, 120), 255, 4, (60, 20, 70))
        last = self.times[k - 1] if k else -9
        age = t - last
        sq = 0.13 * math.exp(-age * 8) * math.cos(age * 26) if k else 0.0
        if t >= self.t_end:                                   # jackpot hop
            age_e = t - self.t_end
            hop = 90 * abs(math.sin(age_e * 6)) * math.exp(-age_e * 1.5)
        else:
            hop = 0.0
        g = 1.0 + 0.36 * k / self.n                              # gets chubbier
        sx, syy = g * (1 + sq), g * (1 - sq)
        cx, cy = self.PX, self.PY - hop
        base = (self.hue, 0.38, 1.0)
        body = _hsv(*base) + (255,)
        dark = _hsv(self.hue, 0.5, 0.85) + (255,)
        deep = _hsv(self.hue, 0.6, 0.62) + (255,)
        # shadow
        E(d, cx, self.PY + 122 * g, 190 * g * (1 - hop / 300), 22, fill=(0, 0, 0, 90))
        # legs
        for lx in (-105, -45, 45, 105):
            RR(d, cx + (lx - 22) * sx, cy + 60 * syy, cx + (lx + 22) * sx, cy + 122 * g, 14 * g, fill=dark)
            RR(d, cx + (lx - 22) * sx, cy + 104 * g, cx + (lx + 22) * sx, cy + 122 * g, 10 * g, fill=deep)
        # tail
        tx = cx - 178 * sx
        A(d, tx - 14 * g, cy - 20 * syy, 18 * g, 16 * g, 200, 520, dark, 8 * g)
        # ears (back)
        P(d, [(cx + 30 * sx, cy - 120 * syy), (cx + 70 * sx, cy - 182 * syy), (cx + 100 * sx, cy - 108 * syy)], fill=dark)
        # body
        E(d, cx, cy, 185 * sx, 132 * syy, fill=dark)
        E(d, cx - 8 * sx, cy - 8 * syy, 176 * sx, 122 * syy, fill=body)
        E(d, cx - 60 * sx, cy - 62 * syy, 70 * sx, 30 * syy, fill=(255, 255, 255, 70))
        # coin slot
        RR(d, cx - 52 * sx, cy - 128 * syy, cx + 52 * sx, cy - 112 * syy, 8, fill=deep)
        # front ear
        P(d, [(cx + 90 * sx, cy - 112 * syy), (cx + 130 * sx, cy - 178 * syy), (cx + 150 * sx, cy - 92 * syy)], fill=body)
        P(d, [(cx + 104 * sx, cy - 112 * syy), (cx + 128 * sx, cy - 158 * syy), (cx + 140 * sx, cy - 100 * syy)],
          fill=_hsv(self.hue, 0.55, 0.95) + (255,))
        # snout
        sxp, syp = cx + 165 * sx, cy + 12 * syy
        E(d, sxp, syp, 44 * sx, 38 * syy, fill=dark)
        E(d, sxp - 3, syp - 3, 40 * sx, 34 * syy, fill=_hsv(self.hue, 0.48, 1.0) + (255,))
        for nx in (-13, 13):
            E(d, sxp + nx * sx, syp, 7 * sx, 11 * syy, fill=deep)
        # eye (happy squint just after each coin, blinks now and then, stars at the jackpot)
        ex, ey = cx + 95 * sx, cy - 42 * syy
        blink = any(0 <= t - b < 0.12 for b in self.blinks)
        if t >= self.t_end:
            P(d, [(ex + 22 * math.cos(math.radians(a_)) * (1 if i % 2 == 0 else 0.45),
                   ey + 22 * math.sin(math.radians(a_)) * (1 if i % 2 == 0 else 0.45))
                  for i, a_ in enumerate(range(-90, 270, 36))], fill=(255, 210, 40, 255))
        elif (k and age < 0.25) or blink:
            A(d, ex, ey + 6, 16, 12, 200, 340, (40, 20, 40, 255), 6)
        else:
            E(d, ex, ey, 14, 17, fill=(40, 20, 40, 255))
            E(d, ex - 5, ey - 6, 5, fill=(255, 255, 255, 255))
        E(d, ex + 10, ey + 42 * syy, 26, 14, fill=(255, 90, 140, 110))          # blush
        # mouth: a grin that grows with the money
        grin = 10 + 14 * k / self.n
        A(d, cx + 128 * sx, cy + 56 * syy, grin, grin * 0.7, 10, 170, deep, 6)
        # coins in flight
        for i, tc in enumerate(self.times):
            t0 = tc - self.fly
            if t0 <= t < tc:
                u = (t - t0) / self.fly
                x0, y0 = self.src[i]
                x1, y1 = cx, cy - 135 * syy
                x = _lerp(x0, x1, u)
                y = _lerp(y0, y1, u) - 260 * 4 * u * (1 - u)
                coin(d, x, y, 26 * (1 - 0.25 * u), t * 7 + i, self.coin_font)
            elif 0 <= t - tc < 0.55:
                a_ = t - tc
                self.text(big, cx, cy - 175 * g - 90 * a_, "+$", 40, (255, 225, 110), int(255 * (1 - a_ / 0.55)), 3,
                          (70, 20, 60))
        if t >= self.t_end:                                     # coin fountain
            age_e = t - self.t_end
            prng = random.Random(self.seed)
            for j in range(26):
                ang = prng.uniform(-2.4, -0.7)
                sp = prng.uniform(300, 650)
                x = cx + math.cos(ang) * sp * age_e
                y = cy - 140 + math.sin(ang) * sp * age_e + 700 * age_e * age_e
                coin(d, x, y, 18, t * 8 + j, None)
        return self.done(big, t, "JACKPOT!", y=790)


# ------------------------------------------------------------------------------------------------ gumball
class Gumball(Hi):
    """Gumballs drop from a chute into a glass jar with a face; its eyes follow each ball; full on the last word."""

    JX0, JX1, JY0, JY1 = 250, 830, 300, 828     # jar inside
    R = 21
    PALETTE = [(255, 82, 110), (255, 196, 40), (64, 214, 140), (70, 170, 255), (180, 120, 255), (255, 140, 60),
               (255, 120, 200), (120, 230, 230)]

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        r = self.R
        x0, x1, y0, y1 = self.JX0 + 4, self.JX1 - 4, self.JY0 + 30, self.JY1 - 4
        rows, y, j = [], y1 - r, 0
        while y > y0 + r:
            off = r if j % 2 else 0
            row = []
            x = x0 + r + off
            while x <= x1 - r:
                cr = 70                                          # rounded bottom corners
                okc = True
                for ccx in (x0 + cr, x1 - cr):
                    ccy = y1 - cr
                    if ((x < x0 + cr and ccx == x0 + cr) or (x > x1 - cr and ccx == x1 - cr)) and y > ccy:
                        okc = math.hypot(x - ccx, y - ccy) <= cr - r + 2
                if okc:
                    row.append((x + rng.uniform(-1.5, 1.5), y + rng.uniform(-1.5, 1.5)))
                x += 2 * r + 0.5
            rng.shuffle(row)
            rows.append(row)
            y -= 2 * r * 0.875
            j += 1
        self.balls = [(x, y, rng.randrange(len(self.PALETTE))) for row in rows for (x, y) in row]
        self.n = len(self.balls)
        self.fall = 0.62
        self.times = schedule(self.n, 1.0, self.t_end, 0.45)
        self.events = list(self.times)
        self._bg = gradient(self.w, self.h, [(0, (26, 40, 80)), (1, (14, 22, 50))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for i in range(-10, 30):                                 # soft candy stripes
            x = i * 90
            P(bd, [(x, 0), (x + 40, 0), (x + 40 - 600, self.h), (x - 600, self.h)], fill=(255, 255, 255, 8))
        E(bd, 540, 838, 380, 26, fill=(0, 0, 0, 80))
        self.sprites = {}
        for ci, col in enumerate(self.PALETTE):
            im = Image.new("RGBA", (int(2 * r + 4) * S, int(2 * r + 4) * S), (0, 0, 0, 0))
            sd = ImageDraw.Draw(im)
            c = r + 2
            E(sd, c, c, r, fill=_mix(col, (0, 0, 0), 0.3) + (255,))
            E(sd, c - 2, c - 2, r - 3, fill=col + (255,))
            E(sd, c - 7, c - 8, 6, 4.5, fill=(255, 255, 255, 210))
            self.sprites[ci] = im

    def frame(self, t):
        big = self._bg.copy()
        d = ImageDraw.Draw(big, "RGBA")
        k = sum(1 for x in self.times if x <= t)
        self.faint2(big, f"{int(100 * k / self.n)}%", 200, 560, a=22)
        # jar back glass
        RR(d, self.JX0 - 10, self.JY0 - 10, self.JX1 + 10, self.JY1 + 10, 80, fill=(200, 230, 255, 26))
        # landed balls
        target = None
        for i, ((bx, by, ci), tc) in enumerate(zip(self.balls, self.times)):
            if t >= tc:
                age = t - tc
                dy = -16 * math.exp(-age * 9) * abs(math.sin(age * 14)) if age < 0.7 else 0.0
                self.paste(big, self.sprites[ci], bx, by + dy)
        # balls in the air
        for i, ((bx, by, ci), tc) in enumerate(zip(self.balls, self.times)):
            t0 = tc - self.fall
            if t0 <= t < tc:
                u = (t - t0) / self.fall
                x = _lerp(540, bx, _ease(u))
                y = _lerp(186, by, u * u)
                self.paste(big, self.sprites[ci], x, y)
                if target is None:
                    target = (x, y)
        d = ImageDraw.Draw(big, "RGBA")
        # front glass: rim, outline, highlight streaks
        RR(d, self.JX0 - 10, self.JY0 - 10, self.JX1 + 10, self.JY1 + 10, 80, outline=(230, 245, 255, 170), width=7)
        RR(d, self.JX0 + 18, self.JY0 + 40, self.JX0 + 36, self.JY1 - 90, 9, fill=(255, 255, 255, 60))
        RR(d, self.JX0 + 46, self.JY0 + 60, self.JX0 + 54, self.JY0 + 260, 4, fill=(255, 255, 255, 45))
        RR(d, self.JX0 - 24, self.JY0 - 26, self.JX1 + 24, self.JY0 + 4, 14, fill=(230, 245, 255, 120))
        # the jar's face: eyes follow the falling ball, smile grows as it fills
        fill = k / self.n
        look = target or (540, 186)
        for ex in (470, 610):
            ey = 470
            E(d, ex, ey, 34, 38, fill=(255, 255, 255, 235), outline=(30, 30, 50, 255), width=4)
            ang = math.atan2(look[1] - ey, look[0] - ex)
            E(d, ex + 13 * math.cos(ang), ey + 15 * math.sin(ang), 15, fill=(25, 25, 40, 255))
            E(d, ex + 13 * math.cos(ang) - 5, ey + 15 * math.sin(ang) - 6, 5, fill=(255, 255, 255, 255))
        sm = 20 + 40 * fill
        if t >= self.t_end:
            d.chord([(540 - sm) * S, (540 - sm * 0.5) * S, (540 + sm) * S, (540 + sm) * S], 0, 180,
                    fill=(40, 20, 40, 255))
        else:
            A(d, 540, 545, sm, sm * 0.55, 15, 165, (30, 30, 50, 255), 7)
        for ex in (430, 650):
            E(d, ex, 530, 22, 12, fill=(255, 110, 150, int(60 + 110 * fill)))
        # chute (slides away as the lid comes down)
        cu = _smooth((t - (self.t_end - 0.6)) / 0.3)
        RR(d, 506, 120 - 160 * cu, 574, 172 - 160 * cu, 10, fill=(230, 60, 80, 255))
        RR(d, 496, 160 - 160 * cu, 584, 180 - 160 * cu, 8, fill=(190, 36, 60, 255))
        # lid pops on at the end
        if t >= self.t_end - 0.35:
            u = min(1.0, (t - (self.t_end - 0.35)) / 0.35)
            bounce = abs(math.sin(min(t - self.t_end, 1.2) * 9)) * math.exp(-max(0, t - self.t_end) * 6) * 30 \
                if t > self.t_end else 0
            ly = _lerp(110, self.JY0 - 52, u * u) - bounce
            RR(d, self.JX0 - 34, ly, self.JX1 + 34, ly + 40, 16, fill=(230, 60, 80, 255))
            RR(d, self.JX0 - 34, ly + 26, self.JX1 + 34, ly + 40, 12, fill=(190, 36, 60, 255))
            E(d, 540, ly - 6, 26, 18, fill=(230, 60, 80, 255))
            RR(d, self.JX0 - 10, ly + 6, self.JX0 + 80, ly + 14, 4, fill=(255, 255, 255, 90))
        return self.done(big, t, "FULL!", y=420)


# ------------------------------------------------------------------------------------------------ jelly
class Jelly(Hi):
    """A googly-eyed jelly blob hops across floating islands eating fruit, growing a little each time, and wins a
    crown on the last island on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(34, int(self.t_end / 1.15))
        self.n = n
        self.land = [1.2] + schedule(n, 1.9, self.t_end, 0.4)
        self.events = self.land[1:]
        xs, ys, ws = [260.0], [690.0], [230.0]
        for i in range(n):
            xs.append(xs[-1] + rng.uniform(330, 410))
            ys.append(min(740.0, max(500.0, ys[-1] + rng.uniform(-130, 130))))
            ws.append(rng.uniform(170, 230) if i < n - 1 else 300)
        self.px, self.py, self.pw = xs, ys, ws
        self.items = [None] + [rng.choice(["berry", "cherry", "coin", "star", "berry", "cherry"]) for _ in range(n - 1)] \
            + ["crown"]
        self.hue0 = rng.random()
        self.sky = gradient(self.w, self.h, [(0, (120, 200, 255)), (0.7, (190, 230, 255)), (1, (220, 245, 255))])
        sd = ImageDraw.Draw(self.sky, "RGBA")
        E(sd, 880, 270, 90, fill=(255, 240, 160, 90))
        E(sd, 880, 270, 62, fill=(255, 236, 140, 255))
        self.clouds = [(rng.uniform(0, 4000), rng.uniform(170, 420), rng.uniform(0.5, 1.0)) for _ in range(16)]
        self.coin_font = self.big_font(22)

    def state(self, t):
        """Blob x, foot y, hop index k (the island it is on or heading to), and phase."""
        ld = self.land
        if t < ld[0]:
            return self.px[0], self.py[0], 0, "rest", t
        for k in range(1, len(ld)):
            if t < ld[k]:
                hop = min(0.62, 0.78 * (ld[k] - ld[k - 1]))
                t_off = ld[k] - hop
                if t < t_off:
                    return self.px[k - 1], self.py[k - 1], k - 1, "rest", t - ld[k - 1]
                u = (t - t_off) / hop
                ya, yb = self.py[k - 1], self.py[k]
                h = 150 + max(0.0, ya - yb) * 0.5
                x = _lerp(self.px[k - 1], self.px[k], u)
                y = _lerp(ya, yb, u) - h * 4 * u * (1 - u)
                return x, y, k, "air", u
        return self.px[-1], self.py[-1], len(ld) - 1, "rest", t - ld[-1]

    def item(self, d, kind, x, y, t, scale=1.0):
        bob = 6 * math.sin(t * 4 + x * 0.01)
        y = y + bob
        s = scale
        if kind == "berry":
            P(d, [(x - 22 * s, y - 14 * s), (x + 22 * s, y - 14 * s), (x + 4 * s, y + 24 * s), (x - 4 * s, y + 24 * s)],
              fill=(235, 50, 70, 255))
            E(d, x, y - 12 * s, 22 * s, 12 * s, fill=(235, 50, 70, 255))
            for sx_, sy_ in ((-8, -6), (6, -4), (-2, 6), (9, 8), (-10, 4)):
                E(d, x + sx_ * s, y + sy_ * s, 2 * s, 2.6 * s, fill=(255, 230, 120, 255))
            P(d, [(x - 16 * s, y - 20 * s), (x, y - 28 * s), (x + 16 * s, y - 20 * s), (x, y - 14 * s)],
              fill=(60, 180, 80, 255))
        elif kind == "cherry":
            L(d, [(x - 12 * s, y + 6 * s), (x + 2 * s, y - 26 * s), (x + 14 * s, y + 4 * s)], (90, 140, 50, 255), 4 * s)
            for cx in (-12, 14):
                E(d, x + cx * s, y + 12 * s, 14 * s, fill=(210, 20, 50, 255))
                E(d, x + (cx - 4) * s, y + 7 * s, 4 * s, fill=(255, 200, 210, 255))
        elif kind == "coin":
            coin(d, x, y, 20 * s, t * 4 + x, self.coin_font)
        elif kind == "star":
            pts = [(x + (24 if i % 2 == 0 else 11) * s * math.cos(math.radians(-90 + 36 * i)),
                    y + (24 if i % 2 == 0 else 11) * s * math.sin(math.radians(-90 + 36 * i))) for i in range(10)]
            P(d, pts, fill=(255, 205, 40, 255))
        elif kind == "crown":
            P(d, [(x - 34 * s, y + 18 * s), (x - 38 * s, y - 20 * s), (x - 18 * s, y - 2 * s), (x, y - 28 * s),
                  (x + 18 * s, y - 2 * s), (x + 38 * s, y - 20 * s), (x + 34 * s, y + 18 * s)], fill=(255, 200, 30, 255))
            RR(d, x - 34 * s, y + 10 * s, x + 34 * s, y + 20 * s, 3 * s, fill=(220, 150, 0, 255))
            for gx, col in ((-20, (255, 70, 90)), (0, (70, 170, 255)), (20, (60, 210, 120))):
                E(d, x + gx * s, y + 4 * s, 5 * s, fill=col + (255,))

    def frame(self, t):
        big = self.sky.copy()
        d = ImageDraw.Draw(big, "RGBA")
        bx, by, k, phase, u = self.state(t)
        cam = bx - 360
        # parallax clouds and hills
        for x, y, sc in self.clouds:
            cx = (x - cam * 0.15) % 1600 - 260
            for ox, oy, r in ((-50, 8, 30), (-15, -8, 42), (25, -2, 36), (60, 10, 26)):
                E(d, cx + ox * sc, y + oy * sc, r * sc, fill=(255, 255, 255, 220))
        for par, base, amp, col in ((0.2, 640, 60, (150, 205, 235)), (0.45, 720, 50, (120, 200, 150))):
            pts = [(0, self.h)]
            for i in range(0, 61):
                x = i * self.w / 60
                wx = x + cam * par
                pts.append((x, base - amp * (math.sin(wx * 0.004) + 0.5 * math.sin(wx * 0.011 + 1.3))))
            pts.append((self.w, self.h))
            P(d, pts, fill=col + (255,))
        # islands and their fruit
        for i in range(len(self.px)):
            x = self.px[i] - cam
            if x < -200 or x > self.w + 200:
                continue
            y, w = self.py[i], self.pw[i]
            P(d, [(x - w / 2, y + 18), (x + w / 2, y + 18), (x + w * 0.22, y + 125), (x - w * 0.22, y + 125)],
              fill=(150, 96, 60, 255))
            P(d, [(x - w * 0.3, y + 55), (x + w * 0.3, y + 55), (x + w * 0.1, y + 125), (x - w * 0.1, y + 125)],
              fill=(122, 76, 48, 255))
            for rx_ in (-0.3, 0.05, 0.28):                       # dangling roots
                L(d, [(x + w * rx_, y + 30), (x + w * rx_ + 6, y + 70), (x + w * rx_ - 4, y + 100)], (100, 64, 40, 255), 4)
            RR(d, x - w / 2 - 8, y - 6, x + w / 2 + 8, y + 32, 16, fill=(70, 190, 90, 255))
            RR(d, x - w / 2 - 8, y - 6, x + w / 2 + 8, y + 10, 10, fill=(120, 225, 125, 255))
            for gx in range(int(x - w / 2), int(x + w / 2), 26):    # grass tufts
                P(d, [(gx, y - 4), (gx + 6, y - 16), (gx + 12, y - 4)], fill=(120, 225, 125, 255))
            kind = self.items[i]
            if kind and (k < i or (k == i and phase == "air")):
                self.item(d, kind, x, y - 52, t, 1.8 if kind == "crown" else 1.4)
            if kind and i >= 1 and 0 <= t - self.land[i] < 0.5 and kind != "crown":
                sparkle(d, x, y - 52, t - self.land[i], life=0.5, reach=80)
        eaten = min(k, self.n) if phase == "rest" else k - 1
        self.text(big, 540, 300, f"x{eaten}", 120, (40, 90, 160), 80)
        # the blob
        R = 50 + 26 * max(0, eaten) / self.n
        sxs, sys_ = 1.0, 1.0
        if phase == "air":
            st = 0.16 * math.sin(math.pi * min(1.0, u * 1.6))
            sxs, sys_ = 1 - st, 1 + st
        else:
            age = u
            if k >= 1:
                sq = 0.25 * math.exp(-age * 7) * math.cos(age * 22)
                sxs, sys_ = 1 + sq, 1 - sq
            if k + 1 < len(self.land):                           # crouch before the next hop
                hop = min(0.62, 0.78 * (self.land[k + 1] - self.land[k]))
                to = self.land[k + 1] - hop - t
                if 0 <= to < 0.14:
                    c = 0.14 * (1 - to / 0.14)
                    sxs, sys_ = sxs + c, sys_ - c
        x, foot = bx - cam, by
        rx, ry_ = R * sxs, R * sys_
        cy = foot - ry_
        hue = self.hue0 + 0.015 * max(0, eaten)
        body = _hsv(hue, 0.55, 1.0)
        E(d, x, foot + 2, rx * 0.95, 8, fill=(0, 0, 0, 60))
        E(d, x, cy, rx, ry_, fill=_mix(body, (0, 0, 0), 0.22) + (255,))
        E(d, x - rx * 0.06, cy - ry_ * 0.06, rx * 0.92, ry_ * 0.9, fill=body + (235,))
        E(d, x - rx * 0.38, cy - ry_ * 0.45, rx * 0.26, ry_ * 0.16, fill=(255, 255, 255, 170))
        # googly eyes look at the next fruit
        nxt = min(k + 1, len(self.px) - 1) if phase == "rest" else k
        lx, ly = self.px[nxt] - cam, self.py[nxt] - 52
        for ex in (-0.34, 0.34):
            exx, eyy = x + ex * rx + rx * 0.12, cy - ry_ * 0.22
            er = R * 0.3
            E(d, exx, eyy, er, er * 1.1, fill=(255, 255, 255, 255), outline=(40, 30, 60, 255), width=3)
            ang = math.atan2(ly - eyy, lx - exx)
            wob = 2 * math.sin(t * 13 + ex * 9)
            E(d, exx + er * 0.45 * math.cos(ang) + wob, eyy + er * 0.45 * math.sin(ang), er * 0.5,
              fill=(30, 25, 45, 255))
        mx, my = x + rx * 0.18, cy + ry_ * 0.32
        if phase == "air" and u > 0.55:
            E(d, mx, my, R * 0.2, R * 0.2 * (u - 0.4) * 2.5, fill=(80, 20, 50, 255))
        else:
            A(d, mx, my - 4, R * 0.22, R * 0.16, 20, 160, (80, 20, 50, 255), 4)
        if t >= self.t_end:
            age = t - self.t_end
            drop = max(0.0, 1 - age / 0.3)
            self.item(d, "crown", x, cy - ry_ - 24 - 140 * drop * drop, 0, 1.3)
        return self.done(big, t, "YUM!", y=330)
