"""Split-screen games, set 2 (Kieron 2026-11-26: at least 50 hooking, playful games, none repeated within 4 videos).

chicks, claw, mole, pixel, puzzle, train, aquarium, bridge, hamster, gems, cauldron, fireworks, frog, penguin.
Same contract as the others: planned backwards so the goal lands on the last word; .t_end, .events, frame(t).
All original scenes drawn in code."""
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .game import _ease
from .toons import (INK, WHITE, A, E, L, P, RR, S, Toon, _hsv, _lerp, _mix, _smooth, back_out, blinking, cloud, coin,
                    face, gradient, heart, hills, hop, sparkle, spring, star)


# ------------------------------------------------------------------------------------------------ chicks
class Chicks(Toon):
    """A tray of eggs wobble, crack and hatch fluffy chicks one by one; the last chick hatches on the last word."""

    COLS, ROWS = 8, 5

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.sp = 116
        self.ox = 540 - (self.COLS - 1) * self.sp / 2
        self.oy = 330
        cells = [(c, r) for r in range(self.ROWS) for c in range(self.COLS)]
        rng.shuffle(cells)
        self.order = cells
        self.idx = {c: i for i, c in enumerate(cells)}
        self.plan(len(cells), 1.6, 0.4)
        self.egg = {c: _hsv(rng.choice([0.08, 0.1, 0.55, 0.9, 0.3, 0.12]), rng.uniform(0.1, 0.3), 1.0) for c in cells}
        self.chick = {c: rng.choice([(255, 220, 80), (255, 230, 120), (255, 210, 90)]) for c in cells}
        self.chick[cells[-1]] = (255, 170, 210)                # the last one is pink
        self._bg = gradient(self.w, self.h, [(0, (255, 236, 200)), (1, (250, 200, 150))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, self.ox - 80, self.oy - 70, self.ox + (self.COLS - 1) * self.sp + 80,
           self.oy + (self.ROWS - 1) * self.sp + 80, 40, fill=(200, 160, 110, 255))
        for c, r in cells:
            x, y = self.ox + c * self.sp, self.oy + r * self.sp
            E(bd, x, y + 30, 50, 26, fill=(160, 120, 80, 255))
            E(bd, x, y + 26, 44, 20, fill=(130, 95, 60, 255))
        for _ in range(40):                                     # straw
            x, y = rng.uniform(0, 1080), rng.uniform(780, 880)
            L(bd, [(x, y), (x + rng.uniform(-40, 40), y + rng.uniform(-10, 10))], (240, 200, 90, 200), 4)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        for r in range(self.ROWS):
            for c in range(self.COLS):
                cell = (c, r)
                x, y = self.ox + c * self.sp, self.oy + r * self.sp
                tc = self.times[self.idx[cell]]
                a = t - tc
                if a < 0:
                    wob = 0.0
                    if a > -0.7:
                        wob = math.sin(t * 30) * 0.18 * (1 + a / 0.7)
                    self.egg_draw(d, x, y, cell, wob, crack=a > -0.35)
                else:
                    # bottom shell stays, top shell flies off, chick pops up
                    pop = back_out(min(1.0, a / 0.25))
                    cy = y + 10 - 26 * pop - hop(a - 0.25, 12, 0.3)
                    if self.ended(t):
                        cy -= hop((t - self.t_end + c * 0.05) % 0.5, 24, 0.5)
                    self.chick_draw(d, x, cy, cell, t, a)
                    col = self.egg[cell] + (255,)
                    d.chord([(x - 38) * S, (y - 20) * S, (x + 38) * S, (y + 46) * S], 0, 180, fill=col)
                    P(d, [(x - 38, y + 12), (x - 24, y + 2), (x - 10, y + 12), (x + 6, y + 2), (x + 22, y + 12), (x + 38, y + 4),
                          (x + 38, y + 14), (x - 38, y + 14)], fill=col)
                    if a < 0.6:
                        u = a / 0.6
                        sx = x + 50 * u * (1 if c % 2 else -1)
                        sy = y - 40 - 120 * u + 200 * u * u
                        d.chord([(sx - 30) * S, (sy - 30) * S, (sx + 30) * S, (sy + 26) * S], 180, 360, fill=col)
                        self.float_text(big, x, y - 60, "peep!", a, 0.6, 30, (255, 255, 255), (200, 120, 40))
        self.counter(big, f"{k} / {self.n}", 214, 70, (255, 255, 255), (200, 120, 40), bump=1 - min(1, self.age(t) * 4))
        return self.done(big, t, "HATCHED!", y=560)

    def egg_draw(self, d, x, y, cell, wob, crack):
        c, s = math.cos(wob), math.sin(wob)
        pts = []
        for i in range(28):
            a = 2 * math.pi * i / 28
            ex, ey = 36 * math.cos(a), (44 if math.sin(a) < 0 else 36) * math.sin(a) - 4
            pts.append((x + ex * c - (ey - 30) * s, y + 30 + ex * s + (ey - 30) * c))
        col = self.egg[cell]
        P(d, pts, fill=_mix(col, (180, 140, 120), 0.3) + (255,))
        P(d, [(px - 3, py - 3) for px, py in pts], fill=col + (255,))
        E(d, x - 12 + 30 * s, y - 16, 8, 12, fill=(255, 255, 255, 170))
        if crack:
            L(d, [(x - 22, y - 2), (x - 10, y + 8), (x, y - 4), (x + 10, y + 8), (x + 22, y - 2)], (120, 90, 70, 255), 3)

    def chick_draw(self, d, x, y, cell, t, a):
        col = self.chick[cell]
        E(d, x, y, 34, fill=col + (255,))
        E(d, x - 10, y - 12, 12, 8, fill=(255, 255, 230, 200))
        for j in range(3):
            L(d, [(x - 4 + j * 4, y - 32), (x - 8 + j * 8, y - 46)], col + (255,), 4)
        P(d, [(x - 9, y + 2), (x + 9, y + 2), (x, y + 14)], fill=(255, 140, 40, 255))
        for sx in (-1, 1):
            E(d, x + sx * 13, y - 8, 5.5, fill=INK)
            E(d, x + sx * 13 - 1.5, y - 10, 2, fill=WHITE)
            E(d, x + sx * 22, y + 6, 6, 3.5, fill=(255, 120, 150, 150))
        flap = math.sin(t * 20) * 6 if a < 0.6 or self.ended(t) else 0
        for sx in (-1, 1):
            E(d, x + sx * 32, y + 6 - flap, 10, 16, fill=_mix(col, (230, 150, 40), 0.2) + (255,))


# ------------------------------------------------------------------------------------------------ claw
class Claw(Toon):
    """A prize claw dips into a heap of plush critters and drops each one down the chute; last prize on the last word."""

    RAIL = 250
    CHUTE = 170

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(20, int(self.t_end / 2.2))
        self.plan(n, 2.4, 0.3)
        heap = []
        for row in range(6):
            y = 800 - row * 48
            x = 310 + (row % 2) * 34 + row * 12
            while x < 990 - row * 26:
                if row < 3 or rng.random() < 0.9 - row * 0.1:
                    heap.append((x + rng.uniform(-8, 8), y + rng.uniform(-6, 6), _hsv(rng.random(), 0.45, 1.0),
                                 rng.choice(["bear", "blob", "bunny", "star"])))
                x += 68
        # prizes are taken from the top of the heap first
        order = sorted(range(len(heap)), key=lambda i: heap[i][1] + rng.uniform(-30, 30))
        n = min(n, len(heap) - 8)
        self.plan(n, 2.4, 0.3)
        self.heap = heap
        self.take = order[:n]
        while len(self.take) < n:
            self.take.append(order[len(self.take) % len(order)])
        self.taken_at = {}
        for j, i in enumerate(self.take):
            self.taken_at.setdefault(i, j)
        self._bg = gradient(self.w, self.h, [(0, (90, 40, 140)), (1, (40, 20, 80))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 40, 180, 1040, 870, 30, fill=(255, 120, 180, 255))
        RR(bd, 66, 206, 1014, 844, 20, fill=(70, 160, 220, 255))
        RR(bd, 66, 206, 1014, 844, 20, fill=(200, 240, 255, 50))
        for j in range(22):
            E(bd, 70 + j * 45, 194, 7, fill=(255, 240, 150, 255) if j % 2 else (255, 255, 255, 255))
        # chute
        RR(bd, self.CHUTE - 90, 600, self.CHUTE + 90, 844, 10, fill=(60, 40, 90, 255))
        RR(bd, self.CHUTE - 100, 580, self.CHUTE + 100, 610, 8, fill=(255, 210, 60, 255))
        RR(bd, 66, self.RAIL - 10, 1014, self.RAIL + 8, 6, fill=(170, 170, 190, 255))

    def plush(self, d, x, y, col, kind, t, s=1.0, mood="smile"):
        c = col + (255,)
        if kind == "bear":
            for sx in (-1, 1):
                E(d, x + sx * 22 * s, y - 26 * s, 12 * s, fill=c)
        elif kind == "bunny":
            for sx in (-1, 1):
                E(d, x + sx * 12 * s, y - 40 * s, 8 * s, 20 * s, fill=c)
        elif kind == "star":
            star(d, x, y, 42 * s, c, 0.0, 0.55)
        if kind != "star":
            E(d, x, y, 34 * s, 31 * s, fill=c)
        E(d, x - 10 * s, y - 12 * s, 10 * s, 6 * s, fill=(255, 255, 255, 110))
        face(d, x, y + 2 * s, 0.6 * s, (0, 0), False, mood)

    def claw_pos(self, t):
        """(x, y, open 0..1, held prize index or None)."""
        k = self.k(t)
        if k >= self.n:
            return self.CHUTE, self.RAIL + 40, 1.0, None
        t0 = self.times[k - 1] if k else 0.4
        t1 = self.times[k]
        span = t1 - t0
        i = self.take[k]
        tx, ty = self.heap[i][0], self.heap[i][1] - 60
        u = (t - t0) / span
        top = self.RAIL + 40
        if u < 0.28:
            v = _smooth(u / 0.28)
            return _lerp(self.CHUTE, tx, v), top, 1.0, None
        if u < 0.48:
            v = _smooth((u - 0.28) / 0.2)
            return tx, _lerp(top, ty, v), 1.0, None
        if u < 0.56:
            v = (u - 0.48) / 0.08
            return tx, ty, 1 - v, None
        if u < 0.74:
            v = _smooth((u - 0.56) / 0.18)
            return tx, _lerp(ty, top, v), 0.0, i
        if u < 0.95:
            v = _smooth((u - 0.74) / 0.21)
            return _lerp(tx, self.CHUTE, v), top, 0.0, i
        return self.CHUTE, top, (u - 0.95) / 0.05, None

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        cx, cy, op, held = self.claw_pos(t)
        held_now = {self.take[j] for j in range(k)}
        for i, (x, y, col, kind) in enumerate(self.heap):
            if i in held_now or i == held:
                continue
            look = ((cx - x) / 500, -0.8)
            self.plush(d, x, y, col, kind, t, 1.0, "wow" if abs(cx - x) < 70 and cy > y - 140 else "smile")
        # last dropped prize sliding down the chute
        if k:
            a = self.age(t)
            if a < 0.5:
                x, y, col, kind = self.heap[self.take[k - 1]]
                self.plush(d, self.CHUTE, _lerp(self.RAIL + 110, 760, min(1, a / 0.35)), col, kind, t, 1.0, "grin")
        # cable + claw
        L(d, [(cx, self.RAIL), (cx, cy - 30)], (90, 90, 110, 255), 7)
        RR(d, cx - 50, self.RAIL - 26, cx + 50, self.RAIL + 18, 10, fill=(230, 230, 240, 255))
        RR(d, cx - 36, cy - 46, cx + 36, cy - 6, 12, fill=(200, 200, 215, 255))
        E(d, cx, cy - 26, 10, fill=(255, 90, 120, 255))
        if held is not None:
            x, y, col, kind = self.heap[held]
            self.plush(d, cx, cy + 44, col, kind, t, 1.0, "grin")
        spread = 22 + 34 * op
        for sx in (-1, 1):
            L(d, [(cx + sx * 18, cy - 12), (cx + sx * (18 + spread), cy + 30), (cx + sx * (8 + spread * 0.6), cy + 70)],
              (170, 170, 190, 255), 12)
        self.counter(big, f"{k} prizes", 340, 64, (255, 240, 150), (90, 30, 90), bump=1 - min(1, self.age(t) * 4))
        return self.done(big, t, "WINNER!", y=520)


# ------------------------------------------------------------------------------------------------ mole
class Mole(Toon):
    """Cheeky moles pop out of their holes and a squeaky mallet bonks each one; the golden mole on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(34, int(self.t_end / 1.15))
        self.plan(n, 1.6, 0.4)
        self.holes = [(250 + c * 290, 440 + r * 175) for r in range(3) for c in range(3)]
        seq, last = [], -1
        for _ in range(n):
            h = rng.randrange(9)
            while h == last:
                h = rng.randrange(9)
            seq.append(h)
            last = h
        self.seq = seq
        self.up = 0.85
        self._bg = gradient(self.w, self.h, [(0, (130, 210, 110)), (1, (80, 170, 80))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(120):
            x, y = rng.uniform(0, 1080), rng.uniform(150, 880)
            L(bd, [(x, y), (x + 4, y - 14)], (60, 140, 60, 140), 3)
        for _ in range(12):
            x, y = rng.uniform(0, 1080), rng.uniform(300, 880)
            for j in range(5):
                a = j * 2 * math.pi / 5
                E(bd, x + 8 * math.cos(a), y + 8 * math.sin(a), 7, fill=(255, 255, 255, 220))
            E(bd, x, y, 5, fill=(255, 210, 60, 255))
        for x, y in self.holes:
            E(bd, x, y + 30, 100, 36, fill=(110, 70, 40, 255))
            E(bd, x, y + 28, 86, 28, fill=(40, 26, 20, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        # moles: up from tc - up to tc, then dizzy and back down
        hole_state = {}
        for i, tc in enumerate(self.times):
            if tc - self.up <= t < tc + 0.5:
                hole_state[self.seq[i]] = (i, t - tc)
        for h, (x, y) in enumerate(self.holes):
            if h not in hole_state:
                continue
            i, a = hole_state[h]
            if a < 0:
                rise = back_out(min(1.0, (a + self.up) / 0.22))
            else:
                rise = 1 - _smooth((a - 0.18) / 0.3)
            gold = i == self.n - 1
            body = (255, 205, 60) if gold else (150, 100, 70)
            # draw the mole on its own layer, keep only what is above the hole's middle line, then the front lip
            box = (int((x - 130) * S), int((y - 200) * S), int((x + 130) * S), int((y + 30) * S))
            layer = big.crop(box)
            d_main = d
            d = ImageDraw.Draw(layer, "RGBA")
            x0b, y0b = x, y
            x, y = 130, 200
            my = y + 40 - 110 * rise
            sq = 1 - 0.35 * max(0.0, 1 - a / 0.15) if 0 <= a < 0.15 else 1.0
            z = 1.3
            E(d, x, my + 10, 56 * z, 64 * sq * z, fill=_mix(body, (0, 0, 0), 0.15) + (255,))
            E(d, x, my, 52 * z, 60 * sq * z, fill=body + (255,))
            for sx in (-1, 1):
                E(d, x + sx * 44 * z, my - 50 * sq * z, 14 * z, fill=body + (255,))
                E(d, x + sx * 44 * z, my - 50 * sq * z, 7 * z, fill=(255, 170, 170, 255))
            E(d, x, my + 22 * sq * z, 28 * z, 20 * z, fill=(255, 220, 190, 255))
            E(d, x, my + 8 * sq * z, 12 * z, 9 * z, fill=(255, 120, 150, 255))
            mood = ("o" if a > -0.15 else "smile") if a < 0 else "sleep"
            face(d, x, my - 18 * sq * z, 0.8 * z, (0, 0), False, mood, eye_gap=0.9)
            if 0 <= a < 0.5:
                for j in range(3):
                    ang = t * 8 + j * 2.1
                    star(d, x + 50 * math.cos(ang), my - 70 + 16 * math.sin(ang), 11, (255, 230, 80, 255), ang)
            big.paste(layer, box[:2])
            d = d_main
            x, y = x0b, y0b
            # lip of the hole in front
            d.chord([(x - 86) * S, (y + 2) * S, (x + 86) * S, (y + 58) * S], 0, 180, fill=(40, 26, 20, 255))
            d.chord([(x - 100) * S, (y - 6) * S, (x + 100) * S, (y + 66) * S], 0, 180, fill=(110, 70, 40, 255))
            d.chord([(x - 100) * S, (y + 14) * S, (x + 100) * S, (y + 66) * S], 0, 180, fill=(80, 170, 80, 255))
        # mallet: hovers over the next mole, swings down on the hit
        nxt = min(k, self.n - 1)
        hx, hy = self.holes[self.seq[nxt]] if k < self.n else self.holes[self.seq[-1]]
        if k:
            px, py = self.holes[self.seq[k - 1]]
            u = _smooth((t - self.times[k - 1]) / 0.3)
            hx, hy = _lerp(px, hx, u), _lerp(py, hy, u)
        to_hit = self.times[nxt] - t if k < self.n else 9
        swing = 1.0 if to_hit < 0.1 and to_hit >= 0 else (max(0.0, 1 - age / 0.12) if k else 0)
        ang = math.radians(-35 + 60 * swing)
        mx, my = hx + 120, hy - 150 + 80 * swing
        hx2, hy2 = mx - math.cos(ang) * 120, my + math.sin(ang) * 120 * 0.4 + 60 * swing
        L(d, [(mx + 70, my + 100), (hx2, hy2)], (180, 120, 70, 255), 14)
        RR(d, hx2 - 60, hy2 - 38, hx2 + 60, hy2 + 38, 18, fill=(230, 60, 80, 255))
        RR(d, hx2 - 60, hy2 - 38, hx2 - 40, hy2 + 38, 10, fill=(255, 210, 60, 255))
        RR(d, hx2 + 40, hy2 - 38, hx2 + 60, hy2 + 38, 10, fill=(255, 210, 60, 255))
        if k:
            px, py = self.holes[self.seq[k - 1]]
            self.float_text(big, px, py - 150, "BONK!", age, 0.5, 44, (255, 255, 255), (200, 50, 70))
        self.counter(big, f"{k * 10}", 230, 96, (255, 255, 255), (40, 100, 40), bump=1 - min(1, age * 4))
        return self.done(big, t, "BONKED!", y=500)


# ------------------------------------------------------------------------------------------------ pixel
PIXEL_ART = {
    "coin": ["....oooooo....", "..oo######oo..", ".o###$$$$###o.", ".o##$$##$$##o.", "o###$$########",
             "o####$$######o", "o#####$$#####o", "o######$$####o", "o#######$$###o", "o###$$##$$###o",
             ".o###$$$$###o.", ".o##########o.", "..oo######oo..", "....oooooo...."],
    "heart": ["..ooo....ooo..", ".o###o..o###o.", "o##w##oo#####o", "o#w##########o", "o############o",
              "o############o", ".o##########o.", "..o########o..", "...o######o...", "....o####o....",
              ".....o##o.....", "......oo......", "..............", ".............."],
    "cat": ["o..........o..", "oo........oo..", "o#o......o#o..", "o##oooooo##o..", "o##########o..",
            "o##w#####w##o.", "o##k#####k##o.", "o###########o.", "o####ppp####o.", "o###########o.",
            ".o#########o..", "..ooooooooo...", "..............", ".............."],
    "rocket": [".....oo.......", "....o##o......", "...o####o.....", "...o#ww#o.....", "...o#ww#o.....",
               "...o####o.....", "...o####o.....", "..oo####oo....", ".o#o####o#o...", ".o#o####o#o...",
               ".oo.offo.oo...", "....offo......", ".....ff.......", ".............."],
}
PIXEL_COLS = {
    "coin": {"o": (200, 120, 10), "#": (255, 200, 40), "$": (200, 130, 0)},
    "heart": {"o": (200, 30, 70), "#": (255, 70, 110), "w": (255, 210, 225)},
    "cat": {"o": (200, 110, 50), "#": (255, 170, 80), "w": (255, 255, 255), "k": (40, 30, 50), "p": (255, 120, 150)},
    "rocket": {"o": (240, 70, 90), "#": (245, 245, 255), "w": (80, 180, 255), "f": (255, 170, 40)},
}


class Pixel(Toon):
    """A pixel-art picture is painted square by square by a little paint cursor; finished on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.pic = rng.choice(list(PIXEL_ART))
        art = PIXEL_ART[self.pic]
        self.cols = PIXEL_COLS[self.pic]
        cells = [(x, y) for y, row in enumerate(art) for x, ch in enumerate(row) if ch != "."]
        self.cells = cells
        self.ch = {(x, y): art[y][x] for x, y in cells}
        # paint in short strokes along rows (snake order), several squares per hit
        cells.sort(key=lambda p: (p[1], p[0] if p[1] % 2 == 0 else -p[0]))
        per = max(2, round(len(cells) / max(30, self.t_end / 1.05)))
        self.strokes = [cells[i:i + per] for i in range(0, len(cells), per)]
        self.plan(len(self.strokes), 1.2, 0.35)
        self.cell = 44
        self.ox = 540 - 7 * self.cell
        self.oy = 290
        self._bg = gradient(self.w, self.h, [(0, (40, 44, 80)), (1, (24, 26, 50))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, self.ox - 24, self.oy - 24, self.ox + 14 * self.cell + 24, self.oy + 12 * self.cell + 24, 18,
           fill=(255, 210, 90, 255))
        RR(bd, self.ox - 8, self.oy - 8, self.ox + 14 * self.cell + 8, self.oy + 12 * self.cell + 8, 10,
           fill=(30, 34, 64, 255))
        for y in range(12):
            for x in range(14):
                if (x + y) % 2 == 0:
                    RR(bd, self.ox + x * self.cell, self.oy + y * self.cell, self.ox + (x + 1) * self.cell,
                       self.oy + (y + 1) * self.cell, 0, fill=(38, 43, 78, 255))
        self.when = {}
        for i, st in enumerate(self.strokes):
            for j, c in enumerate(st):
                self.when[c] = (i, j)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        cur = None
        for c in self.cells:
            i, j = self.when[c]
            tc = self.times[i] - 0.25 + 0.25 * (j + 1) / len(self.strokes[i])
            if t >= tc:
                a = t - tc
                x, y = self.ox + c[0] * self.cell, self.oy + c[1] * self.cell
                g = max(0.2, back_out(min(1.0, a / 0.18)))
                m = self.cell / 2 * (1 - g)
                col = self.cols[self.ch[c]]
                RR(d, x + m + 1, y + m + 1, x + self.cell - m - 1, y + self.cell - m - 1, 4, fill=col + (255,))
                if g > 0.9:
                    RR(d, x + 5, y + 5, x + self.cell / 2, y + self.cell / 3, 3, fill=(255, 255, 255, 50))
            elif cur is None:
                cur = c
        # paint cursor (a round brush tip with a face) hovers at the next square
        if cur is not None:
            x, y = self.ox + cur[0] * self.cell + self.cell / 2, self.oy + cur[1] * self.cell + self.cell / 2
            col = self.cols[self.ch[cur]]
            L(d, [(x + 30, y - 30), (x + 130, y - 130)], (200, 140, 80, 255), 16)
            RR(d, x + 14, y - 46, x + 46, y - 14, 6, fill=(180, 180, 200, 255))
            E(d, x + 10, y - 10, 22, fill=col + (255,))
        self.counter(big, f"{int(100 * k / self.n)}%", 214, 70, (255, 255, 255), (40, 40, 90))
        if self.ended(t):
            sparkle(d, 540, self.oy + 6 * self.cell, t - self.t_end, 0.9, (255, 255, 255), 14, 300)
        return self.done(big, t, "MASTERPIECE!", y=560)


# ------------------------------------------------------------------------------------------------ puzzle
class Puzzle(Toon):
    """Jigsaw pieces fly out of the box and click into place one at a time; the last piece on the last word."""

    COLS, ROWS = 7, 5

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.cw = 120
        self.pw, self.ph = self.COLS * self.cw, self.ROWS * self.cw
        self.ox, self.oy = 540 - self.pw / 2, 220
        pic = self.picture(rng)
        # tabs: +1 out, -1 in, for the right and bottom edge of every cell
        right = [[rng.choice((-1, 1)) for _ in range(self.COLS)] for _ in range(self.ROWS)]
        down = [[rng.choice((-1, 1)) for _ in range(self.COLS)] for _ in range(self.ROWS)]
        cells = [(c, r) for r in range(self.ROWS) for c in range(self.COLS)]
        # edges first, then the middle, like people do
        cells.sort(key=lambda p: (0 if p[0] in (0, self.COLS - 1) or p[1] in (0, self.ROWS - 1) else 1, rng.random()))
        self.order = cells
        self.plan(len(cells), 1.4, 0.4)
        self.fly = 0.7
        pad = 40
        self.sprites = {}
        for c, r in cells:
            m = Image.new("L", ((self.cw + 2 * pad) * S, (self.cw + 2 * pad) * S), 0)
            md = ImageDraw.Draw(m)
            md.rectangle([pad * S, pad * S, (pad + self.cw) * S, (pad + self.cw) * S], fill=255)
            tr = 22

            def knob(cx, cy, sign):
                md.ellipse([(cx - tr) * S, (cy - tr) * S, (cx + tr) * S, (cy + tr) * S], fill=255 if sign > 0 else 0)

            mid = pad + self.cw / 2
            if c < self.COLS - 1:
                knob(pad + self.cw + (tr - 6) * right[r][c], mid, right[r][c])
            if r < self.ROWS - 1:
                knob(mid, pad + self.cw + (tr - 6) * down[r][c], down[r][c])
            if c > 0:
                s_ = -right[r][c - 1]
                knob(pad - (tr - 6) * s_, mid, s_)
            if r > 0:
                s_ = -down[r - 1][c]
                knob(mid, pad - (tr - 6) * s_, s_)
            box = ((c * self.cw - pad) * S, (r * self.cw - pad) * S, ((c + 1) * self.cw + pad) * S,
                   ((r + 1) * self.cw + pad) * S)
            crop = Image.new("RGBA", m.size, (0, 0, 0, 0))
            crop.paste(pic.crop(box), (0, 0))
            crop.putalpha(ImageChops.multiply(m, crop.getchannel("A")))
            edge = m.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
            line = Image.new("RGBA", m.size, (60, 40, 70, 255))
            line.putalpha(ImageChops.multiply(edge, m))
            crop.alpha_composite(line)
            self.sprites[(c, r)] = crop
        self.pad = pad
        self.src = [(rng.uniform(150, 930), 1000) for _ in cells]
        self._bg = gradient(self.w, self.h, [(0, (70, 110, 160)), (1, (40, 70, 120))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, self.ox - 18, self.oy - 18, self.ox + self.pw + 18, self.oy + self.ph + 18, 16, fill=(30, 40, 70, 255))
        RR(bd, self.ox, self.oy, self.ox + self.pw, self.oy + self.ph, 6, fill=(50, 62, 95, 255))
        pic_faint = pic.copy()
        pic_faint.putalpha(pic_faint.getchannel("A").point(lambda v: v * 30 // 255))
        self._bg.paste(pic_faint.convert("RGB"), (int(self.ox * S), int(self.oy * S)), pic_faint)

    def picture(self, rng):
        """An original sunny landscape with a smiling sun, drawn fresh each video."""
        w, h = self.pw, self.ph
        hue = rng.choice([0.55, 0.6, 0.08, 0.85])
        im = gradient(w, h, [(0, _hsv(hue, 0.45, 1.0)), (0.6, _hsv(hue + 0.05, 0.25, 1.0)), (1, (255, 240, 220))])
        im = im.convert("RGBA")
        d = ImageDraw.Draw(im, "RGBA")
        sx = rng.uniform(150, w - 150)
        E(d, sx, 140, 90, fill=(255, 220, 90, 255))
        for j in range(12):
            a = j * math.pi / 6
            L(d, [(sx + 105 * math.cos(a), 140 + 105 * math.sin(a)), (sx + 135 * math.cos(a), 140 + 135 * math.sin(a))],
              (255, 220, 90, 255), 10)
        face(d, sx, 146, 2.2, (0, 0.3), False, "grin")
        for x, y, s in ((140, 110, 0.9), (w - 160, 180, 0.8)):
            cloud(d, x, y, s, 245, False)
        hills(d, w, 420, 90, (120, 200, 120, 255), rng.uniform(0, 6), 1.0, h)
        hills(d, w, 500, 60, (80, 170, 90, 255), rng.uniform(0, 6), 1.5, h)
        for j in range(5):
            x = 80 + j * 170 + rng.uniform(-30, 30)
            y = 520 + rng.uniform(-20, 30)
            RR(d, x - 8, y, x + 8, y + 60, 4, fill=(120, 80, 50, 255))
            E(d, x, y - 10, 44, fill=(60, 150, 80, 255))
            E(d, x - 12, y - 22, 16, fill=(110, 200, 110, 200))
        for j in range(14):
            x, y = rng.uniform(20, w - 20), rng.uniform(560, h - 20)
            E(d, x, y, 9, fill=_hsv(rng.random(), 0.6, 1.0) + (255,))
        return im

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        for i in range(k):
            c, r = self.order[i]
            a = t - self.times[i]
            x = self.ox + (c + 0.5) * self.cw
            y = self.oy + (r + 0.5) * self.cw
            self.paste(big, self.sprites[(c, r)], x, y)
        for i in range(k, min(self.n, k + 3)):
            tc = self.times[i]
            if tc - self.fly <= t < tc:
                u = (t - (tc - self.fly)) / self.fly
                c, r = self.order[i]
                x1, y1 = self.ox + (c + 0.5) * self.cw, self.oy + (r + 0.5) * self.cw
                sx, sy = self.src[i]
                e = _ease(u)
                x, y = _lerp(sx, x1, e), _lerp(sy, y1, e) - 120 * math.sin(math.pi * u)
                spr = self.sprites[(c, r)]
                sc = 1.0 + 0.25 * math.sin(math.pi * u)
                spr = spr.resize((int(spr.width * sc), int(spr.height * sc)), Image.BICUBIC).rotate(
                    (1 - e) * 40 * (1 if i % 2 else -1), resample=Image.BICUBIC)
                shadow = Image.new("RGBA", spr.size, (0, 0, 0, 0))
                shadow.putalpha(spr.getchannel("A").point(lambda v: v * 70 // 255))
                self.paste(big, shadow, x + 12, y + 18)
                self.paste(big, spr, x, y)
        d = ImageDraw.Draw(big, "RGBA")
        if k:
            a = self.age(t)
            c, r = self.order[k - 1]
            if a < 0.35:
                x, y = self.ox + (c + 0.5) * self.cw, self.oy + (r + 0.5) * self.cw
                RR(d, x - 60, y - 60, x + 60, y + 60, 10, outline=(255, 255, 255, int(255 * (1 - a / 0.35))), width=6)
                self.float_text(big, x, y - 70, "click", a, 0.35, 30, (255, 255, 255), (40, 60, 110))
        self.corner(big, f"{k}/{self.n}", 950, 830, 52, (255, 255, 255), (30, 40, 80))
        return self.done(big, t, "COMPLETE!", y=520)


# ------------------------------------------------------------------------------------------------ train
class Train(Toon):
    """A little steam train chugs through the countryside scooping up coins; its wagons fill with gold and it pulls
    into the station on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(36, int(self.t_end / 1.1))
        self.plan(n, 1.6, 0.35)
        self.speed = 260.0
        self.engine_x = 760
        self.wagons = 3
        self.cols = [_hsv(rng.choice([0.0, 0.55, 0.12, 0.8, 0.3]), 0.55, 0.95) for _ in range(self.wagons)]
        self.coin_y = [rng.uniform(470, 600) for _ in range(n)]
        self.trees = [(rng.uniform(0, 3000), rng.uniform(0.7, 1.2), rng.choice([0.3, 0.33, 0.25])) for _ in range(40)]
        self.hill_ph = rng.uniform(0, 6)
        self.sky = gradient(self.w, self.h, [(0, (130, 200, 255)), (0.7, (200, 235, 255)), (1, (220, 240, 255))])

    def dist(self, t):
        """How far the world has scrolled; the train slows into the station at the end."""
        if t < self.t_end:
            return self.speed * t
        a = min(t - self.t_end, 0.8)
        return self.speed * self.t_end + self.speed * (a - a * a / 1.6)

    def frame(self, t):
        big = self.sky.copy()
        d = ImageDraw.Draw(big, "RGBA")
        x0 = self.dist(t)
        k = self.k(t)
        age = self.age(t)
        cloud(d, (200 - x0 * 0.05) % 1300 - 100, 260, 0.8, 230)
        cloud(d, (800 - x0 * 0.05) % 1300 - 100, 330, 0.6, 230)
        pts = [(0, 900)] + [(x, 600 - 60 * math.sin((x + x0 * 0.3) / 260 + self.hill_ph)) for x in range(0, 1100, 20)] + [(1080, 900)]
        P(d, pts, fill=(140, 210, 130, 255))
        pts = [(0, 900)] + [(x, 660 - 40 * math.sin((x + x0 * 0.6) / 180 + 2)) for x in range(0, 1100, 20)] + [(1080, 900)]
        P(d, pts, fill=(110, 190, 110, 255))
        for tx, s, h in self.trees:
            x = (tx - x0 * 0.6) % 3000 - 100
            if -100 < x < 1180:
                y = 660 - 40 * math.sin((x + x0 * 0.6) / 180 + 2) + 10
                RR(d, x - 7 * s, y - 50 * s, x + 7 * s, y, 3, fill=(120, 80, 50, 255))
                E(d, x, y - 70 * s, 36 * s, 42 * s, fill=_hsv(h, 0.5, 0.7) + (255,))
        ground = 760
        RR(d, 0, ground, self.w, self.h, 0, fill=(160, 120, 80, 255))
        for x in range(-80, 1160, 46):                         # sleepers
            xx = x - (x0 % 46)
            RR(d, xx, ground - 6, xx + 26, ground + 14, 3, fill=(110, 80, 50, 255))
        RR(d, 0, ground - 10, self.w, ground - 4, 2, fill=(150, 150, 170, 255))
        # station at the end
        st_x = self.engine_x + 160 + (self.speed * self.t_end + self.speed * 0.5 - x0)
        if st_x < 1300:
            RR(d, st_x, 540, st_x + 360, ground - 10, 8, fill=(240, 220, 190, 255))
            P(d, [(st_x - 30, 550), (st_x + 180, 460), (st_x + 390, 550)], fill=(200, 70, 60, 255))
            RR(d, st_x + 60, 600, st_x + 300, 650, 10, fill=(60, 120, 80, 255))
            self.text(big, st_x + 180, 625, "GOLD TOWN", 30, (255, 240, 170))
            d = ImageDraw.Draw(big, "RGBA")
        # coins along the track: each is scooped by the engine at its time
        for i, tc in enumerate(self.times):
            x = self.engine_x + 120 + (tc - t) * self.speed
            if t < tc and -40 < x < 1120:
                coin(d, x, self.coin_y[i] + 8 * math.sin(t * 3 + i), 26, t * 5 + i)
            elif 0 <= t - tc < 0.5:
                a = t - tc
                wi = int(self.wagons * i / self.n)
                wx = self.engine_x - 210 - wi * 200
                coin(d, _lerp(self.engine_x + 120, wx, a / 0.5), _lerp(self.coin_y[i], 600, a / 0.5) - 80 * math.sin(math.pi * a / 0.5),
                     22, t * 9)
        # wagons fill with gold
        bounce = 3 * abs(math.sin(t * 9)) if t < self.t_end else 0
        for wi in range(self.wagons):
            wx = self.engine_x - 210 - wi * 200
            got = max(0, min(self.n / self.wagons, k - wi * self.n / self.wagons)) / (self.n / self.wagons)
            wy = ground - 30 - bounce
            for ox in (-55, 55):
                E(d, wx + ox, wy + 8, 22, fill=(60, 50, 60, 255))
                E(d, wx + ox, wy + 8, 9, fill=(170, 170, 190, 255))
            if got > 0:
                for j in range(int(14 * got)):
                    cx = wx - 60 + (j % 5) * 30 + (j // 5 % 2) * 14
                    cy = wy - 70 - (j // 5) * 18
                    E(d, cx, cy, 20, 12, fill=(255, 205, 40, 255))
                    E(d, cx - 4, cy - 3, 8, 4, fill=(255, 240, 160, 255))
            RR(d, wx - 85, wy - 80, wx + 85, wy - 4, 12, fill=self.cols[wi] + (255,))
            RR(d, wx - 85, wy - 80, wx + 85, wy - 64, 8, fill=_mix(self.cols[wi], (255, 255, 255), 0.3) + (255,))
            L(d, [(wx + 85, wy - 20), (wx + 115, wy - 20)], (60, 50, 60, 255), 6)
        # engine
        ex, ey = self.engine_x, ground - 30 - bounce
        for ox, r in ((-60, 30), (10, 30), (70, 22)):
            E(d, ex + ox, ey + 2, r, fill=(60, 50, 60, 255))
            E(d, ex + ox, ey + 2, r * 0.4, fill=(220, 60, 70, 255))
            ang = -x0 / r
            L(d, [(ex + ox, ey + 2), (ex + ox + r * 0.8 * math.cos(ang), ey + 2 + r * 0.8 * math.sin(ang))], (220, 60, 70, 255), 4)
        RR(d, ex - 110, ey - 150, ex - 20, ey - 10, 12, fill=(220, 60, 70, 255))
        RR(d, ex - 96, ey - 134, ex - 34, ey - 84, 8, fill=(180, 230, 255, 255))
        RR(d, ex - 124, ey - 168, ex - 6, ey - 146, 8, fill=(60, 50, 60, 255))
        RR(d, ex - 30, ey - 100, ex + 110, ey - 10, 40, fill=(60, 120, 220, 255))
        RR(d, ex + 40, ey - 150, ex + 76, ey - 96, 8, fill=(60, 50, 60, 255))
        RR(d, ex + 30, ey - 160, ex + 86, ey - 144, 6, fill=(60, 50, 60, 255))
        P(d, [(ex + 100, ey - 30), (ex + 150, ey - 6), (ex + 100, ey - 6)], fill=(255, 210, 60, 255))
        face(d, ex + 70, ey - 56, 1.0, (1, 0), blinking(t, self.blinks),
             "star" if self.ended(t) else ("grin" if age < 0.4 else "smile"))
        for j in range(5):                                      # steam puffs
            ph = (t * 1.3 + j / 5) % 1
            E(d, ex + 58 - 260 * ph, ey - 170 - 90 * ph, 18 + 30 * ph, fill=(255, 255, 255, int(220 * (1 - ph))))
        if self.ended(t):
            a = t - self.t_end
            heart(d, ex + 58, ey - 200 - 120 * a, 28 + 20 * a, (255, 90, 130, int(255 * max(0, 1 - a))))
        self.counter(big, f"{k} coins", 214, 70, (255, 230, 120), (120, 60, 20), bump=1 - min(1, age * 4))
        return self.done(big, t, "ALL ABOARD!", y=420)


# ------------------------------------------------------------------------------------------------ aquarium
class Aquarium(Toon):
    """An empty fish tank comes to life: fish, plants, shells and a crab drop in one by one; the treasure chest
    bursts open on the last word."""

    TANK = (90, 250, 990, 840)

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.5))
        self.plan(n, 1.4, 0.35)
        x0, y0, x1, y1 = self.TANK
        kinds = []
        for i in range(n):
            r = rng.random()
            kinds.append("fish" if r < 0.55 else ("plant" if r < 0.72 else ("shell" if r < 0.85 else ("star" if r < 0.94 else "crab"))))
        kinds[-1] = "chest"
        self.items = []
        for i, kd in enumerate(kinds):
            if kd == "fish":
                self.items.append((kd, rng.uniform(y0 + 80, y1 - 140), rng.uniform(60, 140), rng.random(),
                                   _hsv(rng.choice([0.0, 0.08, 0.13, 0.55, 0.8, 0.92, 0.45]), 0.6, 1.0), rng.uniform(0.7, 1.15)))
            elif kd == "chest":
                self.items.append((kd, 540, 0, 0, (0, 0, 0), 1))
            else:
                self.items.append((kd, rng.uniform(x0 + 60, x1 - 60), 0, rng.random(),
                                   _hsv(rng.random(), 0.5, 1.0), rng.uniform(0.8, 1.2)))
        self.fall = 0.7
        self.bubbles = [(rng.uniform(x0 + 30, x1 - 30), rng.uniform(0, 1), rng.uniform(40, 90), rng.uniform(4, 9)) for _ in range(26)]
        self._bg = gradient(self.w, self.h, [(0, (40, 50, 80)), (1, (25, 30, 55))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, x0 - 16, y0 - 16, x1 + 16, y1 + 24, 30, fill=(70, 80, 110, 255))
        water = gradient(x1 - x0, y1 - y0, [(0, (110, 210, 240)), (1, (40, 120, 190))])
        self._bg.paste(water, (x0 * S, y0 * S))
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for i in range(6):                                       # light rays
            xr = x0 + 80 + i * 150
            P(bd, [(xr, y0), (xr + 50, y0), (xr - 40, y1), (xr - 120, y1)], fill=(255, 255, 255, 14))
        pts = [(x0, y1)] + [(x, y1 - 50 - 14 * math.sin(x / 60)) for x in range(x0, x1 + 1, 20)] + [(x1, y1)]
        P(bd, pts, fill=(240, 210, 150, 255))
        for _ in range(40):
            E(bd, rng.uniform(x0, x1), rng.uniform(y1 - 40, y1 - 4), rng.uniform(3, 7), fill=(210, 180, 120, 255))
        RR(bd, x0 - 24, y0 - 30, x1 + 24, y0 - 6, 10, fill=(90, 100, 130, 255))

    def ground(self, x):
        return self.TANK[3] - 50 - 14 * math.sin(x / 60)

    def fish(self, d, x, y, col, s, flip, t):
        tail = 8 * math.sin(t * 10)
        P(d, [(x - flip * 30 * s, y), (x - flip * 56 * s, y - (20 + tail) * s), (x - flip * 56 * s, y + (20 - tail) * s)],
          fill=_mix(col, (0, 0, 0), 0.15) + (255,))
        E(d, x, y, 40 * s, 28 * s, fill=col + (255,))
        L(d, [(x - flip * 6 * s, y - 24 * s), (x - flip * 6 * s, y + 24 * s)], (255, 255, 255, 120), 6 * s)
        P(d, [(x - flip * 10 * s, y - 24 * s), (x + flip * 10 * s, y - 40 * s), (x + flip * 16 * s, y - 22 * s)],
          fill=_mix(col, (0, 0, 0), 0.15) + (255,))
        face(d, x + flip * 18 * s, y - 2 * s, 0.5 * s, (flip * 0.7, 0), False, "smile", eye_gap=0.7)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        x0, y0, x1, y1 = self.TANK
        for bx, ph, sp, r in self.bubbles:
            y = y1 - ((ph * (y1 - y0) + sp * t) % (y1 - y0))
            E(d, bx + 6 * math.sin(t * 2 + ph * 9), y, r, outline=(255, 255, 255, 140), width=2)
        for i in range(min(self.n, k + 1)):
            kd, a1, a2, ph, col, s = self.items[i]
            tc = self.times[i]
            if t < tc - self.fall:
                continue
            u = min(1.0, (t - (tc - self.fall)) / self.fall)
            if kd == "fish":
                if t < tc:
                    fx, fy = _lerp(540, 540 + (ph - 0.5) * 400, u), _lerp(y0 - 40, a1, _ease(u))
                    self.fish(d, fx, fy, col, s, 1, t)
                else:
                    a = t - tc
                    span = x1 - x0 - 140
                    pos = (ph * 2 * span + a * a2 + (540 + (ph - 0.5) * 400 - x0 - 70)) % (2 * span)
                    flip = 1 if pos < span else -1
                    fx = x0 + 70 + (pos if pos < span else 2 * span - pos)
                    self.fish(d, fx, a1 + 18 * math.sin(a * 1.5 + ph * 7), col, s, flip, t)
            else:
                gx = a1
                gy = self.ground(gx)
                y = _lerp(y0 - 40, gy, u * u) - (hop(t - tc, 16, 0.25) if t >= tc else 0)
                if kd == "plant":
                    h = 140 * s * (min(1.0, (t - tc) / 0.5) if t >= tc else 0.3)
                    for j in (-1, 0, 1):
                        pts = [(gx + j * 18 + 12 * math.sin(t * 1.5 + q * 0.8 + j), y - q * h / 6) for q in range(7)]
                        L(d, pts, _hsv(0.33 + 0.04 * j, 0.6, 0.75) + (255,), 12)
                elif kd == "shell":
                    d.pieslice([(gx - 30) * S, (y - 34) * S, (gx + 30) * S, (y + 26) * S], 180, 360, fill=(255, 190, 200, 255))
                    for j in range(5):
                        a = math.pi + j * math.pi / 4
                        L(d, [(gx, y - 4), (gx + 28 * math.cos(a), y - 4 + 28 * math.sin(a))], (230, 140, 160, 255), 3)
                elif kd == "star":
                    star(d, gx, y - 14, 30, (255, 140, 80, 255), ph)
                    E(d, gx - 5, y - 18, 4, fill=(255, 220, 190, 255))
                elif kd == "crab":
                    cx = gx + 60 * math.sin(t * 0.8 + ph * 6) if t >= tc else gx
                    for sx in (-1, 1):
                        for j in range(3):
                            L(d, [(cx + sx * 20, y - 14), (cx + sx * (40 + j * 6), y - 2 + j * 3)], (220, 60, 50, 255), 5)
                        E(d, cx + sx * 46, y - 46 - 4 * math.sin(t * 6), 14, 12, fill=(240, 80, 60, 255))
                    E(d, cx, y - 20, 34, 22, fill=(240, 80, 60, 255))
                    face(d, cx, y - 26, 0.55, (0, 0), False, "grin")
                elif kd == "chest":
                    cy = y
                    RR(d, gx - 80, cy - 70, gx + 80, cy, 10, fill=(150, 90, 40, 255))
                    RR(d, gx - 80, cy - 70, gx + 80, cy - 56, 6, fill=(255, 200, 60, 255))
                    lid = _smooth((t - self.t_end) / 0.25) if t >= tc else 0
                    ang = lid * 1.2
                    P(d, [(gx - 84, cy - 70), (gx + 84, cy - 70), (gx + 84, cy - 70 - 50 * math.cos(ang)),
                          (gx - 84, cy - 70 - 50 * math.cos(ang))], fill=(170, 105, 50, 255))
                    if lid > 0:
                        for j in range(12):
                            a = -math.pi * (0.1 + 0.8 * j / 11)
                            r = 60 + 140 * _ease(min(1.0, (t - self.t_end) / 0.6))
                            coin(d, gx + math.cos(a) * r, cy - 80 + math.sin(a) * r, 18, t * 6 + j)
        d.rectangle([x0 * S, y0 * S, x1 * S, (y0 + 6) * S], fill=(255, 255, 255, 60))
        RR(d, x0 + 20, y0 + 30, x0 + 36, y1 - 90, 8, fill=(255, 255, 255, 40))
        self.counter(big, f"{int(100 * k / self.n)}% alive", 205, 64, (200, 245, 255), (20, 60, 100))
        return self.done(big, t, "FULL TANK!", y=520)


# ------------------------------------------------------------------------------------------------ bridge
class Bridge(Toon):
    """Planks fly in and lay a rope bridge across a canyon while a little car rolls along behind the builder;
    it reaches the other side on the last word."""

    L0, L1 = 230, 850
    DECK = 610

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(34, min(48, int(self.t_end / 1.2)))
        self.plan(n, 1.6, 0.35)
        self.pw = (self.L1 - self.L0) / n
        self.fly = 0.55
        self.car_col = _hsv(rng.choice([0.0, 0.55, 0.12, 0.8]), 0.6, 1.0)
        self._bg = gradient(self.w, self.h, [(0, (255, 170, 120)), (0.6, (255, 210, 160)), (1, (250, 230, 190))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        E(bd, 540, 360, 120, fill=(255, 240, 180, 255))
        for x, y, s in ((180, 260, 0.6), (900, 300, 0.7)):
            cloud(bd, x, y, s, 220, False)
        hills(bd, self.w, 520, 50, (220, 150, 140, 255), 0.2, 1.3)
        # canyon: river far below
        RR(bd, self.L0 - 10, 640, self.L1 + 10, self.h, 0, fill=(150, 90, 70, 255))
        RR(bd, self.L0 + 60, 800, self.L1 - 60, self.h, 0, fill=(80, 160, 220, 255))
        for i in range(6):
            L(bd, [(self.L0 + 90 + i * 80, 830 + (i % 2) * 18), (self.L0 + 130 + i * 80, 830 + (i % 2) * 18)],
              (220, 240, 255, 200), 4)
        for side, x0, x1 in ((0, -20, self.L0), (1, self.L1, 1100)):
            P(bd, [(x0, self.DECK), (x1, self.DECK), (x1 + (40 if side == 0 else -40), self.h), (x0, self.h)],
              fill=(190, 120, 80, 255))
            RR(bd, x0, self.DECK - 14, x1, self.DECK + 10, 6, fill=(110, 190, 100, 255))
        for px in (self.L0 - 20, self.L1 + 20):
            RR(bd, px - 10, self.DECK - 110, px + 10, self.DECK, 5, fill=(140, 90, 50, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        sag = lambda x: 26 * math.sin(math.pi * min(1.0, max(0.0, (x - self.L0) / (self.L1 - self.L0))))
        front = self.L0 + k * self.pw
        # ropes reach to the front
        rope = [(x, self.DECK - 100 + sag(x) * 1.3) for x in np.linspace(self.L0 - 20, max(self.L0, front), 20)]
        if len(rope) > 1:
            L(d, rope, (120, 80, 50, 255), 5)
        for i in range(k):
            x = self.L0 + i * self.pw
            y = self.DECK + sag(x + self.pw / 2) - hop(t - self.times[i], 10, 0.2)
            col = (200, 140, 80) if i % 2 else (215, 155, 90)
            RR(d, x + 1, y - 10, x + self.pw - 1, y + 10, 3, fill=col + (255,))
            if i % 3 == 0:
                L(d, [(x + self.pw / 2, y - 8), (x + self.pw / 2, self.DECK - 100 + sag(x) * 1.3)], (120, 80, 50, 255), 3)
        # plank in flight
        if k < self.n:
            tc = self.times[k]
            if t >= tc - self.fly:
                u = (t - (tc - self.fly)) / self.fly
                tx = self.L0 + k * self.pw
                x = _lerp(tx + 200, tx, u)
                y = _lerp(200, self.DECK + sag(tx), u) - 100 * math.sin(math.pi * u)
                c, s_ = math.cos(u * 6), math.sin(u * 6)
                hw, hh = self.pw / 2, 10
                P(d, [(x + c * hw - s_ * hh, y + s_ * hw + c * hh), (x - c * hw - s_ * hh, y - s_ * hw + c * hh),
                      (x - c * hw + s_ * hh, y - s_ * hw - c * hh), (x + c * hw + s_ * hh, y + s_ * hw - c * hh)],
                  fill=(215, 155, 90, 255))
        # the car follows the front, and drives off the end
        if self.ended(t):
            cx = _lerp(self.L1 - 60, self.L1 + 110, _smooth((t - self.t_end) / 0.6))
        else:
            cx = min(front - 50, self.L0 - 40 + (front - self.L0) * 0.98) if k else self.L0 - 80
            cx = max(self.L0 - 80, cx)
        cy = self.DECK + sag(cx) - 40 - abs(math.sin(t * 9)) * 2
        RR(d, cx - 70, cy - 20, cx + 70, cy + 22, 16, fill=self.car_col + (255,))
        RR(d, cx - 40, cy - 56, cx + 36, cy - 14, 14, fill=self.car_col + (255,))
        RR(d, cx - 30, cy - 48, cx + 26, cy - 22, 8, fill=(190, 235, 255, 255))
        for wx in (-42, 42):
            E(d, cx + wx, cy + 24, 20, fill=(50, 45, 60, 255))
            E(d, cx + wx, cy + 24, 8, fill=(200, 200, 215, 255))
        face(d, cx + 46, cy + 2, 0.6, (1, 0), blinking(t, self.blinks), "star" if self.ended(t) else ("grin" if age < 0.3 else "smile"))
        E(d, cx + 70, cy - 4, 6, fill=(255, 245, 180, 255))
        if self.ended(t):
            a = t - self.t_end
            RR(d, self.L1 + 150, self.DECK - 160, self.L1 + 158, self.DECK - 10, 3, fill=(90, 70, 60, 255))
            wave = 6 * math.sin(a * 10)
            P(d, [(self.L1 + 158, self.DECK - 160), (self.L1 + 230, self.DECK - 140 + wave), (self.L1 + 158, self.DECK - 116)],
              fill=(255, 80, 90, 255))
        self.counter(big, f"{int(100 * k / self.n)}%", 222, 84, (255, 255, 255), (150, 70, 40), bump=1 - min(1, age * 4))
        return self.done(big, t, "MADE IT!", y=440)


# ------------------------------------------------------------------------------------------------ hamster
class Hamster(Toon):
    """A chubby hamster sprints in its wheel, charging a giant battery bar by bar; the bulb blazes on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.3))
        self.plan(n, 1.6, 0.35)
        self.fur = rng.choice([(240, 180, 110), (250, 225, 190), (200, 150, 110)])
        self._bg = gradient(self.w, self.h, [(0, (110, 170, 230)), (1, (70, 110, 190))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 0, 800, self.w, self.h, 0, fill=(230, 200, 140, 255))
        for _ in range(60):
            x = rng.uniform(0, 1080)
            L(bd, [(x, 806 + rng.uniform(0, 70)), (x + rng.uniform(-20, 20), 806 + rng.uniform(0, 70))], (250, 225, 160, 255), 4)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        wx, wy, R = 360, 520, 230
        speed = 2.0 + 10.0 * k / self.n
        rot = sum(2.0 + 10.0 * i / self.n for i in range(0, 1)) * t + 5.0 * (k / self.n) * t
        # stand
        P(d, [(wx - 20, wy), (wx + 20, wy), (wx + 120, 800), (wx + 90, 800)], fill=(150, 160, 190, 255))
        P(d, [(wx - 20, wy), (wx + 20, wy), (wx - 90, 800), (wx - 120, 800)], fill=(170, 180, 210, 255))
        # wheel
        E(d, wx, wy, R, outline=(240, 240, 255, 255), width=14)
        E(d, wx, wy, R - 24, outline=(200, 205, 230, 255), width=6)
        for j in range(16):
            a = rot + j * math.pi / 8
            L(d, [(wx + (R - 20) * math.cos(a), wy + (R - 20) * math.sin(a)), (wx + R * math.cos(a), wy + R * math.sin(a))],
              (200, 205, 230, 255), 6)
        for j in range(6):
            a = rot + j * math.pi / 3
            L(d, [(wx, wy), (wx + (R - 24) * math.cos(a), wy + (R - 24) * math.sin(a))], (230, 232, 250, 140), 4)
        E(d, wx, wy, 18, fill=(150, 160, 190, 255))
        # hamster running at the bottom of the wheel
        hx, hy = wx, wy + R - 80 - abs(math.sin(t * speed * 2)) * 10
        fur = self.fur + (255,)
        leg = math.sin(t * speed * 3)
        for j, (lx, ph) in enumerate(((-40, 0), (40, math.pi))):
            sw = 22 * math.sin(t * speed * 3 + ph)
            E(d, hx + lx + sw, hy + 52, 13, 9, fill=(255, 170, 170, 255))
        E(d, hx, hy, 80, 60, fill=fur)
        E(d, hx + 10, hy + 18, 50, 34, fill=(255, 245, 230, 255))
        E(d, hx + 70, hy - 20, 44, 40, fill=fur)
        E(d, hx + 54, hy - 56, 14, fill=fur)
        E(d, hx + 54, hy - 56, 8, fill=(255, 170, 170, 255))
        E(d, hx + 92, hy - 4, 16, 12, fill=(255, 240, 225, 255))
        face(d, hx + 78, hy - 20, 0.75, (1, 0), blinking(t, self.blinks), "grin" if age < 0.4 or self.ended(t) else "smile",
             eye_gap=0.8)
        for j in range(3):                                       # speed lines
            ph = (t * 3 + j / 3) % 1
            L(d, [(hx - 100 - 60 * ph, hy - 20 + j * 20), (hx - 70 - 60 * ph, hy - 20 + j * 20)],
              (255, 255, 255, int(200 * (1 - ph) * k / self.n)), 4)
        # cable to the battery
        L(d, [(wx, wy), (720, wy + 40), (740, 640)], (60, 60, 80, 255), 8)
        # battery
        bx0, by0, bx1, by1 = 690, 420, 830, 780
        RR(d, bx0, by0, bx1, by1, 20, fill=(50, 50, 70, 255))
        RR(d, (bx0 + bx1) / 2 - 30, by0 - 26, (bx0 + bx1) / 2 + 30, by0 + 4, 8, fill=(50, 50, 70, 255))
        bars = 10
        lit = k / self.n * bars
        for j in range(bars):
            y1 = by1 - 14 - j * 34
            f = max(0.0, min(1.0, lit - j))
            col = _mix((80, 230, 120), (255, 220, 60), j / bars)
            RR(d, bx0 + 14, y1 - 26, bx1 - 14, y1, 6, fill=(70, 70, 92, 255))
            if f > 0:
                RR(d, bx0 + 14, y1 - 26, bx0 + 14 + (bx1 - bx0 - 28) * f, y1, 6, fill=col + (255,))
        # bulb
        on = _smooth((t - self.t_end) / 0.2)
        bx, by = 950, 470
        L(d, [(bx1, 520), (bx - 20, 560)], (60, 60, 80, 255), 6)
        glow = 0.15 + 0.35 * k / self.n
        if on > 0:
            for r, a in ((260, 30), (180, 50), (120, 80)):
                E(d, bx, by, r * on, fill=(255, 240, 150, int(a * on)))
        E(d, bx, by, 74, fill=_mix((200, 200, 200), (255, 240, 140), max(glow, on)) + (230,))
        RR(d, bx - 34, by + 60, bx + 34, by + 110, 8, fill=(150, 160, 180, 255))
        for j in range(3):
            L(d, [(bx - 34, by + 72 + j * 14), (bx + 34, by + 72 + j * 14)], (110, 120, 140, 255), 3)
        face(d, bx, by - 4, 1.0, (-0.6, 0), False, "star" if on > 0.5 else ("happy" if glow > 0.3 else "sleep"))
        self.counter(big, f"{int(100 * k / self.n)}% charged", 205, 62, (255, 240, 150), (40, 50, 110))
        return self.done(big, t, "LIGHTS ON!", y=360)


# ------------------------------------------------------------------------------------------------ gems
class Gems(Toon):
    """A little drill robot digs straight down through dirt, rock and gems; it hits a treasure chest on the last word."""

    B = 110

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(34, int(self.t_end / 1.2))
        self.plan(n, 1.4, 0.3)
        self.cols = 9
        self.ox = 540 - self.cols * self.B / 2
        self.surface = 520
        self.grid = {}
        for row in range(n + 6):
            layer = min(3, row // max(1, n // 4))
            for c in range(self.cols):
                r = rng.random()
                gem = None
                if r < 0.08 + 0.04 * layer:
                    gem = rng.choice([(255, 70, 110), (80, 200, 255), (120, 240, 140), (200, 120, 255), (255, 210, 60)])
                self.grid[(c, row)] = (layer, gem, rng.random())
        self.shaft = []
        c = self.cols // 2
        for row in range(n):
            self.shaft.append((c, row))
        for row in range(n):                                     # the shaft always passes through a gem now and then
            if row % 3 == 1:
                lay = self.grid[(c, row)][0]
                self.grid[(c, row)] = (lay, rng.choice([(255, 70, 110), (80, 200, 255), (120, 240, 140), (255, 210, 60)]), 0.5)
        self.layer_cols = [((150, 100, 60), (125, 80, 48)), ((130, 110, 100), (110, 92, 84)), ((100, 90, 120), (82, 74, 100)),
                           ((80, 60, 100), (64, 48, 82))]

    def cam(self, t):
        k = self.k(t) + min(1.0, self.age(t) / 0.35) - 1 if self.k(t) else 0
        return max(0.0, self.surface + max(0, k) * self.B - 560)

    def block(self, d, x, y, cell):
        layer, gem, r = cell
        a, b = self.layer_cols[layer]
        RR(d, x + 2, y + 2, x + self.B - 2, y + self.B - 2, 12, fill=b + (255,))
        RR(d, x + 2, y + 2, x + self.B - 8, y + self.B - 8, 12, fill=a + (255,))
        E(d, x + 30 + 50 * r, y + 30 + 30 * (1 - r), 8, fill=b + (255,))
        E(d, x + 70 - 30 * r, y + 70, 5, fill=b + (255,))
        if gem:
            cx, cy = x + self.B / 2, y + self.B / 2
            P(d, [(cx, cy - 30), (cx + 26, cy - 6), (cx, cy + 30), (cx - 26, cy - 6)], fill=gem + (255,))
            P(d, [(cx, cy - 30), (cx + 26, cy - 6), (cx, cy - 2), (cx - 26, cy - 6)], fill=_mix(gem, (255, 255, 255), 0.4) + (255,))
            E(d, cx - 8, cy - 14, 4, fill=(255, 255, 255, 230))

    def frame(self, t):
        cam = self.cam(t)
        big = gradient(self.w, self.h, [(0, (130, 200, 255)), (1, (180, 225, 255))])
        d = ImageDraw.Draw(big, "RGBA")
        k = self.k(t)
        age = self.age(t)
        sy = self.surface - cam
        if sy > -200:
            cloud(d, 200, sy - 260, 0.7, 230)
            cloud(d, 860, sy - 200, 0.6, 230)
            RR(d, 0, sy - 30, self.w, sy + 10, 0, fill=(110, 190, 100, 255))
        dug = set(self.shaft[:k])
        first_row = max(0, int((cam - self.surface) // self.B))
        for row in range(first_row, first_row + 9):
            y = self.surface + row * self.B - cam
            if y > self.h:
                break
            for c in range(self.cols):
                x = self.ox + c * self.B
                if (c, row) in dug:
                    RR(d, x, y, x + self.B, y + self.B, 0, fill=(40, 28, 30, 255))
                    continue
                if (c, row) not in self.grid:
                    continue
                if (c, row) == (self.shaft[-1][0], self.shaft[-1][1] + 1):
                    continue
                self.block(d, x, y, self.grid[(c, row)])
            RR(d, 0, y, self.ox, y + self.B, 0, fill=self.layer_cols[self.grid[(0, row)][0] if (0, row) in self.grid else 3][1] + (255,))
            RR(d, self.ox + self.cols * self.B, y, self.w, y + self.B, 0,
               fill=self.layer_cols[self.grid[(0, row)][0] if (0, row) in self.grid else 3][1] + (255,))
        # treasure chest below the last block
        lc, lr = self.shaft[-1]
        chx = self.ox + lc * self.B + self.B / 2
        chy = self.surface + (lr + 1) * self.B - cam + self.B / 2
        if chy < self.h + 100:
            RR(d, chx - 60, chy - 30, chx + 60, chy + 40, 10, fill=(150, 90, 40, 255))
            RR(d, chx - 60, chy - 10, chx + 60, chy, 0, fill=(255, 200, 60, 255))
            lid = _smooth((t - self.t_end) / 0.25)
            RR(d, chx - 64, chy - 34 - 40 * lid, chx + 64, chy - 10 - 40 * lid, 10, fill=(170, 105, 50, 255))
            if lid > 0:
                for j in range(10):
                    a = -math.pi * (0.1 + 0.8 * j / 9)
                    r = 40 + 160 * _ease(min(1.0, (t - self.t_end) / 0.6))
                    coin(d, chx + math.cos(a) * r, chy - 40 + math.sin(a) * r, 18, t * 7 + j)
        # the drill robot sits on top of the next block
        c, row = self.shaft[min(k, self.n - 1)] if k < self.n else self.shaft[-1]
        rx = self.ox + c * self.B + self.B / 2
        target_y = self.surface + (row if k < self.n else row + 0.6) * self.B - cam
        ry = target_y - 50 + (2 * math.sin(t * 50) if k < self.n else 0)
        RR(d, rx - 50, ry - 70, rx + 50, ry + 10, 22, fill=(255, 200, 60, 255))
        RR(d, rx - 40, ry - 60, rx + 40, ry - 24, 14, fill=(60, 70, 100, 255))
        face(d, rx, ry - 44, 0.7, (0, 0.6), blinking(t, self.blinks), "star" if self.ended(t) else "smile",
             ink=(120, 255, 200, 255), blush=False)
        sp = t * 30
        P(d, [(rx - 30, ry + 10), (rx + 30, ry + 10), (rx, ry + 60)], fill=(180, 185, 205, 255))
        for j in range(3):
            yy = ry + 18 + j * 14 + (sp % 1) * 6
            ww = 28 - j * 9
            L(d, [(rx - ww, yy), (rx + ww, yy + 6)], (120, 125, 150, 255), 4)
        if k < self.n:
            for j in range(6):                                   # dirt flying
                ph = (t * 4 + j / 6) % 1
                a = -math.pi * (0.15 + 0.7 * ((j * 37) % 6) / 5)
                E(d, rx + math.cos(a) * 80 * ph, ry + 56 + math.sin(a) * 60 * ph + 80 * ph * ph, 7 * (1 - ph) + 2,
                  fill=self.layer_cols[self.grid[(c, row)][0]][0] + (int(255 * (1 - ph)),))
        if k and self.grid[self.shaft[k - 1]][1]:
            gem = self.grid[self.shaft[k - 1]][1]
            if age < 0.6:
                gy = ry - 120 - 200 * age
                P(d, [(rx + 80, gy - 24), (rx + 100, gy), (rx + 80, gy + 24), (rx + 60, gy)], fill=gem + (int(255 * (1 - age / 0.6)),))
        gems = sum(1 for i in range(k) if self.grid[self.shaft[i]][1])
        self.counter(big, f"{k * 10} m", 205, 70, (255, 255, 255), (60, 40, 30))
        self.corner(big, f"{gems} gems", 900, 236, 44, (255, 230, 255), (90, 40, 110))
        return self.done(big, t, "TREASURE!", y=430)


# ------------------------------------------------------------------------------------------------ cauldron
class Cauldron(Toon):
    """Ingredients plop into a bubbling cauldron that changes colour with every splash; MAGIC on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.35))
        self.plan(n, 1.4, 0.35)
        self.fall = 0.75
        self.kinds = [rng.choice(["mush", "star", "leaf", "gem", "eye", "feather"]) for _ in range(n)]
        self.src = [(rng.choice((-50, 1130)), rng.uniform(300, 520)) for _ in range(n)]
        self.h0 = rng.random()
        self._bg = gradient(self.w, self.h, [(0, (40, 24, 70)), (1, (20, 14, 40))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(80):
            E(bd, rng.uniform(0, 1080), rng.uniform(150, 600), rng.uniform(1, 2.5), fill=(255, 255, 255, rng.randint(60, 180)))
        RR(bd, 0, 820, self.w, self.h, 0, fill=(60, 40, 60, 255))
        for i in range(12):                                      # stone floor
            RR(bd, i * 92 + (i % 2) * 20, 832, i * 92 + 80, 870, 8, fill=(80, 60, 80, 255))

    def potion(self, t):
        k = self.k(t)
        return _hsv(self.h0 + 0.13 * k, 0.65, 0.95)

    def ingredient(self, d, kd, x, y, s, rot):
        if kd == "mush":
            RR(d, x - 9 * s, y, x + 9 * s, y + 22 * s, 6, fill=(250, 240, 220, 255))
            d.chord([(x - 26 * s) * S, (y - 22 * s) * S, (x + 26 * s) * S, (y + 14 * s) * S], 180, 360, fill=(230, 60, 70, 255))
            E(d, x - 9 * s, y - 10 * s, 4 * s, fill=WHITE)
            E(d, x + 8 * s, y - 6 * s, 3 * s, fill=WHITE)
        elif kd == "star":
            star(d, x, y, 24 * s, (255, 220, 70, 255), rot)
        elif kd == "leaf":
            P(d, [(x - 24 * s * math.cos(rot), y - 24 * s * math.sin(rot)), (x + 10 * s, y - 12 * s),
                  (x + 24 * s * math.cos(rot), y + 24 * s * math.sin(rot)), (x - 10 * s, y + 12 * s)], fill=(90, 200, 90, 255))
        elif kd == "gem":
            P(d, [(x, y - 22 * s), (x + 18 * s, y), (x, y + 22 * s), (x - 18 * s, y)], fill=(120, 220, 255, 255))
            E(d, x - 5 * s, y - 8 * s, 3 * s, fill=WHITE)
        elif kd == "eye":
            E(d, x, y, 18 * s, fill=WHITE)
            E(d, x + 4 * s * math.cos(rot), y + 4 * s * math.sin(rot), 9 * s, fill=(90, 180, 90, 255))
            E(d, x + 4 * s * math.cos(rot), y + 4 * s * math.sin(rot), 4 * s, fill=INK)
        else:
            P(d, [(x - 28 * s, y + 6 * s), (x, y - 10 * s), (x + 28 * s, y - 4 * s), (x, y + 10 * s)], fill=(255, 140, 200, 255))
            L(d, [(x - 30 * s, y + 6 * s), (x + 30 * s, y - 4 * s)], (200, 80, 150, 255), 3)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        col = self.potion(t)
        prev = _hsv(self.h0 + 0.13 * (k - 1), 0.65, 0.95) if k else col
        mix = min(1.0, age / 0.4)
        liquid = _mix(prev, col, mix)
        cx, cy = 540, 640
        # fire
        for j in range(7):
            fx = cx - 150 + j * 50
            fl = 40 + 18 * math.sin(t * 12 + j * 1.7)
            P(d, [(fx - 24, 830), (fx, 830 - fl - 30), (fx + 24, 830)], fill=(255, 120, 40, 230))
            P(d, [(fx - 12, 830), (fx, 830 - fl), (fx + 12, 830)], fill=(255, 220, 90, 255))
        # glow from the potion
        E(d, cx, cy - 120, 300, 130, fill=liquid + (40,))
        # pot
        E(d, cx, cy + 20, 230, 190, fill=(40, 36, 50, 255))
        E(d, cx - 30, cy, 190, 160, fill=(60, 56, 76, 255))
        for sx in (-1, 1):
            RR(d, cx + sx * 170 - 20, cy + 150, cx + sx * 170 + 20, cy + 200, 8, fill=(40, 36, 50, 255))
        E(d, cx, cy - 140, 240, 50, fill=(30, 26, 40, 255))
        sl = spring(age, 8, 16, 6)
        E(d, cx, cy - 138 + sl, 210, 38, fill=liquid + (255,))
        E(d, cx - 40, cy - 146 + sl, 120, 14, fill=_mix(liquid, (255, 255, 255), 0.35) + (255,))
        RR(d, cx - 250, cy - 154, cx + 250, cy - 126, 14, fill=(80, 76, 100, 255))
        # bubbles
        for j in range(9):
            ph = (t * 0.9 + j / 9) % 1
            bx = cx - 170 + (j * 43) % 340
            r = 10 + 16 * ph
            E(d, bx, cy - 140 - 120 * ph * (0.6 + 0.4 * (j % 2)), r, outline=liquid + (int(230 * (1 - ph)),), width=4)
        face(d, cx, cy + 20, 1.7, (0, -0.6), blinking(t, self.blinks),
             "star" if self.ended(t) else ("wow" if age < 0.3 else "grin"), ink=(220, 220, 240, 255))
        # ingredients in flight
        for i in range(k, min(self.n, k + 3)):
            tc = self.times[i]
            if tc - self.fall <= t < tc:
                u = (t - (tc - self.fall)) / self.fall
                sx, sy = self.src[i]
                x = _lerp(sx, cx + (sx - cx) * 0.1, u)
                y = _lerp(sy, cy - 150, u) - 220 * 4 * u * (1 - u)
                self.ingredient(d, self.kinds[i], x, y, 2.0, u * 8)
        if k and age < 0.5:                                      # splash
            for j in range(10):
                a = -math.pi * (0.1 + 0.8 * j / 9)
                r = 30 + 160 * age
                E(d, cx + math.cos(a) * r, cy - 150 + math.sin(a) * r + 300 * age * age, 10 * (1 - age / 0.5) + 2,
                  fill=liquid + (255,))
        if self.ended(t):                                        # puff of magic
            a = t - self.t_end
            for j in range(14):
                ang = j * 2 * math.pi / 14
                r = 60 + 280 * _ease(min(1.0, a / 0.6))
                star(d, cx + math.cos(ang) * r, cy - 200 + math.sin(ang) * r * 0.6, 22, _hsv(j / 14, 0.5, 1.0) + (255,), a * 4)
        self.counter(big, f"{k} / {self.n}", 214, 70, (230, 210, 255), (60, 30, 90), bump=1 - min(1, age * 4))
        return self.done(big, t, "MAGIC!", y=420)


# ------------------------------------------------------------------------------------------------ fireworks
class Fireworks(Toon):
    """Fireworks over a lake: rings, hearts, stars and willows burst one after another; a grand finale on the last
    word."""

    WATER = 700

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(36, int(self.t_end / 1.1))
        self.plan(n, 1.4, 0.4)
        self.rise = 0.8
        self.shots = [(rng.uniform(170, 910), rng.uniform(270, 480), _hsv(rng.random(), 0.6, 1.0),
                       rng.choice(["ring", "heart", "star", "willow", "ring", "double"]), rng.uniform(0.8, 1.2)) for _ in range(n)]
        self.finale = [(rng.uniform(150, 930), rng.uniform(260, 470), _hsv(rng.random(), 0.6, 1.0), rng.uniform(0, 0.35))
                       for _ in range(9)]
        self._bg = gradient(self.w, self.h, [(0, (8, 8, 30)), (0.7, (30, 20, 70)), (0.8, (14, 16, 44)), (1, (10, 10, 30))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(100):
            E(bd, rng.uniform(0, 1080), rng.uniform(150, 640), rng.uniform(1, 2.2), fill=(255, 255, 255, rng.randint(50, 160)))
        x = 0
        while x < 1080:                                          # far shore skyline
            bw, bh = rng.uniform(40, 90), rng.uniform(30, 110)
            RR(bd, x, self.WATER - bh, x + bw, self.WATER, 3, fill=(20, 18, 50, 255))
            x += bw + 2
        RR(bd, 0, self.WATER, self.w, self.h, 0, fill=(16, 18, 50, 255))

    def burst_pts(self, kind, n=24):
        out = []
        for q in range(n):
            a = q * 2 * math.pi / n
            if kind == "heart":
                hx = 16 * math.sin(a) ** 3
                hy = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
                out.append((hx / 17, hy / 17))
            elif kind == "star":
                r = 1.0 if q % 2 == 0 else 0.5
                out.append((r * math.cos(a - math.pi / 2), r * math.sin(a - math.pi / 2)))
            else:
                out.append((math.cos(a), math.sin(a)))
        return out

    def burst(self, d, x, y, col, kind, a, s=1.0):
        if a < 0 or a > 1.6:
            return
        fade = max(0.0, 1 - a / 1.6)
        R = 190 * s * _ease(min(1.0, a / 0.7))
        if a < 0.25:
            u = a / 0.25
            E(d, x, y, 34 * (1 - u) + 8, fill=(255, 255, 240, int(230 * (1 - u))))
            E(d, x, y, 70 * u + 20, fill=_mix(col, (255, 255, 255), 0.5) + (int(70 * (1 - u)),))
        E(d, x, y + 30 * a * a, R * 1.05, fill=col + (int(14 * fade),))
        grav = 60 * a * a
        if kind == "willow":
            for q in range(18):
                ang = q * 2 * math.pi / 18
                pts = [(x + math.cos(ang) * R * f, y + math.sin(ang) * R * f + grav * f * f * 3) for f in np.linspace(0.2, 1, 6)]
                L(d, pts, (255, 220, 140, int(220 * fade)), 6)
                E(d, pts[-1][0], pts[-1][1], 6 * fade + 2, fill=(255, 240, 200, int(255 * fade)))
            return
        for px, py in self.burst_pts(kind, 32):
            ex, ey = x + px * R, y + py * R + grav
            L(d, [(x + px * R * 0.6, y + py * R * 0.6 + grav * 0.7), (ex, ey)], col + (int(200 * fade),), 7)
            E(d, ex, ey, 10 * fade + 3, fill=_mix(col, (255, 255, 255), 0.5) + (int(255 * fade),))
            if a > 0.5:                                          # glitter trail
                E(d, x + px * R * 0.8, y + py * R * 0.8 + grav + 20 * a, 3, fill=(255, 255, 255, int(200 * fade * (0.5 + 0.5 * math.sin(a * 40 + px * 9)))))
        if kind == "double":
            for px, py in self.burst_pts("ring", 12):
                E(d, x + px * R * 0.5, y + py * R * 0.5 + grav, 5 * fade + 1, fill=(255, 255, 255, int(255 * fade)))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        for i, tc in enumerate(self.times):
            x, y, col, kind, s = self.shots[i]
            if tc - self.rise <= t < tc:
                u = (t - (tc - self.rise)) / self.rise
                yy = _lerp(self.WATER, y, _ease(u))
                E(d, x, yy, 5, fill=(255, 240, 200, 255))
                L(d, [(x, yy), (x, yy + 40)], (255, 200, 120, 120), 3)
            a = t - tc
            if 0 <= a < 1.6:
                self.burst(d, x, y, col, kind, a, s)
                # reflection in the lake
                ry = 2 * self.WATER - y + 80
                E(d, x, min(self.h - 20, ry), 70 * s * max(0.0, 1 - a / 1.6), 12, fill=col + (int(70 * max(0, 1 - a / 1.6)),))
        if self.ended(t):
            for x, y, col, delay in self.finale:
                self.burst(d, x, y, col, "ring", t - self.t_end - delay, 1.3)
        for j in range(12):                                      # ripples
            yy = self.WATER + 20 + j * 14
            xx = (j * 173 + t * 30) % 1200 - 60
            L(d, [(xx, yy), (xx + 60, yy)], (255, 255, 255, 25), 3)
        self.counter(big, f"{k}", 220, 84, (255, 240, 200), (60, 30, 90), bump=1 - min(1, self.age(t) * 4))
        return self.done(big, t, "FINALE!", y=420)


# ------------------------------------------------------------------------------------------------ frog
class Frog(Toon):
    """A chubby frog on a lily pad snaps flies out of the air with its tongue, getting rounder each time; a big
    happy burp on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(34, int(self.t_end / 1.25))
        self.plan(n, 1.6, 0.4)
        self.flies = [(rng.uniform(160, 920), rng.uniform(260, 520), rng.uniform(0, 6.28)) for _ in range(n)]
        self.zap = 0.25
        self._bg = gradient(self.w, self.h, [(0, (150, 220, 255)), (0.55, (200, 240, 230)), (0.56, (80, 170, 170)),
                                              (1, (40, 120, 140))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        hills(bd, self.w, 560, 40, (120, 200, 130, 255), 0.4, 1.5, 620)
        for x in range(0, 1080, 26):                             # reeds
            h = 60 + 50 * abs(math.sin(x * 0.07))
            L(bd, [(x, 600), (x + 6, 600 - h)], (70, 150, 90, 255), 5)
            if x % 78 == 0:
                RR(bd, x + 1, 600 - h - 30, x + 13, 600 - h + 4, 6, fill=(140, 90, 60, 255))
        for x, y, r in ((160, 760, 70), (920, 720, 60), (820, 840, 50)):
            d_ = bd
            d_.pieslice([(x - r) * S, (y - r * 0.4) * S, (x + r) * S, (y + r * 0.4) * S], 20, 340, fill=(70, 160, 80, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        fx, fy = 540, 700
        g = 1 + 0.45 * k / self.n
        # lily pad
        d.pieslice([(fx - 230) * S, (fy + 40) * S, (fx + 230) * S, (fy + 140) * S], 300, 600, fill=(60, 150, 80, 255))
        d.pieslice([(fx - 220) * S, (fy + 36) * S, (fx + 220) * S, (fy + 128) * S], 300, 600, fill=(90, 190, 100, 255))
        # flies buzzing (only the next few are on screen)
        for i in range(k, min(self.n, k + 4)):
            x0, y0, ph = self.flies[i]
            x = x0 + 30 * math.sin(t * 3 + ph)
            y = y0 + 20 * math.sin(t * 5 + ph * 2)
            tc = self.times[i]
            if tc - self.zap <= t < tc:
                u = (t - (tc - self.zap)) / self.zap
                x, y = _lerp(x, fx, u * u), _lerp(y, fy - 110 * g, u * u)
            fl = 1 + 0.4 * abs(math.sin(t * 40 + i))
            E(d, x - 16, y - 20, 18, 12 * fl, fill=(255, 255, 255, 180))
            E(d, x + 16, y - 20, 18, 12 * fl, fill=(255, 255, 255, 180))
            E(d, x, y, 22, 18, fill=(60, 60, 80, 255))
            E(d, x + 10, y - 5, 7, fill=(255, 80, 80, 255))
            E(d, x - 4, y - 6, 3, fill=(255, 255, 255, 200))
        # tongue: out to the fly and back
        nxt = min(k, self.n - 1)
        if k < self.n:
            tc = self.times[nxt]
            if tc - self.zap <= t < tc:
                x0, y0, ph = self.flies[nxt]
                x = x0 + 30 * math.sin(t * 3 + ph)
                y = y0 + 20 * math.sin(t * 5 + ph * 2)
                u = (t - (tc - self.zap)) / self.zap
                ext = math.sin(math.pi * min(1.0, u * 1.0)) if u < 0.5 else 1 - u
                ext = 1 - abs(1 - 2 * u)
                tx, ty = _lerp(fx, x, ext), _lerp(fy - 110 * g, y, ext)
                L(d, [(fx, fy - 110 * g), (tx, ty)], (255, 110, 140, 255), 14)
                E(d, tx, ty, 14, fill=(255, 110, 140, 255))
        # frog
        sq = spring(age, 0.06, 18, 8)
        bw, bh = 150 * g * (1 + sq), 110 * g * (1 - sq)
        burp = self.ended(t)
        E(d, fx, fy + 10, bw, bh, fill=(60, 170, 80, 255))
        E(d, fx, fy + 30, bw * 0.7, bh * 0.6, fill=(190, 240, 160, 255))
        for sx in (-1, 1):
            E(d, fx + sx * bw * 0.85, fy + bh * 0.75, 50, 22, fill=(60, 170, 80, 255))
            ex, ey = fx + sx * 70 * g, fy - bh * 0.9
            E(d, ex, ey, 46, fill=(60, 170, 80, 255))
            E(d, ex, ey, 32, fill=WHITE)
            if blinking(t, self.blinks) or burp:
                A(d, ex, ey + 4, 18, 12, 200, 340, INK, 6)
            else:
                E(d, ex + 4 * sx, ey + 4, 15, fill=INK)
                E(d, ex - 2, ey - 4, 5, fill=WHITE)
            E(d, fx + sx * 100 * g, fy - 10, 22, 12, fill=(255, 130, 160, 130))
        if burp:
            a = t - self.t_end
            E(d, fx, fy - 30, 44, 36, fill=(120, 40, 60, 255))
            for j in range(4):
                r = 30 + 40 * j + 160 * a
                A(d, fx, fy - 60, r, r * 0.5, 210, 330, (255, 255, 255, int(200 * max(0, 1 - a))), 5)
        else:
            A(d, fx, fy - 46, 70 * g, 26, 10, 170, INK, 6)
        if k:
            self.float_text(big, fx + 160, fy - 200, "gulp!", age, 0.5, 40, (255, 255, 255), (40, 110, 60))
        self.counter(big, f"{k} flies", 214, 70, (255, 255, 255), (40, 110, 60), bump=1 - min(1, age * 4))
        return self.done(big, t, "BURP!", y=420)


# ------------------------------------------------------------------------------------------------ penguin
class Penguin(Toon):
    """A penguin belly-slides down a snowy hill, scooping fish as it whooshes along; it zooms into its igloo on the
    last word."""

    SPEED = 340.0

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(36, int(self.t_end / 1.15))
        self.plan(n, 1.6, 0.35)
        self.px = 360
        self.ph = rng.uniform(0, 6)
        self.fish_up = [rng.uniform(40, 150) for _ in range(n)]
        self.sky = gradient(self.w, self.h, [(0, (90, 140, 220)), (0.7, (180, 210, 245)), (1, (220, 235, 255))])
        self.peaks = [(rng.uniform(0, 2400), rng.uniform(140, 260), rng.uniform(160, 260)) for _ in range(9)]

    def ground(self, wx):
        """Ground height at world x (gentle bumps)."""
        return 640 + 40 * math.sin(wx / 230 + self.ph) + 22 * math.sin(wx / 90)

    def frame(self, t):
        big = self.sky.copy()
        d = ImageDraw.Draw(big, "RGBA")
        k = self.k(t)
        age = self.age(t)
        if t < self.t_end:
            wx0 = self.SPEED * t
        else:
            a = min(t - self.t_end, 0.6)
            wx0 = self.SPEED * self.t_end + self.SPEED * (a - a * a / 1.2)
        for px, ph, pw in self.peaks:
            x = (px - wx0 * 0.2) % 2400 - 300
            P(d, [(x - pw, 640), (x, 640 - ph * 1.6), (x + pw, 640)], fill=(170, 190, 230, 255))
            P(d, [(x - pw * 0.3, 640 - ph * 1.6 * 0.7), (x, 640 - ph * 1.6), (x + pw * 0.3, 640 - ph * 1.6 * 0.7)],
              fill=(250, 252, 255, 255))
        pts = [(0, self.h)] + [(x, self.ground(x + wx0)) for x in range(0, 1100, 15)] + [(1080, self.h)]
        P(d, pts, fill=(240, 246, 255, 255))
        L(d, [(x, self.ground(x + wx0)) for x in range(0, 1100, 15)], (200, 215, 245, 255), 6)
        # igloo at the end
        ig_x = self.px + 120 + (self.SPEED * self.t_end + self.SPEED * 0.3 - wx0)
        if ig_x < 1300:
            gy = self.ground(ig_x + wx0)
            d.chord([(ig_x - 150) * S, (gy - 150) * S, (ig_x + 150) * S, (gy + 150) * S], 180, 360, fill=(250, 252, 255, 255))
            for j in range(4):
                A(d, ig_x, gy, 150 - j * 0, 150 - j * 36, 180, 360, (200, 215, 245, 255), 3)
            d.chord([(ig_x - 60) * S, (gy - 80) * S, (ig_x + 60) * S, (gy + 80) * S], 180, 360, fill=(70, 90, 140, 255))
        # fish to scoop: placed so the penguin reaches each one at its time
        for i, tc in enumerate(self.times):
            x = self.px + (tc - t) * self.SPEED + 60
            if t < tc and -50 < x < 1130:
                y = self.ground(x + wx0) - 60 - self.fish_up[i] * 0.4
                self.fish(d, x, y + 6 * math.sin(t * 4 + i), (255, 160, 60) if i % 3 else (120, 200, 255))
            elif 0 <= t - tc < 0.45:
                a = t - tc
                self.float_text(big, self.px + 40, self.ground(self.px + wx0) - 160, "+1", a, 0.45, 42, (255, 255, 255),
                                (40, 70, 140))
        # penguin on its belly, tilted to the slope
        x = self.px
        gy = self.ground(x + wx0)
        slope = (self.ground(x + wx0 + 10) - self.ground(x + wx0 - 10)) / 20
        ang = math.atan(slope)
        jump = hop(t - self.t_end, 60, 0.4) if self.ended(t) else 0
        cy = gy - 62 - jump
        im, sd = self.sprite(260, 160)
        c = (130, 80)
        E(sd, c[0], c[1], 110, 46, fill=(40, 44, 66, 255))
        E(sd, c[0] + 10, c[1] + 12, 86, 30, fill=(250, 250, 255, 255))
        E(sd, c[0] + 96, c[1] - 14, 44, 40, fill=(40, 44, 66, 255))
        E(sd, c[0] + 104, c[1] - 6, 28, 24, fill=(250, 250, 255, 255))
        P(sd, [(c[0] + 136, c[1] - 12), (c[0] + 160, c[1] - 4), (c[0] + 136, c[1] + 2)], fill=(255, 170, 40, 255))
        P(sd, [(c[0] - 100, c[1] - 10), (c[0] - 130, c[1] - 30), (c[0] - 124, c[1] + 6)], fill=(255, 170, 40, 255))
        E(sd, c[0] - 20, c[1] - 40, 40, 14, fill=(40, 44, 66, 255))
        face(sd, c[0] + 110, c[1] - 14, 0.65, (1, 0), blinking(t, self.blinks),
             "star" if self.ended(t) else ("grin" if age < 0.4 else "happy"), eye_gap=0.8)
        im = im.resize((int(im.width * 1.45), int(im.height * 1.45)), Image.BICUBIC)
        im = im.rotate(-math.degrees(ang), resample=Image.BICUBIC, expand=True)
        self.paste(big, im, x, cy)
        d = ImageDraw.Draw(big, "RGBA")
        for j in range(8):                                       # snow spray
            ph = (t * 3 + j / 8) % 1
            E(d, x - 120 - 140 * ph, gy - 10 - 70 * ph * (1 - ph) * 4 * (0.5 + (j % 3) * 0.3), 8 * (1 - ph) + 2,
              fill=(255, 255, 255, int(230 * (1 - ph))))
        self.counter(big, f"{k} fish", 214, 70, (255, 255, 255), (40, 70, 140), bump=1 - min(1, age * 4))
        return self.done(big, t, "HOME!", y=420)

    def fish(self, d, x, y, col):
        P(d, [(x + 34, y), (x + 60, y - 22), (x + 60, y + 22)], fill=_mix(col, (0, 0, 0), 0.2) + (255,))
        E(d, x, y, 42, 26, fill=col + (255,))
        E(d, x - 6, y - 10, 20, 7, fill=(255, 255, 255, 110))
        E(d, x - 20, y - 4, 6, fill=INK)
