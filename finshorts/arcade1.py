"""Split-screen games, set 1 (Kieron 2026-11-26: at least 50 hooking, playful games, none repeated within 4 videos).

bubblewrap, pancakes, sprout, cake, icecream, popcorn, sheep, hive, skyline, fishing, ufo, hoops, snowman, blender.
Each is planned backwards from the video length so the goal lands on the last word, and exposes .t_end, .events
(small hits, for the soft coin sound) and frame(t). All original scenes drawn in code."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw

from .game import _ease
from .toons import (INK, WHITE, A, E, L, P, RR, S, Toon, _hsv, _lerp, _mix, _smooth, back_out, blinking,
                    cloud, coin, confetti, drop_shadow, face, gradient, heart, hills, hop, sparkle, spring, star)


# ------------------------------------------------------------------------------------------------ bubblewrap
class BubbleWrap(Toon):
    """A fingertip pops a sheet of bubble wrap, bubble by bubble; the last pop on the last word."""

    COLS, ROWS = 9, 6

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.cell = 104
        self.ox = (self.w - self.COLS * self.cell) / 2 + self.cell / 2
        self.oy = 318
        self.cell = 98
        self.ox = (self.w - self.COLS * self.cell) / 2 + self.cell / 2
        cells = [(c, r) for r in range(self.ROWS) for c in range(self.COLS)]
        # wander: next bubble is the nearest unpopped one, with a little randomness, so the finger glides
        order, cur, left = [], cells[rng.randrange(len(cells))], set(cells)
        while left:
            left.discard(cur)
            order.append(cur)
            if not left:
                break
            near = sorted(left, key=lambda q: (q[0] - cur[0]) ** 2 + (q[1] - cur[1]) ** 2 + rng.uniform(0, 1.6))
            cur = near[0]
        self.order = order
        self.plan(len(order), 1.0, 0.4)
        self.hue = rng.choice([0.55, 0.62, 0.75, 0.85, 0.48])
        self._bg = gradient(self.w, self.h, [(0, _hsv(self.hue, 0.55, 0.75)), (1, _hsv(self.hue + 0.06, 0.65, 0.45))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, self.ox - 82, self.oy - 82, self.ox + (self.COLS - 1) * self.cell + 82,
           self.oy + (self.ROWS - 1) * self.cell + 82, 36, fill=(225, 240, 255, 60), outline=(255, 255, 255, 90), width=4)
        self.wob = [rng.uniform(0, 6.28) for _ in cells]

    def xy(self, c, r):
        return self.ox + c * self.cell, self.oy + r * self.cell

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        self.counter(big, f"{int(100 * k / self.n)}% popped", 210, 64)
        popped = {self.order[i]: self.times[i] for i in range(k)}
        for i, (c, r) in enumerate((c, r) for r in range(self.ROWS) for c in range(self.COLS)):
            x, y = self.xy(c, r)
            if (c, r) in popped:
                age = t - popped[(c, r)]
                E(d, x, y + 6, 40, 34, fill=(255, 255, 255, 40))
                A(d, x, y + 6, 30, 18, 200, 340, (255, 255, 255, 110), 4)
                L(d, [(x - 18, y + 2), (x - 4, y + 12), (x + 10, y), (x + 20, y + 10)], (255, 255, 255, 90), 3)
                if age < 0.45:
                    u = age / 0.45
                    for j in range(8):
                        a = j * math.pi / 4 + 0.3
                        r0, r1 = 30 + 40 * u, 44 + 56 * u
                        L(d, [(x + math.cos(a) * r0, y + math.sin(a) * r0), (x + math.cos(a) * r1, y + math.sin(a) * r1)],
                          (255, 255, 255, int(255 * (1 - u))), 5)
            else:
                b = 1 + 0.025 * math.sin(t * 2.2 + self.wob[i])
                E(d, x + 4, y + 8, 44 * b, fill=(0, 0, 0, 40))
                E(d, x, y, 44 * b, fill=(235, 248, 255, 110), outline=(255, 255, 255, 170), width=3)
                E(d, x - 14, y - 16, 14, 10, fill=(255, 255, 255, 200))
                E(d, x + 16, y + 18, 6, fill=(255, 255, 255, 90))
        # the fingertip glides to the next bubble and presses
        nxt = min(k, self.n - 1)
        prev = self.order[k - 1] if k else self.order[0]
        t_prev = self.times[k - 1] if k else 0.0
        t_next = self.times[nxt]
        u = _smooth((t - t_prev) / max(0.05, (t_next - t_prev) * 0.75)) if k < self.n else 1.0
        x0, y0 = self.xy(*prev)
        x1, y1 = self.xy(*self.order[nxt])
        fx, fy = _lerp(x0, x1, u), _lerp(y0, y1, u)
        press = max(0.0, 1 - abs(t - t_next) / 0.12) if k < self.n else 0.0
        press = max(press, max(0.0, 1 - self.age(t) / 0.12))
        lift = 26 * (1 - press) + (14 * math.sin(math.pi * u) if 0 < u < 1 else 0)
        self.finger(d, fx + 30, fy + 20 - lift, press)
        if k:
            age = self.age(t)
            x, y = self.xy(*self.order[k - 1])
            self.float_text(big, x, y - 60, "POP!", age, 0.5, 38, (255, 255, 255), (60, 30, 90))
        return self.done(big, t, "POPPED!", y=560)

    def finger(self, d, x, y, press):
        skin, dark = (255, 205, 170, 255), (220, 160, 125, 255)
        sq = 1 - 0.1 * press
        RR(d, x - 30, y - 12, x + 34, y + 200, 32, fill=dark)
        RR(d, x - 34, y - 18 * sq, x + 30, y + 196, 32, fill=skin)
        RR(d, x - 22, y - 8 * sq, x + 16, y + 36, 16, fill=(255, 232, 220, 255))
        A(d, x - 2, y + 90, 22, 8, 200, 340, dark, 3)
        A(d, x - 2, y + 110, 20, 7, 200, 340, dark, 3)


# ------------------------------------------------------------------------------------------------ pancakes
class Pancakes(Toon):
    """A pan flips pancakes onto a plate; the stack grows (top pancake has the face); butter and syrup at the end."""

    TH = 15

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = min(34, max(26, int(self.t_end / 1.8)))
        self.plan(n, 1.4, 0.35)
        self.fly = 0.9
        self.off = [rng.uniform(-14, 14) for _ in range(n)]
        self.wid = [rng.uniform(168, 186) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (255, 214, 150)), (1, (240, 150, 100))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for y in range(160, 900, 70):                              # checked tablecloth at the bottom
            pass
        RR(bd, 0, 760, self.w, self.h, 0, fill=(225, 90, 80, 255))
        for i in range(0, 1080, 90):
            RR(bd, i, 760, i + 45, self.h, 0, fill=(245, 245, 240, 120))
        for j in range(760, 900, 45):
            RR(bd, 0, j, self.w, j + 22, 0, fill=(245, 245, 240, 70))
        for _ in range(30):
            E(bd, rng.uniform(0, 1080), rng.uniform(150, 740), rng.uniform(2, 5), fill=(255, 255, 255, 60))
        self.px = 620

    def pancake(self, d, x, y, w, top=True, gold=0.0):
        E(d, x, y + 9, w, 26, fill=(176, 104, 40, 255))
        E(d, x, y, w, 25, fill=(232, 168, 82, 255))
        if top:
            E(d, x, y - 3, w * 0.86, 18, fill=_mix((246, 196, 110), (255, 220, 140), gold) + (255,))
            for ox, oy in ((-0.5, 0.1), (0.3, -0.2), (0.1, 0.25), (-0.1, -0.3), (0.55, 0.15)):
                E(d, x + ox * w * 0.8, y + oy * 30, 6, 3, fill=(205, 135, 60, 180))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        plate_y = 800
        E(d, self.px, plate_y + 6, 270, 40, fill=(0, 0, 0, 50))
        E(d, self.px, plate_y, 260, 38, fill=(225, 230, 240, 255))
        E(d, self.px, plate_y - 4, 200, 24, fill=(245, 248, 255, 255))
        top_y = plate_y - 18
        squish = spring(age, 0.08, 22, 9)
        for i in range(k):
            y = plate_y - 18 - i * self.TH
            if i == k - 1:
                y -= hop(age, 8, 0.2)
            self.pancake(d, self.px + self.off[i], y, self.wid[i] * (1 + (squish if i == k - 1 else 0)),
                         top=(i == k - 1))
            top_y = y
        self.counter(big, f"{k} pancakes", 232, 74, (255, 255, 255), (150, 70, 30), bump=1 - min(1, age * 4))
        # face on the top pancake (looks at the incoming one)
        look = (-0.6, -0.8) if k < self.n else (0, 0)
        if k:
            mood = "star" if self.ended(t) else ("open" if age < 0.3 else ("grin" if k > self.n * 0.6 else "smile"))
            face(d, self.px + self.off[k - 1], top_y - 2, 1.25, look, blinking(t, self.blinks), mood)
        # butter and syrup at the end
        if self.ended(t):
            ea = t - self.t_end
            by = _lerp(160, top_y - 34, min(1, ea / 0.25) ** 2) - hop(ea - 0.25, 18, 0.3)
            ty = top_y - 6
            sy = min(1.0, ea / 0.6)
            E(d, self.px + 6, ty, 150 * (0.4 + 0.6 * sy), 20 * sy + 4, fill=(150, 70, 20, 200))
            for j, dx in enumerate((-120, -60, 40, 110)):
                dl = 120 * min(1.0, max(0.0, ea - 0.1 * j) / 0.9)
                RR(d, self.px + dx - 9, ty, self.px + dx + 9, ty + dl, 9, fill=(160, 78, 22, 220))
            RR(d, self.px - 40, by - 20, self.px + 40, by + 18, 8, fill=(255, 230, 110, 255))
            RR(d, self.px - 40, by - 20, self.px + 40, by - 4, 8, fill=(255, 245, 170, 255))
        # pan + flying pancake
        nxt = self.times[k] if k < self.n else None
        tilt = 0.0
        pan_x, pan_y = 210, 400
        if nxt is not None:
            t0 = nxt - self.fly
            if t >= t0:
                u = (t - t0) / self.fly
                tilt = -18 * math.sin(min(1, u * 3) * math.pi)
                x = _lerp(pan_x + 30, self.px + self.off[k], u)
                ty2 = plate_y - 18 - k * self.TH
                y = _lerp(pan_y - 30, ty2, u) - 360 * 4 * u * (1 - u)
                rot = u * 360
                sx = abs(math.cos(math.radians(rot)))
                E(d, x, y + 8 * sx, self.wid[k] * 0.9, 26 * sx + 6, fill=(176, 104, 40, 255))
                E(d, x, y, self.wid[k] * 0.9, 24 * sx + 4, fill=(240, 180, 95, 255))
            elif t >= t0 - 0.8:
                tilt = 4 * math.sin(t * 30) * (t - (t0 - 0.8)) / 0.8      # sizzle
        c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

        def rot(px, py):
            return pan_x + (px - pan_x) * c - (py - pan_y) * s, pan_y + (px - pan_x) * s + (py - pan_y) * c

        P(d, [rot(pan_x - 330, pan_y - 6), rot(pan_x - 150, pan_y - 10), rot(pan_x - 150, pan_y + 10),
              rot(pan_x - 330, pan_y + 14)], fill=(60, 50, 60, 255))
        hx, hy = rot(pan_x, pan_y)
        E(d, hx, hy + 14, 170, 40, fill=(40, 36, 48, 255))
        E(d, hx, hy, 165, 34, fill=(70, 66, 82, 255))
        E(d, hx, hy - 4, 140, 24, fill=(36, 34, 44, 255))
        if nxt is not None and t < nxt - self.fly:
            E(d, hx, hy - 8, 110, 18, fill=(240, 180, 95, 255))
            for j in range(3):                                     # steam
                ph = (t * 0.7 + j / 3) % 1
                E(d, hx - 50 + 50 * j + 10 * math.sin(t * 3 + j), hy - 40 - 120 * ph, 14 + 16 * ph,
                  fill=(255, 255, 255, int(110 * (1 - ph))))
        return self.done(big, t, "BREAKFAST!", y=470)


# ------------------------------------------------------------------------------------------------ sprout
class Sprout(Toon):
    """A happy cloud waters a pot; the plant grows leaf by leaf and a giant flower blooms on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.25))
        self.plan(n, 1.6, 0.3)
        self.fall = 0.55
        self.hue = rng.choice([0.0, 0.08, 0.83, 0.92, 0.55])
        self.sway = rng.uniform(0, 6)
        self.leaves = sorted(rng.uniform(0.12, 0.92) for _ in range(9))
        self.cx = [rng.uniform(380, 700) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (150, 215, 255)), (0.7, (205, 240, 255)), (1, (220, 245, 230))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        E(bd, 900, 300, 70, fill=(255, 240, 150, 255))
        E(bd, 900, 300, 100, fill=(255, 240, 150, 50))
        for x, y, s in ((140, 360, 0.9), (330, 520, 0.6), (980, 560, 0.7)):
            cloud(bd, x, y, s, 200)
        hills(bd, self.w, 760, 40, (120, 200, 120, 255), 0.5, 1.2)
        hills(bd, self.w, 800, 30, (95, 180, 100, 255), 2.0, 1.6)
        self.pot = (540, 790)

    def stem(self, h, t):
        """Points of the stem from the pot up to height h (px)."""
        x0, y0 = self.pot[0], self.pot[1] - 70
        pts = []
        for i in range(31):
            s = i / 30
            y = y0 - h * s
            x = x0 + math.sin(s * 3.2 + self.sway) * 40 * s + math.sin(t * 1.4 + s * 2) * 8 * s
            pts.append((x, y))
        return pts

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        g = (k + min(1.0, age / 0.4) - 1 if k else 0) / self.n
        g = max(0.0, g)
        H = 40 + 330 * g
        pts = self.stem(H, t)
        self.corner(big, f"{int(5 + 115 * g)} cm", 170, 236, 60, (255, 255, 255), (40, 110, 60))
        L(d, pts, (60, 150, 70, 255), 18)
        L(d, pts, (100, 195, 95, 255), 10)
        for j, p in enumerate(self.leaves):
            hh = p * 370
            if hh < H - 20:
                grow = back_out(min(1.0, (H - 20 - hh) / 60))
                i = int(p * 370 / H * 30) if H else 0
                x, y = pts[min(30, i)]
                side = 1 if j % 2 else -1
                ln = 70 * grow
                lx, ly = x + side * ln, y - ln * 0.35
                P(d, [(x, y), (x + side * ln * 0.5, y - ln * 0.62), (lx, ly), (x + side * ln * 0.5, y + ln * 0.1)],
                  fill=(80, 180, 85, 255))
                L(d, [(x, y), (x + side * ln * 0.8, y - ln * 0.3)], (60, 140, 70, 255), 3)
        tip = pts[-1]
        # bud / bloom
        bloom = _smooth((t - (self.t_end - 0.15)) / 0.5)
        if bloom <= 0:
            E(d, tip[0], tip[1] - 6, 18 + 10 * g, 22 + 12 * g, fill=_hsv(self.hue, 0.6, 0.95) + (255,))
            P(d, [(tip[0] - 20, tip[1]), (tip[0], tip[1] - 26), (tip[0] + 20, tip[1])], fill=(80, 170, 80, 255))
        else:
            r = 40 + 70 * back_out(bloom)
            rot = (t - self.t_end) * 0.6
            for i in range(10):
                a = rot + i * math.pi / 5
                E(d, tip[0] + math.cos(a) * r * 0.9, tip[1] + math.sin(a) * r * 0.9, r * 0.52,
                  fill=_hsv(self.hue + 0.03 * (i % 2), 0.55, 1.0) + (255,))
            E(d, tip[0], tip[1], r * 0.62, fill=(255, 205, 60, 255))
            face(d, tip[0], tip[1] + 4, r / 80, (0, 0), False, "grin")
        # pot with a face
        px, py = self.pot
        P(d, [(px - 110, py - 70), (px + 110, py - 70), (px + 84, py + 70), (px - 84, py + 70)], fill=(214, 110, 70, 255))
        RR(d, px - 130, py - 96, px + 130, py - 56, 14, fill=(232, 130, 85, 255))
        RR(d, px - 130, py - 96, px + 130, py - 82, 10, fill=(245, 160, 115, 255))
        mood = "star" if self.ended(t) else ("happy" if age < 0.35 else "smile")
        face(d, px, py, 1.15, (0, -0.8), blinking(t, self.blinks), mood)
        # the rain cloud drifts to each drop's spot
        nxt = min(k, self.n - 1)
        cx = _lerp(self.cx[k - 1] if k else 540, self.cx[nxt], _smooth((t - (self.times[k - 1] if k else 0)) / 0.6))
        if t >= self.times[-1] - 0.05:
            cx = _lerp(self.cx[-1], 1300, _smooth((t - self.times[-1] + 0.05) / 0.7))
        cy = 245 + 8 * math.sin(t * 2)
        cloud(d, cx, cy, 0.85, 250)
        face(d, cx + 4, cy + 10, 0.75, (0, 0.6), blinking(t + 0.7, self.blinks), "smile" if k < self.n else "grin")
        # drops
        for i, tc in enumerate(self.times):
            t0 = tc - self.fall
            if t0 <= t < tc:
                u = (t - t0) / self.fall
                x0 = self.cx[i]
                x = _lerp(x0, tip[0], u)
                y = _lerp(cy + 50, tip[1] - 10, u * u)
                E(d, x, y, 11, 15, fill=(70, 160, 255, 255))
                P(d, [(x - 10, y - 4), (x, y - 26), (x + 10, y - 4)], fill=(70, 160, 255, 255))
                E(d, x - 3, y - 3, 3.5, fill=(220, 240, 255, 255))
            elif 0 <= t - tc < 0.35:
                u = (t - tc) / 0.35
                for j in (-1, 1):
                    E(d, tip[0] + j * 30 * u, tip[1] - 20 * math.sin(u * math.pi), 6 * (1 - u) + 1,
                      fill=(70, 160, 255, int(255 * (1 - u))))
        return self.done(big, t, "BLOOM!", y=600)


