"""Absurd 'brainrot' cartoon loops for the split screen (Kieron 2026-11-27: "something brainrot like lava spread on
toast by a penguin").

lavatoast, barista, pigeon, catdough, goldfish, bananasurf. Each is a silly little job done over and over, faster and
faster, with a counter, and a payoff on the last word. Same contract as the games: .t_end, .events (small hits, for
the soft coin sound) and frame(t). Original characters drawn in code with the shared toons kit."""
import math

from PIL import ImageDraw

from .toons import (INK, WHITE, A, E, L, P, RR, S, Toon, _hsv, _lerp, _mix, _smooth, back_out, blinking, cloud, coin,
                    face, gradient, heart, hop, sparkle, spring, star)


def _cycle(self, t):
    """(k, u): hits so far and progress 0..1 through the current job (the job ends with hit k+1)."""
    k = self.k(t)
    if k >= self.n:
        return k, 1.0
    prev = self.times[k - 1] if k else 0.4
    return k, min(1.0, max(0.0, (t - prev) / max(0.05, self.times[k] - prev)))


def seg(u, a, b):
    """0..1 progress of u inside the window [a, b]."""
    return min(1.0, max(0.0, (u - a) / max(1e-6, b - a)))


def arc(p0, p1, u, h):
    return _lerp(p0[0], p1[0], u), _lerp(p0[1], p1[1], u) - h * 4 * u * (1 - u)


def shades(d, x, y, s=1.0):
    """Cool-guy sunglasses."""
    for sx in (-1, 1):
        RR(d, x + sx * 26 * s - 20 * s, y - 12 * s, x + sx * 26 * s + 20 * s, y + 12 * s, 7 * s, fill=(20, 20, 30, 255))
        L(d, [(x + sx * 26 * s - 12 * s, y - 6 * s), (x + sx * 26 * s - 2 * s, y - 6 * s)], (255, 255, 255, 170), 3 * s)
    L(d, [(x - 8 * s, y - 4 * s), (x + 8 * s, y - 4 * s)], (20, 20, 30, 255), 5 * s)


def crown(d, x, y, s=1.0):
    P(d, [(x - 40 * s, y), (x - 44 * s, y - 40 * s), (x - 20 * s, y - 18 * s), (x, y - 48 * s), (x + 20 * s, y - 18 * s),
          (x + 44 * s, y - 40 * s), (x + 40 * s, y)], fill=(255, 200, 30, 255))
    for i, cx in enumerate((-20, 0, 20)):
        E(d, x + cx * s, y - 9 * s, 5 * s, fill=((230, 50, 80, 255), (60, 150, 255, 255), (60, 200, 120, 255))[i])


