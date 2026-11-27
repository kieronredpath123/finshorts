"""Split-screen games, set 3 (Kieron 2026-11-26: at least 50 hooking, playful games, none repeated within 4 videos).

pizza, sushi, kite, sandcastle, marble, archery, lemonade, gears, balloons, puppy, robot, pusher, volcano.
Same contract as the others: planned backwards so the goal lands on the last word; .t_end, .events, frame(t).
All original scenes drawn in code."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw

from .game import _ease
from .toons import (INK, WHITE, A, E, L, P, RR, S, Toon, _hsv, _lerp, _mix, _smooth, back_out, blinking, cloud, coin,
                    face, gradient, heart, hills, hop, sparkle, spring, star)


# ------------------------------------------------------------------------------------------------ pizza
class Pizza(Toon):
    """Toppings fly onto a pizza with a cheesy grin until it's loaded; it gets sliced on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(34, int(self.t_end / 1.2))
        self.plan(n, 1.2, 0.4)
        self.fall = 0.6
        self.cx, self.cy, self.R = 540, 545, 275
        self.tops = []
        tries = 0
        while len(self.tops) < n and tries < 4000:
            tries += 1
            a, r = rng.uniform(0, 2 * math.pi), self.R * 0.82 * math.sqrt(rng.random())
            x, y = self.cx + r * math.cos(a), self.cy + r * math.sin(a)
            if abs(x - self.cx) < 120 and -80 < y - self.cy < 90:        # keep the face clear
                continue
            if all((x - q[0]) ** 2 + (y - q[1]) ** 2 > 60 ** 2 for q in self.tops) or tries > 3000:
                self.tops.append((x, y, rng.choice(["pep", "pep", "mush", "olive", "basil", "pepper"]), rng.uniform(0, 6.28)))
        while len(self.tops) < n:
            self.tops.append(self.tops[len(self.tops) % len(self.tops)])
        self.src = [(rng.choice((-60, 1140)), rng.uniform(200, 500)) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (255, 225, 190)), (1, (240, 180, 140))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for i in range(0, 1080, 120):
            RR(bd, i, 150, i + 60, self.h, 0, fill=(255, 255, 255, 40))
        E(bd, self.cx, self.cy + 20, self.R + 60, self.R * 0.95 + 40, fill=(0, 0, 0, 40))
        E(bd, self.cx, self.cy, self.R + 50, fill=(190, 130, 80, 255))
        E(bd, self.cx, self.cy, self.R + 38, fill=(215, 155, 100, 255))
        for j in range(12):
            a = j * math.pi / 6
            L(bd, [(self.cx + math.cos(a) * (self.R + 10), self.cy + math.sin(a) * (self.R + 10)),
                   (self.cx + math.cos(a) * (self.R + 40), self.cy + math.sin(a) * (self.R + 40))], (190, 130, 80, 255), 3)

    def topping(self, d, x, y, kind, rot, s=1.0):
        if kind == "pep":
            E(d, x, y + 3 * s, 30 * s, fill=(150, 30, 30, 255))
            E(d, x, y, 30 * s, fill=(210, 50, 50, 255))
            for j in range(4):
                a = rot + j * 1.6
                E(d, x + 14 * s * math.cos(a), y + 14 * s * math.sin(a), 4 * s, fill=(240, 120, 110, 255))
        elif kind == "mush":
            d.chord([(x - 24 * s) * S, (y - 20 * s) * S, (x + 24 * s) * S, (y + 16 * s) * S], 180, 360, fill=(235, 220, 200, 255))
            RR(d, x - 9 * s, y - 4 * s, x + 9 * s, y + 18 * s, 6, fill=(245, 235, 220, 255))
        elif kind == "olive":
            E(d, x, y, 16 * s, fill=(40, 40, 50, 255))
            E(d, x, y, 7 * s, fill=(240, 200, 120, 255))
        elif kind == "basil":
            P(d, [(x - 22 * s * math.cos(rot), y - 22 * s * math.sin(rot)), (x + 6 * s, y - 10 * s),
                  (x + 22 * s * math.cos(rot), y + 22 * s * math.sin(rot)), (x - 6 * s, y + 10 * s)], fill=(60, 160, 70, 255))
        else:
            A(d, x, y, 22 * s, 16 * s, math.degrees(rot), math.degrees(rot) + 220, (90, 190, 80, 255), 9 * s)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        cx, cy, R = self.cx, self.cy, self.R
        melt = 0.5 + 0.5 * min(1.0, k / self.n * 2)
        E(d, cx, cy, R + 6, fill=(220, 70, 50, 255))
        E(d, cx, cy, R - 6, fill=_mix((250, 220, 120), (255, 200, 80), melt) + (255,))
        for j in range(18):                                     # cheese bubbles
            a = j * 2.4
            r = R * 0.75 * ((j * 37) % 10) / 10
            E(d, cx + r * math.cos(a), cy + r * math.sin(a), 16, fill=(255, 235, 150, 200))
        mood = "star" if self.ended(t) else ("open" if age < 0.25 else "grin")
        face(d, cx, cy, 2.4, (0, -0.4), blinking(t, self.blinks), mood)
        for i in range(k):
            x, y, kind, rot = self.tops[i]
            self.topping(d, x, y - hop(t - self.times[i], 10, 0.2), kind, rot)
        for i in range(k, min(self.n, k + 3)):
            tc = self.times[i]
            if tc - self.fall <= t < tc:
                u = (t - (tc - self.fall)) / self.fall
                x, y, kind, rot = self.tops[i]
                sx, sy = self.src[i]
                self.topping(d, _lerp(sx, x, u), _lerp(sy, y, u) - 200 * 4 * u * (1 - u), kind, rot + u * 8, 1.3 - 0.3 * u)
        if self.ended(t):                                       # the slicer rolls across, then steam
            a = t - self.t_end
            for j in range(4):
                ang = j * math.pi / 4
                f = _smooth((a - j * 0.1) / 0.2)
                if f > 0:
                    L(d, [(cx - math.cos(ang) * R * f, cy - math.sin(ang) * R * f), (cx + math.cos(ang) * R * f, cy + math.sin(ang) * R * f)],
                      (200, 120, 60, 200), 5)
            for j in range(4):
                ph = (a * 0.8 + j / 4) % 1
                E(d, cx - 150 + j * 100 + 12 * math.sin(a * 4 + j), cy - R * 0.5 - 200 * ph, 20 + 20 * ph,
                  fill=(255, 255, 255, int(150 * (1 - ph))))
        self.corner(big, f"{int(100 * k / self.n)}%", 160, 236, 64, (255, 255, 255), (170, 60, 40))
        return self.done(big, t, "PIZZA!", y=560)


