"""Stick figure animations for the split screen (Kieron 2026-11-27: "one minute stick figure animations or some kind of
animation that keeps the viewers hooked").

parkour, pencil, juggle, pyramid. Each one is a single minute-long story drawn like a flipbook doodle on notebook
paper: ink stick figures with a coloured headband, marker-coloured scenery, and slightly "boiling" hand-drawn lines.
Same contract as the games: planned backwards from the video length so the big moment lands on the last word, with
.t_end, .events (small hits, for the soft coin sound) and frame(t). All original, drawn in code."""
import math
import random

from PIL import ImageDraw

from .toons import (INK, A, E, L, P, RR, S, Toon, _hsv, _lerp, _mix, _smooth, back_out, blinking, cloud, coin,
                    face, gradient, sparkle, spring, star)

PAPER = (251, 247, 234)
RULE = (170, 196, 236, 150)
MARGIN = (238, 132, 140, 170)
BANDS = [(235, 70, 80), (40, 150, 240), (255, 170, 20), (60, 190, 110), (170, 90, 230), (255, 110, 170),
         (20, 190, 200), (250, 120, 40)]


# ------------------------------------------------------------------------------------------------ the rig
def _d(a, f):
    """Unit vector for angle a measured from straight down, positive = towards where the figure faces."""
    return math.sin(a) * f, math.cos(a)


def rig(x, y, p, s=1.0, f=1, rot=0.0, pivot=None):
    """Joint positions of a stick figure whose hip is at (x, y). p holds angles (radians): lean, head, sh_l/sh_r
    (upper arms, absolute), el_l/el_r (elbow bend), hip_l/hip_r (thighs, absolute), kn_l/kn_r (knee bend).
    rot spins the whole figure about pivot (default the hip): positive = a forward flip."""
    g = p.get
    T, TH, SH, UA, LA = 56 * s, 43 * s, 43 * s, 34 * s, 32 * s
    lean = g("lean", 0.0)
    nx, ny = _d(lean + math.pi, f)
    hip = (x, y)
    neck = (x + nx * T, y + ny * T)
    hx, hy = _d(lean + g("head", 0.0) + math.pi, f)
    head = (neck[0] + hx * 19 * s, neck[1] + hy * 19 * s)
    sh = (_lerp(x, neck[0], 0.9), _lerp(y, neck[1], 0.9))
    j = {"hip": hip, "neck": neck, "head": head, "sh": sh}
    for side in ("l", "r"):
        a1 = g("sh_" + side, 0.0)
        ux, uy = _d(a1, f)
        el = (sh[0] + ux * UA, sh[1] + uy * UA)
        vx, vy = _d(a1 + g("el_" + side, 0.0), f)
        j["el_" + side] = el
        j["ha_" + side] = (el[0] + vx * LA, el[1] + vy * LA)
        b1 = g("hip_" + side, 0.0)
        ux, uy = _d(b1, f)
        kn = (x + ux * TH, y + uy * TH)
        vx, vy = _d(b1 - g("kn_" + side, 0.0), f)
        j["kn_" + side] = kn
        j["ft_" + side] = (kn[0] + vx * SH, kn[1] + vy * SH)
    if rot:
        px, py = pivot or hip
        c, sn = math.cos(rot * f), math.sin(rot * f)
        j = {k: (px + (a - px) * c - (b - py) * sn, py + (a - px) * sn + (b - py) * c) for k, (a, b) in j.items()}
    return j


def stick(d, j, s=1.0, f=1, band=None, t=0.0, mood="smile", blink=False, ink=INK, width=None, look=None):
    """Draw a rig: far limbs, torso, near limbs, head with a profile face and a fluttering headband."""
    w = width or max(4.0, 8.5 * s)

    def limb(*pts):
        L(d, pts, ink, w)
        for q in pts:
            E(d, q[0], q[1], w / 2, fill=ink)

    limb(j["sh"], j["el_r"], j["ha_r"])
    limb(j["hip"], j["kn_r"], j["ft_r"])
    limb(j["hip"], j["neck"])
    limb(j["hip"], j["kn_l"], j["ft_l"])
    limb(j["sh"], j["el_l"], j["ha_l"])
    hx, hy = j["head"]
    r = 18 * s
    # which way is "up" for the head (handles flips): from the neck to the head centre
    ux, uy = (hx - j["neck"][0]) / (19 * s), (hy - j["neck"][1]) / (19 * s)
    fx, fy = -uy * f, ux * f           # "forward" across the face
    if band:
        bx, by = hx + ux * 7 * s, hy + uy * 7 * s
        for k, ph in ((0, 0.0), (1, 1.7)):        # two tails flapping behind
            wv = math.sin(t * 13 + ph) * 7 * s
            tx = bx - fx * (r + 4 * s)
            ty = by - fy * (r + 4 * s)
            L(d, [(tx, ty), (tx - fx * 22 * s + ux * (wv - 4 * s - 6 * k * s), ty - fy * 22 * s + uy * (wv - 4 * s - 6 * k * s)),
                  (tx - fx * 40 * s + ux * (-wv - 2 * s - 10 * k * s), ty - fy * 40 * s + uy * (-wv - 2 * s - 10 * k * s))],
              band + (255,), 6 * s)
    E(d, hx, hy, r, fill=(255, 255, 255, 255), outline=ink, width=w * 0.75)
    if band:
        bx, by = hx + ux * 8 * s, hy + uy * 8 * s
        L(d, [(bx - fx * r * 0.98, by - fy * r * 0.98), (bx + fx * r * 0.98, by + fy * r * 0.98)], band + (255,), 6.5 * s)
    lx, ly = look if look else (0.0, 0.0)
    for off in (2.0, 9.5):
        ex = hx + fx * off * s - ux * 1.5 * s + lx * 2 * s
        ey = hy + fy * off * s - uy * 1.5 * s + ly * 2 * s
        if blink:
            L(d, [(ex - 2.5 * s, ey), (ex + 2.5 * s, ey)], ink, 2.2 * s)
        else:
            E(d, ex, ey, 2.6 * s, 3.2 * s, fill=ink)
    mx, my = hx + fx * 7 * s - ux * 9 * s, hy + fy * 7 * s - uy * 9 * s
    if mood in ("grin", "open", "wow"):
        E(d, mx, my, 4.5 * s, (4.5 if mood == "grin" else 5.5) * s, fill=ink)
    elif mood == "flat":
        L(d, [(mx - 4 * s, my), (mx + 4 * s, my)], ink, 2.4 * s)
    else:
        A(d, mx, my - 3 * s, 5 * s, 4 * s, 20, 160, ink, 2.4 * s)