# ------------------------------------------------------------------------------------------------ lava toast
class LavaToast(Toon):
    """A penguin chef pops toast, dips a butter knife in a jar of bubbling lava, spreads it on thick and flips the
    slice onto a smoking tower of lava toast. Faster and faster; sunglasses on for the last slice."""

    BOARD_Y = 690

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(20, min(30, int(self.t_end / 2.2)))
        self.plan(n, 2.2, 0.4)
        self.wob = [rng.uniform(-10, 10) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (150, 220, 215)), (1, (120, 195, 200))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for y in range(160, 700, 64):                               # tiled backsplash
            L(bd, [(0, y), (self.w, y)], (255, 255, 255, 70), 3)
            for x in range(((y // 64) % 2) * 32, self.w, 64):
                L(bd, [(x, y), (x, y + 64)], (255, 255, 255, 50), 3)
        RR(bd, 0, 700, self.w, self.h, 0, fill=(205, 140, 90, 255))
        RR(bd, 0, 700, self.w, 722, 0, fill=(230, 170, 115, 255))
        for x in range(0, self.w, 140):
            L(bd, [(x, 740), (x + 60, 870)], (180, 115, 70, 120), 4)
        self.tx, self.jx, self.sx, self.px = 135, 975, 790, 585

    def slice(self, d, x, y, w=150, lava=1.0, glow=0.0, drip=0.0):
        """A slice of toast seen side-on with a layer of lava spread over the first `lava` fraction."""
        RR(d, x - w / 2, y - 14, x + w / 2, y + 14, 10, fill=(170, 100, 40, 255))
        RR(d, x - w / 2 + 6, y - 9, x + w / 2 - 6, y + 9, 7, fill=(240, 200, 130, 255))
        if lava > 0:
            x1 = x - w / 2 + w * lava
            col = _mix((255, 90, 20), (255, 200, 60), 0.5 + 0.5 * glow)
            E(d, (x - w / 2 + x1) / 2, y - 18, (x1 - x + w / 2) / 2 + 14, 22, fill=col + (50,))
            RR(d, x - w / 2 + 2, y - 26, max(x1, x - w / 2 + 20), y - 10, 8, fill=col + (255,))
            L(d, [(x - w / 2 + 12, y - 19), (x1 - 10, y - 19)], (255, 235, 120, 255), 4)
            if drip and lava > 0.9:
                for k_, dx in enumerate((-0.3, 0.15, 0.38)):
                    ln = 8 + 18 * drip * (0.6 + 0.4 * k_ / 2)
                    RR(d, x + dx * w - 5, y - 14, x + dx * w + 5, y - 6 + ln, 5, fill=(255, 110, 30, 255))

    def frame(self, t):
        big, d = self.canvas()
        k, u = _cycle(self, t)
        done = self.ended(t)
        age = self.age(t)
        knife_tip = None
        if not done and k < self.n and 0.42 < u < 0.82:
            knife_tip = (self.px - 95 + 190 * seg(u, 0.42, 0.8) + 14 * math.sin(u * 90), self.BOARD_Y - 40)
        # toaster with a face
        tx = self.tx
        RR(d, tx - 105, 545, tx + 105, 700, 34, fill=(200, 210, 225, 255))
        RR(d, tx - 95, 555, tx + 95, 690, 28, fill=(225, 232, 242, 255))
        for sx in (-40, 40):
            RR(d, tx + sx - 30, 538, tx + sx + 30, 552, 6, fill=(60, 60, 75, 255))
        RR(d, tx + 98, 600, tx + 122, 616, 6, fill=(60, 60, 75, 255))
        face(d, tx, 630, 0.8, (0.7, -0.4), blinking(t + 1, self.blinks), "grin" if u < 0.2 and not done else "smile")
        # lava jar, glowing and bubbling
        jx = self.jx
        E(d, jx, 560, 130, fill=(255, 120, 40, 40))
        RR(d, jx - 82, 470, jx + 82, 700, 30, fill=(230, 245, 255, 150), outline=(255, 255, 255, 220), width=5)
        RR(d, jx - 72, 520, jx + 72, 690, 24, fill=(255, 100, 20, 255))
        RR(d, jx - 72, 520, jx + 72, 560, 20, fill=(255, 170, 40, 255))
        for i in range(7):
            ph = (t * 0.8 + i / 7) % 1
            bx = jx - 55 + (i * 37) % 110
            E(d, bx, 680 - 150 * ph, 6 + 6 * ph, fill=(255, 230, 120, int(255 * (1 - ph))))
        RR(d, jx - 88, 450, jx + 88, 478, 10, fill=(150, 90, 60, 255))
        RR(d, jx - 50, 590, jx + 50, 640, 8, fill=(255, 245, 225, 255))
        self.text(big, jx, 615, "LAVA", 30, (220, 60, 20))
        # penguin chef
        px, py = self.px - 180, 470 + 6 * math.sin(t * 3)
        if k and age < 0.25:
            py -= hop(age, 18, 0.25)
        E(d, px, py + 70, 125, 160, fill=(40, 44, 66, 255))
        E(d, px, py + 95, 92, 125, fill=(250, 250, 255, 255))
        E(d, px, py - 60, 92, 82, fill=(40, 44, 66, 255))
        E(d, px, py - 48, 70, 58, fill=(250, 250, 255, 255))
        mood = "star" if done else ("wow" if knife_tip else ("grin" if age < 0.4 and k else "happy"))
        face(d, px, py - 62, 1.0, ((self.jx - px) / 600 if 0.22 < u < 0.42 else 0.0, 0.6), blinking(t, self.blinks), mood)
        P(d, [(px - 14, py - 42), (px + 14, py - 42), (px, py - 26)], fill=(255, 160, 30, 255))
        if done:
            shades(d, px, py - 72, 1.1)
        # chef hat
        RR(d, px - 55, py - 160, px + 55, py - 118, 10, fill=(255, 255, 255, 255))
        for ox in (-38, 0, 38):
            E(d, px + ox, py - 178, 38, fill=(255, 255, 255, 255))
        # cutting board
        RR(d, self.px - 135, self.BOARD_Y, self.px + 135, self.BOARD_Y + 18, 9, fill=(160, 100, 55, 255))
        # tower of finished slices (wobbles when one lands)
        wob = spring(age, 6, 16, 6) if k else 0.0
        gap = min(26.0, 400.0 / self.n)
        for i in range(k):
            y = self.BOARD_Y + 4 - i * gap
            off = self.wob[i] * 0.4 + wob * (i / max(1, k))
            self.slice(d, self.sx + off, y, 150, 1.0, 0.5 + 0.5 * math.sin(t * 6 + i), 1.0)
        top = self.BOARD_Y + 4 - k * gap
        for j in range(4):                                          # smoke from the tower
            ph = (t * 0.6 + j / 4) % 1
            E(d, self.sx - 20 + 40 * math.sin(j * 2 + t), top - 40 - 160 * ph, 14 + 30 * ph,
              fill=(255, 255, 255, int(150 * (1 - ph))))
        # the current slice: toaster -> board -> spread -> flip onto the tower
        if not done and k < self.n:
            if u < 0.22:
                v = seg(u, 0.0, 0.22)
                x, y = arc((tx, 540), (self.px, self.BOARD_Y - 14), v, 260)
                self.slice(d, x, y, 200, 0.0)
            elif u < 0.84:
                lava = seg(u, 0.42, 0.8)
                self.slice(d, self.px, self.BOARD_Y - 14, 200, lava, 0.3)
                if 0.42 < u < 0.82:
                    for j in range(2):
                        ph = (t * 2 + j / 2) % 1
                        E(d, self.px - 50 + 100 * lava, self.BOARD_Y - 60 - 60 * ph, 8 + 12 * ph,
                          fill=(255, 255, 255, int(170 * (1 - ph))))
            else:
                v = seg(u, 0.84, 1.0)
                x, y = arc((self.px, self.BOARD_Y - 14), (self.sx, top - 22), v, 140)
                self.slice(d, x, y, 150, 1.0, 0.4)
        # flippers: left rests, right holds the butter knife and does the work
        sh_r = (px + 85, py + 30)
        if knife_tip:
            hand = (knife_tip[0] + 10, knife_tip[1] - 30)
        elif 0.22 <= u < 0.42 and not done:
            v = math.sin(math.pi * seg(u, 0.22, 0.42))
            hand = (_lerp(px + 150, self.jx - 10, v), _lerp(py + 90, 470, v))
        elif done:
            hand = (px + 170, py - 80 + 12 * math.sin(t * 10))
        else:
            hand = (px + 140, py + 110)
        L(d, [sh_r, hand], (40, 44, 66, 255), 38)
        E(d, hand[0], hand[1], 19, fill=(40, 44, 66, 255))
        kx, ky = hand[0] + 6, hand[1] + 6
        L(d, [(kx, ky), (kx + 14, ky + 44)], (130, 90, 60, 255), 10)
        L(d, [(kx + 14, ky + 44), (kx + 24, ky + 84)], (215, 220, 235, 255), 12)
        if 0.32 < u < 0.8 and not done:
            E(d, kx + 24, ky + 84, 8, fill=(255, 120, 30, 255))
        L(d, [(px - 85, py + 30), (px - 150, py + 120 + 8 * math.sin(t * 4))], (40, 44, 66, 255), 38)
        P(d, [(px - 60, py + 225), (px - 10, py + 225), (px - 35, py + 240)], fill=(255, 160, 30, 255))
        if k and age < 0.5:
            sparkle(d, self.sx, top + 10, age, 0.5, (255, 200, 60), 8, 70)
            self.float_text(big, self.sx + 110, top - 10, "+1", age, 0.5, 44, (255, 220, 90), (120, 40, 10))
        self.counter(big, f"lava toast: {k}", 214, 66, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "LAVA TOAST!", y=430)


# ------------------------------------------------------------------------------------------------ octopus barista
def tentacle(d, x0, y0, x1, y1, t, ph, col, w0=30, w1=8, bend=60, cups=True):
    """A curvy tapering tentacle from (x0, y0) to (x1, y1)."""
    pts = []
    nx, ny = -(y1 - y0), x1 - x0
    ln = max(1.0, math.hypot(nx, ny))
    nx, ny = nx / ln, ny / ln
    for i in range(13):
        v = i / 12
        wv = math.sin(v * math.pi) * bend * math.sin(t * 3 + ph + v * 2.5)
        pts.append((_lerp(x0, x1, v) + nx * wv, _lerp(y0, y1, v) + ny * wv))
    for i in range(12):
        w = _lerp(w0, w1, i / 11)
        L(d, [pts[i], pts[i + 1]], col, w)
        E(d, pts[i + 1][0], pts[i + 1][1], w / 2, fill=col)
    if cups:
        for i in range(2, 12, 2):
            E(d, pts[i][0] - nx * 4, pts[i][1] - ny * 4, _lerp(w0, w1, i / 11) * 0.22, fill=(255, 190, 220, 255))
    return pts[-1]


class Barista(Toon):
    """An octopus barista runs the whole cafe at once: cups slide in, one tentacle pours, another draws a latte heart,
    the rest juggle a croissant, a phone and a tiny umbrella. The last order lands on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(24, min(40, int(self.t_end / 1.7)))
        self.plan(n, 1.8, 0.4)
        self.cupcol = [_hsv(rng.choice([0.0, 0.08, 0.55, 0.62, 0.85, 0.12]), 0.45, 1.0) for _ in range(n)]
        self.art = [rng.choice(["heart", "heart", "leaf", "smile"]) for _ in range(n)]
        self._bg = gradient(self.w, self.h, [(0, (255, 226, 200)), (1, (245, 200, 170))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 690, 290, 1030, 520, 16, fill=(50, 60, 60, 255), outline=(160, 110, 70, 255), width=10)
        RR(bd, 0, 700, self.w, self.h, 0, fill=(130, 85, 60, 255))
        RR(bd, 0, 700, self.w, 720, 0, fill=(160, 110, 80, 255))
        self.col = (180, 110, 230, 255)

    def cup(self, d, x, y, col, fill=0.0, art=None, a=1.0):
        P(d, [(x - 52, y - 70), (x + 52, y - 70), (x + 40, y), (x - 40, y)], fill=col + (255,))
        A(d, x + 54, y - 40, 22, 22, 270, 90, col + (255,), 10)
        E(d, x, y - 70, 52, 12, fill=(255, 255, 255, 255))
        if fill > 0:
            c = _mix((110, 60, 30), (200, 150, 100), min(1.0, fill * 1.2))
            E(d, x, y - 70, 46 * min(1.0, fill * 1.4), 9 * min(1.0, fill * 1.4), fill=c + (255,))
        if art and fill >= 1.0:
            if art == "heart":
                heart(d, x, y - 71, 13 * a, (255, 245, 230, 255))
            elif art == "leaf":
                E(d, x, y - 70, 16 * a, 6 * a, fill=(255, 245, 230, 255))
                L(d, [(x - 14, y - 70), (x + 14, y - 70)], (200, 150, 100, 255), 2)
            else:
                A(d, x, y - 72, 12 * a, 5 * a, 20, 160, (255, 245, 230, 255), 3)

    def frame(self, t):
        big, d = self.canvas()
        k, u = _cycle(self, t)
        done = self.ended(t)
        age = self.age(t)
        # chalkboard tally of orders
        self.text(big, 860, 330, "ORDERS", 34, (255, 255, 255))
        for i in range(k):
            gx, gi = i // 5, i % 5
            x0 = 720 + gx * 52
            if x0 > 1000:
                break
            if gi < 4:
                L(d, [(x0 + gi * 10, 380 + (gx // 6) * 60), (x0 + gi * 10, 430 + (gx // 6) * 60)], (255, 255, 255, 230), 4)
            else:
                L(d, [(x0 - 6, 425 + (gx // 6) * 60), (x0 + 40, 385 + (gx // 6) * 60)], (255, 255, 255, 230), 4)
        # finished cups line up on the left shelf (last 6)
        for i in range(max(0, k - 6), k):
            j = i - max(0, k - 6)
            self.cup(d, 70 + j * 0, 0, (0, 0, 0)) if False else None
        # octopus body behind the counter
        ox, oy = 470, 470 + 8 * math.sin(t * 2.2)
        arms = []
        for i, (ex, ey, ph) in enumerate(((150, 380, 0.0), (90, 560, 1.3), (790, 330, 2.1), (850, 560, 3.0))):
            tip = tentacle(d, ox + (i % 2 * 2 - 1) * 60, oy + 120, ex + 30 * math.sin(t * 2 + ph),
                           ey + 30 * math.cos(t * 2.4 + ph), t, ph, self.col, 34, 12, 50)
            arms.append(tip)
        E(d, ox, oy + 30, 190, 170, fill=self.col)
        E(d, ox - 60, oy - 40, 50, 36, fill=(205, 150, 245, 255))
        for sx in (-120, 120):
            E(d, ox + sx, oy + 70, 22, fill=(150, 80, 200, 255))
        face(d, ox, oy + 40, 1.6, (0.0, 0.7), blinking(t, self.blinks), "star" if done else ("grin" if age < 0.4 and k else "happy"))
        RR(d, ox - 110, oy - 140, ox + 110, oy - 110, 12, fill=(40, 40, 50, 255))   # little barista cap
        E(d, ox, oy - 140, 80, 40, fill=(40, 40, 50, 255))
        # props in the waving arms
        cx_, cy_ = arms[0]
        P(d, [(cx_ - 34, cy_ + 8), (cx_, cy_ - 22), (cx_ + 34, cy_ + 8)], fill=(240, 175, 80, 255))   # croissant
        A(d, cx_, cy_ + 4, 22, 14, 200, 340, (200, 130, 50, 255), 4)
        px_, py_ = arms[2]
        RR(d, px_ - 18, py_ - 32, px_ + 18, py_ + 32, 6, fill=(40, 44, 66, 255))   # phone
        RR(d, px_ - 13, py_ - 25, px_ + 13, py_ + 24, 3, fill=(120, 220, 255, 255))
        heart(d, px_, py_, 8, (255, 90, 130, 255))
        ux, uy = arms[3]
        L(d, [(ux, uy), (ux, uy - 70)], (90, 60, 40, 255), 4)                    # tiny umbrella
        d.chord([(ux - 50) * S, (uy - 110) * S, (ux + 50) * S, (uy - 40) * S], 180, 360, fill=(255, 90, 120, 255))
        ux, uy = arms[1]
        E(d, ux, uy, 28, fill=(255, 140, 190, 255))                              # donut
        E(d, ux, uy, 9, fill=(180, 110, 230, 255))
        # counter top
        RR(d, 0, 690, self.w, 712, 0, fill=(235, 220, 200, 255))
        # current cup: slides in, pour, art, slides out to the left onto the finished line
        cupx = 600
        if not done and k < self.n:
            fill = seg(u, 0.25, 0.7)
            if u < 0.22:
                x = _lerp(1160, cupx, _smooth(seg(u, 0, 0.22)))
            elif u > 0.86:
                x = _lerp(cupx, 330, _smooth(seg(u, 0.86, 1.0)))
            else:
                x = cupx
            # pouring tentacle with the coffee pot
            pour = 0.22 <= u < 0.72
            pot_tip = (cupx + 40, 560) if pour else (cupx + 150, 520)
            tentacle(d, ox + 140, oy + 140, pot_tip[0] + 50, pot_tip[1], t, 0.7, self.col, 34, 14, 25, False)
            pxx, pyy = pot_tip[0] + 60, pot_tip[1] - 10
            P(d, [(pxx - 40, pyy - 50), (pxx + 30, pyy - 50), (pxx + 40, pyy + 30), (pxx - 30, pyy + 30)], fill=(90, 95, 110, 255))
            P(d, [(pxx - 40, pyy - 40), (pxx - 70, pyy - 20 if pour else pyy - 50), (pxx - 40, pyy - 20)], fill=(90, 95, 110, 255))
            if pour:
                L(d, [(pxx - 68, pyy - 20), (cupx, 615)], (110, 60, 30, 255), 9)
            # milk tentacle draws the latte art
            if 0.7 <= u < 0.86:
                tentacle(d, ox - 100, oy + 150, cupx - 10, 600, t, 1.9, self.col, 30, 12, 20, False)
                RR(d, cupx - 30, 560, cupx + 10, 610, 6, fill=(250, 250, 255, 255))
            art_a = seg(u, 0.72, 0.86)
            self.cup(d, x, 700, self.cupcol[k], fill, self.art[k] if u > 0.72 else None, art_a)
        # the finished queue (slides off left)
        for i in range(max(0, k - 3), k):
            j = k - 1 - i
            self.cup(d, 300 - j * 120, 700, self.cupcol[i], 1.0, self.art[i], 1.0)
        if k and age < 0.5:
            sparkle(d, 300, 620, age, 0.5, (255, 210, 120), 8, 60)
            self.float_text(big, 300, 560, "+1", age, 0.5, 44, (255, 255, 255), (120, 60, 160))
        self.counter(big, f"lattes: {k}", 214, 66, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "ORDER UP!", y=430)


# ------------------------------------------------------------------------------------------------ pigeon CEO
class Pigeon(Toon):
    """A pigeon in a tie runs a company: papers slide across the desk and it slams APPROVED on every one, bobbing its
    head, while the chart on the wall climbs. The biggest deal of all gets stamped on the last word."""

    DESK = 650

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(26, min(44, int(self.t_end / 1.5)))
        self.plan(n, 1.6, 0.4)
        self.chart = [0.0]
        for i in range(n):
            self.chart.append(self.chart[-1] + rng.uniform(-0.3, 1.0))
        top = max(self.chart) or 1
        self.chart = [c / top for c in self.chart]
        self._bg = gradient(self.w, self.h, [(0, (200, 215, 240)), (1, (170, 185, 220))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 40, 250, 400, 560, 12, fill=(150, 200, 255, 255), outline=(255, 255, 255, 255), width=10)   # window
        for bx, bh, bw in ((80, 160, 60), (150, 240, 70), (230, 120, 50), (290, 200, 80), (370, 140, 40)):
            RR(bd, bx, 560 - bh, bx + bw, 560, 0, fill=(110, 140, 190, 255))
        L(bd, [(240, 250), (240, 560)], (255, 255, 255, 255), 8)
        RR(bd, 650, 240, 1030, 540, 10, fill=(255, 255, 255, 255), outline=(60, 70, 100, 255), width=6)   # chart board
        RR(bd, 0, self.DESK, self.w, self.h, 0, fill=(120, 75, 50, 255))
        RR(bd, 0, self.DESK, self.w, self.DESK + 22, 0, fill=(150, 100, 70, 255))

    def frame(self, t):
        big, d = self.canvas()
        k, u = _cycle(self, t)
        done = self.ended(t)
        age = self.age(t)
        # chart: line so far, the newest point eased in
        pts = []
        for i in range(k + 1):
            v = self.chart[i]
            if i == k and k:
                v = _lerp(self.chart[k - 1], v, _smooth(age / 0.3))
            pts.append((680 + 320 * i / self.n, 510 - 240 * v))
        if len(pts) > 1:
            P(d, pts + [(pts[-1][0], 515), (680, 515)], fill=(80, 200, 120, 70))
            L(d, pts, (40, 170, 90, 255), 7)
        E(d, pts[-1][0], pts[-1][1], 9, fill=(40, 170, 90, 255))
        self.text(big, 840, 280, "PROFIT", 30, (60, 70, 100))
        # pigeon
        bob = 14 * math.sin(t * 2 * math.pi * 1.6)         # pigeon head bob
        px, py = 420, 470
        E(d, px, py + 90, 150, 140, fill=(150, 160, 180, 255))
        E(d, px + 10, py + 110, 110, 110, fill=(185, 192, 210, 255))
        hx = px + 10 + bob
        E(d, hx - 10, py - 20, 90, 70, fill=(110, 170, 150, 255))            # shimmery neck
        E(d, hx + 10, py - 30, 75, 60, fill=(150, 110, 190, 160))
        E(d, hx, py - 95, 78, 70, fill=(150, 160, 180, 255))
        face(d, hx - 5, py - 95, 1.0, (0.4, 0.3), blinking(t, self.blinks), "star" if done else ("grin" if age < 0.3 and k else "smile"), blush=False)
        P(d, [(hx + 55, py - 92), (hx + 100, py - 78), (hx + 55, py - 68)], fill=(240, 160, 60, 255))
        E(d, hx + 60, py - 90, 10, 6, fill=(255, 255, 255, 255))
        # tie
        P(d, [(px - 18, py + 20), (px + 18, py + 20), (px + 8, py + 34), (px - 8, py + 34)], fill=(220, 40, 60, 255))
        P(d, [(px - 8, py + 34), (px + 8, py + 34), (px + 22, py + 140), (px, py + 165), (px - 22, py + 140)], fill=(230, 50, 70, 255))
        # current paper slides in from the right, gets stamped, then flies to the stack
        RR(d, 0, self.DESK, self.w, self.h, 0, fill=(120, 75, 50, 255))
        RR(d, 0, self.DESK, self.w, self.DESK + 22, 0, fill=(150, 100, 70, 255))
        paper_x = 720
        # stack of approved papers on the left of the desk
        for i in range(min(k, 40)):
            y = self.DESK + 10 - i * 7
            RR(d, 40 + (i * 37 % 9) - 4, y - 6, 220 + (i * 37 % 9) - 4, y + 2, 2, fill=(250, 250, 245, 255),
               outline=(200, 200, 210, 255), width=1)
        if not done and k < self.n:
            if u < 0.3:
                x = _lerp(1200, paper_x, back_out(seg(u, 0, 0.3)))
            else:
                x = paper_x
            RR(d, x - 120, self.DESK - 4, x + 120, self.DESK + 26, 3, fill=(250, 250, 245, 255))
            for j in range(3):
                L(d, [(x - 90, self.DESK + 4 + j * 7), (x + 70 - j * 30, self.DESK + 4 + j * 7)], (180, 185, 200, 255), 2)
        if k:   # the just-stamped paper flies to the stack
            v = seg(age, 0, 0.35)
            if v < 1 and not done:
                x, y = arc((paper_x, self.DESK), (130, self.DESK - min(k, 40) * 7), v, 160)
                RR(d, x - 120, y - 4, x + 120, y + 26, 3, fill=(250, 250, 245, 255))
                RR(d, x - 60, y, x + 60, y + 20, 3, outline=(220, 40, 60, 255), width=3)
        # stamp: lifts during the job and slams down at the hit
        lift = math.sin(math.pi * seg(u, 0.3, 1.0)) if not done else 0.0
        lift = 1 - (1 - seg(u, 0.3, 0.75)) ** 2 if u < 0.75 else 1 - seg(u, 0.75, 1.0) ** 3
        if done or k >= self.n:
            lift = 0.0
        sx_, sy_ = paper_x + 30, self.DESK - 30 - 220 * lift
        sq = 1 + 0.25 * max(0.0, 1 - age / 0.12) if k else 1
        gold = done
        RR(d, sx_ - 45 * sq, sy_ - 12, sx_ + 45 * sq, sy_ + 26, 8, fill=(255, 200, 40, 255) if gold else (220, 40, 60, 255))
        RR(d, sx_ - 16, sy_ - 90, sx_ + 16, sy_ - 10, 8, fill=(120, 80, 50, 255))
        E(d, sx_, sy_ - 100, 30, 24, fill=(255, 200, 40, 255) if gold else (90, 60, 40, 255))
        # wing holds the stamp
        L(d, [(px + 100, py + 60), (sx_ - 10, sy_ - 70)], (130, 140, 165, 255), 40)
        E(d, sx_ - 10, sy_ - 70, 24, fill=(130, 140, 165, 255))
        if k and age < 0.6:
            a = int(255 * (1 - age / 0.6))
            self.text(big, paper_x, self.DESK - 90 - 60 * age, "APPROVED", 46, (220, 40, 60), a, 4, (255, 255, 255))
            for j in range(8):
                ang = j * math.pi / 4
                r0, r1 = 60 + 200 * age, 80 + 260 * age
                L(d, [(sx_ + math.cos(ang) * r0, self.DESK + math.sin(ang) * r0 * 0.4),
                      (sx_ + math.cos(ang) * r1, self.DESK + math.sin(ang) * r1 * 0.4)], (255, 255, 255, a), 5)
        if done:
            for i in range(26):                                  # money rain
                ph = ((t - self.t_end) * 0.9 + i / 26) % 1
                coin(d, 40 + (i * 157) % 1000, 160 + 700 * ph, 18, t * 6 + i)
        self.counter(big, f"deals approved: {k}", 214, 60, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "DEAL DONE!", y=430)


# ------------------------------------------------------------------------------------------------ cat dough
class CatDough(Toon):
    """A cat kneads a ball of dough, paw paw paw. Every knead it grows, until the cat is riding on top of a dough
    mountain; it bakes into a giant golden loaf on the last word."""

    COUNTER = 800

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        n = max(36, min(70, int(self.t_end / 0.95)))
        self.plan(n, 1.4, 0.35)
        self._bg = gradient(self.w, self.h, [(0, (255, 236, 210)), (1, (250, 210, 180))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for x in range(0, self.w, 120):                              # striped wallpaper
            RR(bd, x, 0, x + 60, self.COUNTER, 0, fill=(255, 255, 255, 60))
        RR(bd, 0, self.COUNTER, self.w, self.h, 0, fill=(110, 170, 200, 255))
        RR(bd, 0, self.COUNTER, self.w, self.COUNTER + 18, 0, fill=(140, 195, 225, 255))
        RR(bd, 860, 580, 1010, 800, 20, fill=(240, 230, 215, 255))  # flour bag
        RR(bd, 880, 650, 990, 720, 10, fill=(255, 255, 255, 255))

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        done = self.ended(t)
        g = k / self.n
        grow_in = _smooth(age / 0.25) if k else 0
        size = 1 + 1.7 * ((k - 1 + grow_in) / self.n if k else 0)
        rx, ry = 120 * size, 64 * size
        cx, base = 480, self.COUNTER
        squash = 1 - 0.08 * max(0.0, 1 - age / 0.18) if k else 1
        bake = _smooth((t - self.t_end) / 0.4) if done else 0.0
        doughc = _mix((250, 235, 205), (225, 160, 70), bake)
        E(d, cx, base - 4, rx * 1.05, 18, fill=(0, 0, 0, 40))
        hd = 2 * ry * squash
        d.chord([(cx - rx / squash) * S, (base - hd) * S, (cx + rx / squash) * S, (base + hd) * S],
                180, 360, fill=doughc + (255,))
        E(d, cx - rx * 0.35, base - hd * 0.75, rx * 0.22, hd * 0.07, fill=(255, 255, 255, 140))
        if bake:
            for j in range(3):
                A(d, cx + (j - 1) * rx * 0.45, base - hd * 0.8, rx * 0.12, hd * 0.12, 230, 310, (180, 110, 40, 255), 8)
        face(d, cx, base - hd * 0.4, 0.8 + 0.5 * size / 3, (0.5, -0.6), blinking(t + 2, self.blinks),
             "star" if done else ("o" if age < 0.15 and k else "happy"))
        top = base - hd * 0.98
        # the cat sits behind/on top of the dough: on the right side while small, on top once it's big
        on_top = size > 1.9
        catx = cx + (rx * 0.25 if on_top else rx + 70)
        caty = (top + 10) if on_top else base - 40
        self.cat(d, catx, caty, t, k, age, on_top, done, cx)
        # flour poofs
        if k and age < 0.5:
            for j in range(6):
                ang = math.pi + j * math.pi / 5
                r = 30 + 160 * age
                E(d, cx + rx * 0.3 + math.cos(ang) * r, top + 10 + math.sin(ang) * r * 0.6, 18 + 30 * age,
                  fill=(255, 255, 255, int(200 * (1 - age / 0.5))))
        self.counter(big, f"dough: {int(size * 100)}%", 214, 66, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "MEGA LOAF!", y=430)

    def cat(self, d, x, y, t, k, age, on_top, done, cx):
        body = (255, 160, 70, 255)
        dark = (225, 120, 40, 255)
        tail = 30 * math.sin(t * 3)
        L(d, [(x + 60, y - 30), (x + 120, y - 70 + tail), (x + 110, y - 140 + tail)], body, 22)
        E(d, x + 20, y - 70, 80, 70, fill=body)
        for j in range(3):
            A(d, x + 20, y - 70, 60 - j * 0, 30 + j * 12, 200, 250, dark, 6)
        hx, hy = x - 30, y - 150 + (6 * math.sin(t * 2.4))
        P(d, [(hx - 60, hy - 20), (hx - 46, hy - 85), (hx - 10, hy - 45)], fill=body)
        P(d, [(hx + 60, hy - 20), (hx + 46, hy - 85), (hx + 10, hy - 45)], fill=body)
        P(d, [(hx - 50, hy - 30), (hx - 44, hy - 68), (hx - 22, hy - 44)], fill=(255, 170, 190, 255))
        P(d, [(hx + 50, hy - 30), (hx + 44, hy - 68), (hx + 22, hy - 44)], fill=(255, 170, 190, 255))
        E(d, hx, hy, 70, 58, fill=body)
        for sx in (-1, 1):
            for j in (-1, 1):
                L(d, [(hx + sx * 40, hy + 14 + j * 6), (hx + sx * 90, hy + 8 + j * 14)], (90, 60, 40, 200), 3)
        face(d, hx, hy, 0.95, (-0.8, 0.6), blinking(t, self.blinks), "happy" if not done else "sleep")
        P(d, [(hx - 8, hy + 6), (hx + 8, hy + 6), (hx, hy + 14)], fill=(255, 120, 150, 255))
        if done:
            for j in range(3):
                ph = ((t - self.t_end) * 0.8 + j / 3) % 1
                self.text_z(d, hx + 60 + 40 * ph, hy - 80 - 80 * ph, 1 - ph)
            return
        # two front paws take turns pressing into the dough
        for side in (0, 1):
            press = 0.0
            if k:
                mine = (k - 1) % 2 == side
                press = max(0.0, 1 - age / 0.22) if mine else 0.0
            nxt = k < self.n and k % 2 == side
            if nxt:
                tc = self.times[k]
                press = max(press, 0.4 * max(0.0, 1 - abs(t - tc + 0.12) / 0.12))
            lift = 40 * (1 - press)
            pxp = x - 90 - side * 70
            pyp = y - 20 - lift + (10 if on_top else 0) + 14 * press
            L(d, [(x - 10 - side * 20, y - 70), (pxp, pyp)], body, 32)
            E(d, pxp, pyp, 24, 18, fill=body)
            for j in (-1, 0, 1):
                E(d, pxp + j * 10, pyp + 12, 5, fill=(255, 190, 200, 255))

    def text_z(self, d, x, y, a):
        a = int(255 * max(0.0, a))
        L(d, [(x, y), (x + 22, y), (x, y + 22), (x + 22, y + 22)], (80, 80, 120, a), 5)


# ------------------------------------------------------------------------------------------------ goldfish gym
class Goldfish(Toon):
    """A goldfish in a sweatband bench-presses a barbell straight through the walls of its bowl. Rep after rep, more
    plates go on; the last rep is a new world record."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, min(56, int(self.t_end / 1.15)))
        self.plan(n, 1.5, 0.35)
        self.plate_cols = [_hsv(rng.choice([0.0, 0.58, 0.12, 0.33, 0.8]), 0.7, 0.95) for _ in range(12)]
        self._bg = gradient(self.w, self.h, [(0, (70, 80, 110)), (1, (50, 55, 80))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        RR(bd, 800, 260, 1050, 500, 10, fill=(240, 235, 220, 255))                  # motivational poster
        RR(bd, 815, 275, 1035, 400, 6, fill=(255, 150, 60, 255))
        RR(bd, 0, 760, self.w, self.h, 0, fill=(40, 40, 52, 255))
        for x in range(0, self.w, 90):
            L(bd, [(x, 760), (x - 40, 880)], (60, 60, 75, 255), 3)
        self.cx, self.cy = 400, 560

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        done = self.ended(t)
        self.text(big, 925, 435, "NO KRILL", 32, (40, 40, 60))
        self.text(big, 925, 470, "NO THRILL", 24, (40, 40, 60))
        fx_ = 935 + 14 * math.sin(t * 3)
        E(d, fx_, 338, 44, 28, fill=(255, 230, 120, 255))
        P(d, [(fx_ - 40, 338), (fx_ - 72, 316), (fx_ - 72, 360)], fill=(255, 230, 120, 255))
        cx, cy = self.cx, self.cy
        # bench + bowl
        RR(d, cx - 170, 700, cx + 170, 730, 10, fill=(30, 30, 40, 255))
        for sx in (-130, 130):
            RR(d, cx + sx - 12, 720, cx + sx + 12, 770, 4, fill=(30, 30, 40, 255))
        # rep motion: bar rises to the top at each hit, sinks between
        nxt = self.times[k] if k < self.n else self.t_end
        prev = self.times[k - 1] if k else 0.0
        u = (t - prev) / max(0.05, nxt - prev)
        h = 1 - math.sin(math.pi * min(1.0, u)) * 0.85 if not done else 1.0
        h = 0.15 + 0.85 * (1 - (min(1.0, u) * 2 - 1) ** 2) * 0 + (1 - math.sin(math.pi * min(1.0, u))) * 0.85
        if done:
            h = 1.0
        slosh = 10 * math.sin(t * 5) + (14 * max(0.0, 1 - age / 0.4) * math.sin(age * 30) if k else 0)
        E(d, cx, cy, 200, 190, fill=(170, 220, 255, 90), outline=(220, 245, 255, 220), width=7)
        P(d, [(cx - 196, cy - 40 + slosh), (cx + 196, cy - 40 - slosh), (cx + 150, cy + 140), (cx - 150, cy + 140)],
          fill=(90, 170, 240, 120))
        d.chord([(cx - 190) * S, (cy - 180) * S, (cx + 190) * S, (cy + 186) * S], 20, 160, fill=(90, 170, 240, 120))
        for i in range(6):                                           # bubbles
            ph = (t * 0.5 + i / 6) % 1
            E(d, cx - 120 + i * 45, cy + 150 - 220 * ph, 6 + 4 * (i % 2), outline=(255, 255, 255, int(220 * (1 - ph))), width=3)
        # fish (strains as the plates pile up)
        strain = min(1.0, k / self.n)
        fy = cy + 30
        P(d, [(cx - 100, fy), (cx - 160, fy - 50 - 10 * math.sin(t * 8)), (cx - 160, fy + 50 + 10 * math.sin(t * 8))],
          fill=(255, 140, 40, 255))
        E(d, cx, fy, 110, 78, fill=(255, 150, 50, 255))
        E(d, cx + 10, fy + 20, 70, 40, fill=(255, 185, 90, 255))
        RR(d, cx - 30, fy - 78, cx + 110, fy - 58, 10, fill=(255, 255, 255, 255))   # sweatband
        RR(d, cx - 30, fy - 72, cx + 110, fy - 64, 4, fill=(230, 50, 70, 255))
        mood = "star" if done else ("grin" if age < 0.3 and k else ("flat" if strain > 0.6 else "smile"))
        face(d, cx + 40, fy - 18, 0.95, (0.3, -0.8), blinking(t, self.blinks), mood)
        if strain > 0.5 and not done:
            E(d, cx + 100, fy - 50, 7, 10, fill=(160, 220, 255, 255))         # sweat drop
        # barbell through the bowl
        by = fy - 110 - 120 * h
        plates = 1 + min(11, k // 4)
        L(d, [(cx - 330, by), (cx + 330, by)], (200, 205, 215, 255), 12)
        bend = 6 * strain
        for side in (-1, 1):
            for p in range(min(plates, 6)):
                x = cx + side * (250 + p * 18)
                RR(d, x - 9, by - 70 + p * 4 + bend, x + 9, by + 70 - p * 4 + bend, 6, fill=self.plate_cols[p] + (255,))
        # fins hold the bar
        for sx in (-1, 1):
            L(d, [(cx + sx * 40, fy - 40), (cx + sx * 90, by + 10)], (255, 130, 40, 255), 26)
        if k and age < 0.5:
            self.float_text(big, cx + 250, by - 80, "REP!", age, 0.5, 44, (255, 220, 90), (90, 40, 10))
        kg = 20 + plates * 20 * 2
        self.counter(big, f"reps: {k}  ({kg}kg)", 214, 60, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "NEW RECORD!", y=430)


# ------------------------------------------------------------------------------------------------ banana surf
class BananaSurf(Toon):
    """A banana in sunglasses surfs the milk in a giant cereal bowl on a cornflake, launching through floating cereal
    loops. On the last word it rides the biggest wave and wins the crown."""

    SPEED = 360.0
    X = 360

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(26, min(48, int(0.55 * (self.t_end - 1.6) / 0.72)))
        self.plan(n, 1.6, 0.45)
        self.jump = min(0.6, 0.8 * min(b - a for a, b in zip([0.0] + self.times, self.times)))
        self.ox = [self.X + self.SPEED * tc for tc in self.times]
        self.lcol = [_hsv(rng.choice([0.0, 0.08, 0.15, 0.33, 0.58, 0.8]), 0.65, 1.0) for _ in range(n)]
        self.hh = [rng.uniform(140, 210) for _ in range(n)]
        self.spin = [rng.random() < 0.35 for _ in range(n)]
        self.float_bits = [(rng.uniform(0, 3000), rng.uniform(0, 1), _hsv(rng.random(), 0.6, 1.0)) for _ in range(26)]
        self._bg = gradient(self.w, self.h, [(0, (255, 210, 225)), (0.6, (255, 236, 210)), (1, (255, 245, 230))])

    def milk(self, x, w0, t):
        return 640 + 22 * math.sin((x + w0) / 120 + t * 2) + 12 * math.sin((x + w0) / 47 - t * 3)

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        done = self.ended(t)
        w0 = self.SPEED * t if not done else self.SPEED * self.t_end + self.SPEED * (min(t - self.t_end, 0.8) - min(t - self.t_end, 0.8) ** 2 / 1.6)
        # giant spoon + cereal box in the background
        sx = (900 - w0 * 0.15) % 1600 - 200
        RR(d, sx, 220, sx + 230, 560, 16, fill=(255, 120, 80, 255))
        RR(d, sx + 20, 250, sx + 210, 340, 12, fill=(255, 220, 90, 255))
        self.text(big, sx + 115, 296, "LOOPS", 40, (220, 60, 50))
        for i in range(3):
            E(d, sx + 60 + i * 55, 430, 22, outline=self.lcol[i % len(self.lcol)] + (255,), width=10)
        # bowl rim (the far edge)
        E(d, 540, 620, 760, 110, fill=(255, 255, 255, 255))
        # milk
        pts = [(0, self.h)] + [(x, self.milk(x, w0, t)) for x in range(0, 1100, 20)] + [(self.w, self.h)]
        P(d, pts, fill=(250, 250, 255, 255))
        L(d, [(x, self.milk(x, w0, t)) for x in range(0, 1100, 20)], (215, 225, 245, 255), 6)
        for fx, fv, col in self.float_bits:                         # cereal floating in the milk
            x = (fx - w0) % 3000 - 200
            if -40 < x < 1120:
                y = self.milk(x, w0, t) + 30 + 140 * fv
                E(d, x, y, 22, 14, outline=col + (255,), width=8)
        # bowl front lip
        P(d, [(0, 790), (1080, 790), (1080, self.h), (0, self.h)], fill=(120, 190, 240, 255))
        L(d, [(0, 790), (1080, 790)], (170, 220, 255, 255), 10)
        # loops to jump through
        for i, ox in enumerate(self.ox):
            x = ox - w0
            if not -120 < x < 1200:
                continue
            tc = self.times[i]
            yy = self.milk(self.X, w0, tc) - self.hh[i]
            passed = t >= tc
            col = self.lcol[i] if not passed else _mix(self.lcol[i], (255, 255, 255), 0.4)
            if passed and t - tc < 0.4:
                sparkle(d, x, yy, t - tc, 0.4, (255, 220, 120), 10, 80)
            E(d, x, yy, 50, 66, outline=col + (255,), width=18)
            E(d, x - 10, yy - 40, 8, 5, fill=(255, 255, 255, 180))
        # banana on a cornflake board
        gy = self.milk(self.X, w0, t)
        y_off, rot = 0.0, 0.0
        for i in (k - 1, min(k, self.n - 1)):
            if i < 0:
                continue
            u = (t - (self.times[i] - self.jump / 2)) / self.jump
            if 0 <= u <= 1:
                y_off = -(self.hh[i] + 20) * 4 * u * (1 - u)
                if self.spin[i]:
                    rot = 360 * _smooth(u)
        if done:
            y_off = -hop((t - self.t_end) % 0.6, 40, 0.6)
        im, sd = self.sprite(260, 300)
        c = (130, 200)
        P(sd, [(c[0] - 110, c[1] + 56), (c[0] + 120, c[1] + 50), (c[0] + 100, c[1] + 76), (c[0] - 100, c[1] + 80)],
          fill=(240, 180, 70, 255))
        L(sd, [(c[0] - 90, c[1] + 64), (c[0] + 90, c[1] + 62)], (210, 140, 40, 255), 4)
        A(sd, c[0] + 60, c[1] - 10, 110, 150, 120, 240, (255, 225, 60, 255), 52)
        A(sd, c[0] + 60, c[1] - 10, 86, 128, 125, 235, (255, 240, 130, 255), 10)
        E(sd, c[0] - 18, c[1] - 150, 9, 14, fill=(110, 80, 30, 255))
        face(sd, c[0] - 40, c[1] - 30, 0.7, (1, 0), blinking(t, self.blinks), "grin" if y_off < -30 or done else "happy",
             blush=True)
        shades(sd, c[0] - 40, c[1] - 38, 0.7)
        if done:
            crown(sd, c[0] - 30, c[1] - 120, 0.9)
        tilt = math.degrees(math.atan((self.milk(self.X + 10, w0, t) - self.milk(self.X - 10, w0, t)) / 20))
        im = im.rotate(-tilt - rot, resample=3, expand=False)
        self.paste(big, im, self.X, gy - 120 + y_off)
        d = ImageDraw.Draw(big, "RGBA")
        for j in range(6):                                          # milk spray behind
            ph = (t * 3 + j / 6) % 1
            E(d, self.X - 120 - 90 * ph, gy - 10 - 50 * math.sin(math.pi * ph), 10 * (1 - ph) + 4,
              fill=(255, 255, 255, int(230 * (1 - ph))))
        if k and age < 0.5:
            self.float_text(big, self.X + 70, gy - 300, "+1", age, 0.5, 44, (255, 255, 255), (200, 80, 120))
        self.counter(big, f"loops: {k}", 214, 66, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "CEREAL KING!", y=430)


# ------------------------------------------------------------------------------------------------ dog balloon chaos
class DogPop(Toon):
    """Kieron 2026-11-28: a dog blows up a balloon until it bursts and shreds go everywhere; more dogs run in and blow
    up balloons, those burst, more dogs come... until the whole field is popping. On the last word every dog blows
    into one giant balloon and it goes off."""

    WAVES = [1, 2, 4, 7, 11, 16]

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = sum(self.WAVES) + 1
        self.plan(n, 4.0, 0.25)
        # pop i belongs to dog d in wave w; dogs stay once they arrive and grab a new balloon every wave
        self.spots = []
        for _ in range(self.WAVES[-1]):
            for _try in range(300):
                x, y = rng.uniform(100, 980), rng.uniform(480, 830)
                if all((x - a) ** 2 + ((y - b) * 1.6) ** 2 > 135 ** 2 for a, b in self.spots):
                    break
            self.spots.append((x, y))
        self.spots[0] = (540, 760)
        self.spots.sort(key=lambda p: abs(p[0] - 540) + abs(p[1] - 760) * 0.5)
        self.pops = []                    # (time, dog, wave)
        i = 0
        self.wave_start = []
        for w, cnt in enumerate(self.WAVES):
            order = list(range(cnt))
            rng.shuffle(order)
            self.wave_start.append(self.times[i - 1] if i else 0.0)
            for dg in order:
                self.pops.append((self.times[i], dg, w))
                i += 1
        self.final = self.times[-1]
        self.arrive = {}
        for w, cnt in enumerate(self.WAVES):
            for dg in range(self.WAVES[w - 1] if w else 0, cnt):
                self.arrive[dg] = self.wave_start[w]
        self.bcol = [_hsv(rng.random(), 0.7, 1.0) for _ in range(n)]
        self.dcol = [rng.choice([(200, 130, 70), (240, 220, 190), (120, 85, 60), (230, 180, 110), (90, 80, 80)])
                     for _ in range(self.WAVES[-1])]
        self.face_dir = [1 if x < 540 else -1 for x, _ in self.spots]
        self.shreds = []                  # (pop time, x, y, vx, vy, col, rot)
        for pi, (tp, dg, w) in enumerate(self.pops):
            bx, by = self.balloon_xy(dg, 70)
            for _ in range(9):
                ang = rng.uniform(0, 2 * math.pi)
                sp = rng.uniform(200, 520)
                self.shreds.append((tp, bx, by, math.cos(ang) * sp, math.sin(ang) * sp - 250, self.bcol[pi],
                                    rng.uniform(0, 6), rng.uniform(self.spots[dg][1] - 20, min(860, self.spots[dg][1] + 60))))
        self._bg = gradient(self.w, self.h, [(0, (150, 210, 255)), (0.45, (200, 235, 255)), (0.46, (140, 210, 110)),
                                             (1, (100, 180, 90))])
        bd = ImageDraw.Draw(self._bg, "RGBA")
        for _ in range(120):
            x, y = rng.uniform(0, 1080), rng.uniform(420, 880)
            L(bd, [(x, y), (x + 3, y - 9)], (70, 140, 60, 150), 3)
        self.clouds = [(rng.uniform(0, 1080), rng.uniform(250, 330), rng.uniform(0.5, 0.8)) for _ in range(4)]

    def scale(self, dg):
        return 0.8 + 0.65 * (self.spots[dg][1] - 480) / 350

    def balloon_xy(self, dg, r):
        x, y = self.spots[dg]
        s = self.scale(dg)
        f = self.face_dir[dg]
        return x + 62 * s * f, y - 70 * s - r * 0.9

    def current(self, dg, t):
        """(pop time, pop index, inflate start) of the balloon dog dg is blowing at time t, or None."""
        best = None
        for pi, (tp, d_, w) in enumerate(self.pops):
            if d_ != dg or tp <= t - 0.0:
                continue
            start = max(self.wave_start[w], self.arrive.get(dg, 0) + 0.6)
            if t >= start - 0.01:
                best = (tp, pi, start)
            break
        return best

    def last_pop(self, dg, t):
        lp = None
        for tp, d_, w in self.pops:
            if d_ == dg and tp <= t:
                lp = tp
        return lp

    def frame(self, t):
        big, d = self.canvas()
        k = self.k(t)
        age = self.age(t)
        done = self.ended(t)
        for cx, cy, cs in self.clouds:
            cloud(d, (cx + t * 8) % 1300 - 100, cy, cs, 230)
        # shreds already on the ground, and ones still flying
        for tp, x0, y0, vx, vy, col, rot, ground in self.shreds:
            a = t - tp
            if a < 0:
                continue
            x, y = x0 + vx * a, y0 + vy * a + 900 * a * a
            if y >= ground:
                # where it landed (solve for the landing time once)
                ta = (-vy + math.sqrt(max(0.0, vy * vy + 3600 * (ground - y0)))) / 1800
                x, y, spin = x0 + vx * ta, ground, rot
            else:
                spin = rot + a * 12
            c, s_ = math.cos(spin), math.sin(spin)
            L(d, [(x - 12 * c, y - 12 * s_), (x, y + 4), (x + 12 * c, y + 12 * s_)], col + (255,), 7)
        # the giant final balloon: every dog blows into it during the last stretch
        if t >= self.wave_start[-1]:
            t0 = self.wave_start[-1]
            u = min(1.0, (t - t0) / max(0.3, self.final - t0))
            if not done:
                r = 40 + 230 * u ** 1.6 + 6 * math.sin(t * 20) * u
                E(d, 540, 520 - r * 0.5, r, r * 1.1, fill=(255, 60, 90, 255))
                E(d, 540 - r * 0.35, 520 - r * 0.95, r * 0.18, r * 0.28, fill=(255, 255, 255, 140))
                face(d, 540, 520 - r * 0.45, 0.4 + 2.2 * u, (0, 0), False, "wow" if u > 0.7 else "o")
            else:
                a = t - self.t_end
                for j in range(60):
                    ang = j * 0.37
                    sp = 300 + (j * 53) % 500
                    x, y = 540 + math.cos(ang) * sp * a, 420 + math.sin(ang) * sp * a + 600 * a * a
                    L(d, [(x - 14, y), (x, y + 6), (x + 14, y)], _hsv(j * 0.13, 0.7, 1.0) + (255,), 8)
        # dogs (back to front)
        here = [dg for dg in range(self.WAVES[-1]) if t >= self.arrive.get(dg, 99)]
        for dg in sorted(here, key=lambda q: self.spots[q][1]):
            x, y = self.spots[dg]
            s = self.scale(dg)
            f = self.face_dir[dg]
            arr = t - self.arrive[dg]
            if arr < 0.6 and dg:                                   # runs in from the side
                u = _smooth(arr / 0.6)
                x = _lerp(-80 if x < 540 else 1160, x, u)
                y -= abs(math.sin(arr * 14)) * 20
            cur = self.current(dg, t) if not done else None
            lp = self.last_pop(dg, t)
            since = t - lp if lp is not None else 99
            blowing = cur is not None and t >= cur[2]
            r = 0.0
            if blowing:
                tp, pi, start = cur
                u = min(1.0, (t - start) / max(0.3, tp - start))
                puff = 0.5 + 0.5 * math.sin(t * 14 + dg)
                r = (14 + 80 * u ** 0.8 + 4 * puff) * s
            self.dog(d, x, y, s, f, t, dg, blowing, since)
            if blowing and r > 0:
                bx, by = x + 62 * s * f, y - 70 * s - r * 0.9
                tp, pi, start = cur
                col = self.bcol[pi]
                wob = 1 + 0.04 * math.sin(t * 30) * u
                E(d, bx, by, r * wob, r * 1.12, fill=col + (255,))
                E(d, bx - r * 0.35, by - r * 0.45, r * 0.2, r * 0.3, fill=(255, 255, 255, 150))
                P(d, [(bx - 7 * s, by + r * 1.1), (bx + 7 * s, by + r * 1.1), (bx, by + r * 1.1 + 9 * s)], fill=col + (255,))
            if 0 <= since < 0.35:                                  # the burst
                bx, by = x + 62 * s * f, y - 70 * s - 70 * s
                q = since / 0.35
                for j in range(10):
                    ang = j * math.pi / 5 + 0.3
                    r0, r1 = (20 + 90 * q) * s, (40 + 130 * q) * s
                    L(d, [(bx + math.cos(ang) * r0, by + math.sin(ang) * r0), (bx + math.cos(ang) * r1, by + math.sin(ang) * r1)],
                      (255, 255, 255, int(255 * (1 - q))), 6 * s)
                self.text(big, bx, by, "POP!", int(46 * s + 10), (255, 255, 255), int(255 * (1 - q * q)), 4, (220, 40, 80))
        self.counter(big, f"pops: {k}", 214, 66, bump=max(0.0, 1 - age / 0.2) if k else 0)
        return self.done(big, t, "KABOOM!", y=430)

    def dog(self, d, x, y, s, f, t, dg, blowing, since):
        body = self.dcol[dg] + (255,)
        dark = _mix(self.dcol[dg], (40, 25, 20), 0.45) + (255,)
        E(d, x, y + 30 * s, 50 * s, 10 * s, fill=(0, 0, 0, 45))
        jump = -hop(since, 40 * s, 0.4) if since < 0.4 else 0
        y += jump
        E(d, x - 10 * s * f, y, 40 * s, 30 * s, fill=body)                  # sitting body
        for lx in (-26, 6):
            RR(d, x + (lx - 6) * s * f - 8 * s, y + 6 * s, x + (lx - 6) * s * f + 8 * s, y + 32 * s, 7 * s, fill=dark)
        tail = math.sin(t * (18 if since < 2 else 8) + dg) * 18 * s
        L(d, [(x - 46 * s * f, y + 4 * s), (x - 68 * s * f, y - 18 * s + tail)], body, 9 * s)
        hx, hy = x + 26 * s * f, y - 36 * s
        E(d, hx, hy, 30 * s, 27 * s, fill=body)
        E(d, hx - 18 * s * f, hy - 4 * s, 10 * s, 22 * s, fill=dark)           # floppy ear
        if since < 0.5:                                                        # ears blown back by the bang
            E(d, hx - 30 * s * f, hy - 16 * s, 18 * s, 8 * s, fill=dark)
        cheek = 1.0 + (0.25 * (0.5 + 0.5 * math.sin(t * 14 + dg)) if blowing else 0)
        E(d, hx + 18 * s * f, hy + 8 * s, 15 * s * cheek, 12 * s * cheek, fill=_mix(self.dcol[dg], (255, 255, 255), 0.35) + (255,))
        E(d, hx + 30 * s * f, hy + 3 * s, 5 * s, fill=(30, 25, 30, 255))     # nose
        mood = "wow" if since < 0.6 else ("flat" if blowing else "happy")
        for ex in (-6, 8):
            px = hx + ex * s * f
            if mood == "wow":
                E(d, px, hy - 8 * s, 6 * s, 7 * s, fill=(255, 255, 255, 255), outline=(30, 25, 30, 255), width=2 * s)
                E(d, px, hy - 8 * s, 2.5 * s, fill=(30, 25, 30, 255))
            elif mood == "flat":
                L(d, [(px - 4 * s, hy - 8 * s), (px + 4 * s, hy - 10 * s)], (30, 25, 30, 255), 3 * s)
            else:
                A(d, px, hy - 6 * s, 4.5 * s, 4 * s, 200, 340, (30, 25, 30, 255), 3 * s)
        if since < 1.2:                                                        # dizzy stars after a bang
            for j in range(3):
                ang = t * 6 + j * 2.1
                star(d, hx + math.cos(ang) * 26 * s, hy - 34 * s + math.sin(ang) * 8 * s, 6 * s, (255, 220, 60, 255), t)