# ------------------------------------------------------------------------------------------------ sushi
class Sushi(Toon):
    """Plates ride a conveyor belt to a round, hungry cat who gobbles each one and stacks the plate into a tower;
    full on the last word."""

    SPEED = 220.0
    CAT = 820

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, min(46, int(self.t_end / 1.35)))
        self.plan(n, 2.0, 0.35)
        self.kind = [rng.choice(["roll", "nigiri", "nigiri_s", "egg", "roll_c"]) for _ in range(n)]
        self.plate = [rng.choice([(240, 90, 90), (90, 160, 240), (250, 200, 70), (120, 200, 120)]) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (255, 235, 210)), (1, (240, 200, 170))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for i in range(6):                                       # paper lanterns
            x = 100 + i * 180
            L(bd, [(x, 150), (x, 200)], (90, 60, 50, 255), 3)
            E(bd, x, 240, 40, 46, fill=(240, 80, 70, 255))
            for j in (-1, 0, 1):
                A(bd, x, 240, 40 * (0.3 + 0.35 * abs(j)), 46, 270, 450, (200, 50, 50, 255), 2)
            RR(bd, x - 20, 194, x + 20, 202, 3, fill=(60, 40, 40, 255))
            RR(bd, x - 20, 280, x + 20, 288, 3, fill=(60, 40, 40, 255))
        RR(bd, 0, 640, self.w, 720, 0, fill=(120, 120, 140, 255))
        RR(bd, 0, 650, self.w, 700, 0, fill=(150, 150, 170, 255))
        RR(bd, 0, 720, self.w, self.h, 0, fill=(170, 110, 70, 255))
        RR(bd, 0, 720, self.w, 734, 0, fill=(200, 140, 90, 255))

    def sushi(self, d, x, y, kind, plate):
        E(d, x, y + 22, 70, 18, fill=_mix(plate, (0, 0, 0), 0.25) + (255,))
        E(d, x, y + 18, 70, 18, fill=plate + (255,))
        E(d, x, y + 16, 50, 11, fill=(255, 255, 255, 255))
        if kind.startswith("roll"):
            for ox in (-26, 26):
                RR(d, x + ox - 22, y - 26, x + ox + 22, y + 16, 10, fill=(40, 50, 45, 255))
                E(d, x + ox, y - 26, 22, 9, fill=(250, 250, 245, 255))
                E(d, x + ox, y - 26, 10, 5, fill=(255, 130, 90, 255) if kind == "roll" else (120, 200, 110, 255))
        else:
            RR(d, x - 46, y - 6, x + 46, y + 16, 12, fill=(250, 250, 245, 255))
            top = (255, 140, 100) if kind == "nigiri" else ((255, 200, 70) if kind == "egg" else (240, 100, 110))
            RR(d, x - 52, y - 24, x + 52, y + 2, 14, fill=top + (255,))
            for j in range(4):
                L(d, [(x - 40 + j * 24, y - 22), (x - 30 + j * 24, y)], (255, 255, 255, 120), 3)
            if kind == "egg":
                RR(d, x - 8, y - 26, x + 8, y + 16, 3, fill=(40, 50, 45, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        belt_y = 640
        for x in range(-60, 1140, 60):                           # belt slats
            xx = x + (t * self.SPEED) % 60
            L(d, [(xx, 650), (xx, 700)], (130, 130, 150, 255), 3)
        # plates on the belt reach the cat's mouth at their time
        for i, tc in enumerate(self.times):
            x = self.CAT - 40 - (tc - t) * self.SPEED
            if t < tc and -100 < x < self.CAT:
                self.sushi(d, x, belt_y - 24, self.kind[i], self.plate[i])
        # the stack of empty plates next to the cat
        sx = 980
        for j in range(k):
            y = 716 - j * 12 - (hop(age, 10, 0.2) if j == k - 1 else 0)
            if y < 260:
                break
            pl = self.plate[j]
            E(d, sx, y + 4, 62, 15, fill=_mix(pl, (0, 0, 0), 0.25) + (255,))
            E(d, sx, y, 62, 15, fill=pl + (255,))
        # the cat
        cx, cy = self.CAT - 160, 560
        chew = abs(math.sin(age * 20)) if age < 0.5 else 0
        g = 1 + 0.25 * k / self.n
        E(d, cx, cy + 50, 120 * g, 100, fill=(250, 250, 250, 255))
        E(d, cx, cy - 50, 100, 86, fill=(250, 250, 250, 255))
        for sxn in (-1, 1):
            P(d, [(cx + sxn * 90, cy - 90), (cx + sxn * 76, cy - 160), (cx + sxn * 30, cy - 120)], fill=(250, 250, 250, 255))
            P(d, [(cx + sxn * 80, cy - 100), (cx + sxn * 72, cy - 140), (cx + sxn * 44, cy - 118)], fill=(255, 170, 180, 255))
        E(d, cx - 40, cy - 80, 26, 18, fill=(255, 190, 120, 255))
        for sxn in (-1, 1):
            for j in (-1, 1):
                L(d, [(cx + sxn * 50, cy - 30 + j * 6), (cx + sxn * 120, cy - 36 + j * 16)], (180, 180, 190, 255), 3)
        nxt_dist = (self.times[k] - t) if k < self.n else 9
        mood = "star" if self.ended(t) else ("open" if nxt_dist < 0.25 else ("happy" if chew > 0 else "smile"))
        face(d, cx + 10, cy - 50, 1.4, (1, 0.4), blinking(t, self.blinks), mood)
        # paw reaching for the plate
        reach = max(0.0, 1 - nxt_dist / 0.3) if k < self.n else 0
        E(d, cx + 90 + 40 * reach, cy + 60 - 30 * reach, 30, 26, fill=(250, 250, 250, 255))
        if k:
            self.float_text(big, cx + 120, cy - 170, "nom!", age, 0.5, 40, (255, 255, 255), (200, 80, 70))
        if self.ended(t):
            a = t - self.t_end
            heart(d, cx + 60, cy - 200 - 100 * a, 30 + 20 * a, (255, 90, 120, int(255 * max(0, 1 - a))))
        self.counter(big, f"{k} plates", 214, 70, (255, 255, 255), (170, 60, 50), bump=1 - min(1, age * 4))
        return self.done(big, t, "SO FULL!", y=420)


# ------------------------------------------------------------------------------------------------ kite
class Kite(Toon):
    """A kite with a face climbs the sky on gusts of wind, adding a bow to its tail at every gust; a rainbow
    appears on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.4))
        self.plan(n, 1.6, 0.35)
        self.col = rng.choice([((255, 90, 110), (255, 200, 60)), ((80, 170, 255), (255, 240, 120)), ((160, 100, 255), (120, 240, 200))])
        self.bows = [_hsv(rng.random(), 0.6, 1.0) for _ in range(n)]
        self.H = 5000.0
        self.clouds = [(rng.uniform(-100, 1180), rng.uniform(0, self.H), rng.uniform(0.6, 1.3)) for _ in range(34)]
        self.birds = [(rng.uniform(0, self.H), rng.uniform(0, 1080), rng.choice((-1, 1))) for _ in range(10)]

    def alt(self, t):
        k = self.k(t)
        f = (k + _smooth(min(1.0, self.age(t) / 0.6)) - 1) / self.n if k else 0
        return self.H * max(0.0, f)

    def frame(self, t):
        alt = self.alt(t)
        p = alt / self.H
        top = _mix((120, 190, 255), (60, 90, 200), p)
        bot = _mix((200, 235, 255), (150, 180, 250), p)
        big = gradient(self.w, self.h, [(0, top), (1, bot)])
        d = ImageDraw.Draw(big, "RGBA")
        k = self.k(t)
        age = self.age(t)
        for x, a, s in self.clouds:
            y = 600 - (a - alt) * 0.6
            if -100 < y < 980:
                cloud(d, (x + 20 * t * s) % 1300 - 100, y, s, 235)
        for a, x0, dr in self.birds:
            y = 600 - (a - alt) * 0.6
            if -40 < y < 920:
                x = (x0 + dr * 90 * t) % 1200 - 60
                fl = 12 * math.sin(t * 10 + a)
                L(d, [(x - 22, y - fl), (x, y), (x + 22, y - fl)], (60, 60, 90, 255), 5)
        # rainbow at the end
        if self.ended(t):
            a = _smooth((t - self.t_end) / 0.5)
            for j, c in enumerate([(255, 80, 80), (255, 160, 60), (255, 230, 80), (90, 210, 110), (80, 160, 255), (160, 100, 240)]):
                A(d, 540, 900, 560 - j * 26, 520 - j * 26, 180, 180 + 180 * a, c + (220,), 26)
        # kite sways; string to the bottom
        kx = 540 + 120 * math.sin(t * 0.9) + 40 * math.sin(t * 2.3)
        ky = 430 + 30 * math.sin(t * 1.7) - (hop(age, 40, 0.5) if k else 0)
        tilt = 0.25 * math.sin(t * 1.3)
        L(d, [(kx, ky + 90), (kx - 200, 700), (300, 900)], (255, 255, 255, 200), 3)
        # tail with bows
        tail = []
        for j in range(max(2, k + 1)):
            f = j * 30
            tail.append((kx + math.sin(t * 3 - j * 0.6) * (10 + j * 4) - f * math.sin(tilt) * 0.3, ky + 110 + f))
        L(d, tail, (255, 255, 255, 220), 3)
        for j in range(min(k, len(tail) - 1)):
            x, y = tail[j + 1]
            if y > 960:
                break
            c = self.bows[j] + (255,)
            P(d, [(x, y), (x - 18, y - 12), (x - 18, y + 12)], fill=c)
            P(d, [(x, y), (x + 18, y - 12), (x + 18, y + 12)], fill=c)
            E(d, x, y, 5, fill=c)
        c1, c2 = self.col
        ct, st_ = math.cos(tilt), math.sin(tilt)

        def R(px, py):
            return kx + px * ct - py * st_, ky + px * st_ + py * ct
        P(d, [R(0, -130), R(95, 0), R(0, 110), R(-95, 0)], fill=c1 + (255,))
        P(d, [R(0, -130), R(95, 0), R(0, 0)], fill=c2 + (255,))
        P(d, [R(0, 110), R(-95, 0), R(0, 0)], fill=c2 + (255,))
        L(d, [R(0, -130), R(0, 110)], (255, 255, 255, 160), 3)
        L(d, [R(-95, 0), R(95, 0)], (255, 255, 255, 160), 3)
        face(d, kx, ky - 4, 1.1, (0.3 * math.sin(t), -0.2), blinking(t, self.blinks),
             "star" if self.ended(t) else ("grin" if age < 0.5 else "smile"))
        if k and age < 0.5:                                      # gust lines
            for j in range(4):
                y = ky - 60 + j * 40
                x0 = 100 + 800 * (age / 0.5)
                L(d, [(x0 - 160, y), (x0, y)], (255, 255, 255, int(200 * (1 - age / 0.5))), 5)
        self.counter(big, f"{int(alt * 0.2):,} m", 214, 70, (255, 255, 255), (40, 70, 150))
        return self.done(big, t, "SO HIGH!", y=640)


# ------------------------------------------------------------------------------------------------ sandcastle
class Sandcastle(Toon):
    """A bucket flips and plops sand, piece by piece, into a grand castle on the beach; the flag goes up on the
    last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        base = 780
        pieces = []
        # bottom wall blocks, then towers floor by floor, then turret tops and windows
        for i in range(7):
            pieces.append(("block", 270 + i * 90, base, 86, 70))
        for i in range(5):
            pieces.append(("block", 315 + i * 90, base - 70, 86, 70))
        for x in (270, 810, 540):
            for f in range(3 if x != 540 else 4):
                pieces.append(("tower", x, base - 70 * (f + 1) - (70 if x == 540 else 0), 100, 70))
        for x, top in ((270, base - 210), (810, base - 210), (540, base - 350)):
            pieces.append(("cone", x, top, 120, 70))
        for i in range(5):
            pieces.append(("crenel", 335 + i * 90, base - 140, 40, 26))
        for x, y in ((270, base - 120), (810, base - 120), (540, base - 220), (540, base - 290), (420, base - 30), (660, base - 30)):
            pieces.append(("window", x, y, 30, 40))
        pieces.append(("door", 540, base, 70, 90))
        for x in (200, 330, 750, 880, 470, 610):
            pieces.append(("shell", x, base + 50 + rng.uniform(-10, 20), 20, 20))
        pieces.append(("flag", 540, base - 420, 0, 0))
        self.pieces = pieces
        self.plan(len(pieces), 1.2, 0.35)
        self.fall = 0.5
        self.flag = _hsv(rng.choice([0.0, 0.6, 0.8, 0.12]), 0.7, 1.0)
        self._bg = gradient(self.w, self.h, [(0, (120, 200, 255)), (0.45, (190, 235, 255)), (0.46, (60, 170, 220)),
                                              (0.58, (120, 210, 230)), (0.59, (250, 225, 170)), (1, (240, 205, 150))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        E(bd, 900, 250, 70, fill=(255, 240, 150, 255))
        for x, y, s in ((200, 260, 0.6), (620, 220, 0.5)):
            cloud(bd, x, y, s, 220, False)
        for _ in range(80):
            E(bd, rng.uniform(0, 1080), rng.uniform(540, 880), rng.uniform(1.5, 3), fill=(210, 180, 120, 160))

    def sand(self, base):
        return {"block": (235, 200, 140), "tower": (225, 188, 128), "cone": (215, 176, 118)}.get(base, (235, 200, 140))

    def draw_piece(self, d, p, t, a):
        kind, x, y, w, h = p
        sq = spring(a, 0.08, 20, 9) if a < 1 else 0
        if kind in ("block", "tower"):
            col = self.sand(kind)
            hw, hh = w / 2 * (1 + sq), h * (1 - sq)
            RR(d, x - hw, y - hh, x + hw, y, 10, fill=_mix(col, (150, 110, 60), 0.25) + (255,))
            RR(d, x - hw, y - hh, x + hw - 8, y - 6, 10, fill=col + (255,))
            L(d, [(x - hw + 10, y - hh + 20), (x + hw - 20, y - hh + 22)], (250, 225, 175, 255), 3)
        elif kind == "cone":
            P(d, [(x - w / 2, y), (x, y - h * 1.5 * (1 - sq)), (x + w / 2, y)], fill=(215, 176, 118, 255))
            P(d, [(x - w / 2, y), (x, y - h * 1.5 * (1 - sq)), (x - 6, y)], fill=(235, 200, 140, 255))
        elif kind == "crenel":
            RR(d, x - w / 2, y - h, x + w / 2, y, 6, fill=(225, 188, 128, 255))
        elif kind == "window":
            d.chord([(x - w / 2) * S, (y - h) * S, (x + w / 2) * S, (y + h * 0.2) * S], 180, 360, fill=(110, 80, 50, 255))
            RR(d, x - w / 2, y - h / 2 - 2, x + w / 2, y + h / 2 - 10, 3, fill=(110, 80, 50, 255))
        elif kind == "door":
            d.chord([(x - w / 2) * S, (y - h) * S, (x + w / 2) * S, (y - h + w) * S], 180, 360, fill=(120, 85, 55, 255))
            RR(d, x - w / 2, y - h + w / 2, x + w / 2, y, 2, fill=(120, 85, 55, 255))
        elif kind == "shell":
            d.pieslice([(x - 22) * S, (y - 24) * S, (x + 22) * S, (y + 20) * S], 180, 360, fill=(255, 190, 200, 255))
            for j in range(4):
                ang = math.pi + j * math.pi / 3 + 0.5
                L(d, [(x, y - 2), (x + 20 * math.cos(ang), y - 2 + 20 * math.sin(ang))], (230, 140, 160, 255), 2)
        elif kind == "flag":
            up = min(1.0, a / 0.4)
            RR(d, x - 4, y, x + 4, y + 70, 2, fill=(120, 90, 60, 255))
            wave = 8 * math.sin(t * 8)
            fy = y + 50 - 50 * up
            P(d, [(x + 4, fy), (x + 80, fy + 14 + wave), (x + 4, fy + 30)], fill=self.flag + (255,))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        for j in range(3):                                       # waves lapping
            y = 520 + j * 18 + 6 * math.sin(t * 1.5 + j)
            L(d, [(x, y + 6 * math.sin(x / 40 + t * 2 + j)) for x in range(0, 1100, 30)], (255, 255, 255, 140), 4)
        for i in range(k):
            self.draw_piece(d, self.pieces[i], t, t - self.times[i])
        if k < self.n:                                           # bucket flipping over the next spot
            tc = self.times[k]
            kind, x, y, w, h = self.pieces[k]
            if t >= tc - self.fall:
                u = (t - (tc - self.fall)) / self.fall
                by = _lerp(170, y - max(h, 40) - 40, _ease(u))
                flip = min(1.0, u * 1.6) * 180
            else:
                prev = self.pieces[k - 1] if k else self.pieces[0]
                x = _lerp(prev[1], x, _smooth((t - (self.times[k - 1] if k else 0)) / 0.4))
                by, flip = 170, 0
            c, s_ = math.cos(math.radians(flip)), math.sin(math.radians(flip))

            def R(px, py):
                return x + px * c - py * s_, by + px * s_ + py * c
            P(d, [R(-50, -40), R(50, -40), R(38, 40), R(-38, 40)], fill=(255, 100, 120, 255))
            P(d, [R(-54, -46), R(54, -46), R(54, -34), R(-54, -34)], fill=(255, 150, 160, 255))
            A(d, x, by - 40 * c, 50, 40, 180 if c > 0 else 0, 360 if c > 0 else 180, (255, 240, 120, 255), 5)
        # crab watching
        cx = 120 + 30 * math.sin(t * 0.6)
        for sx in (-1, 1):
            E(d, cx + sx * 40, 800 - 6 * math.sin(t * 5), 14, 12, fill=(240, 80, 60, 255))
        E(d, cx, 830, 40, 26, fill=(240, 80, 60, 255))
        face(d, cx, 822, 0.6, (1, -0.6), blinking(t, self.blinks), "star" if self.ended(t) else "grin")
        self.corner(big, f"{int(100 * k / self.n)}%", 160, 236, 64, (255, 255, 255), (60, 120, 170))
        return self.done(big, t, "CASTLE!", y=430)


# ------------------------------------------------------------------------------------------------ marble
class Marble(Toon):
    """A glassy marble zigzags down an endless run of ramps, dinging a bell at every turn; it drops into a golden
    cup on the last word."""

    STEP = 130

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.45))
        self.plan(n, 1.6, 0.25)
        self.hue = rng.random()
        self.cols = [_hsv(self.hue + i * 0.07, 0.5, 1.0) for i in range(n + 2)]
        self._bg = gradient(self.w, self.h, [(0, (40, 50, 90)), (1, (25, 30, 60))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(60):
            E(bd, rng.uniform(0, 1080), rng.uniform(150, 880), rng.uniform(1.5, 3), fill=(255, 255, 255, rng.randint(30, 90)))

    def ramp(self, i):
        """Ramp i runs from the top end (x0, y0) to the low end (x1, y1)."""
        y = 300 + i * self.STEP
        if i % 2 == 0:
            return 170, y, 910, y + 70
        return 910, y, 170, y + 70

    def pos(self, t):
        k = self.k(t)
        if k >= self.n:
            x0, y0, x1, y1 = self.ramp(self.n - 1)
            a = t - self.t_end
            return x1, y1 + 60 * min(1.0, a / 0.2), self.n - 1
        t0 = self.times[k - 1] if k else 0.6
        u = (t - t0) / (self.times[k] - t0)
        x0, y0, x1, y1 = self.ramp(k)
        roll = min(1.0, u / 0.82)
        roll = roll * roll * 0.35 + roll * 0.65
        if u < 0.82:
            return _lerp(x0, x1, roll), _lerp(y0, y1, roll) - 26, k
        v = (u - 0.82) / 0.18                                    # drop to the next ramp
        nx0, ny0 = self.ramp(k + 1)[:2] if k + 1 < self.n else (x1, y1 + 60)
        return x1 + (12 if x1 > 540 else -12) * v, _lerp(y1 - 26, ny0 - 26, v * v), k

    def frame(self, t):
        big, d = self.canvas()
        mx, my, idx = self.pos(t)
        cam = max(0.0, my - 520)
        k = self.k(t)
        age = self.age(t)
        for i in range(max(0, idx - 4), min(self.n, idx + 7)):
            x0, y0, x1, y1 = self.ramp(i)
            y0 -= cam
            y1 -= cam
            col = self.cols[i]
            L(d, [(x0, y0), (x1, y1)], _mix(col, (0, 0, 0), 0.35) + (255,), 30)
            L(d, [(x0, y0 - 5), (x1, y1 - 5)], col + (255,), 18)
            # bell at the low end
            bx = x1 + (40 if x1 > 540 else -40)
            ring = max(0.0, 1 - (t - self.times[i]) / 0.5) if t >= self.times[i] else 0
            sw = 0.5 * math.sin((t - self.times[i]) * 30) * ring if ring else 0
            c, s_ = math.cos(sw), math.sin(sw)
            hx, hy = bx, y1 - 70
            L(d, [(hx, hy - 30), (hx, hy - 10)], (180, 180, 200, 255), 4)
            P(d, [(hx + px * c - py * s_, hy + 26 + px * s_ + py * c) for px, py in [(-26, 4), (26, 4), (18, -24), (0, -34), (-18, -24)]],
              fill=(255, 210, 60, 255))
            E(d, hx + 30 * s_, hy + 34, 6, fill=(200, 140, 20, 255))
            if ring:
                A(d, hx, hy + 10, 40 + 40 * (1 - ring), 30 + 30 * (1 - ring), 200, 340, (255, 240, 160, int(255 * ring)), 4)
        # golden cup at the bottom
        x0, y0, x1, y1 = self.ramp(self.n - 1)
        cy = y1 + 60 - cam
        if cy < self.h + 100:
            P(d, [(x1 - 70, cy - 40), (x1 + 70, cy - 40), (x1 + 44, cy + 50), (x1 - 44, cy + 50)], fill=(255, 200, 50, 255))
            E(d, x1, cy - 40, 70, 16, fill=(200, 140, 20, 255))
            RR(d, x1 - 12, cy + 50, x1 + 12, cy + 80, 4, fill=(255, 200, 50, 255))
            RR(d, x1 - 50, cy + 78, x1 + 50, cy + 92, 6, fill=(255, 200, 50, 255))
        # the marble
        y = my - cam
        r = 42
        y -= 10
        E(d, mx, y, r + 2, fill=(30, 40, 80, 120))
        E(d, mx, y, r, fill=(120, 200, 255, 235))
        sp = t * 9
        A(d, mx, y, r * 0.65, r * 0.3, math.degrees(sp), math.degrees(sp) + 200, (255, 120, 160, 255), 6)
        E(d, mx - 10, y - 12, 9, 6, fill=(255, 255, 255, 230))
        face(d, mx, y + 6, 0.72, (1 if self.ramp(idx)[2] > self.ramp(idx)[0] else -1, 0.2), False,
             "star" if self.ended(t) else ("grin" if age < 0.4 else "smile"), blush=False)
        if k:
            self.float_text(big, 540, 420, "ding!", age, 0.45, 40, (255, 240, 160), (90, 60, 20))
        self.counter(big, f"{k} dings", 214, 70, (255, 240, 160), (60, 40, 90), bump=1 - min(1, age * 4))
        return self.done(big, t, "IN THE CUP!", y=440)


# ------------------------------------------------------------------------------------------------ archery
class Archery(Toon):
    """A little archer looses arrow after arrow into a wobbling target; the last one splits the bullseye."""

    TX, TY = 820, 540

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.45))
        self.plan(n, 1.6, 0.35)
        self.fly = 0.45
        self.hits = []
        for i in range(n):
            r = abs(rng.gauss(0, 70)) if i < n - 1 else 0.0
            a = rng.uniform(0, 2 * math.pi)
            self.hits.append((self.TX + 0.35 * r * math.cos(a), self.TY + r * math.sin(a), r))
        self.pts = [10 - min(9, int(r // 22)) for _, _, r in self.hits]
        self.cum = np.cumsum(self.pts)
        self._bg = gradient(self.w, self.h, [(0, (150, 210, 255)), (0.62, (210, 240, 255)), (0.63, (130, 200, 110)),
                                              (1, (100, 170, 90))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        hills(bd, self.w, 560, 40, (150, 210, 140, 255), 0.6, 1.2, 600)
        for x, y, s in ((180, 260, 0.7), (560, 300, 0.5)):
            cloud(bd, x, y, s, 220, False)
        L(bd, [(self.TX - 40, self.TY + 120), (self.TX - 90, 800)], (140, 90, 50, 255), 14)
        L(bd, [(self.TX + 40, self.TY + 120), (self.TX + 90, 800)], (140, 90, 50, 255), 14)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        wob = spring(age, 6, 22, 7) if k else 0
        tx, ty = self.TX + wob, self.TY
        # target (seen at an angle: narrow ellipses)
        rings = [(255, 255, 255), (240, 60, 70), (255, 255, 255), (240, 60, 70), (80, 160, 255), (255, 210, 60)]
        E(d, tx + 10, ty + 6, 80, 220, fill=(120, 80, 50, 255))
        for j, c in enumerate(rings):
            r = 210 * (1 - j / len(rings))
            E(d, tx, ty, r * 0.36, r, fill=c + (255,))
        # stuck arrows (last 14)
        for i in range(max(0, k - 14), k):
            hx, hy, _ = self.hits[i]
            hx += wob
            q = 1.0 if t - self.times[i] > 0.12 else 1 + 0.4 * math.sin((t - self.times[i]) * 80)
            L(d, [(hx, hy), (hx - 110 * q, hy + 10)], (140, 90, 50, 255), 7)
            P(d, [(hx - 110, hy + 10), (hx - 140, hy - 6), (hx - 128, hy + 12), (hx - 140, hy + 28)], fill=_hsv(i * 0.13, 0.6, 1.0) + (255,))
        # arrow in flight
        if k < self.n:
            tc = self.times[k]
            if tc - self.fly <= t < tc:
                u = (t - (tc - self.fly)) / self.fly
                hx, hy, _ = self.hits[k]
                x = _lerp(300, hx, u)
                y = _lerp(560, hy, u) - 60 * math.sin(math.pi * u)
                ang = math.atan2((hy - 560) - 60 * math.pi * math.cos(math.pi * u), hx - 300)
                c, s_ = math.cos(ang), math.sin(ang)
                L(d, [(x, y), (x - 120 * c, y - 120 * s_)], (140, 90, 50, 255), 7)
                P(d, [(x + 16 * c, y + 16 * s_), (x - 8 * s_, y + 8 * c), (x + 8 * s_, y - 8 * c)], fill=(150, 150, 170, 255))
        # the archer: a round knight-ish blob with a bow
        ax, ay = 230, 640
        draw = 0.0
        if k < self.n:
            tc = self.times[k]
            span = tc - (self.times[k - 1] if k else 0)
            draw = _smooth((t - (tc - self.fly - min(0.6, span * 0.5))) / min(0.6, span * 0.5)) if t < tc - self.fly else 0.0
        E(d, ax, 790, 70, 12, fill=(0, 0, 0, 50))
        E(d, ax, ay + 60, 76, 88, fill=(90, 190, 120, 255))
        E(d, ax, ay - 40, 64, fill=(255, 220, 190, 255))
        d.chord([(ax - 68) * S, (ay - 112) * S, (ax + 68) * S, (ay - 4) * S], 180, 360, fill=(90, 160, 90, 255))
        P(d, [(ax + 20, ay - 96), (ax + 90, ay - 130), (ax + 60, ay - 84)], fill=(90, 160, 90, 255))
        face(d, ax + 14, ay - 34, 0.85, (1, 0), blinking(t, self.blinks), "star" if self.ended(t) else ("grin" if age < 0.4 else "smile"))
        bx = ax + 90
        A(d, bx - 20, ay + 20, 50, 110, 300, 420, (140, 90, 50, 255), 9)
        sx = bx - 20 - 40 * draw
        L(d, [(bx - 20 + 50 * math.cos(math.radians(300)), ay + 20 + 110 * math.sin(math.radians(300))), (sx, ay + 20),
              (bx - 20 + 50 * math.cos(math.radians(60)), ay + 20 + 110 * math.sin(math.radians(60)))], (255, 255, 255, 230), 3)
        score = int(self.cum[k - 1]) if k else 0
        self.counter(big, f"{score}", 230, 100, (255, 255, 255), (60, 90, 140), bump=1 - min(1, age * 4))
        if k:
            self.float_text(big, self.TX - 150, self.TY - 260, f"+{self.pts[k - 1]}", age, 0.6, 50, (255, 230, 120), (150, 50, 50))
        return self.done(big, t, "BULLSEYE!", y=430)


# ------------------------------------------------------------------------------------------------ lemonade
class Lemonade(Toon):
    """A smiling pitcher pours fizzy lemonade into a row of glasses, a glug at a time; the last glass gets its
    lemon slice on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.glasses = [(170 + i * 185, 520 + (i % 2) * 0) for i in range(5)] + [(170 + i * 185, 800) for i in range(5)]
        self.per = max(3, round(max(30, self.t_end / 1.25) / len(self.glasses)))
        self.plan(len(self.glasses) * self.per, 1.6, 0.35)
        self.pour = 0.45
        self.drink = rng.choice([((255, 230, 90), (255, 245, 170)), ((255, 140, 170), (255, 200, 215)), ((150, 230, 130), (210, 250, 190))])
        self._bg = gradient(self.w, self.h, [(0, (180, 230, 255)), (1, (255, 230, 200))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for y in (540, 820):
            RR(bd, 40, y + 4, 1040, y + 30, 8, fill=(190, 130, 90, 255))
            RR(bd, 40, y + 4, 1040, y + 12, 6, fill=(220, 160, 110, 255))

    def glass_level(self, gi, t):
        lv = 0.0
        for j in range(self.per):
            i = gi * self.per + j
            tc = self.times[i]
            lv += _smooth((t - (tc - self.pour)) / self.pour) / self.per
        return lv

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        c1, c2 = self.drink
        for gi, (gx, gy) in enumerate(self.glasses):
            lv = self.glass_level(gi, t)
            top, h, w0, w1 = gy - 190, 190, 62, 50
            if lv > 0:
                ly = gy - h * 0.92 * lv
                f = (gy - ly) / h
                wl = _lerp(w1, w0, f)
                P(d, [(gx - wl, ly), (gx + wl, ly), (gx + w1, gy - 4), (gx - w1, gy - 4)], fill=c1 + (235,))
                E(d, gx, ly, wl, 8, fill=c2 + (255,))
                for j in range(4):
                    ph = (t * 0.8 + j / 4 + gi * 0.3) % 1
                    by = _lerp(gy - 10, ly + 6, ph)
                    if by > ly + 6:
                        E(d, gx - 24 + 16 * j, by, 4, outline=(255, 255, 255, 180), width=2)
                if lv > 0.5:
                    for j, (ox, oy) in enumerate(((-18, 30), (14, 50))):
                        RR(d, gx + ox - 15, ly + oy - 15, gx + ox + 15, ly + oy + 15, 6, fill=(230, 245, 255, 170))
            P(d, [(gx - w0, top), (gx + w0, top), (gx + w1, gy), (gx - w1, gy)], fill=(220, 240, 255, 50))
            L(d, [(gx - w0, top), (gx - w1, gy), (gx + w1, gy), (gx + w0, top)], (255, 255, 255, 220), 5)
            RR(d, gx - w0 + 10, top + 20, gx - w0 + 20, gy - 40, 5, fill=(255, 255, 255, 80))
            if lv >= 0.999:
                done_t = self.times[gi * self.per + self.per - 1]
                a = back_out(min(1.0, (t - done_t) / 0.3))
                L(d, [(gx + 20, top + 30), (gx + 50, top - 70 * a)], (255, 90, 120, 255), 9)
                E(d, gx - w0 + 6, top + 4, 26 * a, fill=(255, 230, 80, 255))
                E(d, gx - w0 + 6, top + 4, 20 * a, fill=(255, 245, 170, 255))
                for j in range(6):
                    ang = j * math.pi / 3
                    L(d, [(gx - w0 + 6, top + 4), (gx - w0 + 6 + 18 * a * math.cos(ang), top + 4 + 18 * a * math.sin(ang))],
                      (255, 220, 60, 255), 2)
        # pitcher hovers over the glass being filled
        gi = min(self.n - 1, k) // self.per
        gx, gy = self.glasses[gi]
        prev_gi = max(0, min(self.n - 1, k - 1)) // self.per
        if prev_gi != gi and k > 0:
            u = _smooth((t - self.times[k - 1]) / 0.35)
            px0, py0 = self.glasses[prev_gi]
            gx, gy = _lerp(px0, gx, u), _lerp(py0, gy, u)
        pouring = k < self.n and self.times[k] - self.pour <= t < self.times[k]
        tilt = 0.6 if pouring else 0.15
        px, py = gx + 110, gy - 330
        if pouring:
            L(d, [(px - 80, py + 30), (gx + 6, gy - 30)], c1 + (230,), 14)
        c, s_ = math.cos(tilt), math.sin(tilt)

        def R(qx, qy):
            return px + qx * c + qy * s_, py - qx * s_ + qy * c
        P(d, [R(-70, -80), R(70, -80), R(80, 90), R(-80, 90)], fill=(220, 240, 255, 130))
        P(d, [R(-74, -10), R(74, -10), R(80, 90), R(-80, 90)], fill=c1 + (230,))
        L(d, [R(-70, -80), R(-80, 90), R(80, 90), R(70, -80)], (255, 255, 255, 230), 5)
        P(d, [R(-70, -80), R(-110, -60), R(-70, -50)], fill=(255, 255, 255, 200))
        A(d, *R(100, 0), 40, 50, 270, 450, (255, 255, 255, 230), 10)
        fx, fy = R(0, 30)
        face(d, fx, fy, 0.9, (-0.8, 0.6), blinking(t, self.blinks), "star" if self.ended(t) else ("happy" if pouring else "smile"))
        full = sum(1 for g in range(len(self.glasses)) if self.glass_level(g, t) >= 0.999)
        self.corner(big, f"{full}/{len(self.glasses)}", 940, 236, 56, (255, 255, 255), (200, 120, 30))
        return self.done(big, t, "CHEERS!", y=430)


# ------------------------------------------------------------------------------------------------ gears
class Gears(Toon):
    """Gears pop in one by one and mesh into a long whirring chain from a crank to a bell; the bell rings on the
    last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(26, min(40, int(self.t_end / 1.6)))
        gears = [(120.0, 300.0, 54.0)]
        dirx = 1
        while len(gears) < n:
            x, y, r = gears[-1]
            placed = False
            for attempt in range(80):
                nr = float(rng.choice([36, 42, 48, 54, 62]))
                horiz = 100 < x + dirx * (r + nr + 70) < 980 and attempt < 60
                ang = (0.0 if dirx > 0 else math.pi) + rng.uniform(-0.35, 0.35) if horiz else math.pi / 2 + rng.uniform(-0.3, 0.3)
                nx, ny = x + (r + nr - 4) * math.cos(ang), y + (r + nr - 4) * math.sin(ang)
                if not (80 < nx < 1000 and 270 < ny < 810):
                    continue
                if any(math.hypot(nx - gx, ny - gy) < nr + gr + 8 for gx, gy, gr in gears[:-1]):
                    continue
                gears.append((nx, ny, nr))
                if not horiz:
                    dirx = -dirx
                placed = True
                break
            if not placed:
                break
        self.gears = gears
        self.plan(len(gears) - 1, 1.6, 0.35)
        # each gear turns the other way to its neighbour, at a speed set by its size
        self.dir, self.ratio = [1], [1.0]
        for i in range(1, len(gears)):
            self.dir.append(-self.dir[-1])
            self.ratio.append(gears[0][2] / gears[i][2])
        self.phase = [0.0]
        for i in range(1, len(gears)):
            x0, y0, r0 = gears[i - 1]
            x1, y1, r1 = gears[i]
            self.phase.append(rng.uniform(0, 6.28))
        self.cols = [_hsv(rng.choice([0.08, 0.55, 0.0, 0.8, 0.33, 0.12]), 0.55, 0.95) for _ in gears]
        self._bg = gradient(self.w, self.h, [(0, (50, 60, 90)), (1, (30, 36, 60))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for x in range(0, 1080, 60):
            for y in range(160, 900, 60):
                E(bd, x + 30, y, 2.5, fill=(255, 255, 255, 30))

    def gear(self, d, x, y, r, rot, col, s=1.0):
        teeth = max(8, int(r / 6))
        pts = []
        for j in range(teeth * 2):
            a = rot + j * math.pi / teeth
            rr = (r + 8) if j % 2 == 0 else (r - 4)
            for da in (-0.32, 0.32):
                pts.append((x + rr * s * math.cos(a + da * math.pi / teeth), y + rr * s * math.sin(a + da * math.pi / teeth)))
        P(d, pts, fill=_mix(col, (0, 0, 0), 0.25) + (255,))
        E(d, x, y, (r - 2) * s, fill=col + (255,))
        E(d, x, y, r * 0.55 * s, fill=_mix(col, (0, 0, 0), 0.15) + (255,))
        for j in range(4):
            a = rot + j * math.pi / 2
            E(d, x + r * 0.3 * s * math.cos(a), y + r * 0.3 * s * math.sin(a), r * 0.1 * s, fill=_mix(col, (0, 0, 0), 0.35) + (255,))
        E(d, x, y, 7 * s, fill=(240, 240, 250, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        spin = 1.6 * t
        for i, (x, y, r) in enumerate(self.gears):
            appear = self.times[i - 1] if i else 0.0
            if t < appear:
                break
            a = t - appear
            s = back_out(min(1.0, a / 0.3))
            rot = self.dir[i] * spin * self.ratio[i] + self.phase[i]
            self.gear(d, x, y, r, rot, self.cols[i], s)
            if i % 5 == 0 or i == len(self.gears) - 1:
                face(d, x, y, r / 60, (0, 0), blinking(t + i, self.blinks), "grin" if a < 0.5 else "smile", blush=True)
        # crank at the first gear, bell after the last
        x0, y0, r0 = self.gears[0]
        ca = spin
        L(d, [(x0, y0), (x0 + 70 * math.cos(ca), y0 + 70 * math.sin(ca))], (200, 200, 220, 255), 10)
        E(d, x0 + 70 * math.cos(ca), y0 + 70 * math.sin(ca), 14, fill=(255, 90, 110, 255))
        xl, yl, rl = self.gears[-1]
        ring = self.ended(t)
        sw = 0.4 * math.sin((t - self.t_end) * 25) * math.exp(-(t - self.t_end) * 1.5) if ring else 0
        bx, by = xl, yl - rl - 40
        pop = back_out(min(1.0, max(0.0, t - self.t_end + 0.25) / 0.25))
        c, s_ = math.cos(sw), math.sin(sw)
        bell = [(px * pop, py * pop) for px, py in [(-50, 40), (50, 40), (36, -10), (24, -44), (0, -56), (-24, -44), (-36, -10)]]
        if pop > 0:
            P(d, [(bx + px * c - py * s_, by + px * s_ + py * c) for px, py in bell], fill=(255, 205, 60, 255))
            E(d, bx + 40 * s_, by + 46 * pop, 10 * pop, fill=(200, 140, 20, 255))
        if ring:
            a = t - self.t_end
            for j in range(3):
                A(d, bx, by, 70 + 40 * j + 120 * a, 50 + 30 * j + 90 * a, 200, 340, (255, 240, 160, int(255 * max(0, 1 - a))), 5)
        self.corner(big, f"{min(k + 1, len(self.gears))} gears", 900, 236, 48, (255, 230, 150), (40, 50, 80))
        return self.done(big, t, "DING DING!", y=560)


# ------------------------------------------------------------------------------------------------ balloons
class Balloons(Toon):
    """A pump puffs up balloon after balloon and ties them to a basket with a bunny in it; with the last one the
    basket floats away on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.nb = 9
        self.per = max(3, round(max(30, self.t_end / 1.3) / self.nb))
        self.plan(self.nb * self.per, 1.4, 0.35)
        self.cols = [_hsv(h, 0.55, 1.0) for h in np.linspace(0, 1, self.nb, endpoint=False)]
        rng.shuffle(self.cols)
        self.spots = []
        for i in range(self.nb):
            row = 0 if i < 4 else (1 if i < 7 else 2)
            idx = i if i < 4 else (i - 4 if i < 7 else i - 7)
            cnt = 4 if row == 0 else (3 if row == 1 else 2)
            self.spots.append((540 + (idx - (cnt - 1) / 2) * 120, 330 + row * 90))
        self._bg = gradient(self.w, self.h, [(0, (130, 200, 255)), (1, (200, 235, 255))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for x, y, s in ((140, 300, 0.8), (920, 380, 0.7), (300, 560, 0.5)):
            cloud(bd, x, y, s, 230)
        hills(bd, self.w, 800, 30, (110, 200, 110, 255), 0.4, 1.2)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        lift = 0.0
        if self.ended(t):
            a = t - self.t_end
            lift = 260 * a * a + 60 * a
        bx, by = 540, 730 - lift
        tied = k // self.per
        cur = min(self.nb - 1, tied)
        cur_size = (k % self.per) / self.per if tied < self.nb else 1.0
        # strings and balloons
        for i in range(self.nb):
            if i < tied:
                size = 1.0
            elif i == tied and k < self.n:
                size = 0.2 + 0.8 * cur_size
            else:
                continue
            sx, sy = self.spots[i]
            if i == tied:                                        # still on the pump
                sx, sy = 870, 480
            sx += 10 * math.sin(t * 1.3 + i)
            sy -= lift
            sq = spring(age, 0.08, 18, 7) if i == tied else 0
            r = 58 * size
            if i < tied:
                L(d, [(sx, sy + r), (bx + (i - 4) * 8, by - 60)], (255, 255, 255, 220), 3)
            E(d, sx, sy, r * (1 + sq), r * 1.18 * (1 - sq), fill=self.cols[i] + (255,))
            E(d, sx - r * 0.35, sy - r * 0.45, r * 0.22, r * 0.3, fill=(255, 255, 255, 120))
            P(d, [(sx - 9, sy + r * 1.18 + 10), (sx, sy + r * 1.1), (sx + 9, sy + r * 1.18 + 10)], fill=self.cols[i] + (255,))
            if size > 0.6:
                face(d, sx, sy + 6, r / 70, (0, 0.4), blinking(t + i, self.blinks), "grin" if i == tied else "smile", blush=True)
        # pump
        if k < self.n:
            press = max(0.0, 1 - abs(t - self.times[k] + 0.15) / 0.15)
            press = max(press, max(0.0, 1 - age / 0.12))
            px, py = 900, 640
            L(d, [(870, 540), (px, py - 60)], (90, 90, 110, 255), 8)
            RR(d, px - 34, py - 60, px + 34, py + 140, 12, fill=(80, 140, 230, 255))
            RR(d, px - 8, py - 140 + 50 * press, px + 8, py - 60, 4, fill=(180, 180, 200, 255))
            RR(d, px - 60, py - 156 + 50 * press, px + 60, py - 134 + 50 * press, 10, fill=(255, 90, 110, 255))
            RR(d, px - 60, py + 130, px + 60, py + 150, 8, fill=(60, 100, 190, 255))
        # basket with a bunny
        for sx in (-1, 1):
            E(d, bx + sx * 26, by - 120, 16, 44, fill=(250, 250, 255, 255))
            E(d, bx + sx * 26, by - 116, 8, 30, fill=(255, 190, 200, 255))
        E(d, bx, by - 70, 56, 50, fill=(250, 250, 255, 255))
        face(d, bx, by - 70, 0.85, (0, -0.8), blinking(t, self.blinks), "star" if self.ended(t) else "smile")
        RR(d, bx - 90, by - 40, bx + 90, by + 50, 18, fill=(200, 140, 80, 255))
        for j in range(3):
            L(d, [(bx - 90, by - 10 + j * 26), (bx + 90, by - 10 + j * 26)], (170, 110, 60, 255), 4)
        for j in range(5):
            L(d, [(bx - 70 + j * 35, by - 40), (bx - 70 + j * 35, by + 50)], (170, 110, 60, 255), 3)
        if not self.ended(t):
            E(d, bx, 790, 110, 14, fill=(0, 0, 0, 40))
        self.corner(big, f"{tied}/{self.nb}", 160, 236, 60, (255, 255, 255), (50, 90, 160))
        return self.done(big, t, "UP UP AWAY!", y=600)


# ------------------------------------------------------------------------------------------------ puppy
class Puppy(Toon):
    """Treats fly in from the side and a waggy puppy leaps to catch every one; a giant bone on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(32, int(self.t_end / 1.3))
        self.plan(n, 1.6, 0.35)
        self.fly = 0.8
        self.fur = rng.choice([((240, 200, 140), (200, 140, 90)), ((250, 250, 250), (60, 60, 70)), ((210, 150, 100), (150, 95, 60))])
        self.peak = [rng.uniform(200, 340) for _ in range(n)]
        self.kind = [rng.choice(["bone", "biscuit", "bone"]) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (140, 210, 255)), (0.6, (210, 240, 255)), (0.61, (130, 210, 110)), (1, (100, 180, 90))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        hills(bd, self.w, 640, 40, (150, 220, 130, 255), 0.6, 1.2, 690)
        for x, y, s in ((170, 280, 0.7), (760, 250, 0.6)):
            cloud(bd, x, y, s, 230, False)
        for x in (80, 1000):                                     # trees
            RR(bd, x - 16, 470, x + 16, 660, 8, fill=(140, 95, 60, 255))
            for ox, oy, r in ((-40, 450, 60), (40, 450, 60), (0, 400, 70)):
                E(bd, x + ox, oy, r, fill=(80, 170, 90, 255))
        for _ in range(16):
            x, y = rng.uniform(0, 1080), rng.uniform(700, 870)
            E(bd, x, y, 6, fill=(255, 255, 255, 230))
            E(bd, x, y, 3, fill=(255, 210, 60, 255))

    def treat(self, d, x, y, kind, rot, s=1.0):
        if kind == "biscuit":
            RR(d, x - 26 * s, y - 16 * s, x + 26 * s, y + 16 * s, 8, fill=(200, 140, 80, 255))
            for j in range(3):
                E(d, x - 12 * s + j * 12 * s, y, 3 * s, fill=(150, 95, 50, 255))
            return
        c, sn = math.cos(rot), math.sin(rot)
        for sx in (-1, 1):
            for sy in (-1, 1):
                E(d, x + sx * 26 * s * c - sy * 9 * s * sn, y + sx * 26 * s * sn + sy * 9 * s * c, 11 * s, fill=(250, 245, 230, 255))
        L(d, [(x - 24 * s * c, y - 24 * s * sn), (x + 24 * s * c, y + 24 * s * sn)], (250, 245, 230, 255), 14 * s)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        px, ground = 420, 780
        nxt = self.times[k] if k < self.n else None
        jump = 0.0
        if nxt is not None and nxt - 0.3 <= t < nxt:
            jump = hop(t - (nxt - 0.3), 120, 0.6)
        elif k and age < 0.3:
            jump = hop(age + 0.3, 120, 0.6)
        if self.ended(t):
            jump = hop((t - self.t_end) % 0.45, 60, 0.45)
        g = 1 + 0.2 * k / self.n
        c1, c2 = self.fur
        py = ground - 90 - jump
        E(d, px, ground + 6, 110 * (1 - jump / 300), 16, fill=(0, 0, 0, 50))
        wag = math.sin(t * (14 if age < 1 else 8)) * 0.6
        L(d, [(px - 100 * g, py + 10), (px - 140 * g - 20 * math.sin(wag), py - 40 + 30 * math.cos(wag))], c1 + (255,), 18)
        for lx in (-60, -20, 40, 80):
            RR(d, px + lx - 14, py + 30, px + lx + 14, py + 90 + jump * 0.3 * (1 if lx < 0 else -1) * 0, 12, fill=c1 + (255,))
        E(d, px, py + 20, 120 * g, 70 * g, fill=c1 + (255,))
        E(d, px + 20, py + 34, 70 * g, 36 * g, fill=(255, 250, 240, 255))
        hx, hy = px + 110, py - 50
        E(d, hx, hy, 74, 66, fill=c1 + (255,))
        for sx in (-1, 1):
            flap = 10 * math.sin(t * 10 + sx) if jump > 0 else 0
            E(d, hx + sx * 64, hy - 10 + flap, 26, 48, fill=c2 + (255,))
        E(d, hx + 30, hy + 26, 34, 26, fill=(255, 250, 240, 255))
        E(d, hx + 42, hy + 10, 12, 9, fill=(50, 40, 50, 255))
        open_mouth = nxt is not None and nxt - 0.35 <= t < nxt
        if open_mouth:
            E(d, hx + 30, hy + 44, 18, 14, fill=(120, 40, 60, 255))
        mood = "star" if self.ended(t) else ("happy" if age < 0.5 else "smile")
        face(d, hx - 6, hy - 6, 1.0, (0.8, -0.5), blinking(t, self.blinks), mood, blush=True)
        # the treat in the air / in the mouth
        if nxt is not None and nxt - self.fly <= t < nxt:
            u = (t - (nxt - self.fly)) / self.fly
            tx, ty = hx + 40, ground - 90 - 120 - 40
            x = _lerp(1120, tx, u)
            y = _lerp(380, ty, u) - self.peak[k] * 4 * u * (1 - u)
            self.treat(d, x, y, self.kind[k], u * 8)
        elif k and age < 0.4:
            self.treat(d, hx + 46, hy + 40, self.kind[k - 1], 0.2, 0.8)
            self.float_text(big, hx + 60, hy - 120, "chomp!", age, 0.4, 36, (255, 255, 255), (150, 90, 40))
        if self.ended(t):
            a = t - self.t_end
            s = back_out(min(1.0, a / 0.3))
            self.treat(d, hx + 30, hy - 200, "bone", 0.0, 3.0 * s)
            for j in range(3):
                heart(d, hx - 120 + j * 120, hy - 300 - 90 * a, 22, (255, 90, 130, int(255 * max(0, 1 - a))))
        self.counter(big, f"{k} treats", 214, 70, (255, 255, 255), (150, 90, 40), bump=1 - min(1, age * 4))
        return self.done(big, t, "GOOD PUP!", y=430)


# ------------------------------------------------------------------------------------------------ robot
class Robot(Toon):
    """Parts zoom in and bolt together into a friendly robot; it powers up and waves on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        parts = ["footL", "footR", "legL", "legR", "hips", "body", "panel", "armL", "armR", "handL", "handR", "neck",
                 "head", "earL", "earR", "visor", "antenna"]
        want = max(32, int(self.t_end / 1.3))
        bolts = want - len(parts)
        seq = []
        per = bolts / len(parts)
        acc = 0.0
        for p in parts:
            seq.append(("part", p))
            acc += per
            while acc >= 1:
                seq.append(("bolt", p))
                acc -= 1
        self.seq = seq
        self.plan(len(seq), 1.4, 0.35)
        self.fly = 0.5
        self.col = rng.choice([(90, 170, 255), (255, 120, 140), (120, 220, 160), (255, 190, 80)])
        self.part_t = {}
        bolt_n = {}
        self.bolts = []
        for i, (kind, p) in enumerate(seq):
            if kind == "part":
                self.part_t[p] = self.times[i]
            else:
                bolt_n[p] = bolt_n.get(p, 0) + 1
                self.bolts.append((p, bolt_n[p], self.times[i]))
        self._bg = gradient(self.w, self.h, [(0, (40, 46, 80)), (1, (24, 28, 54))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for x in range(0, 1080, 54):
            L(bd, [(x, 150), (x, 880)], (255, 255, 255, 10), 2)
        for y in range(150, 880, 54):
            L(bd, [(0, y), (1080, y)], (255, 255, 255, 10), 2)
        RR(bd, 0, 830, self.w, self.h, 0, fill=(60, 66, 100, 255))
        for i in range(0, 1080, 80):
            P(bd, [(i, 830), (i + 40, 830), (i + 10, 880), (i - 30, 880)], fill=(255, 200, 60, 120))

    GEOM = {"footL": (450, 810, 80, 40), "footR": (630, 810, 80, 40), "legL": (465, 740, 40, 100), "legR": (615, 740, 40, 100),
            "hips": (540, 680, 190, 40), "body": (540, 560, 240, 200), "panel": (540, 570, 130, 90),
            "armL": (385, 555, 36, 150), "armR": (695, 555, 36, 150), "handL": (385, 650, 34, 34), "handR": (695, 650, 34, 34),
            "neck": (540, 450, 50, 30), "head": (540, 370, 200, 140), "earL": (432, 370, 26, 50), "earR": (648, 370, 26, 50),
            "visor": (540, 365, 150, 60), "antenna": (540, 285, 8, 40)}

    def draw_part(self, d, p, ox, oy, t, s=1.0, wave=0.0):
        x, y, w, h = self.GEOM[p]
        x, y = x + ox, y + oy
        w, h = w * s, h * s
        col = self.col
        dark = _mix(col, (0, 0, 0), 0.3)
        metal, metal_d = (200, 205, 225), (150, 155, 180)
        if p.startswith("foot"):
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 16, fill=dark + (255,))
        elif p.startswith("leg") or p == "neck":
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 10, fill=metal + (255,))
            for j in range(3):
                L(d, [(x - w / 2, y - h / 2 + (j + 1) * h / 4), (x + w / 2, y - h / 2 + (j + 1) * h / 4)], metal_d + (255,), 3)
        elif p == "hips":
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 14, fill=dark + (255,))
        elif p == "body":
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 34, fill=dark + (255,))
            RR(d, x - w / 2, y - h / 2, x + w / 2 - 12, y + h / 2 - 12, 34, fill=col + (255,))
        elif p == "panel":
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 14, fill=(40, 44, 70, 255))
            on = self.ended(t)
            for j in range(3):
                lit = on or int(t * 3 + j) % 3 == 0
                E(d, x - 36 + j * 36, y - 14, 12, fill=((120, 255, 160) if j == 0 else (255, 220, 80) if j == 1 else (255, 100, 120)) + ((255,) if lit else (90,)))
            heart(d, x, y + 22, 14, (255, 90, 130, 255 if on else 120))
        elif p.startswith("arm"):
            ang = wave if p == "armR" else 0.0
            c, s_ = math.cos(ang), math.sin(ang)
            top = (x, y - h / 2)
            end = (top[0] + h * s_, top[1] + h * c)
            L(d, [top, end], metal + (255,), w)
            E(d, top[0], top[1], w * 0.7, fill=dark + (255,))
        elif p.startswith("hand"):
            ang = wave if p == "handR" else 0.0
            if p == "handR" and ang:
                ax, ay, aw, ah = self.GEOM["armR"]
                tx, ty = ax + ox, ay + oy - ah / 2
                x, y = tx + (ah + 10) * math.sin(ang), ty + (ah + 10) * math.cos(ang)
            E(d, x, y, w, fill=dark + (255,))
            E(d, x, y + 8, w * 0.5, fill=(40, 44, 70, 255))
        elif p == "head":
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 40, fill=dark + (255,))
            RR(d, x - w / 2, y - h / 2, x + w / 2 - 10, y + h / 2 - 10, 40, fill=col + (255,))
        elif p.startswith("ear"):
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 10, fill=metal + (255,))
        elif p == "visor":
            RR(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, 26, fill=(30, 34, 60, 255))
            on = _smooth((t - self.t_end) / 0.2)
            eye = _mix((90, 110, 150), (120, 255, 220), on)
            if on > 0.5:
                face(d, x, y + 2, 1.1, (0, 0), False, "happy", blush=False, ink=eye + (255,))
            else:
                for sx in (-1, 1):
                    E(d, x + sx * 34, y - 4, 12, fill=eye + (255,))
        elif p == "antenna":
            L(d, [(x, y + h / 2), (x, y - h / 2)], metal + (255,), 6)
            blink = 0.5 + 0.5 * math.sin(t * 8)
            E(d, x, y - h / 2 - 12, 14, fill=(255, 90, 110, int(140 + 115 * blink)))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        wave = 0.0
        if self.ended(t):
            wave = 2.4 + 0.4 * math.sin((t - self.t_end) * 12)
        bob = 0.0
        if self.ended(t):
            bob = -hop((t - self.t_end) % 0.5, 20, 0.5)
        order = ["armL", "legL", "legR", "footL", "footR", "hips", "body", "panel", "armR", "handL", "handR", "neck", "earL",
                 "earR", "head", "visor", "antenna"]
        for p in order:
            tp = self.part_t[p]
            if t >= tp:
                a = t - tp
                s = 1 + spring(a, 0.08, 20, 9)
                self.draw_part(d, p, 0, bob, t, s, wave if p in ("armR", "handR") else 0.0)
            elif t >= tp - self.fly:
                u = (t - (tp - self.fly)) / self.fly
                x, y, w, h = self.GEOM[p]
                sx = -500 if x < 540 else 500
                if x == 540:
                    sx = 0
                sy = -600 if x == 540 else -200
                e = _ease(u)
                self.draw_part(d, p, sx * (1 - e), sy * (1 - e) + bob, t, 1.0)
        for p, j, tb in self.bolts:
            if t < tb or t < self.part_t[p]:
                continue
            x, y, w, h = self.GEOM[p]
            bx = x + (-w / 2 + 14 if j % 2 else w / 2 - 14) * 0.9
            by = y + (-h / 2 + 14 if j <= 2 else h / 2 - 14) * 0.8 + bob
            a = t - tb
            rot = max(0.0, 1 - a / 0.3) * 12
            E(d, bx, by, 8, fill=(230, 232, 245, 255))
            L(d, [(bx - 5 * math.cos(rot), by - 5 * math.sin(rot)), (bx + 5 * math.cos(rot), by + 5 * math.sin(rot))], (120, 125, 150, 255), 3)
            if a < 0.3:
                sparkle(d, bx, by, a, 0.3, (255, 240, 160), 6, 24)
        if self.ended(t):
            self.float_text(big, 790, 330, "HELLO!", t - self.t_end, 0.9, 48, (120, 255, 220), (30, 40, 80))
        self.counter(big, f"{int(100 * k / self.n)}%", 214, 76, (120, 255, 220), (30, 40, 80))
        return self.done(big, t, "ONLINE!", y=470)


# ------------------------------------------------------------------------------------------------ pusher
class Pusher(Toon):
    """An arcade coin pusher: coins drop on the shelf, the pusher shoves, and coins tumble over the edge into the
    tray one by one; jackpot on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(36, int(self.t_end / 1.1))
        self.plan(n, 1.4, 0.35)
        self.carpet = [(rng.uniform(-1, 1), rng.random()) for _ in range(70)]
        self.fall_x = [rng.uniform(-0.8, 0.8) for _ in range(n)]
        self.tray = [(rng.uniform(250, 830), rng.uniform(0, 1)) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (90, 30, 110)), (1, (40, 14, 60))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 90, 170, 990, 880, 40, fill=(230, 60, 110, 255))
        RR(bd, 120, 200, 960, 880, 26, fill=(30, 20, 50, 255))
        for j in range(18):
            E(bd, 110 + j * 51, 186, 8, fill=(255, 230, 120, 255) if j % 2 else (255, 255, 255, 255))
        RR(bd, 200, 760, 880, 860, 20, fill=(70, 50, 90, 255))           # tray
        RR(bd, 200, 760, 880, 776, 10, fill=(110, 90, 130, 255))

    def shelf_xy(self, xn, u):
        """Shelf position: xn in -1..1 across, u in 0..1 back to front (perspective)."""
        y = _lerp(380, 640, u)
        half = _lerp(250, 360, u)
        return 540 + xn * half, y, _lerp(0.7, 1.0, u)

    def coin_flat(self, d, x, y, s, a=255):
        E(d, x, y + 6 * s, 38 * s, 15 * s, fill=(180, 110, 10, a))
        E(d, x, y, 38 * s, 15 * s, fill=(255, 200, 40, a))
        E(d, x, y, 26 * s, 9 * s, fill=(255, 225, 110, a))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        push = 0.5 + 0.5 * math.sin(t * 2.6)
        # shelf
        P(d, [(290, 380), (790, 380), (900, 640), (180, 640)], fill=(170, 175, 200, 255))
        P(d, [(180, 640), (900, 640), (900, 668), (180, 668)], fill=(120, 125, 150, 255))
        # pusher block at the back
        pf = 380 + 40 * push
        P(d, [(300, 300), (780, 300), (780 + 20 * push, pf), (300 - 20 * push, pf)], fill=(240, 90, 130, 255))
        P(d, [(300 - 20 * push, pf - 18), (780 + 20 * push, pf - 18), (780 + 20 * push, pf), (300 - 20 * push, pf)], fill=(200, 60, 100, 255))
        # carpet of coins creeping forward (one row's worth per coin that falls)
        drift = (k + min(1.0, age / 0.5) - 1 if k else 0) * 0.02
        for xn, u0 in self.carpet:
            u = (u0 + drift) % 1.0
            u = 0.12 + 0.86 * u
            x, y, s = self.shelf_xy(xn * 0.9, u)
            if y > pf + 6:
                self.coin_flat(d, x, y, s)
        # coin that tips over the edge at its time, and the next one teetering
        for i in range(max(0, k - 1), min(self.n, k + 1)):
            tc = self.times[i]
            x, y, s = self.shelf_xy(self.fall_x[i], 0.99)
            if t < tc and i == k:
                tip = max(0.0, 1 - (tc - t) / 0.5)
                self.coin_flat(d, x, y + 6 * tip, 1.0)
            elif 0 <= t - tc < 0.5:
                a = (t - tc) / 0.5
                tx, ty = self.tray[i][0], 800
                cx = _lerp(x, tx, a)
                cy = y + (ty - y) * a * a
                k2 = abs(math.cos(a * 9))
                E(d, cx, cy, 30 * max(0.25, k2), 30, fill=(255, 200, 40, 255))
                E(d, cx, cy, 20 * max(0.25, k2), 20, fill=(255, 225, 110, 255))
        # tray pile
        for i in range(min(k, 60)):
            tx, r = self.tray[i]
            ty = 818 - r * 20 - (i // 15) * 8
            self.coin_flat(d, tx, ty, 0.7)
        # coin slot drops a new coin on the shelf now and then
        sx = 540 + 200 * math.sin(t * 0.9)
        RR(d, sx - 50, 220, sx + 50, 250, 10, fill=(255, 210, 60, 255))
        drop = (t * 1.2) % 1
        cy = _lerp(250, 400, drop * drop)
        if cy < pf + 30:
            E(d, sx, cy, 26, 26 * abs(math.cos(drop * 6)) + 4, fill=(255, 200, 40, 255))
        self.counter(big, f"${k * 25:,}", 300, 84, (255, 230, 120), (90, 30, 90), bump=1 - min(1, age * 4))
        if k:
            self.float_text(big, 540, 720, "+$25", age, 0.5, 42, (255, 255, 255), (90, 30, 90))
        if self.ended(t):
            a = t - self.t_end
            for j in range(18):
                ang = -math.pi * (0.1 + 0.8 * j / 17)
                r = 80 + 420 * a
                coin(d, 540 + math.cos(ang) * r, 640 + math.sin(ang) * r + 600 * a * a, 20, t * 8 + j)
        return self.done(big, t, "JACKPOT!", y=520)


# ------------------------------------------------------------------------------------------------ volcano
class Volcano(Toon):
    """A model volcano with a nervous face gets spoon after spoon of fizz; the pressure needle climbs and it erupts
    in rainbow foam on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.35))
        self.plan(n, 1.4, 0.35)
        self.fall = 0.55
        self.kind = [rng.choice(["soda", "vinegar", "soda", "glitter"]) for _ in range(n)]
        self.foam = [(rng.uniform(-1.0, 1.0), rng.uniform(900, 1500), _hsv(rng.random(), 0.5, 1.0), rng.uniform(22, 44)) for _ in range(80)]
        self._bg = gradient(self.w, self.h, [(0, (255, 225, 200)), (1, (250, 190, 170))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 0, 800, self.w, self.h, 0, fill=(150, 100, 70, 255))
        RR(bd, 0, 800, self.w, 816, 0, fill=(180, 125, 90, 255))
        for i in range(5):                                       # science-fair poster
            RR(bd, 760, 300, 1000, 600, 16, fill=(255, 255, 255, 255))
        RR(bd, 780, 320, 980, 360, 8, fill=(120, 180, 255, 255))
        for j in range(4):
            RR(bd, 790, 380 + j * 50, 970, 400 + j * 50, 6, fill=(230, 230, 240, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        p = k / self.n
        shake = (2 + 10 * p) * math.sin(t * 50) * (1 if k else 0) * (0.3 + 0.7 * max(0.0, 1 - age / 0.4))
        if self.ended(t):
            shake = 0
        vx, vy = 400 + shake, 800
        # foam eruption behind the cone first
        erupt = self.ended(t)
        if erupt:
            a = t - self.t_end
            for xn, sp, col, r in self.foam:
                x = vx + xn * sp * 0.45 * a
                y = vy - 330 - sp * a + 1400 * a * a
                if y < vy:
                    E(d, x, y, r * (1 + a), fill=col + (255,))
        # cone
        P(d, [(vx - 260, vy), (vx - 70, vy - 330), (vx + 70, vy - 330), (vx + 260, vy)], fill=(140, 95, 70, 255))
        P(d, [(vx - 260, vy), (vx - 70, vy - 330), (vx - 10, vy - 330), (vx - 120, vy)], fill=(165, 115, 85, 255))
        level = min(1.0, p) * 60
        E(d, vx, vy - 330, 70, 18, fill=(90, 60, 50, 255))
        if k:
            E(d, vx, vy - 330 - level * 0.2, 60, 12, fill=(255, 140, 170, 255))
        for j in range(4):                                       # dribbles grow
            ln = 40 + 120 * p * (0.5 + 0.5 * ((j * 7) % 3) / 2)
            x0 = vx - 50 + j * 34
            RR(d, x0 - 10, vy - 334, x0 + 10, vy - 330 + ln * (1 if p > 0.25 else 0), 10, fill=(255, 140, 170, 255))
        mood = "star" if erupt else ("wow" if p > 0.75 else ("o" if age < 0.3 else "smile"))
        face(d, vx, vy - 150, 1.8, (0.4, -0.8), blinking(t, self.blinks), mood)
        # spoon / dropper over the crater
        if k < self.n:
            tc = self.times[k]
            kd = self.kind[k]
            tip = max(0.0, 1 - abs(t - (tc - self.fall)) / 0.2)
            sx, sy = vx + 120, vy - 470
            if kd == "vinegar":
                RR(d, sx - 18, sy - 90, sx + 18, sy, 8, fill=(220, 240, 255, 220))
                RR(d, sx - 22, sy - 120, sx + 22, sy - 90, 10, fill=(255, 90, 110, 255))
            else:
                L(d, [(sx + 160, sy - 60), (sx + 20, sy)], (200, 200, 215, 255), 14)
                c, s_ = math.cos(0.6 * tip), math.sin(0.6 * tip)
                E(d, sx, sy, 40, 18, fill=(200, 200, 215, 255))
                E(d, sx, sy - 4, 32, 12, fill=(255, 255, 255, 255) if kd == "soda" else (255, 200, 240, 255))
            if t >= tc - self.fall:
                u = (t - (tc - self.fall)) / self.fall
                y = _lerp(sy, vy - 330, u * u)
                x = _lerp(sx, vx, u)
                if kd == "vinegar":
                    E(d, x, y, 10, 14, fill=(200, 230, 255, 255))
                elif kd == "soda":
                    for j in range(5):
                        E(d, x + (j - 2) * 8, y + (j % 2) * 6, 7, fill=(255, 255, 255, 255))
                else:
                    for j in range(5):
                        star(d, x + (j - 2) * 12, y + (j % 2) * 8, 8, _hsv(j / 5, 0.6, 1.0) + (255,), t * 4)
        if k and age < 0.5:                                      # fizz
            for j in range(8):
                ph = age / 0.5
                E(d, vx - 40 + j * 12, vy - 340 - 80 * ph * (0.5 + (j % 3) * 0.25), 8 * (1 - ph) + 2,
                  fill=(255, 200, 220, int(255 * (1 - ph))))
        # pressure gauge
        gx, gy = 820, 720
        E(d, gx, gy, 86, fill=(60, 60, 80, 255))
        E(d, gx, gy, 74, fill=(250, 250, 255, 255))
        for j in range(4):
            a0, a1 = math.pi * (0.85 + 1.3 * j / 4), math.pi * (0.85 + 1.3 * (j + 1) / 4)
            A(d, gx, gy, 64, 64, math.degrees(a0), math.degrees(a1), _mix((120, 220, 120), (255, 80, 80), j / 3) + (255,), 10)
        na = math.pi * (0.85 + 1.3 * min(1.0, p)) + (0.05 * math.sin(t * 40) if p > 0.8 else 0)
        L(d, [(gx, gy), (gx + 56 * math.cos(na), gy + 56 * math.sin(na))], (40, 40, 60, 255), 6)
        E(d, gx, gy, 9, fill=(40, 40, 60, 255))
        self.corner(big, f"{int(100 * p)}%", 820, 600, 44, (255, 255, 255), (150, 60, 60))
        return self.done(big, t, "KABOOM!", y=420)