def run_pose(ph, sprint=1.0):
    return {"lean": 0.22 * sprint, "head": -0.1,
            "hip_l": 0.78 * math.sin(ph), "hip_r": 0.78 * math.sin(ph + math.pi),
            "kn_l": 0.25 + 1.35 * max(0.0, math.cos(ph)), "kn_r": 0.25 + 1.35 * max(0.0, math.cos(ph + math.pi)),
            "sh_l": -0.95 * math.sin(ph), "sh_r": -0.95 * math.sin(ph + math.pi), "el_l": 1.45, "el_r": 1.45}


def stand_pose(t, ph=0.0):
    b = 0.04 * math.sin(t * 2.4 + ph)
    return {"lean": b, "hip_l": 0.1, "hip_r": -0.1, "kn_l": 0.05, "kn_r": 0.05,
            "sh_l": 0.25 + b, "sh_r": -0.2 - b, "el_l": 0.25, "el_r": 0.3}


def tuck_pose(u=1.0):
    return {"lean": 0.25, "head": 0.1, "hip_l": 1.6 * u, "hip_r": 1.35 * u, "kn_l": 2.3 * u, "kn_r": 2.1 * u,
            "sh_l": 2.4 * u, "sh_r": 2.0 * u, "el_l": 0.6, "el_r": 0.7}


def cheer_pose(t):
    w = 0.25 * math.sin(t * 9)
    return {"lean": -0.05, "head": -0.25, "hip_l": 0.25, "hip_r": -0.25, "kn_l": 0.05, "kn_r": 0.05,
            "sh_l": 2.6 + w, "sh_r": -2.6 - w, "el_l": 0.3, "el_r": -0.3}


def crouch_pose(u):
    return {"lean": 0.45 * u, "hip_l": 1.1 * u, "hip_r": 0.9 * u, "kn_l": 1.9 * u, "kn_r": 1.7 * u,
            "sh_l": -0.6 * u, "sh_r": -0.8 * u, "el_l": 0.4, "el_r": 0.4}


def mix_pose(a, b, u):
    return {k: _lerp(a.get(k, 0.0), b.get(k, 0.0), u) for k in set(a) | set(b)}


def leg_drop(p, s=1.0):
    """How far below the hip the lower foot is, so figures stand on the ground."""
    T = 43 * s
    return max(T * math.cos(p.get("hip_" + q, 0.0)) + T * math.cos(p.get("hip_" + q, 0.0) - p.get("kn_" + q, 0.0))
               for q in ("l", "r"))


def ik(sh, target, l1, l2, bend=1):
    """Two-bone reach: elbow position for a hand at target (bend = +1 / -1 picks the side)."""
    dx, dy = target[0] - sh[0], target[1] - sh[1]
    dd = max(1e-3, math.hypot(dx, dy))
    dd2 = min(dd, l1 + l2 - 0.01)
    a = (l1 * l1 - l2 * l2 + dd2 * dd2) / (2 * dd2)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    mx, my = sh[0] + dx * a / dd, sh[1] + dy * a / dd
    return mx + bend * h * (-dy / dd), my + bend * h * (dx / dd)


# ------------------------------------------------------------------------------------------------ doodle helpers
def boil(pts, t, seed, amp=1.6, rate=8):
    """Hand-drawn 'boiling' line: points jitter a little, changing a few times a second."""
    frame = int(t * rate)
    out = []
    for i, (x, y) in enumerate(pts):
        r = random.Random(hash((seed, i, frame)) & 0xFFFFFFFF)
        out.append((x + r.uniform(-amp, amp), y + r.uniform(-amp, amp)))
    return out


def ink_box(d, x0, y0, x1, y1, fill, t, seed, w=5, ink=INK):
    """Marker-filled box with a wobbly ink outline (the fill is nudged off the line, like quick colouring)."""
    P(d, [(x0 + 5, y0 + 4), (x1 + 3, y0 + 6), (x1 - 2, y1 - 3), (x0 + 3, y1)], fill=fill + (255,))
    pts = boil([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], t, seed)
    L(d, pts, ink, w)


def paper(w, h, margin=True):
    bg = gradient(w, h, [(0, PAPER), (1, (244, 238, 220))])
    d = ImageDraw.Draw(bg, "RGBA")
    for y in range(176, h, 46):
        L(d, [(0, y), (w, y)], RULE, 2)
    if margin:
        L(d, [(96, 0), (96, h)], MARGIN, 3)
    return bg


class Doodle(Toon):
    """Base for the stick figure films: notebook paper background and ink-on-paper counters."""

    def counter(self, big, txt, y=226, size=74, col=(255, 255, 255), stroke_col=(34, 28, 52), bump=0.0):
        super().counter(big, txt, y, size, col, stroke_col, bump)