# ------------------------------------------------------------------------------------------------ cake
class Cake(Toon):
    """A layer cake builds up: layers drop, sprinkles and berries land on each, candles light on the last word."""

    LAYERS = 5
    LH = 74

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        per = max(6, int(self.t_end / 1.15 / self.LAYERS))
        self.per = per
        self.plan(self.LAYERS * per, 1.2, 0.35)
        hues = [0.95, 0.12, 0.55, 0.8, 0.3, 0.05]
        rng.shuffle(hues)
        self.cols = [_hsv(h, 0.35, 1.0) for h in hues]
        self.icing = [_hsv(h + 0.5, 0.25, 1.0) for h in hues]
        self.widths = [600 - 90 * i for i in range(self.LAYERS)]
        self.toppings = []
        for li in range(self.LAYERS):
            items = []
            for j in range(per - 1):
                kind = rng.choice(["sprinkle", "sprinkle", "berry", "candy", "sprinkle"])
                w = self.widths[li]
                items.append((kind, rng.uniform(-w / 2 + 40, w / 2 - 40), rng.uniform(-14, 14), rng.random()))
            self.toppings.append(items)
        self._bg = gradient(self.w, self.h, [(0, (255, 200, 225)), (1, (220, 160, 230))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for y in range(170, 880, 80):
            for x in range(40 + (y // 80 % 2) * 40, 1080, 80):
                E(bd, x, y, 6, fill=(255, 255, 255, 70))
        RR(bd, 0, 820, self.w, self.h, 0, fill=(170, 110, 190, 255))
        self.fall = 0.55

    def layer_top(self, li):
        return 790 - (li + 1) * self.LH

    def draw_layer(self, d, li, y_off=0.0, sq=0.0):
        w = self.widths[li] * (1 + sq)
        top = self.layer_top(li) + y_off
        x0, x1 = 540 - w / 2, 540 + w / 2
        col = self.cols[li]
        RR(d, x0, top, x1, top + self.LH, 22, fill=_mix(col, (120, 60, 80), 0.25) + (255,))
        RR(d, x0, top, x1 - 10, top + self.LH - 8, 22, fill=col + (255,))
        ic = self.icing[li]
        RR(d, x0 - 6, top - 6, x1 + 6, top + 22, 14, fill=ic + (255,))
        for j in range(int(w // 60)):                              # drips
            dx = x0 + 30 + j * 60
            ln = 14 + 12 * ((j * 7 + li * 3) % 3)
            RR(d, dx - 11, top + 6, dx + 11, top + 20 + ln, 11, fill=ic + (255,))
        RR(d, x0 + 20, top + 2, x0 + 120, top + 10, 4, fill=(255, 255, 255, 120))

    def topping(self, d, kind, x, y, h):
        if kind == "sprinkle":
            a = h * math.pi
            c = _hsv(h * 5, 0.7, 1.0) + (255,)
            L(d, [(x - 9 * math.cos(a), y - 9 * math.sin(a) * 0.5), (x + 9 * math.cos(a), y + 9 * math.sin(a) * 0.5)], c, 6)
        elif kind == "berry":
            E(d, x, y - 10, 16, fill=(225, 40, 70, 255))
            E(d, x - 5, y - 15, 4, fill=(255, 200, 210, 255))
            L(d, [(x, y - 24), (x + 6, y - 36)], (60, 140, 60, 255), 3)
        else:
            E(d, x, y - 6, 14, 10, fill=_hsv(h, 0.5, 1.0) + (255,))
            L(d, [(x - 10, y - 9), (x + 10, y - 3)], (255, 255, 255, 220), 3)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        # stand
        E(d, 540, 810, 360, 30, fill=(0, 0, 0, 40))
        RR(d, 200, 790, 880, 812, 11, fill=(250, 250, 255, 255))
        RR(d, 500, 812, 580, 840, 6, fill=(230, 230, 245, 255))
        full_layers = 0
        for i in range(k):
            if i % self.per == 0:
                full_layers += 1
        for li in range(self.LAYERS):
            ti = li * self.per
            tc = self.times[ti]
            if t >= tc:
                a = t - tc
                self.draw_layer(d, li, -hop(a, 10, 0.22), spring(a, 0.03, 20, 8))
                for j, (kind, x, y, h) in enumerate(self.toppings[li]):
                    tj = self.times[ti + 1 + j]
                    if t >= tj:
                        self.topping(d, kind, 540 + x, self.layer_top(li) + 4 + y - hop(t - tj, 14, 0.2), h)
            elif t >= tc - self.fall:
                u = (t - (tc - self.fall)) / self.fall
                self.draw_layer(d, li, -(1 - u * u) * 700)
            # toppings in the air
            for j, (kind, x, y, h) in enumerate(self.toppings[li]):
                tj = self.times[ti + 1 + j]
                if tj - self.fall <= t < tj:
                    u = (t - (tj - self.fall)) / self.fall
                    self.topping(d, kind, 540 + x * u, _lerp(150, self.layer_top(li) + 4 + y, u * u), h)
        # face on the bottom layer
        if k:
            mood = "star" if self.ended(t) else ("happy" if age < 0.25 else "smile")
            face(d, 540, 790 - self.LH / 2 + 6, 1.1, (0, -0.7), blinking(t, self.blinks), mood)
        # candles at the end
        top = self.layer_top(self.LAYERS - 1)
        cu = _smooth((t - (self.t_end - 0.6)) / 0.4)
        if cu > 0:
            for j, dx in enumerate((-60, -20, 20, 60)):
                h = 70 * back_out(cu)
                RR(d, 540 + dx - 8, top - h, 540 + dx + 8, top + 4, 5, fill=_hsv(j * 0.25, 0.4, 1.0) + (255,))
                for s in range(3):
                    L(d, [(540 + dx - 8, top - h + 14 + s * 22), (540 + dx + 8, top - h + 6 + s * 22)],
                      (255, 255, 255, 200), 3)
                if self.ended(t):
                    fl = 1 + 0.15 * math.sin(t * 30 + j)
                    E(d, 540 + dx, top - h - 18, 20, fill=(255, 220, 120, 70))
                    E(d, 540 + dx, top - h - 16, 8 * fl, 15 * fl, fill=(255, 170, 40, 255))
                    E(d, 540 + dx, top - h - 12, 4, 8, fill=(255, 250, 200, 255))
        self.counter(big, f"{int(100 * k / self.n)}%", 222, 72, (255, 255, 255), (150, 60, 120))
        return self.done(big, t, "PARTY!", y=470)


# ------------------------------------------------------------------------------------------------ icecream
class IceCream(Toon):
    """Scoops with faces drop onto a cone; the tower sways higher and higher; a cherry on the last word."""

    R = 64
    STEP = 50

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(28, int(self.t_end / 1.45))
        self.plan(n, 1.4, 0.3)
        self.fall = 0.5
        flavours = [(255, 190, 210), (250, 240, 210), (140, 90, 60), (180, 240, 190), (200, 170, 255), (255, 220, 120),
                    (150, 220, 255), (255, 150, 120)]
        self.col = [flavours[rng.randrange(len(flavours))] for _ in range(n)]
        for i in range(1, n):
            while self.col[i] == self.col[i - 1]:
                self.col[i] = flavours[rng.randrange(len(flavours))]
        self.dx = [rng.uniform(-10, 10) for _ in range(n)]
        self.moods = [rng.choice(["smile", "happy", "o", "grin", "smile"]) for _ in range(n)]
        self.sprink = [[(rng.uniform(-40, 40), rng.uniform(-40, 10), rng.random()) for _ in range(5)] for _ in range(n)]
        self.dots = [(rng.uniform(0, 1080), rng.uniform(0, 4000), rng.uniform(6, 14), rng.random()) for _ in range(90)]

    def base_y(self):
        return 780

    def cam(self, t):
        k = self.k(t) + min(1.0, self.age(t) / 0.6) - 1 if self.k(t) else 0
        top = self.base_y() - 100 - max(0, k) * self.STEP
        return max(0.0, 460 - top)       # keep the top scoop around y=460

    def scoop(self, d, x, y, i, t, look):
        col = self.col[i]
        R = self.R
        E(d, x, y + 6, R, R * 0.88, fill=_mix(col, (60, 30, 40), 0.25) + (255,))
        E(d, x, y, R, R * 0.86, fill=col + (255,))
        for j in range(6):
            a = math.pi * (0.1 + 0.8 * j / 5)
            E(d, x + math.cos(a) * R * 0.92, y + R * 0.55 + math.sin(a) * 8, 16, 12, fill=col + (255,))
        E(d, x - R * 0.4, y - R * 0.45, 18, 11, fill=(255, 255, 255, 120))
        for sx, sy, h in self.sprink[i][:3 if col != (140, 90, 60) else 5]:
            a = h * 3.14
            L(d, [(x + sx - 6 * math.cos(a), y + sy - 6 * math.sin(a)), (x + sx + 6 * math.cos(a), y + sy + 6 * math.sin(a))],
              _hsv(h * 7, 0.7, 1.0) + (255,), 5)
        face(d, x, y + 10, 0.85, look, blinking(t + i * 0.37, self.blinks), self.moods[i], ink=(70, 40, 50, 255))

    def frame(self, t):
        big = gradient(self.w, self.h, [(0, (255, 236, 245)), (1, (255, 205, 225))])
        d = ImageDraw.Draw(big, "RGBA")
        cam = self.cam(t)
        for x, y, r, h in self.dots:
            yy = (y + cam * 0.4) % 1000 - 60
            E(d, x, yy, r, fill=_hsv(h, 0.25, 1.0) + (120,))
        k = self.k(t)
        age = self.age(t)
        sway_amp = 4 + 22 * k / self.n
        by = self.base_y() + cam
        # cone
        E(d, 540, by + 90, 150, 16, fill=(0, 0, 0, 40))
        P(d, [(470, by - 80), (610, by - 80), (540, by + 90)], fill=(220, 160, 90, 255))
        for j in range(-4, 5):
            L(d, [(470 + j * 20, by - 80), (540 + j * 6, by + 70)], (190, 125, 60, 255), 3)
            L(d, [(610 - j * 20, by - 80), (540 - j * 6, by + 70)], (190, 125, 60, 255), 3)
        def pos(i):
            s = i / max(1, self.n)
            sway = sway_amp * math.sin(t * 2.1) * s * (i / 8)
            sq = spring(age, 10, 18, 8) * s if i >= k - 3 else 0
            return 540 + self.dx[i] + sway + sq, by - 100 - i * self.STEP
        nxt = min(k, self.n - 1)
        fall_x = pos(nxt)[0]
        for i in range(k):
            x, y = pos(i)
            if i == k - 1:
                y += -hop(age, 12, 0.22)
            look = (0.0, -0.9) if i >= k - 2 and k < self.n else ((fall_x - x) / 400, -0.2)
            self.scoop(d, x, y, i, t, look)
        if k < self.n:
            tc = self.times[k]
            if t >= tc - self.fall:
                u = (t - (tc - self.fall)) / self.fall
                x, y = pos(k)
                self.scoop(d, x, _lerp(-120, y, u * u), k, t, (0, 0.8))
        if self.ended(t):
            x, y = pos(self.n - 1)
            ea = t - self.t_end
            cy = _lerp(-60, y - 78, min(1.0, ea / 0.25) ** 2) - hop(ea - 0.25, 22, 0.3)
            L(d, [(x, cy - 16), (x + 16, cy - 56)], (90, 150, 60, 255), 5)
            E(d, x, cy, 26, fill=(220, 30, 50, 255))
            E(d, x - 8, cy - 8, 7, fill=(255, 190, 200, 255))
        self.counter(big, f"{k} scoops", 226, 76, (255, 255, 255), (200, 80, 120), bump=1 - min(1, age * 4))
        return self.done(big, t, "TOWER!", y=540)


# ------------------------------------------------------------------------------------------------ popcorn
class Popcorn(Toon):
    """A pot pops corn that flies into a striped bucket with a face; it fills to a mountain on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        r = 21
        x_top0, x_top1, x_bot0, x_bot1, y0, y1 = 300, 780, 360, 720, 450, 830
        slots = []
        y, j = y1 - r, 0
        while y > y0 - 120:
            f = (y1 - y) / (y1 - y0)
            a, b = _lerp(x_bot0, x_top0, f) + r, _lerp(x_bot1, x_top1, f) - r
            if y < y0:                                               # heap above the rim
                hf = (y0 - y) / 120
                cx, half = 540, (x_top1 - x_top0) / 2 * (1 - hf) - r
                a, b = cx - half, cx + half
            x = a + (r if j % 2 else 0)
            row = []
            while x <= b:
                row.append((x + rng.uniform(-3, 3), y + rng.uniform(-3, 3)))
                x += 2 * r * 0.95
            rng.shuffle(row)
            slots += row
            y -= 2 * r * 0.8
            j += 1
        self.slots = slots
        self.plan(len(slots), 1.2, 0.4)
        self.fall = 0.7
        self.shape = [[(rng.uniform(-11, 11), rng.uniform(-11, 11), rng.uniform(9, 14)) for _ in range(5)]
                      for _ in slots]
        self.spr = []
        for i in range(12):
            im, sd = self.sprite(60, 60)
            for ox, oy, rr in self.shape[i]:
                E(sd, 30 + ox, 30 + oy, rr + 1.5, fill=(225, 190, 110, 255))
            for ox, oy, rr in self.shape[i]:
                E(sd, 29 + ox, 29 + oy, rr, fill=(255, 250, 225, 255))
            E(sd, 30, 32, 6, fill=(255, 205, 90, 200))
            self.spr.append(im)
        self._bg = gradient(self.w, self.h, [(0, (40, 20, 60)), (1, (90, 30, 50))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for i in range(14):                                          # cinema curtain folds
            x = i * 80
            RR(bd, x, 150, x + 40, self.h, 20, fill=(150, 20, 40, 60))
        E(bd, 540, 850, 360, 26, fill=(0, 0, 0, 90))
        self.geom = (x_top0, x_top1, x_bot0, x_bot1, y0, y1)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        x_top0, x_top1, x_bot0, x_bot1, y0, y1 = self.geom
        self.corner(big, f"{int(100 * k / self.n)}%", 170, 236, 64, (255, 240, 200), (120, 30, 40))
        # bucket back
        P(d, [(x_top0, y0), (x_top1, y0), (x_bot1, y1), (x_bot0, y1)], fill=(150, 20, 40, 255))
        for i in range(k):
            x, y = self.slots[i]
            dy = -hop(t - self.times[i], 10, 0.2)
            self.paste(big, self.spr[i % 12], x, y + dy)
        d = ImageDraw.Draw(big, "RGBA")
        # bucket front: stripes
        stripes = 8
        for s in range(stripes):
            f0, f1 = s / stripes, (s + 1) / stripes
            col = (235, 50, 60, 255) if s % 2 == 0 else (250, 245, 240, 255)
            top_a, top_b = _lerp(x_top0, x_top1, f0), _lerp(x_top0, x_top1, f1)
            bot_a, bot_b = _lerp(x_bot0, x_bot1, f0), _lerp(x_bot0, x_bot1, f1)
            yy = y0 + 150
            P(d, [(_lerp(top_a, bot_a, 150 / (y1 - y0)), yy), (_lerp(top_b, bot_b, 150 / (y1 - y0)), yy), (bot_b, y1),
                  (bot_a, y1)], fill=col)
        RR(d, x_top0 + 20, y0 + 150, x_top1 - 20, y0 + 166, 6, fill=(255, 200, 60, 255))
        mood = "star" if self.ended(t) else ("open" if age < 0.15 else "grin")
        face(d, 540, y0 + 240, 1.5, (0, -1), blinking(t, self.blinks), mood)
        # pot at the top with a rattling lid
        px, py = 540, 250
        rattle = 3 * math.sin(t * 40) if k < self.n else 0
        RR(d, px - 120, py - 20, px + 120, py + 70, 30, fill=(150, 160, 185, 255))
        RR(d, px - 120, py - 20, px + 110, py + 56, 30, fill=(185, 195, 215, 255))
        RR(d, px - 170, py, px - 116, py + 18, 9, fill=(80, 70, 90, 255))
        RR(d, px + 116, py, px + 170, py + 18, 9, fill=(80, 70, 90, 255))
        lid_up = hop(age, 26, 0.18) if k < self.n else 0
        E(d, px + rattle, py - 18 - lid_up, 130, 24, fill=(105, 115, 140, 255))
        E(d, px + rattle, py - 24 - lid_up, 126, 20, fill=(140, 150, 175, 255))
        E(d, px + rattle, py - 46 - lid_up, 20, 12, fill=(80, 70, 90, 255))
        # kernels in flight
        for i in range(k, min(self.n, k + 6)):
            tc = self.times[i]
            t0 = tc - self.fall
            if t0 <= t < tc:
                u = (t - t0) / self.fall
                tx, ty = self.slots[i]
                sx = px + (60 if tx > 540 else -60)
                x = _lerp(sx, tx, u)
                y = _lerp(py - 30, ty, u) - 260 * 4 * u * (1 - u)
                spr = self.spr[i % 12].rotate(u * 300, resample=Image.BICUBIC)
                self.paste(big, spr, x, y)
        d = ImageDraw.Draw(big, "RGBA")
        if k:
            x, y = self.slots[k - 1]
            self.float_text(big, x, y - 30, "pop", age, 0.45, 32, (255, 250, 210), (120, 40, 40))
        return self.done(big, t, "POPCORN!", y=560)


# ------------------------------------------------------------------------------------------------ sheep
class Sheep(Toon):
    """Counting sheep: fluffy sheep leap a fence under a sleepy moon; the last one on the last word."""

    FENCE = 540
    SPEED = 330.0

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.35))
        self.plan(n, 2.4, 0.35)
        self.tint = [(255, 255, 255) if rng.random() < 0.75 else _hsv(rng.choice([0.9, 0.55, 0.15, 0.75]), 0.18, 1.0)
                     for _ in range(n)]
        self.tint[-1] = (255, 225, 120)                              # the golden last sheep
        self.jump = [rng.uniform(0.85, 1.15) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (20, 24, 70)), (0.75, (60, 50, 120)), (1, (70, 60, 130))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(130):
            x, y = rng.uniform(0, 1080), rng.uniform(150, 600)
            E(bd, x, y, rng.uniform(1.2, 3.0), fill=(255, 255, 240, rng.randint(90, 220)))
        hills(bd, self.w, 700, 50, (40, 90, 80, 255), 1.0, 1.0)
        hills(bd, self.w, 740, 30, (50, 120, 90, 255), 3.0, 1.4)
        self.stars_tw = [(rng.uniform(0, 1080), rng.uniform(160, 560), rng.random()) for _ in range(14)]

    def sheep(self, d, x, y, i, t, air):
        col = self.tint[i]
        wool = col + (255,)
        shade = _mix(col, (120, 120, 170), 0.3) + (255,)
        legs = (60, 50, 70, 255)
        if air:
            for lx in (-34, 34):
                L(d, [(x + lx, y + 26), (x + lx + (-26 if lx < 0 else 26), y + 46)], legs, 11)
        else:
            ph = t * 16
            for j, lx in enumerate((-36, -14, 16, 38)):
                sw = 10 * math.sin(ph + j * math.pi / 2)
                L(d, [(x + lx, y + 26), (x + lx + sw, y + 58)], legs, 11)
        for ox, oy, r in ((-40, 0, 30), (-14, -16, 34), (18, -14, 33), (42, 2, 28), (0, 12, 36), (-28, 14, 26), (28, 14, 26)):
            E(d, x + ox, y + oy + 4, r, fill=shade)
        for ox, oy, r in ((-40, 0, 30), (-14, -16, 34), (18, -14, 33), (42, 2, 28), (0, 12, 36), (-28, 14, 26), (28, 14, 26)):
            E(d, x + ox, y + oy, r - 3, fill=wool)
        hx, hy = x + 62, y - 14
        E(d, hx, hy, 30, 34, fill=(70, 60, 85, 255))
        E(d, hx - 22, hy - 22, 14, 8, fill=(70, 60, 85, 255))
        E(d, hx + 22, hy - 22, 14, 8, fill=(70, 60, 85, 255))
        for ox, oy, r in ((-10, -30, 13), (8, -32, 12), (0, -38, 10)):
            E(d, hx + ox, hy + oy, r, fill=wool)
        face(d, hx + 2, hy + 4, 0.55, (0.5, 0), blinking(t + i, self.blinks), "happy" if air else "smile",
             blush=True, ink=(255, 255, 255, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        sleepy = k / self.n
        # moon gets sleepier
        mx, my = 880, 300
        E(d, mx, my, 110, fill=(255, 250, 210, 30))
        E(d, mx, my, 82, fill=(255, 245, 200, 255))
        E(d, mx + 30, my - 22, 70, fill=(36, 34, 90, 255))           # crescent cut-out
        face(d, mx - 34, my + 6, 0.6, (0, 0), False, "sleep" if sleepy > 0.5 else "happy", ink=(120, 100, 60, 255))
        for x, y, ph in self.stars_tw:
            tw = 0.5 + 0.5 * math.sin(t * 2.5 + ph * 30)
            star(d, x, y, 7 + 4 * tw, (255, 250, 200, int(120 + 120 * tw)), 0.3)
        self.counter(big, f"{k}", 300, 150, (255, 250, 210), (40, 30, 90), bump=1 - min(1, age * 4))
        self.text(big, 540, 386, "sheep", 40, (220, 215, 255), 200)
        ground = 740
        fx = self.FENCE
        # fence
        for px in (fx - 70, fx + 70):
            RR(d, px - 12, ground - 120, px + 12, ground + 10, 6, fill=(200, 150, 100, 255))
            P(d, [(px - 12, ground - 120), (px, ground - 136), (px + 12, ground - 120)], fill=(200, 150, 100, 255))
        for yy in (ground - 96, ground - 46):
            RR(d, fx - 110, yy, fx + 110, yy + 20, 6, fill=(225, 175, 120, 255))
        # sheep: each crosses the fence top at its time
        for i, tc in enumerate(self.times):
            x = fx + (t - tc) * self.SPEED
            if -120 < x < self.w + 140:
                dx = x - fx
                span = 230 * self.jump[i]
                air = abs(dx) < span
                y = ground - 60
                if air:
                    u = (dx + span) / (2 * span)
                    y -= 190 * self.jump[i] * 4 * u * (1 - u)
                self.sheep(d, x, y, i, t, air)
        for x in range(0, 1080, 36):                                 # grass tufts in front
            P(d, [(x, 900), (x + 10, ground + 40 + 8 * math.sin(x)), (x + 20, 900)], fill=(40, 100, 70, 255))
        if self.ended(t):
            for j in range(3):
                ph = ((t - self.t_end) * 0.7 + j / 3) % 1
                self.text(big, mx - 120 + 40 * j - 30 * ph, my - 60 - 120 * ph, "z", 34 + 14 * j, (255, 250, 210),
                          int(230 * (1 - ph)))
        return self.done(big, t, "GOODNIGHT!", y=560)


# ------------------------------------------------------------------------------------------------ hive
class Hive(Toon):
    """Busy bees fly in from the flowers and fill a honeycomb cell by cell; the comb glows gold on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.r = 50
        cols, rows = 9, 6
        hw = math.sqrt(3) * self.r
        cells = []
        for row in range(rows):
            for c in range(cols - (row % 2)):
                x = 540 - (cols - 1) * hw / 2 + c * hw + (hw / 2 if row % 2 else 0)
                y = 330 + row * self.r * 1.5
                cells.append((x, y))
        # fill from the bottom up, a little shuffled inside each row
        cells.sort(key=lambda p: (-p[1], rng.random()))
        self.cells = cells
        self.plan(len(cells), 1.2, 0.4)
        self.fly = 1.5
        self.src = [(rng.choice((-80, self.w + 80)), rng.uniform(300, 820)) for _ in cells]
        self.wig = [rng.uniform(0, 6.28) for _ in cells]
        self._bg = gradient(self.w, self.h, [(0, (140, 210, 255)), (1, (190, 235, 200))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        hills(bd, self.w, 830, 30, (110, 190, 110, 255), 0.3, 1.5)
        for i in range(18):
            fx = 30 + i * 60 + rng.uniform(-10, 10)
            fy = 840 + rng.uniform(-10, 20)
            col = _hsv(rng.choice([0.0, 0.12, 0.85, 0.6]), 0.55, 1.0)
            L(bd, [(fx, fy), (fx, fy + 60)], (70, 150, 70, 255), 4)
            for j in range(5):
                a = j * 2 * math.pi / 5
                E(bd, fx + 11 * math.cos(a), fy + 11 * math.sin(a), 9, fill=col + (255,))
            E(bd, fx, fy, 7, fill=(255, 210, 60, 255))
        # empty comb, drawn once
        RR(bd, 540 - 5.3 * hw, 260, 540 + 5.3 * hw, 330 + 5 * self.r * 1.5 + 70, 60, fill=(200, 140, 40, 255))
        for x, y in cells:
            self.hexagon(bd, x, y, self.r - 3, (235, 180, 70, 255))
            self.hexagon(bd, x, y, self.r - 11, (150, 95, 30, 255))

    def hexagon(self, d, x, y, r, col):
        P(d, [(x + r * math.cos(math.pi / 6 + i * math.pi / 3), y + r * math.sin(math.pi / 6 + i * math.pi / 3))
              for i in range(6)], fill=col)

    def bee(self, d, x, y, t, s=1.0, flip=1, carry=True):
        for wx in (-8, 10):                                              # wings flap
            fl = abs(math.sin(t * 40 + wx))
            E(d, x + wx * s, y - 22 * s, 13 * s, (16 + 6 * fl) * s, fill=(255, 255, 255, 170))
        E(d, x, y, 28 * s, 22 * s, fill=(255, 205, 40, 255))
        for sx in (-8, 6):
            RR(d, x + (sx - 4) * s, y - 20 * s, x + (sx + 4) * s, y + 20 * s, 3 * s, fill=(50, 40, 50, 255))
        P(d, [(x - flip * 26 * s, y - 4 * s), (x - flip * 38 * s, y), (x - flip * 26 * s, y + 4 * s)], fill=(50, 40, 50, 255))
        face(d, x + flip * 14 * s, y + 2 * s, 0.38 * s, (flip * 0.6, 0), False, "smile", eye_gap=0.8)
        if carry:
            E(d, x, y + 26 * s, 9 * s, fill=(255, 175, 30, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        glow = _smooth((t - self.t_end) / 0.4)
        for i in range(k):
            x, y = self.cells[i]
            a = t - self.times[i]
            r = (self.r - 12) * min(1.0, 0.4 + a / 0.3)
            col = _mix((255, 175, 25), (255, 225, 90), glow)
            self.hexagon(d, x, y, r, col + (255,))
            E(d, x - 12, y - 14, 10, 6, fill=(255, 245, 190, 200))
        self.counter(big, f"{int(100 * k / self.n)}% honey", 205, 64, (255, 240, 170), (120, 70, 10))
        for i, tc in enumerate(self.times):
            t0 = tc - self.fly
            if t0 <= t < tc + 0.5:
                tx, ty = self.cells[i]
                sx, sy = self.src[i]
                if t < tc:
                    u = (t - t0) / self.fly
                    e = _smooth(u)
                    x = _lerp(sx, tx, e) + 40 * math.sin(u * 9 + self.wig[i]) * (1 - u)
                    y = _lerp(sy, ty - 30, e) + 30 * math.sin(u * 13 + self.wig[i]) * (1 - u)
                    self.bee(d, x, y, t, 1.35, 1 if tx > sx else -1)
                else:
                    u = (t - tc) / 0.5
                    self.bee(d, tx + (u * 160) * (1 if sx < tx else -1) * -1, ty - 30 - 200 * u, t, 1.35,
                             -1 if tx > sx else 1, carry=False)
        if self.ended(t):
            a = t - self.t_end
            for j in range(5):
                ang = a * 3 + j * 2 * math.pi / 5
                self.bee(d, 540 + 330 * math.cos(ang), 520 + 170 * math.sin(ang), t, 1.2,
                         -1 if math.sin(ang) > 0 else 1, carry=False)
        return self.done(big, t, "SWEET!", y=530)


# ------------------------------------------------------------------------------------------------ skyline
class Skyline(Toon):
    """A city at night switches on, block by block, until the whole skyline glows; fireworks on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.bld = []
        x = 10
        while x < self.w - 40:
            bw = rng.choice([110, 130, 150, 170])
            bh = rng.uniform(240, 560)
            self.bld.append((x, bw, bh, rng.choice([(70, 80, 140), (90, 70, 140), (60, 90, 130), (80, 70, 120)]),
                             rng.choice(["flat", "spire", "dome", "step"])))
            x += bw + rng.uniform(6, 16)
        # each building's windows switch on in sections from the bottom; sections across buildings are shuffled
        self.ground = 790
        units = []
        for bi, (x, bw, bh, col, roof) in enumerate(self.bld):
            nrows = int((bh - 40) // 34)
            secs = max(4, (nrows + 1) // 2)
            per = math.ceil(nrows / secs)
            for s in range(secs):
                units.append((bi, s * per, min(nrows, (s + 1) * per)))
        # bottom sections first-ish, random building order
        units.sort(key=lambda u: (u[1] + rng.uniform(0, 8), rng.random()))
        self.units = units
        self.plan(len(units), 1.2, 0.4)
        self.lit = {}
        for i, (bi, r0, r1) in enumerate(units):
            for r in range(r0, r1):
                self.lit[(bi, r)] = i
        self.win_col = [rng.choice([(255, 220, 120), (255, 240, 180), (180, 230, 255), (255, 200, 140)])
                        for _ in range(400)]
        self.cars = [(rng.uniform(0, 1), rng.uniform(120, 240), rng.choice((-1, 1)), _hsv(rng.random(), 0.6, 1.0))
                     for _ in range(7)]
        self._bg = gradient(self.w, self.h, [(0, (12, 10, 40)), (0.7, (50, 30, 90)), (1, (90, 50, 110))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(110):
            E(bd, rng.uniform(0, 1080), rng.uniform(150, 520), rng.uniform(1, 2.8), fill=(255, 255, 255, rng.randint(80, 220)))
        E(bd, 160, 300, 80, fill=(255, 250, 220, 40))
        E(bd, 160, 300, 56, fill=(255, 248, 225, 255))
        E(bd, 145, 290, 12, fill=(230, 225, 205, 255))
        E(bd, 175, 318, 8, fill=(230, 225, 205, 255))
        self.fw = [(rng.uniform(180, 900), rng.uniform(260, 460), _hsv(rng.random(), 0.6, 1.0), rng.uniform(0, 0.6))
                   for _ in range(7)]

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        g = self.ground
        # fireworks behind the buildings
        if self.ended(t):
            for j, (fx, fy, col, delay) in enumerate(self.fw):
                a = t - self.t_end - delay
                if a < 0:
                    if a > -0.35:
                        y = _lerp(g, fy, 1 + a / 0.35)
                        E(d, fx, y, 5, fill=(255, 240, 200, 255))
                    continue
                if a < 1.4:
                    for q in range(16):
                        ang = q * math.pi / 8
                        r = 150 * _ease(a / 0.8)
                        E(d, fx + math.cos(ang) * r, fy + math.sin(ang) * r + 40 * a * a, 7 * (1 - a / 1.4) + 1,
                          fill=col + (int(255 * (1 - a / 1.4)),))
        win = 0
        for bi, (x, bw, bh, col, roof) in enumerate(self.bld):
            top = g - bh
            RR(d, x, top, x + bw, g + 10, 6, fill=col + (255,))
            RR(d, x + bw - 18, top, x + bw, g + 10, 4, fill=_mix(col, (0, 0, 0), 0.25) + (255,))
            if roof == "spire":
                P(d, [(x + bw / 2 - 16, top), (x + bw / 2, top - 70), (x + bw / 2 + 16, top)], fill=col + (255,))
                E(d, x + bw / 2, top - 72, 5, fill=(255, 80, 80, 255) if int(t * 2) % 2 else (120, 40, 40, 255))
            elif roof == "dome":
                d.chord([(x + 12) * S, (top - 50) * S, (x + bw - 12) * S, (top + 50) * S], 180, 360, fill=col + (255,))
            elif roof == "step":
                RR(d, x + 20, top - 34, x + bw - 20, top + 4, 4, fill=col + (255,))
            nrows = int((bh - 40) // 34)
            ncols = int((bw - 30) // 28)
            for r in range(nrows):
                wy = g - 40 - r * 34
                i = self.lit.get((bi, r), 10 ** 9)
                on_t = self.times[i] if i < self.n else 1e9
                for c in range(ncols):
                    wx = x + 16 + c * 28
                    a = t - on_t - c * 0.03
                    win += 1
                    wc = self.win_col[(bi * 31 + r * 7 + c) % 400]
                    if a >= 0:
                        flick = 1.0 if a > 0.12 else (0.4 if int(a * 50) % 2 else 1.0)
                        E(d, wx + 8, wy + 10, 16, fill=wc + (int(40 * flick),))
                        RR(d, wx, wy, wx + 16, wy + 20, 3, fill=_mix((40, 40, 70), wc, flick) + (255,))
                    else:
                        RR(d, wx, wy, wx + 16, wy + 20, 3, fill=(36, 36, 64, 255))
        # road with cars
        RR(d, 0, g + 10, self.w, self.h, 0, fill=(30, 28, 44, 255))
        for x in range(0, 1080, 80):
            RR(d, x + (t * 120) % 80, g + 46, x + 40 + (t * 120) % 80, g + 52, 3, fill=(220, 210, 120, 160))
        for ph, sp, dr, col in self.cars:
            cx = (ph * 1300 + dr * sp * t) % 1300 - 110
            cy = g + 30 if dr > 0 else g + 66
            RR(d, cx - 36, cy - 14, cx + 36, cy + 8, 9, fill=col + (255,))
            RR(d, cx - 20, cy - 28, cx + 20, cy - 10, 8, fill=_mix(col, (255, 255, 255), 0.3) + (255,))
            E(d, cx + dr * 38, cy - 3, 6, fill=(255, 250, 200, 255))
            P(d, [(cx + dr * 40, cy - 6), (cx + dr * 120, cy - 22), (cx + dr * 120, cy + 16)], fill=(255, 250, 200, 40))
        self.counter(big, f"{int(100 * k / self.n)}% lit", 205, 64, (255, 230, 150), (40, 20, 70))
        return self.done(big, t, "CITY ON!", y=470)


# ------------------------------------------------------------------------------------------------ fishing
class Fishing(Toon):
    """A round little cat in a boat reels fish out of the lake into a bucket; a golden fish on the last word."""

    WATER = 500

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(28, int(self.t_end / 1.6))
        self.plan(n, 2.0, 0.35)
        self.reel = 0.8
        self.fly = 0.55
        self.fcol = [_hsv(rng.choice([0.0, 0.08, 0.55, 0.6, 0.8, 0.33, 0.95]), 0.6, 1.0) for _ in range(n)]
        self.fcol[-1] = (255, 205, 40)
        self.swim = [(rng.uniform(0, 1), rng.uniform(560, 830), rng.uniform(40, 110), rng.choice((-1, 1)),
                      _hsv(rng.random(), 0.5, 0.9), rng.uniform(0.6, 1.1)) for _ in range(9)]
        self._bg = gradient(self.w, self.h, [(0, (255, 190, 150)), (0.42, (255, 225, 190)), (0.43, (90, 190, 220)),
                                              (1, (30, 90, 150))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        E(bd, 830, 420, 90, fill=(255, 240, 200, 255))
        for x, y, s in ((150, 270, 0.7), (650, 320, 0.5)):
            cloud(bd, x, y, s, 210, False)
        for i in range(30):
            y = self.WATER + 10 + i * 13
            for x in range(-40, 1080, 140):
                L(bd, [(x + (i * 37) % 140, y), (x + 40 + (i * 37) % 140, y)], (255, 255, 255, 30), 3)
        for i in range(10):                                           # reeds and pebbles
            E(bd, 60 + i * 110, 870, 40, 16, fill=(40, 80, 110, 255))

    def fish(self, d, x, y, col, s=1.0, flip=1, rot=0.0, t=0.0):
        tail = 8 * math.sin(t * 14)
        c, sn = math.cos(rot), math.sin(rot)

        def R(px, py):
            px *= flip
            return x + (px * c - py * sn) * s, y + (px * sn + py * c) * s
        P(d, [R(-34, 0), R(-62, -22 + tail), R(-58, 22 + tail)], fill=_mix(col, (0, 0, 0), 0.2) + (255,))
        pts = [R(40 * math.cos(a), 22 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 24)]
        P(d, pts, fill=col + (255,))
        P(d, [R(-6, -18), R(10, -32), R(18, -18)], fill=_mix(col, (0, 0, 0), 0.2) + (255,))
        ex, ey = R(20, -5)
        E(d, ex, ey, 7 * s, fill=WHITE)
        E(d, ex + 1.5 * flip, ey, 3.5 * s, fill=INK)
        mx, my = R(36, 6)
        E(d, mx, my, 3 * s, fill=(120, 40, 60, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        for ph, y, sp, dr, col, s in self.swim:
            x = (ph * 1300 + dr * sp * t) % 1300 - 110
            self.fish(d, x, y + 10 * math.sin(t * 2 + ph * 9), col, s * 0.8, dr, 0, t)
        # boat bobbing
        bob = 6 * math.sin(t * 1.8)
        bx, by = 330, self.WATER + bob
        rod_tip = (bx + 330, by - 230)
        hook_x = rod_tip[0] + 20
        # line + fish being reeled in
        nxt = self.times[k] if k < self.n else None
        bucket = (bx - 90, by - 50)
        hooked = None
        if nxt is not None and nxt - self.reel - self.fly <= t < nxt - self.fly:
            u = (t - (nxt - self.reel - self.fly)) / self.reel
            hooked = (hook_x, _lerp(800, self.WATER + 20, _ease(u)))
        line_end = hooked or (hook_x, 760)
        L(d, [rod_tip, line_end], (255, 255, 255, 200), 3)
        if hooked:
            self.fish(d, hooked[0], hooked[1] + 30, self.fcol[k], 1.3 if k == self.n - 1 else 1.0, 1,
                      math.pi / 2 + 0.3 * math.sin(t * 20), t)
            for j in range(3):
                E(d, hooked[0] + 30 * math.sin(t * 7 + j), hooked[1] - 30 - j * 40, 8 - j * 2, outline=(255, 255, 255, 150),
                  width=2)
        else:
            E(d, hook_x, 760 + 6 * math.sin(t * 3), 9, fill=(255, 80, 80, 255))
        # fish flying into the bucket
        if nxt is not None and t >= nxt - self.fly:
            u = (t - (nxt - self.fly)) / self.fly
            x = _lerp(hook_x, bucket[0], u)
            y = _lerp(self.WATER - 20, bucket[1] - 20, u) - 220 * 4 * u * (1 - u)
            self.fish(d, x, y, self.fcol[k], 1.3 if k == self.n - 1 else 1.0, -1, u * 6, t)
            if u < 0.3:
                for j in range(6):
                    a = -math.pi * (0.15 + 0.7 * j / 5)
                    E(d, hook_x + math.cos(a) * 80 * u / 0.3, self.WATER + math.sin(a) * 60 * u / 0.3, 7,
                      fill=(220, 245, 255, int(255 * (1 - u / 0.3))))
        # boat
        P(d, [(bx - 230, by - 40), (bx + 230, by - 40), (bx + 170, by + 50), (bx - 170, by + 50)], fill=(200, 80, 60, 255))
        RR(d, bx - 240, by - 52, bx + 240, by - 34, 8, fill=(240, 220, 190, 255))
        E(d, bx, by + 50, 190, 10, fill=(255, 255, 255, 60))
        # bucket of fish
        bxk, byk = bucket
        count_fish = min(k, 6)
        for j in range(count_fish):
            self.fish(d, bxk - 30 + 20 * j % 60, byk - 18 - 8 * (j // 3), self.fcol[k - 1 - j], 0.55, 1 if j % 2 else -1,
                      -1.2 + 0.4 * j, t * 0.3)
        P(d, [(bxk - 52, byk - 30), (bxk + 52, byk - 30), (bxk + 40, byk + 40), (bxk - 40, byk + 40)], fill=(120, 140, 170, 255))
        RR(d, bxk - 56, byk - 36, bxk + 56, byk - 24, 6, fill=(160, 180, 205, 255))
        # cat
        cx, cy = bx + 90, by - 100
        E(d, cx, cy + 20, 70, 62, fill=(255, 170, 80, 255))
        E(d, cx, cy - 50, 62, 54, fill=(255, 170, 80, 255))
        for sx in (-1, 1):
            P(d, [(cx + sx * 56, cy - 70), (cx + sx * 46, cy - 120), (cx + sx * 18, cy - 92)], fill=(255, 170, 80, 255))
            P(d, [(cx + sx * 48, cy - 78), (cx + sx * 42, cy - 106), (cx + sx * 26, cy - 90)], fill=(255, 140, 160, 255))
        for sx in (-1, 1):
            for j in (-1, 1):
                L(d, [(cx + sx * 30, cy - 36 + j * 5), (cx + sx * 74, cy - 40 + j * 12)], (120, 60, 30, 255), 2)
        mood = "star" if self.ended(t) else ("grin" if age < 0.6 else "smile")
        face(d, cx, cy - 46, 1.0, (0.5, -0.2), blinking(t, self.blinks), mood)
        # rod
        L(d, [(cx + 40, cy + 10), rod_tip], (120, 70, 40, 255), 9)
        E(d, cx + 52, cy + 4, 14, fill=(80, 80, 90, 255))
        self.counter(big, f"{k} fish", 214, 70, (255, 255, 255), (40, 80, 120), bump=1 - min(1, age * 4))
        return self.done(big, t, "BIG CATCH!", y=640)


# ------------------------------------------------------------------------------------------------ ufo
class Ufo(Toon):
    """A friendly UFO beams surprised cows up from a moonlit farm, one by one; the last cow on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(26, int(self.t_end / 1.7))
        self.plan(n, 1.8, 0.35)
        self.cows = []
        for i in range(n):
            self.cows.append((rng.uniform(320, 980), rng.uniform(780, 805), rng.choice((-1, 1)), rng.random()))
        self._bg = gradient(self.w, self.h, [(0, (20, 16, 60)), (0.7, (40, 60, 110)), (1, (50, 80, 110))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(120):
            E(bd, rng.uniform(0, 1080), rng.uniform(150, 600), rng.uniform(1, 2.6), fill=(255, 255, 255, rng.randint(80, 220)))
        E(bd, 900, 260, 60, fill=(250, 245, 220, 255))
        hills(bd, self.w, 700, 40, (40, 90, 70, 255), 0.2, 1.0)
        RR(bd, 0, 740, self.w, self.h, 0, fill=(60, 130, 80, 255))
        # barn
        RR(bd, 60, 590, 230, 740, 4, fill=(190, 50, 50, 255))
        P(bd, [(40, 600), (145, 520), (250, 600)], fill=(150, 35, 40, 255))
        RR(bd, 115, 650, 175, 740, 4, fill=(240, 230, 210, 255))
        L(bd, [(115, 650), (175, 740)], (190, 50, 50, 255), 5)
        L(bd, [(175, 650), (115, 740)], (190, 50, 50, 255), 5)
        for x in range(280, 1080, 70):
            RR(bd, x, 715, x + 10, 760, 3, fill=(220, 190, 150, 255))
        RR(bd, 270, 725, 1080, 733, 3, fill=(220, 190, 150, 255))

    def cow(self, d, x, y, s, flip, t, scared=False, rot=0.0):
        c, sn = math.cos(rot), math.sin(rot)

        def R(px, py):
            px *= flip
            return x + (px * c - py * sn) * s, y + (px * sn + py * c) * s
        for lx in (-28, -12, 14, 30):
            a, b = R(lx, 14), R(lx + (6 * math.sin(t * 20 + lx) if scared else 0), 44)
            L(d, [a, b], (60, 50, 60, 255), 10 * s)
        pts = [R(46 * math.cos(a), 30 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 26)]
        P(d, pts, fill=(250, 250, 250, 255))
        for ox, oy, r in ((-14, -8, 12), (16, 6, 10), (-26, 10, 8)):
            px, py = R(ox, oy)
            E(d, px, py, r * s, fill=(50, 45, 55, 255))
        hx, hy = R(48, -18)
        E(d, hx, hy, 24 * s, 22 * s, fill=(250, 250, 250, 255))
        sx, sy = R(60, -10)
        E(d, sx, sy, 16 * s, 12 * s, fill=(255, 180, 190, 255))
        face(d, hx - 2 * flip * s, hy - 6 * s, 0.42 * s, (0.4 * flip, -0.6 if scared else 0), False,
             "wow" if scared else "smile", blush=False)
        for ex in (-14, 14):
            hx2, hy2 = R(48 + ex, -40)
            E(d, hx2, hy2, 5 * s, 8 * s, fill=(230, 210, 170, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        # where the UFO is: glide to the next cow, then beam it up
        prev_x = self.cows[k - 1][0] if k else 540
        t_prev = self.times[k - 1] if k else 0.0
        if k < self.n:
            tc = self.times[k]
            span = tc - t_prev
            glide = min(0.55, span * 0.4)
            u = _smooth((t - t_prev) / glide)
            ux = _lerp(prev_x, self.cows[k][0], u)
            beam = _smooth((t - t_prev - glide) / 0.15)
            lift = _smooth((t - t_prev - glide) / max(0.2, span - glide))
        else:
            ux = _lerp(prev_x, 540, _smooth((t - self.t_end) / 0.4))
            beam, lift = 0.0, 0.0
        uy = 380 + 10 * math.sin(t * 3)
        if self.ended(t):
            uy -= 30 * math.sin((t - self.t_end) * 8) * math.exp(-(t - self.t_end) * 2)
        # cows still on the ground
        for i in range(k + 1, self.n):
            if i > k + 6:
                break
            cx, cy, fl, ph = self.cows[i]
            walk = 8 * math.sin(t * 0.8 + ph * 6)
            self.cow(d, cx + walk, cy, 1.25, fl, t * 0.3)
        # beam + the cow being lifted
        if beam > 0 and k < self.n:
            cx, cy, fl, ph = self.cows[k]
            P(d, [(ux - 50, uy + 30), (ux + 50, uy + 30), (ux + 140, cy + 46), (ux - 140, cy + 46)],
              fill=(150, 255, 200, int(90 * beam)))
            E(d, ux, cy + 46, 140, 20, fill=(180, 255, 210, int(90 * beam)))
            for j in range(4):
                ph2 = (t * 1.5 + j / 4) % 1
                E(d, ux, _lerp(cy + 40, uy + 40, ph2), 110 - 60 * ph2, 10, outline=(200, 255, 230, int(120 * beam)), width=3)
            y = _lerp(cy, uy + 40, lift * lift)
            self.cow(d, _lerp(cx, ux, lift), y, 1.25 * (1 - 0.6 * lift), fl, t, True, math.sin(t * 5) * 0.5 * lift)
        elif k < self.n:
            cx, cy, fl, ph = self.cows[k]
            self.cow(d, cx, cy, 1.25, fl, t * 0.3)
        # the UFO
        E(d, ux, uy + 20, 150, 40, fill=(140, 150, 175, 255))
        E(d, ux, uy + 10, 150, 36, fill=(190, 200, 220, 255))
        d.chord([(ux - 70) * S, (uy - 70) * S, (ux + 70) * S, (uy + 60) * S], 180, 360, fill=(160, 230, 255, 200))
        face(d, ux, uy - 22, 0.9, (0, 0.8), blinking(t, self.blinks), "grin" if age < 0.4 or self.ended(t) else "smile",
             ink=(30, 60, 90, 255))
        for j in range(7):
            lx = ux - 120 + j * 40
            on = (int(t * 8) + j) % 3 == 0
            E(d, lx, uy + 22, 8, fill=(255, 230, 90, 255) if on else (255, 140, 200, 255))
        if k:
            self.float_text(big, ux, uy - 110, "MOO!", age, 0.6, 46, (255, 255, 255), (30, 60, 90))
        self.counter(big, f"{k} cows", 214, 70, (200, 255, 220), (20, 50, 60))
        return self.done(big, t, "ALL ABOARD!", y=560)


# ------------------------------------------------------------------------------------------------ hoops
class Hoops(Toon):
    """A bouncy blob shoots hoops from all over the court; swish after swish until the score hits 100."""

    RIM = (790, 500)

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(self.t_end / 1.6))
        n = min(n, 49)
        threes = 100 - 2 * n                                   # 2s and 3s add up to exactly 100
        threes = max(0, min(n, threes))
        n = n if threes >= 0 else 50
        pts = [3] * threes + [2] * (n - threes)
        rng.shuffle(pts)
        if 2 * (n - threes) + 3 * threes != 100:               # fallback: tune the count
            n, pts = 50, [2] * 50
        self.pts = pts
        self.plan(len(pts), 1.6, 0.35)
        self.fly = 0.85
        self.spots = [(rng.uniform(260, 560) if p == 2 else rng.uniform(150, 330), 740) for p in pts]
        self.rimshot = [rng.random() < 0.25 for _ in pts]
        self.cum = np.cumsum(pts)
        self._bg = gradient(self.w, self.h, [(0, (60, 40, 110)), (0.62, (110, 70, 160)), (0.63, (220, 150, 90)),
                                              (1, (190, 120, 70))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for x in range(-200, 1200, 120):
            L(bd, [(x, 560), (x - 120, 880)], (170, 100, 50, 120), 3)
        A(bd, 800, 900, 520, 200, 180, 360, (255, 255, 255, 140), 5)
        for i in range(24):                                     # crowd lights
            E(bd, 40 + i * 45, 200 + (i % 3) * 30, 10, fill=(255, 255, 255, 30))
        # backboard + pole
        RR(bd, 940, 380, 972, 860, 8, fill=(80, 80, 100, 255))
        RR(bd, 846, 300, 912, 530, 12, fill=(240, 245, 255, 235), outline=(255, 90, 90, 255), width=7)
        RR(bd, 864, 390, 904, 460, 4, outline=(255, 90, 90, 255), width=5)
        RR(bd, 908, 420, 944, 436, 4, fill=(80, 80, 100, 255))

    def ball(self, d, x, y, r=34, spin=0.0):
        E(d, x, y, r, fill=(240, 120, 40, 255))
        E(d, x - 2, y - 2, r - 3, fill=(255, 145, 60, 255))
        A(d, x, y, r - 2, r - 2, math.degrees(spin), math.degrees(spin) + 180, (90, 40, 20, 255), 3)
        L(d, [(x - r * math.cos(spin), y - r * math.sin(spin)), (x + r * math.cos(spin), y + r * math.sin(spin))],
          (90, 40, 20, 255), 3)
        E(d, x - r * 0.4, y - r * 0.4, r * 0.25, r * 0.16, fill=(255, 220, 180, 160))

    def path(self, i, u):
        sx, sy = self.spots[i]
        rx, ry = self.RIM
        if self.rimshot[i] and u > 0.75:                        # clank off the rim, then drop in
            v = (u - 0.75) / 0.25
            return _lerp(rx - 30, rx, v), ry - 10 - 80 * 4 * v * (1 - v) + 30 * v
        uu = u / (0.75 if self.rimshot[i] else 1.0)
        tx, ty = (rx - 30, ry - 10) if self.rimshot[i] else (rx, ry + 20)
        peak = 300 + (sx - 110) * 0.2
        return _lerp(sx, tx, uu), _lerp(sy - 80, ty, uu) - peak * 4 * uu * (1 - uu)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        score = int(self.cum[k - 1]) if k else 0
        self.text(big, 330, 300, f"{score}", int(150 * (1 + 0.12 * max(0.0, 1 - min(1, age * 4)))), (255, 230, 120),
                  255, 5, (60, 30, 90))
        self.text(big, 330, 392, "POINTS", 36, (255, 220, 240), 220)
        rx, ry = self.RIM
        # shooter blob: runs to the next spot and jumps
        nxt = min(k, self.n - 1)
        prevx = self.spots[k - 1][0] if k else 300
        tp = self.times[k - 1] - self.fly if k else 0.0
        t_shot = self.times[nxt] - self.fly
        u = _smooth((t - tp - self.fly * 0.2) / max(0.1, t_shot - tp - self.fly * 0.2)) if k < self.n else 1.0
        bx = _lerp(prevx, self.spots[nxt][0], u) - 40
        jump = hop(t - t_shot + 0.15, 60, 0.45) if k < self.n else hop((t - self.t_end) % 0.5, 50, 0.5)
        by = 770 - jump
        by -= 10
        E(d, bx, 822, 74, 13, fill=(0, 0, 0, 60))
        E(d, bx, by, 82, 72, fill=(90, 210, 255, 255))
        E(d, bx - 22, by - 24, 30, 16, fill=(200, 240, 255, 160))
        face(d, bx + 14, by - 8, 1.3, (0.9, -0.7), blinking(t, self.blinks), "grin" if age < 0.6 else "smile")
        # the ball in flight
        for i in range(max(0, k - 1), min(self.n, k + 1)):
            tc = self.times[i]
            t0 = tc - self.fly
            if t0 <= t < tc + 0.45:
                if t < tc:
                    x, y = self.path(i, (t - t0) / self.fly)
                else:
                    a = t - tc
                    x, y = rx, ry + 20 + 500 * a * a + 160 * a
                    if y > 800:
                        y = 800 - hop(a - 0.4, 40, 0.3)
                self.ball(d, x, y, 40, t * 8)
        # rim + net (net stretches on a swish)
        sw = max(0.0, 1 - age / 0.35) if k else 0.0
        E(d, rx, ry, 62, 12, outline=(255, 90, 50, 255), width=7)
        for j in range(7):
            f = j / 6
            x0 = rx - 58 + 116 * f
            x1 = rx - 34 + 68 * f
            L(d, [(x0, ry + 4), (x1, ry + 80 + 30 * sw)], (255, 255, 255, 220), 3)
        for j in range(3):
            yy = ry + 24 + j * 22 + 10 * sw
            ww = 54 - j * 8
            L(d, [(rx - ww, yy), (rx + ww, yy)], (255, 255, 255, 180), 3)
        if k:
            self.float_text(big, rx - 140, ry - 50, f"+{self.pts[k - 1]}", age, 0.6, 54, (255, 255, 255), (200, 60, 40))
            if age < 0.4:
                self.text(big, rx - 140, ry + 120, "SWISH!", 40, (255, 230, 120), int(255 * (1 - age / 0.4)), 3, (90, 40, 20))
        return self.done(big, t, "100!", y=520)


# ------------------------------------------------------------------------------------------------ snowman
class Snowman(Toon):
    """Snowballs fly in and pack onto a snowman: base, belly, head, then buttons, nose, scarf and hat on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(36, int(self.t_end / 1.25))
        self.extras = ["eyes", "nose", "smile", "buttons", "arms", "scarf", "hat"]
        balls = n - len(self.extras)
        self.split = [int(balls * 0.42), int(balls * 0.33)]
        self.split.append(balls - sum(self.split))
        self.plan(n, 1.2, 0.35)
        self.fall = 0.6
        self.R = [130, 96, 70]
        g = 820
        self.Y = [g - self.R[0], g - 2 * self.R[0] - self.R[1] + 30, g - 2 * self.R[0] - 2 * self.R[1] - self.R[2] + 54]
        self.src = [(rng.choice((-60, 1140)), rng.uniform(300, 600)) for _ in range(n)]
        self.scarf = rng.choice([(225, 60, 70), (60, 120, 220), (150, 80, 200), (250, 140, 40)])
        self.flakes = [(rng.uniform(0, 1080), rng.uniform(0, 880), rng.uniform(2, 6), rng.uniform(30, 90)) for _ in range(90)]
        self._bg = gradient(self.w, self.h, [(0, (120, 160, 220)), (0.75, (190, 215, 245)), (1, (230, 240, 255))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        hills(bd, self.w, 700, 60, (225, 235, 250, 255), 0.4, 1.0)
        for x in (90, 200, 900, 1000):                         # pine trees
            for j in range(3):
                P(bd, [(x - 70 + j * 14, 720 - j * 70), (x, 600 - j * 70), (x + 70 - j * 14, 720 - j * 70)],
                  fill=(40, 110, 90, 255))
                P(bd, [(x - 60 + j * 14, 712 - j * 70), (x, 640 - j * 70), (x + 60 - j * 14, 712 - j * 70)],
                  fill=(245, 250, 255, 200))
        RR(bd, 0, 800, self.w, self.h, 0, fill=(240, 246, 255, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        nb = sum(self.split)
        # how far each section has grown
        done_balls = min(k, nb)
        sec_grow = []
        acc = 0
        for s, cnt in enumerate(self.split):
            got = min(max(0, done_balls - acc), cnt)
            sec_grow.append(got / cnt)
            acc += cnt
        E(d, 540, 830, 200, 24, fill=(150, 170, 210, 120))
        for s in range(3):
            g = sec_grow[s]
            if g <= 0:
                continue
            R = self.R[s] * (0.25 + 0.75 * g)
            wob = spring(age, 0.04, 20, 9) if (k <= nb and s == min(2, next((i for i, x in enumerate(sec_grow) if x < 1), 2))) else 0
            y = self.Y[s] + (self.R[s] - R) * (1 if s == 0 else 0.5)
            E(d, 540, y + 6, R * (1 + wob), R * (1 - wob), fill=(190, 205, 235, 255))
            E(d, 540 - 6, y, R * (1 + wob) - 6, R * (1 - wob) - 6, fill=(250, 252, 255, 255))
            E(d, 540 - R * 0.4, y - R * 0.45, R * 0.25, R * 0.14, fill=(255, 255, 255, 255))
        ex = [self.times[nb + i] if nb + i < self.n else 9e9 for i in range(len(self.extras))]
        hy = self.Y[2]
        if t >= ex[4]:                                          # arms
            for sx in (-1, 1):
                a = back_out(min(1, (t - ex[4]) / 0.3))
                L(d, [(540 + sx * 100, self.Y[1] - 10), (540 + sx * (100 + 110 * a), self.Y[1] - 70 * a)], (110, 70, 40, 255), 9)
                L(d, [(540 + sx * (100 + 80 * a), self.Y[1] - 50 * a), (540 + sx * (100 + 100 * a), self.Y[1] - 95 * a)],
                  (110, 70, 40, 255), 6)
        if t >= ex[3]:
            for j in range(3):
                E(d, 540, self.Y[1] - 40 + j * 40, 9 * back_out(min(1, (t - ex[3]) / 0.3)), fill=(50, 50, 70, 255))
        if t >= ex[0]:
            mood = "grin" if t >= ex[2] else ("o" if t < ex[1] else "flat")
            if self.ended(t):
                mood = "star"
            face(d, 540, hy - 6, 1.35, (0, 0), blinking(t, self.blinks), mood, blush=t >= ex[2])
        if t >= ex[1]:
            a = back_out(min(1, (t - ex[1]) / 0.3))
            P(d, [(540, hy + 2), (540 + 64 * a, hy + 10), (540, hy + 18)], fill=(255, 140, 40, 255))
        if t >= ex[5]:
            a = min(1, (t - ex[5]) / 0.3)
            sy = hy + self.R[2] - 14
            RR(d, 540 - 90 * a, sy, 540 + 90 * a, sy + 30, 14, fill=self.scarf + (255,))
            RR(d, 540 + 30, sy + 10, 540 + 62, sy + 10 + 80 * a, 10, fill=self.scarf + (255,))
        if t >= ex[6] - self.fall:                              # hat drops on, last word
            u = min(1.0, (t - (ex[6] - self.fall)) / self.fall)
            top = _lerp(-80, hy - self.R[2] - 90, u * u) - hop(t - ex[6], 22, 0.3)
            RR(d, 470, top + 86, 610, top + 104, 8, fill=(40, 40, 55, 255))
            RR(d, 490, top, 590, top + 92, 10, fill=(50, 50, 66, 255))
            RR(d, 490, top + 62, 590, top + 80, 0, fill=(220, 50, 60, 255))
        # snowballs in flight
        for i in range(k, min(nb, k + 3)):
            tc = self.times[i]
            if tc - self.fall <= t < tc:
                u = (t - (tc - self.fall)) / self.fall
                acc, s = 0, 0
                for s, cnt in enumerate(self.split):
                    if i < acc + cnt:
                        break
                    acc += cnt
                sx, sy = self.src[i]
                x = _lerp(sx, 540 + (60 if sx > 540 else -60), u)
                y = _lerp(sy, self.Y[s], u) - 160 * 4 * u * (1 - u)
                E(d, x, y + 3, 26, fill=(190, 205, 235, 255))
                E(d, x - 2, y, 24, fill=(255, 255, 255, 255))
        if k and k <= nb:
            self.float_text(big, 540 + (120 if self.src[k - 1][0] > 540 else -120), 500, "+1", age, 0.5, 40,
                            (255, 255, 255), (60, 90, 150))
        for x, y0, r, sp in self.flakes:
            y = (y0 + sp * t) % 900 - 10
            E(d, x + 10 * math.sin(t + y0), y, r, fill=(255, 255, 255, 200))
        self.corner(big, f"{int(100 * k / self.n)}%", 160, 236, 64, (255, 255, 255), (60, 90, 150))
        return self.done(big, t, "SNOWMAN!", y=600)


# ------------------------------------------------------------------------------------------------ blender
class Blender(Toon):
    """Fruit drops into a blender until it's packed; on the last word it whizzes into a smoothie."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        r = 28
        self.jar = (360, 720, 330, 760)     # x0, x1, y_top, y_bottom (jar narrows a little at the bottom)
        x0, x1, y0, y1 = self.jar
        slots, y, j = [], y1 - r, 0
        while y > y0 + r + 10:
            f = (y1 - y) / (y1 - y0)
            a, b = _lerp(x0 + 40, x0, f) + r, _lerp(x1 - 40, x1, f) - r
            x = a + (r if j % 2 else 0)
            row = []
            while x <= b:
                row.append((x + rng.uniform(-3, 3), y + rng.uniform(-3, 3)))
                x += 2 * r * 1.0
            rng.shuffle(row)
            slots += row
            y -= 2 * r * 0.86
            j += 1
        self.slots = slots
        self.plan(len(slots), 1.2, 0.4)
        self.fall = 0.6
        self.kind = [rng.choice(["straw", "blue", "banana", "orange", "kiwi"]) for _ in slots]
        self.rot = [rng.uniform(0, 6.28) for _ in slots]
        self.spr = {kd: self.fruit_sprite(kd) for kd in ("straw", "blue", "banana", "orange", "kiwi")}
        self._bg = gradient(self.w, self.h, [(0, (255, 240, 200)), (1, (255, 200, 170))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for y in range(160, 800, 60):                           # tiles
            for x in range(0, 1080, 60):
                RR(bd, x + 3, y + 3, x + 57, y + 57, 8, fill=(255, 255, 255, 50))
        RR(bd, 0, 830, self.w, self.h, 0, fill=(170, 110, 80, 255))
        RR(bd, 0, 826, self.w, 840, 0, fill=(200, 140, 100, 255))

    def fruit_sprite(self, kind):
        im, d = self.sprite(64, 64)
        c = 32
        if kind == "straw":
            P(d, [(c - 24, c - 12), (c + 24, c - 12), (c, c + 26)], fill=(230, 40, 60, 255))
            E(d, c, c - 10, 24, 16, fill=(230, 40, 60, 255))
            for sx, sy in ((-10, -6), (6, -4), (-2, 6), (10, -14), (-12, -16)):
                E(d, c + sx, c + sy, 2.2, fill=(255, 230, 120, 255))
            P(d, [(c - 16, c - 20), (c, c - 30), (c + 16, c - 20), (c, c - 14)], fill=(70, 170, 70, 255))
        elif kind == "blue":
            E(d, c, c, 20, fill=(70, 80, 190, 255))
            E(d, c - 6, c - 6, 6, fill=(140, 150, 230, 255))
            star(d, c, c - 14, 6, (40, 40, 110, 255))
        elif kind == "banana":
            E(d, c, c, 25, fill=(245, 225, 120, 255))
            E(d, c, c, 21, fill=(255, 248, 200, 255))
            for j in range(3):
                a = j * 2.1
                E(d, c + 8 * math.cos(a), c + 8 * math.sin(a), 2.5, fill=(170, 140, 70, 255))
        elif kind == "orange":
            E(d, c, c, 26, fill=(255, 150, 30, 255))
            E(d, c, c, 21, fill=(255, 200, 90, 255))
            for j in range(8):
                a = j * math.pi / 4
                L(d, [(c, c), (c + 20 * math.cos(a), c + 20 * math.sin(a))], (255, 160, 40, 255), 2)
        else:
            E(d, c, c, 25, fill=(120, 90, 50, 255))
            E(d, c, c, 21, fill=(140, 210, 80, 255))
            E(d, c, c, 8, fill=(240, 250, 210, 255))
            for j in range(10):
                a = j * math.pi / 5
                E(d, c + 13 * math.cos(a), c + 13 * math.sin(a), 1.8, fill=(30, 30, 30, 255))
        return im

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        x0, x1, y0, y1 = self.jar
        blend = _smooth((t - self.t_end) / 0.35)
        jar_pts = [(x0 - 12, y0 - 20), (x1 + 12, y0 - 20), (x1 - 28, y1 + 12), (x0 + 28, y1 + 12)]
        P(d, jar_pts, fill=(220, 240, 255, 60))
        if blend < 1:
            for i in range(k):
                x, y = self.slots[i]
                spr = self.spr[self.kind[i]]
                if blend > 0:
                    a = blend * 12 + i
                    x = 540 + (x - 540) * (1 - blend) + 30 * math.sin(a) * blend
                    y = y + 20 * math.cos(a) * blend
                spr = spr.rotate(math.degrees(self.rot[i]) + (t * 900 * blend), resample=Image.BICUBIC)
                self.paste(big, spr, x, y - hop(t - self.times[i], 8, 0.18))
            d = ImageDraw.Draw(big, "RGBA")
        if blend > 0:
            col = (240, 90, 140)
            P(d, [(x0 + 4, y0 + 30), (x1 - 4, y0 + 30), (x1 - 34, y1 + 6), (x0 + 34, y1 + 6)], fill=col + (int(255 * blend),))
            for j in range(6):
                ph = (t * 3 + j / 6) % 1
                E(d, _lerp(x0 + 60, x1 - 60, j / 5), _lerp(y1 - 20, y0 + 40, ph), 10 * (1 - ph) + 3,
                  fill=(255, 200, 220, int(200 * blend * (1 - ph))))
            A(d, 540, y0 + 200, 140, 40, (t * 800) % 360, (t * 800) % 360 + 140, (255, 170, 200, int(220 * blend)), 8)
        # glass front
        L(d, jar_pts + [jar_pts[0]], (255, 255, 255, 200), 6)
        RR(d, x0 + 16, y0 + 20, x0 + 34, y1 - 60, 9, fill=(255, 255, 255, 70))
        for j in range(4):
            L(d, [(x1 - 4, y0 + 80 + j * 100), (x1 - 30, y0 + 80 + j * 100)], (255, 255, 255, 140), 3)
        # lid drops on just before the end
        lu = _smooth((t - (self.t_end - 0.3)) / 0.3)
        if lu > 0:
            ly = _lerp(140, y0 - 40, lu)
            RR(d, x0 - 20, ly, x1 + 20, ly + 28, 12, fill=(70, 70, 90, 255))
            RR(d, 510, ly - 22, 570, ly + 4, 8, fill=(90, 90, 110, 255))
        # base with a face and a % display
        shake = 4 * math.sin(t * 60) * blend
        RR(d, x0 - 10 + shake, y1 + 10, x1 + 10 + shake, y1 + 74, 20, fill=(220, 60, 80, 255))
        RR(d, x0 - 30 + shake, y1 + 60, x1 + 30 + shake, y1 + 74, 8, fill=(170, 40, 60, 255))
        mood = "star" if self.ended(t) else ("open" if age < 0.15 else "smile")
        face(d, 470 + shake, y1 + 42, 0.75, (0, -0.8), blinking(t, self.blinks), mood)
        RR(d, 580 + shake, y1 + 24, 690 + shake, y1 + 56, 8, fill=(30, 30, 40, 255))
        self.text(big, 635 + shake, y1 + 40, f"{int(100 * k / self.n)}%", 24, (120, 255, 160))
        # falling fruit
        for i in range(k, min(self.n, k + 4)):
            tc = self.times[i]
            if tc - self.fall <= t < tc:
                u = (t - (tc - self.fall)) / self.fall
                x, y = self.slots[i]
                spr = self.spr[self.kind[i]].rotate(u * 360, resample=Image.BICUBIC)
                self.paste(big, spr, _lerp(540, x, u), _lerp(160, y, u * u))
        if blend >= 1:
            d = ImageDraw.Draw(big, "RGBA")
        if self.ended(t):
            a = min(1, (t - self.t_end) / 0.4)
            L(d, [(640, y0 - 160 * a), (600, y0 + 120)], (255, 255, 255, 255), 16)
            L(d, [(640, y0 - 160 * a), (600, y0 + 120)], (80, 200, 255, 255), 6)
        self.corner(big, f"{int(100 * k / self.n)}%", 170, 236, 64, (255, 255, 255), (200, 60, 100))
        return self.done(big, t, "SLURP!", y=560)