# ------------------------------------------------------------------------------------------------ parkour
class Parkour(Doodle):
    """A stick figure free-runs across doodled rooftops: leaps gaps, vaults crates and flips over chimneys, grabbing a
    coin on every jump. It breaks the finish tape on the last word."""

    SPEED = 330.0
    X = 330           # runner's screen x
    ROOF = 700        # roof line

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(24, min(60, int(0.55 * (self.t_end - 1.6) / 0.78)))
        self.plan(n, 1.6, 0.45)
        self.jump = min(0.62, 0.8 * min(b - a for a, b in zip([0.0] + self.times, self.times)))
        kinds, last = [], None
        for i in range(n):
            k = rng.choice(["gap", "gap", "crate", "chimney", "cone", "gap"])
            if k == last and rng.random() < 0.6:
                k = rng.choice(["gap", "crate", "chimney", "cone"])
            kinds.append(k)
            last = k
        kinds[-1] = "tape"
        self.kinds = kinds
        self.flip = [k == "chimney" or (k == "gap" and rng.random() < 0.3) for k in kinds]
        self.ox = [self.X + self.SPEED * tc for tc in self.times]          # world x of each obstacle
        # buildings: split at every gap; long roofs get extra seams so the city keeps changing
        edges = [-400.0]
        for x, k in zip(self.ox, kinds):
            if k == "gap":
                edges += [x - 70, x + 70]
        edges.append(self.ox[-1] + 3000)
        self.blds = []
        for a, b in zip(edges[0::2], edges[1::2]):
            x = a
            while b - x > 700:
                cut = x + rng.uniform(320, 560)
                self.blds.append((x, cut))
                x = cut
            self.blds.append((x, b))
        self.bcol = [_hsv(rng.choice([0.0, 0.08, 0.13, 0.55, 0.6, 0.75, 0.9]), 0.32, 0.98) for _ in self.blds]
        self.bwin = [rng.randrange(3) for _ in self.blds]
        self.far = [(rng.uniform(0, 2600), rng.uniform(120, 300), rng.uniform(90, 170)) for _ in range(14)]
        self.clouds = [(rng.uniform(0, 2400), rng.uniform(250, 400), rng.uniform(0.5, 0.8)) for _ in range(5)]
        self.band = rng.choice(BANDS)
        self._bg = paper(self.w, self.h)

    def wx(self, t):
        if t < self.t_end:
            return self.SPEED * t
        a = min(t - self.t_end, 0.7)
        return self.SPEED * self.t_end + self.SPEED * (a - a * a / 1.4)

    def frame(self, t):
        big, d = self.canvas()
        w0 = self.wx(t)
        k = self.k(t)
        for fx, fh, fw in self.far:                                # far skyline, slow parallax, pencil grey
            x = (fx - w0 * 0.25) % 2600 - 300
            P(d, [(x, self.ROOF + 40), (x, self.ROOF - fh), (x + fw, self.ROOF - fh), (x + fw, self.ROOF + 40)],
              fill=(205, 210, 228, 255))
        for cx, cy, cs in self.clouds:
            x = (cx - w0 * 0.12) % 2400 - 200
            cloud(d, x, cy, cs, 230, shade=False)
            A(d, x, cy + 8 * cs, 70 * cs, 30 * cs, 10, 170, (150, 160, 190, 160), 3)
        # sun with a face, top right
        E(d, 930, 330, 52, fill=(255, 214, 60, 255))
        for i in range(10):
            a = i * math.pi / 5 + t * 0.6
            L(d, [(930 + 64 * math.cos(a), 330 + 64 * math.sin(a)), (930 + 82 * math.cos(a), 330 + 82 * math.sin(a))],
              (255, 190, 40, 255), 6)
        face(d, 930, 334, 0.9, (-0.6, 0.3), blinking(t, self.blinks), "grin" if k and self.age(t) < 0.3 else "smile")
        # rooftops
        for i, (a, b) in enumerate(self.blds):
            x0, x1 = a - w0, b - w0
            if x1 < -30 or x0 > self.w + 30:
                continue
            ink_box(d, x0, self.ROOF, x1, self.h + 20, self.bcol[i], t, i)
            L(d, boil([(x0 - 6, self.ROOF), (x1 + 6, self.ROOF)], t, i + 99), INK, 7)
            for wy in range(self.ROOF + 40, self.h, 70):            # windows
                for wxx in range(int(x0) + 40, int(x1) - 40, 90):
                    lit = (wxx // 90 + wy // 70 + self.bwin[i]) % 3 == 0
                    RR(d, wxx, wy, wxx + 44, wy + 38, 4, fill=(255, 236, 140, 255) if lit else (255, 255, 255, 170),
                       outline=INK, width=3)
        # obstacles + coins
        for i, (ox, kd) in enumerate(zip(self.ox, self.kinds)):
            x = ox - w0
            if not -200 < x < self.w + 200:
                continue
            seed = 500 + i
            if kd == "crate":
                ink_box(d, x - 40, self.ROOF - 80, x + 40, self.ROOF, (215, 160, 100), t, seed)
                L(d, boil([(x - 40, self.ROOF - 80), (x + 40, self.ROOF)], t, seed + 1), INK, 4)
                L(d, boil([(x + 40, self.ROOF - 80), (x - 40, self.ROOF)], t, seed + 2), INK, 4)
            elif kd == "chimney":
                ink_box(d, x - 38, self.ROOF - 150, x + 38, self.ROOF, (225, 110, 90), t, seed)
                for yy in range(int(self.ROOF - 125), self.ROOF, 30):
                    L(d, [(x - 38, yy), (x + 38, yy)], INK + (0,) if False else (34, 28, 52, 120), 3)
                ink_box(d, x - 48, self.ROOF - 168, x + 48, self.ROOF - 150, (200, 90, 75), t, seed + 3)
                for j in range(3):                                 # smoke puffs
                    ph = (t * 0.7 + j / 3) % 1
                    E(d, x + 10 + 30 * ph, self.ROOF - 190 - 120 * ph, 16 + 22 * ph, fill=(255, 255, 255, int(200 * (1 - ph))),
                      outline=(150, 150, 170, int(160 * (1 - ph))), width=3)
            elif kd == "cone":
                P(d, [(x - 32, self.ROOF), (x, self.ROOF - 74), (x + 32, self.ROOF)], fill=(255, 140, 40, 255))
                L(d, boil([(x - 32, self.ROOF), (x, self.ROOF - 74), (x + 32, self.ROOF), (x - 32, self.ROOF)], t, seed), INK, 5)
                L(d, [(x - 19, self.ROOF - 30), (x + 19, self.ROOF - 30)], (255, 255, 255, 255), 9)
            elif kd == "tape":
                for sx in (-1, 1):
                    L(d, boil([(x + sx * 150, self.ROOF), (x + sx * 150, self.ROOF - 200)], t, seed + sx), INK, 7)
                    star(d, x + sx * 150, self.ROOF - 212, 18, (255, 205, 40, 255), t * 2)
                if t < self.times[i]:
                    L(d, [(x - 150, self.ROOF - 120), (x + 150, self.ROOF - 120)], (235, 60, 70, 255), 8)
                else:
                    a = min(1.0, (t - self.times[i]) / 0.5)
                    for sx in (-1, 1):
                        L(d, [(x + sx * 150, self.ROOF - 120), (x + sx * (150 - 100 * (1 - a * 0.5)), self.ROOF - 120 + 90 * a)],
                          (235, 60, 70, 255), 8)
                L(d, [(x - 70, self.ROOF - 250), (x + 70, self.ROOF - 250)], INK, 4)
                self.text(big, x, self.ROOF - 275, "FINISH", 40, (34, 28, 52))
            tc = self.times[i]
            if t < tc and kd != "tape":
                cy = self.ROOF - (190 if kd == "chimney" else 150) - 12 * math.sin(t * 5 + i)
                coin(d, x, cy, 24, t * 4 + i)
            elif 0 <= t - tc < 0.5 and kd != "tape":
                sparkle(d, x - (t - tc) * 0 + self.X - x, self.ROOF - 170, t - tc)
                self.float_text(big, self.X + 30, self.ROOF - 230, "+1", t - tc, 0.5, 40, (255, 210, 60), (60, 40, 20))
        # runner
        pose, y_off, rot = run_pose(t * 2 * math.pi * 2.4), 0.0, 0.0
        y_off -= 6 * abs(math.cos(t * 2 * math.pi * 2.4))
        nxt = min(k, self.n - 1)
        for i in (k - 1, nxt):
            if i < 0:
                continue
            u = (t - (self.times[i] - self.jump / 2)) / self.jump
            if 0 <= u <= 1:
                kd = self.kinds[i]
                hgt = {"chimney": 230, "gap": 130, "crate": 150, "cone": 120, "tape": 90}[kd]
                y_off = -hgt * 4 * u * (1 - u)
                tu = math.sin(math.pi * u)
                pose = mix_pose(pose, tuck_pose(), min(1.0, tu * 1.6))
                if self.flip[i]:
                    rot = 2 * math.pi * _smooth(u)
            elif 0 < u - 1 < 0.18 / self.jump:
                pose = mix_pose(pose, crouch_pose(0.6), 1 - (u - 1) * self.jump / 0.18)
        if self.ended(t):
            a = t - self.t_end
            pose = mix_pose(pose, cheer_pose(t), min(1.0, a / 0.3))
            y_off = -abs(math.sin(a * 7)) * 30 * max(0.0, 1 - a / 1.5) if a > 0.3 else 0
        s = 1.45
        hip_y = self.ROOF - leg_drop(run_pose(0.5), s) - 6 + y_off
        if rot:
            hip_y = self.ROOF - 80 * s + y_off + 20
        j = rig(self.X, hip_y, pose, s, 1, rot, (self.X, hip_y - 40 * s))
        E(d, self.X, self.ROOF + 4, 50 * (1 + y_off / 600), 9, fill=(0, 0, 0, 50))
        for q in range(3):                                          # speed lines
            yy = hip_y - 60 + q * 40
            L(d, [(self.X - 120 - q * 30, yy), (self.X - 70 - q * 30, yy)], (34, 28, 52, 90), 4)
        stick(d, j, s, 1, self.band, t, "grin" if self.ended(t) or y_off < -40 else "smile", blinking(t, self.blinks))
        metres = int(round(100 * min(1.0, w0 / max(1.0, self.SPEED * self.t_end))))
        self.counter(big, f"{metres} m", bump=max(0.0, 1 - self.age(t) / 0.2) if k else 0)
        return self.done(big, t, "FINISH!", y=470)


# ------------------------------------------------------------------------------------------------ pencil
class Pencil(Doodle):
    """A giant pencil draws each ledge just in time; the stick figure leaps up the page from ledge to ledge (the
    camera climbs with it) and lands on a cloud with a trophy on the last word."""

    STEP = 150          # height between ledges

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(22, min(44, int((self.t_end - 1.4) / 1.25)))
        self.plan(n, 1.4, 0.35)
        self.jump = min(0.6, 0.75 * min(b - a for a, b in zip([0.0] + self.times, self.times)))
        xs, x = [540.0], 540.0
        for i in range(n):
            x = min(860, max(220, x + rng.choice((-1, 1)) * rng.uniform(170, 290)))
            xs.append(x)
        xs[-1] = 540.0
        self.xs = xs
        self.wid = [260] + [rng.uniform(200, 270) for _ in range(n - 1)] + [300]
        self.flip = [rng.random() < 0.3 for _ in range(n)]
        self.band = rng.choice(BANDS)
        self.doodles = [(rng.uniform(140, 1000), rng.uniform(0, n * self.STEP + 600), rng.randrange(4),
                         rng.uniform(0.7, 1.2)) for _ in range(int(n * 1.3))]
        self._bg = paper(self.w, self.h)
        self.base = 720

    def ly(self, i):
        """World height of ledge i (0 = floor)."""
        return i * self.STEP

    def cam(self, t):
        """The camera rises with each jump, so the figure stays in the lower middle of the panel."""
        k = self.k(t)
        if k >= self.n:
            return self.ly(self.n)
        u = (t - (self.times[k] - self.jump)) / self.jump
        return _lerp(self.ly(k), self.ly(k + 1), _smooth(u)) if u > 0 else self.ly(k)

    def sy(self, wy, cam):
        return self.base - (wy - cam)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        cam = self.cam(t)
        for x, wy, kind, sc in self.doodles:                        # margin doodles scroll past
            y = self.sy(wy, cam * 0.6)
            if not -60 < y < self.h + 60:
                continue
            col = (150, 165, 205, 200)
            if kind == 0:
                star(d, x, y, 18 * sc, col, 0.3)
            elif kind == 1:
                A(d, x, y, 26 * sc, 12 * sc, 200, 340, col, 4)
                A(d, x + 30 * sc, y, 26 * sc, 12 * sc, 200, 340, col, 4)
            elif kind == 2:
                E(d, x, y, 16 * sc, outline=col, width=4)
            else:
                L(d, [(x - 20 * sc, y), (x, y - 14 * sc), (x + 20 * sc, y)], col, 4)
        # ledges that exist so far, plus the one being drawn
        for i in range(0, self.n + 1):
            y = self.sy(self.ly(i), cam)
            if not -80 < y < self.h + 80:
                continue
            x, hw = self.xs[i], self.wid[i] / 2
            if i == 0:
                prog = 1.0
            else:
                t_from = self.times[i - 2] if i >= 2 else 0.3
                t_to = self.times[i - 1] - self.jump * 0.55
                prog = _smooth((t - t_from) / max(0.2, t_to - t_from))
            if prog <= 0:
                continue
            seed = 900 + i
            if i == self.n:                                        # the goal: a cloud with a trophy
                cloud(d, x, y + 20, 1.6 * prog, 255)
                A(d, x, y + 34, 120 * prog, 40, 10, 170, (150, 160, 190, 200), 4)
                if prog > 0.8:
                    tx, ty = x + 70, y - 46
                    RR(d, tx - 26, ty + 30, tx + 26, ty + 44, 4, fill=(150, 100, 30, 255))
                    d.chord([(tx - 34) * S, (ty - 40) * S, (tx + 34) * S, (ty + 24) * S], 0, 180, fill=(255, 196, 30, 255))
                    RR(d, tx - 34, ty - 40, tx + 34, ty - 8, 6, fill=(255, 196, 30, 255))
                    RR(d, tx - 7, ty + 10, tx + 7, ty + 32, 3, fill=(230, 160, 20, 255))
                    star(d, tx, ty - 18, 12, (255, 240, 170, 255), t)
                continue
            x0 = x - hw
            x1 = x0 + 2 * hw * prog
            P(d, [(x0, y), (x1, y), (x1 - 6, y + 30), (x0 + 6, y + 30)], fill=(_hsv(0.08 + 0.09 * (i % 7), 0.4, 1.0)) + (255,))
            L(d, boil([(x0, y), (x1, y)], t, seed), INK, 6)
            L(d, boil([(x0 + 6, y + 30), (max(x0 + 6, x1 - 6), y + 30)], t, seed + 1), INK, 4)
            for hx in range(int(x0) + 16, int(x1) - 10, 22):        # hatching
                L(d, [(hx, y + 28), (hx + 12, y + 4)], (34, 28, 52, 110), 3)
        # the pencil, at the tip of the ledge being drawn (or resting after the end)
        dr = min(k + 1, self.n)
        if not self.ended(t) and dr >= 1:
            t_from = self.times[dr - 2] if dr >= 2 else 0.3
            t_to = self.times[dr - 1] - self.jump * 0.55
            prog = _smooth((t - t_from) / max(0.2, t_to - t_from))
            y = self.sy(self.ly(dr), cam)
            if dr == self.n:
                px, py = self.xs[dr] - 140 + 280 * prog, y + 20 - 40 * math.sin(prog * math.pi)
            else:
                px, py = self.xs[dr] - self.wid[dr] / 2 + self.wid[dr] * prog, y
            self.pencil(d, px, py + 3 * math.sin(t * 40), t)
        # the stick figure
        s = 1.5
        foot = leg_drop(stand_pose(t), s)
        if k >= self.n and t >= self.t_end:
            fx = self.xs[self.n] - 40
            y = self.sy(self.ly(self.n), cam) - 4
            a = t - self.t_end
            pose = cheer_pose(t)
            j = rig(fx, y - foot - abs(math.sin(a * 6)) * 24 * max(0.0, 1 - a / 1.6), pose, s, 1)
            stick(d, j, s, 1, self.band, t, "grin", False)
        else:
            nxt = k
            tj = self.times[nxt] - self.jump
            frm, to = (self.xs[k] if k else self.xs[0]), self.xs[min(nxt + 1, self.n)]
            f = 1 if to >= frm else -1
            u = (t - tj) / self.jump
            if nxt < self.n and u >= 0:
                x = _lerp(frm, to, _smooth(u) * 0.3 + u * 0.7)
                if nxt + 1 == self.n:
                    to = to - 40
                    x = _lerp(frm, to, u)
                y0, y1 = self.sy(self.ly(k), cam), self.sy(self.ly(k + 1), cam)
                yy = _lerp(y0, y1, u) - 110 * 4 * u * (1 - u)
                pose = mix_pose(stand_pose(t), tuck_pose(), math.sin(math.pi * u))
                rot = 2 * math.pi * _smooth(u) if self.flip[nxt] else 0.0
                j = rig(x, yy - foot, pose, s, f, rot, (x, yy - foot - 30 * s))
                stick(d, j, s, f, self.band, t, "open" if 0.2 < u < 0.8 else "smile")
            else:
                # waiting on the ledge: idle bounce, crouch just before the jump, look at the pencil
                x = frm
                y = self.sy(self.ly(k), cam) - 4
                wait = tj - t
                pose = stand_pose(t)
                if wait < 0.25:
                    pose = mix_pose(pose, crouch_pose(0.8), 1 - wait / 0.25)
                land = self.age(t)
                if land < 0.18:
                    pose = mix_pose(pose, crouch_pose(0.7), 1 - land / 0.18)
                j = rig(x, y - leg_drop(pose, s), pose, s, f)
                stick(d, j, s, f, self.band, t, "smile", blinking(t, self.blinks), look=(0.6 * f, -0.6))
            if k and self.age(t) < 0.5:
                sparkle(d, self.xs[k], self.sy(self.ly(k), cam), self.age(t), 0.5, (255, 200, 60), 8, 50)
        self.counter(big, f"{k * 10} ft", bump=max(0.0, 1 - self.age(t) / 0.2) if k else 0)
        return self.done(big, t, "TOP!", y=470)

    def pencil(self, d, x, y, t):
        """A fat yellow pencil, tip on (x, y), leaning right."""
        a = math.radians(-55)
        ux, uy = math.cos(a), math.sin(a)          # along the pencil, from tip to eraser
        nx, ny = -uy, ux
        L_, W = 330, 26

        def pt(u, v):
            return (x + ux * u + nx * v, y + uy * u + ny * v)
        P(d, [pt(0, 0), pt(46, -W), pt(46, W)], fill=(250, 214, 170, 255))
        P(d, [pt(0, 0), pt(16, -W * 0.35), pt(16, W * 0.35)], fill=(50, 44, 60, 255))
        P(d, [pt(46, -W), pt(L_, -W), pt(L_, W), pt(46, W)], fill=(255, 200, 40, 255))
        P(d, [pt(46, -W * 0.33), pt(L_, -W * 0.33), pt(L_, W * 0.33), pt(46, W * 0.33)], fill=(255, 220, 90, 255))
        P(d, [pt(L_, -W), pt(L_ + 26, -W), pt(L_ + 26, W), pt(L_, W)], fill=(190, 190, 205, 255))
        P(d, [pt(L_ + 26, -W), pt(L_ + 70, -W), pt(L_ + 70, W), pt(L_ + 26, W)], fill=(255, 140, 160, 255))
        L(d, [pt(0, 0), pt(46, -W), pt(L_ + 70, -W), pt(L_ + 70, W), pt(46, W), pt(0, 0)], INK, 4)
        face(d, *pt(190, 0), 0.75, (-0.7, 0.7), blinking(t, self.blinks), "grin")


# ------------------------------------------------------------------------------------------------ juggle
JUGGLE_ITEMS = ["ball", "apple", "duck", "fish", "egg", "banana", "cup", "pin", "toast", "donut", "phone", "melon",
                "cactus", "cheese", "sock", "pineapple"]


def item(d, kind, x, y, r=26, rot=0.0, hue=0.0):
    """Little marker-coloured objects to juggle."""
    c, s_ = math.cos(rot), math.sin(rot)

    def R(u, v):
        return (x + u * c - v * s_, y + u * s_ + v * c)
    if kind == "ball":
        E(d, x, y, r, fill=_hsv(hue, 0.7, 1.0) + (255,), outline=INK, width=4)
        A(d, x, y, r * 0.7, r * 0.3, 0, 180, (255, 255, 255, 220), 4)
    elif kind == "apple":
        E(d, x, y + 2, r, fill=(235, 60, 60, 255), outline=INK, width=4)
        L(d, [R(0, -r), R(4, -r - 12)], INK, 4)
        E(d, *R(12, -r - 6), 8, 5, fill=(80, 190, 80, 255))
    elif kind == "duck":
        E(d, x, y + 6, r * 1.1, r * 0.75, fill=(255, 215, 40, 255), outline=INK, width=4)
        E(d, *R(r * 0.5, -r * 0.5), r * 0.55, fill=(255, 215, 40, 255), outline=INK, width=4)
        P(d, [R(r * 1.0, -r * 0.55), R(r * 1.45, -r * 0.4), R(r * 1.0, -r * 0.25)], fill=(255, 130, 30, 255))
        E(d, *R(r * 0.65, -r * 0.65), 3.5, fill=INK)
    elif kind == "fish":
        P(d, [R(-r * 1.3, -r * 0.6), R(-r * 0.8, 0), R(-r * 1.3, r * 0.6)], fill=(255, 140, 60, 255))
        E(d, x, y, r * 1.0, r * 0.6, fill=(255, 160, 70, 255), outline=INK, width=4)
        E(d, *R(r * 0.5, -r * 0.1), 4, fill=INK)
    elif kind == "egg":
        E(d, x, y, r * 0.75, r * 0.95, fill=(255, 255, 250, 255), outline=INK, width=4)
    elif kind == "banana":
        A(d, x, y - r * 0.6, r * 1.2, r * 1.1, 30, 150, (255, 220, 60, 255), r * 0.55)
        A(d, x, y - r * 0.6, r * 1.45, r * 1.38, 35, 145, INK, 3)
    elif kind == "cup":
        P(d, [R(-r * 0.8, -r * 0.7), R(r * 0.8, -r * 0.7), R(r * 0.6, r * 0.8), R(-r * 0.6, r * 0.8)], fill=(120, 200, 255, 255))
        L(d, [R(-r * 0.8, -r * 0.7), R(r * 0.8, -r * 0.7), R(r * 0.6, r * 0.8), R(-r * 0.6, r * 0.8), R(-r * 0.8, -r * 0.7)], INK, 4)
        A(d, *R(r * 0.85, 0), r * 0.35, r * 0.4, 270, 90, INK, 5)
    elif kind == "pin":
        E(d, *R(0, r * 0.35), r * 0.5, r * 0.75, fill=(255, 255, 255, 255), outline=INK, width=4)
        E(d, *R(0, -r * 0.65), r * 0.3, r * 0.4, fill=(255, 255, 255, 255), outline=INK, width=4)
        L(d, [R(-r * 0.3, -r * 0.2), R(r * 0.3, -r * 0.2)], (235, 60, 60, 255), 6)
    elif kind == "toast":
        RR(d, x - r * 0.85, y - r * 0.7, x + r * 0.85, y + r * 0.85, 10, fill=(225, 160, 80, 255), outline=INK, width=4)
        E(d, x - r * 0.4, y - r * 0.7, r * 0.5, r * 0.4, fill=(225, 160, 80, 255))
        E(d, x + r * 0.4, y - r * 0.7, r * 0.5, r * 0.4, fill=(225, 160, 80, 255))
        RR(d, x - r * 0.6, y - r * 0.4, x + r * 0.6, y + r * 0.6, 8, fill=(250, 220, 160, 255))
    elif kind == "donut":
        E(d, x, y, r, fill=(240, 180, 110, 255), outline=INK, width=4)
        E(d, x, y - 2, r * 0.85, r * 0.8, fill=(255, 120, 180, 255))
        E(d, x, y, r * 0.32, fill=PAPER + (255,), outline=INK, width=3)
    elif kind == "phone":
        RR(d, x - r * 0.55, y - r, x + r * 0.55, y + r, 8, fill=(40, 44, 66, 255), outline=INK, width=4)
        RR(d, x - r * 0.42, y - r * 0.8, x + r * 0.42, y + r * 0.75, 4, fill=(120, 220, 255, 255))
    elif kind == "melon":
        E(d, x, y, r * 1.35, r * 1.15, fill=(70, 170, 80, 255), outline=INK, width=4)
        for k in (-0.6, 0, 0.6):
            A(d, x + k * r, y, r * 0.3, r * 1.1, 270, 90, (30, 110, 50, 255), 4)
    elif kind == "cactus":
        RR(d, x - r * 0.35, y - r, x + r * 0.35, y + r, 12, fill=(90, 190, 90, 255), outline=INK, width=4)
        RR(d, x - r * 0.9, y - r * 0.4, x - r * 0.45, y + r * 0.1, 8, fill=(90, 190, 90, 255), outline=INK, width=3)
        E(d, x, y - r - 4, 6, fill=(255, 110, 170, 255))
    elif kind == "cheese":
        P(d, [R(-r, r * 0.6), R(r, r * 0.6), R(r, -r * 0.2), R(-r, -r * 0.7)], fill=(255, 210, 60, 255))
        L(d, [R(-r, r * 0.6), R(r, r * 0.6), R(r, -r * 0.2), R(-r, -r * 0.7), R(-r, r * 0.6)], INK, 4)
        E(d, *R(0, 0.2 * r), 5, fill=(230, 170, 30, 255))
    elif kind == "sock":
        L(d, [R(-r * 0.2, -r), R(-r * 0.2, r * 0.4), R(r * 0.6, r * 0.6)], (240, 90, 120, 255), r * 0.7)
        L(d, [R(-r * 0.2, -r), R(-r * 0.2, -r * 0.6)], (255, 255, 255, 255), r * 0.7)
    else:   # pineapple
        E(d, x, y + 4, r * 0.75, r * 0.95, fill=(255, 190, 40, 255), outline=INK, width=4)
        for k in (-1, 0, 1):
            P(d, [R(-6 + k * 9, -r * 0.9), R(k * 14, -r * 1.7), R(6 + k * 9, -r * 0.9)], fill=(70, 170, 80, 255))
        for k in (-1, 0, 1):
            L(d, [R(-r * 0.5, k * 14), R(r * 0.5, k * 14 + 10)], (200, 120, 20, 255), 3)


class Juggle(Doodle):
    """A stick figure juggles, and the crowd keeps throwing in something new (an apple, a rubber duck, a fish, a
    phone, a whole melon...). The last throw lands on the last word: everything at once."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.plan(13, 2.0, 0.25)
        kinds = JUGGLE_ITEMS[:]
        rng.shuffle(kinds)
        self.kinds = ["ball", "ball", "ball"] + kinds[:self.n]          # starts with 3, then one new item per hit
        self.hues = [rng.random() for _ in self.kinds]
        self.band = rng.choice(BANDS)
        self.cx, self.floor = 540, 820
        self.crowd = [(x, rng.choice(BANDS), rng.uniform(0, 6)) for x in (140, 250, 840, 950)]
        self._bg = paper(self.w, self.h)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        nb = 3 + k
        s = 1.55
        # stage: a doodled rug and two little crowds on each side
        E(d, self.cx, self.floor + 6, 300, 30, fill=(255, 190, 120, 255), outline=INK, width=4)
        E(d, self.cx, self.floor + 6, 230, 20, outline=(240, 120, 80, 255), width=4)
        for i, (x, band, ph) in enumerate(self.crowd):
            f = 1 if x < self.cx else -1
            throwing = k < self.n and (i % 4) == (k % 4) and -0.6 < t - self.times[k] + 0.6 < 0.6
            pose = cheer_pose(t + ph) if (self.ended(t) or age < 0.6) else stand_pose(t, ph)
            if throwing:
                u = _smooth((t - (self.times[k] - 1.2)) / 0.6)
                pose = mix_pose(stand_pose(t, ph), {"lean": 0.1, "sh_l": -1.2 + 3.6 * u, "el_l": 0.5, "sh_r": -0.3,
                                                    "hip_l": 0.2, "hip_r": -0.2}, 1.0)
            ss = 1.1
            j = rig(x, self.floor - leg_drop(pose, ss) + 8 - (abs(math.sin(t * 8 + ph)) * 16 if age < 0.6 and k else 0),
                    pose, ss, f)
            stick(d, j, ss, f, band, t, "grin" if age < 0.6 else "smile", blinking(t + ph, self.blinks))
        # juggler
        pose = stand_pose(t)
        pose.update({"hip_l": 0.22, "hip_r": -0.22, "kn_l": 0.12, "kn_r": 0.12})
        hip_y = self.floor - leg_drop(pose, s)
        hip_y += 4 * math.sin(t * 2 * math.pi * 1.6)
        j = rig(self.cx, hip_y, pose, s, 1)
        # cascade: items spaced evenly along a figure-eight loop between the two hands
        period = 1.3 + 0.12 * nb
        H = 170 + 16 * nb
        W = 125
        lh = (self.cx - W, hip_y - 22 * s)
        rh = (self.cx + W, hip_y - 22 * s)
        H = min(lh[1] - 300, H)
        pts = []
        for i in range(nb):
            u = (t / period + i / nb) % 1.0
            if u < 0.5:
                v = u / 0.5
                x, y = _lerp(lh[0], rh[0], v), _lerp(lh[1], rh[1], v) - H * 4 * v * (1 - v)
            else:
                v = (u - 0.5) / 0.5
                x, y = _lerp(rh[0], lh[0], v), _lerp(rh[1], lh[1], v) - H * 4 * v * (1 - v)
            pts.append((x, y, u))
        # incoming item flies in from a crowd member, joins the loop at the event
        if k < self.n:
            tc = self.times[k]
            u = (t - (tc - 0.6)) / 0.6
            if 0 <= u < 1:
                sx, _, _ = self.crowd[k % 4]
                x0, y0 = sx, self.floor - 170
                x1, y1 = (lh if sx < self.cx else rh)
                x = _lerp(x0, x1, u)
                y = _lerp(y0, y1, u) - 260 * 4 * u * (1 - u)
                item(d, self.kinds[3 + k], x, y, 34, t * 8, self.hues[3 + k])
        # hands reach for the nearest low item on their side
        for side, hand in (("l", lh), ("r", rh)):
            bob = 14 * math.sin(t / period * 2 * math.pi * nb / 2 + (0 if side == "l" else math.pi))
            target = (hand[0] + (10 if side == "l" else -10), hand[1] + bob)
            el = ik(j["sh"], target, 34 * s, 32 * s, -1 if side == "l" else 1)
            j["el_" + side], j["ha_" + side] = el, target
        mood = "wow" if nb >= 12 else ("grin" if age < 0.5 else "smile")
        stick(d, j, s, 1, self.band, t, mood, blinking(t, self.blinks), look=(0, -1))
        for i, (x, y, u) in enumerate(pts):
            item(d, self.kinds[i], x, y, 34, u * 12, self.hues[i])
        if k and age < 0.6:
            self.float_text(big, self.cx + 200, hip_y - 200, "+1", age, 0.6, 52, (255, 210, 60), (60, 40, 20))
        self.counter(big, f"juggling {nb}", bump=max(0.0, 1 - age / 0.25) if k else 0)
        return self.done(big, t, f"{nb} AT ONCE!", y=470)


# ------------------------------------------------------------------------------------------------ pyramid
class Pyramid(Doodle):
    """Stick figures sprint in one by one and backflip onto each other's shoulders; the last one lands on the very top
    and plants a flag on the last word."""

    ROWS = 6

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.slots = []
        self.s = 0.7
        gap = 140
        rowh = 96
        self.ground = 838
        for r in range(self.ROWS):
            cnt = self.ROWS - r
            for c in range(cnt):
                x = 540 + (c - (cnt - 1) / 2) * gap
                self.slots.append((x, self.ground - r * rowh, r))
        self.plan(len(self.slots), 1.8, 0.35)
        self.bands = [BANDS[(i * 3 + rng.randrange(2)) % len(BANDS)] for i in range(self.n)]
        self.side = [1 if (i % 2 == 0) else -1 for i in range(self.n)]
        self.run = 1.0
        self.fly = 0.62
        self._bg = paper(self.w, self.h)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        s = self.s
        E(d, 540, self.ground + 8, 470, 22, fill=(120, 210, 120, 255), outline=INK, width=4)
        for gx in range(120, 980, 70):
            L(d, [(gx, self.ground + 2), (gx + 6, self.ground - 12)], (40, 140, 60, 255), 4)
        wob_amp = 0.04 * max(0.0, 1 - age / 0.6) if k else 0.0
        # figures in place (bottom rows first so the upper ones overlap)
        for i, (x, foot, r) in enumerate(self.slots):
            tc = self.times[i]
            if t < tc:
                continue
            a = t - tc
            pose = stand_pose(t, i)
            pose.update({"sh_l": 1.75, "sh_r": -1.75, "el_l": -0.35, "el_r": 0.35, "hip_l": 0.32, "hip_r": -0.32,
                         "kn_l": 0.08, "kn_r": 0.08})
            sw = spring(age, wob_amp * (1 + r), 14, 5) if i < k - 1 else 0.0
            pose["lean"] = sw * 6 + 0.02 * math.sin(t * 3 + i)
            if a < 0.2:
                pose = mix_pose(pose, crouch_pose(0.6), 1 - a / 0.2)
            if self.ended(t):
                pose = cheer_pose(t + i * 0.3) if r < self.ROWS - 1 else pose
            if i == self.n - 1 and self.ended(t):       # top one plants the flag and waves it
                pose.update({"sh_l": 2.9 + 0.2 * math.sin(t * 8), "el_l": 0.1, "sh_r": -1.4, "el_r": 0.5})
            hip_y = foot - leg_drop(pose, s)
            j = rig(x + sw * 40, hip_y, pose, s, 1 if i % 2 else -1)
            stick(d, j, s, 1 if i % 2 else -1, self.bands[i], t, "grin" if a < 0.5 or self.ended(t) else "smile",
                  blinking(t + i, self.blinks))
            if i == self.n - 1 and self.ended(t):
                hx, hy = j["ha_l"]
                L(d, [(hx, hy + 10), (hx, hy - 120)], INK, 5)
                wv = math.sin(t * 10) * 8
                P(d, [(hx, hy - 120), (hx + 80, hy - 100 + wv), (hx, hy - 70)], fill=(235, 60, 70, 255))
                star(d, hx + 28, hy - 98 + wv / 2, 10, (255, 230, 120, 255))
        # figures on their way: sprint in from the side, then a flip up to the slot
        for i in range(k, min(self.n, k + 4)):
            tc = self.times[i]
            x1, foot, r = self.slots[i]
            t_fly = tc - self.fly
            t_run = t_fly - self.run
            if t < t_run:
                continue
            f = self.side[i]
            start_x = 540 - f * 640
            take_x = 540 - f * (360 + 20 * r) if r < self.ROWS - 1 else 540 - f * 260
            take_x = min(max(take_x, 60), 1020)
            if t < t_fly:
                u = (t - t_run) / self.run
                x = _lerp(start_x, take_x, u)
                pose = run_pose(t * 2 * math.pi * 2.6)
                hip_y = self.ground - leg_drop(run_pose(0.4), s) - 4 * abs(math.cos(t * 16))
                j = rig(x, hip_y, pose, s, f)
                stick(d, j, s, f, self.bands[i], t, "smile")
            else:
                u = (t - t_fly) / self.fly
                x = _lerp(take_x, x1, u)
                foot_y = _lerp(self.ground, foot, u) - (120 + 40 * r) * 4 * u * (1 - u)
                pose = mix_pose(stand_pose(t), tuck_pose(), math.sin(math.pi * u))
                hip_y = foot_y - leg_drop(stand_pose(t), s)
                j = rig(x, hip_y, pose, s, f, -2 * math.pi * _smooth(u) * (-f * f), (x, hip_y - 26 * s))
                stick(d, j, s, f, self.bands[i], t, "open")
        if k and age < 0.5:
            x, foot, r = self.slots[k - 1]
            sparkle(d, x, foot - 150 * s, age, 0.5, (255, 200, 60), 8, 50)
        self.corner(big, f"{k}/{self.n}", 150, 226, 60)
        return self.done(big, t, "PYRAMID!", y=420)
