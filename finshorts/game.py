"""Bottom-half "satisfying games" for the split-screen experiment (Kieron, 2026-11-25).

Four original games drawn entirely in code, rotated video to video (Kieron: "switch the games each video"), each
planned backwards from the video's length so its goal is reached on the last word:
- snake: a neon snake fills a maze-shaped board, eating coins (details below)
- stack: blocks slide in and stop on a rising tower, overhangs sliced off, the last floor tops it out
- drop:  balls bounce down a peg board into bins and build a perfect bell curve; the last ball fills it
- maze:  a maze carves itself out, then a gold line races from the entrance to the exit

Every game exposes .t_end (goal moment), .events (times of small hits, for the sound track) and frame(t).

snake: a neon snake winds through a maze-shaped route,
eating gold coins, until it fills the whole board. The route and the coin rhythm are planned backwards from the
video's length, so the last coin is eaten and the board hits 100% on the final word of the narration.

How it guarantees the ending:
- The route is a random Hamiltonian cycle (a loop through every cell exactly once), built by walking around
  a random spanning tree on a half-size grid. A snake that only ever follows that loop can never trap itself,
  and every free cell is always somewhere ahead of its head.
- So a coin can be dropped any number of cells ahead (1 .. free cells). We choose those gaps so that they sum
  to exactly (step rate x seconds until the end). Early coins are far apart, late ones come fast as the board
  closes up, which is the satisfying bit.

Nothing here is copied from an existing game: no characters, art or levels. Snake-style movement is a
generic mechanic."""
import colorsys
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BG = (9, 12, 26)
GRID_DOT = (30, 38, 66)
GOLD = (255, 196, 0)


def hamiltonian_cycle(cols, rows, rng):
    """Random loop through every cell of a cols x rows grid (both even). Returns [(x, y), ...] in order."""
    hc, hr = cols // 2, rows // 2
    # random spanning tree on the half grid (randomised Prim: branchy, organic, no long corridors)
    seen = {(0, 0)}
    frontier = [((0, 0), n) for n in ((1, 0), (0, 1)) if n[0] < hc and n[1] < hr]
    tree = set()
    while frontier:
        a, b = frontier.pop(rng.randrange(len(frontier)))
        if b in seen:
            continue
        seen.add(b)
        tree.add((min(a, b), max(a, b)))
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (b[0] + d[0], b[1] + d[1])
            if 0 <= n[0] < hc and 0 <= n[1] < hr and n not in seen:
                frontier.append((b, n))
    # each half-grid node is a 2x2 block of cells joined round its edge; a tree edge opens the shared side
    adj = {(x, y): set() for x in range(cols) for y in range(rows)}

    def link(p, q):
        adj[p].add(q)
        adj[q].add(p)

    def unlink(p, q):
        adj[p].discard(q)
        adj[q].discard(p)

    for bx in range(hc):
        for by in range(hr):
            x, y = 2 * bx, 2 * by
            tl, tr, bl, br = (x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)
            link(tl, tr), link(bl, br), link(tl, bl), link(tr, br)
    for (a, b) in tree:
        (ax, ay), (bx, by) = a, b
        x, y = 2 * ax, 2 * ay
        if bx == ax + 1:   # right neighbour
            unlink((x + 1, y), (x + 1, y + 1)), unlink((x + 2, y), (x + 2, y + 1))
            link((x + 1, y), (x + 2, y)), link((x + 1, y + 1), (x + 2, y + 1))
        else:              # neighbour below
            unlink((x, y + 1), (x + 1, y + 1)), unlink((x, y + 2), (x + 1, y + 2))
            link((x, y + 1), (x, y + 2)), link((x + 1, y + 1), (x + 1, y + 2))
    order, prev, cur = [(0, 0)], None, (0, 0)
    while True:
        nxt = next(n for n in adj[cur] if n != prev)
        if nxt == (0, 0):
            break
        order.append(nxt)
        prev, cur = cur, nxt
    assert len(order) == cols * rows, "route must visit every cell"
    return order


def plan_gaps(n_coins, total, caps, rng):
    """Integer gaps (cells between coins), each 1..cap, summing to exactly `total`; far apart early, quick late."""
    w = [max(1.0, c) ** 0.55 * rng.uniform(0.75, 1.25) for c in caps]
    k = total / sum(w)
    for _ in range(60):
        g = [min(c, max(1.0, x * k)) for x, c in zip(w, caps)]
        s = sum(g)
        if abs(s - total) < 0.5:
            break
        k *= total / s
    g = [max(1, min(c, int(round(x)))) for x, c in zip(g, caps)]
    diff = total - sum(g)
    idx = list(range(n_coins))
    while diff:
        rng.shuffle(idx)
        moved = False
        for i in idx:
            if diff > 0 and g[i] < caps[i]:
                g[i] += 1
                diff -= 1
                moved = True
            elif diff < 0 and g[i] > 1:
                g[i] -= 1
                diff += 1
                moved = True
            if not diff:
                break
        if not moved:
            break
    return g


class FillSnake:
    """Call frame(t) for an RGBA image of the game panel at time t (seconds)."""

    def __init__(self, dur, seed, size=(1080, 880), cell=42, cols=24, rows=16, top=150, grow=3, rate=12.0,
                 font_path=None, end_hold=0.9):
        self.w, self.h = size
        self.cell, self.cols, self.rows = cell, cols, rows
        self.ox = (self.w - cols * cell) // 2
        self.oy = top
        rng = random.Random(seed)
        self.route = hamiltonian_cycle(cols, rows, rng)
        self.n = n = cols * rows
        # rotate the loop so the snake starts somewhere different each video
        k = rng.randrange(n)
        self.route = self.route[k:] + self.route[:k]
        self.l0 = 3
        self.t_end = max(10.0, dur - end_hold)          # the last coin lands here; then a short celebration
        self.dur = dur
        # coins: each adds `grow` cells; the last one tops the snake up to exactly n
        grows = []
        length = self.l0
        while length < n:
            gr = min(grow, n - length)
            grows.append(gr)
            length += gr
        caps, length = [], self.l0
        for gr in grows:
            caps.append(n - length)          # coin must land in the free stretch ahead of the head
            length += gr
        total = int(round(rate * self.t_end))
        total = max(len(grows), min(sum(caps), total))
        gaps = plan_gaps(len(grows), total, caps, rng)
        self.rate = sum(gaps) / self.t_end
        # eat events: (head index along the route, time, length before, growth)
        self.eats, pos, length = [], self.l0 - 1, self.l0
        for g, gr in zip(gaps, grows):
            pos += g
            self.eats.append((pos, pos - (self.l0 - 1), length, gr))
            length += gr
        self.eat_times = [steps / self.rate for _, steps, _, _ in self.eats]
        self.events = self.eat_times
        self.hue0 = rng.random()
        self.font_path = font_path
        self._bg = self._board()
        self._fonts = {}
        self.particles_seed = seed

    # ---------- drawing ----------
    def _font(self, size):
        if size not in self._fonts:
            try:
                self._fonts[size] = ImageFont.truetype(str(self.font_path), size)
            except Exception:
                self._fonts[size] = ImageFont.load_default()
        return self._fonts[size]

    def _board(self):
        im = Image.new("RGBA", (self.w, self.h), BG + (255,))
        d = ImageDraw.Draw(im)
        # soft top edge so the photo half melts into the game half
        for i in range(40):
            d.line([(0, i), (self.w, i)], fill=(0, 0, 0, int(160 * (1 - i / 40))))
        c, ox, oy = self.cell, self.ox, self.oy
        d.rounded_rectangle([ox - 10, oy - 10, ox + self.cols * c + 10, oy + self.rows * c + 10], 22,
                            outline=(46, 58, 104), width=3)
        for x in range(self.cols):
            for y in range(self.rows):
                cx, cy = ox + x * c + c // 2, oy + y * c + c // 2
                d.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=GRID_DOT)
        return im

    def _xy(self, idx):
        """Pixel centre of a (possibly fractional) position along the route."""
        i = math.floor(idx)
        f = idx - i
        a = self.route[i % self.n]
        b = self.route[(i + 1) % self.n]
        c = self.cell
        ax, ay = self.ox + a[0] * c + c / 2, self.oy + a[1] * c + c / 2
        bx, by = self.ox + b[0] * c + c / 2, self.oy + b[1] * c + c / 2
        return ax + (bx - ax) * f, ay + (by - ay) * f

    def state(self, t):
        """Head position (route index, fractional), body length, coins eaten, next coin index."""
        t = min(t, self.t_end)
        steps = self.rate * t
        head = self.l0 - 1 + steps
        eaten = 0
        length = float(self.l0)
        for pos, st, lprev, gr in self.eats:
            if steps + 1e-9 >= st:
                eaten += 1
                # growth is spread over the next `gr` steps: the tail waits while the head moves on
                length = lprev + min(gr, steps - st)
            else:
                break
        if t >= self.t_end:
            length = float(self.n)
        return head, length, eaten

    def frame(self, t):
        im = self._bg.copy()
        d = ImageDraw.Draw(im)
        c = self.cell
        head, length, eaten = self.state(t)
        done = t >= self.t_end
        fill = min(1.0, (length if not done else self.n) / self.n)
        # big faint fill % behind the board
        pct = f"{int(fill * 100)}%"
        f = self._font(260)
        txt = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        ImageDraw.Draw(txt).text((self.w // 2, self.oy + self.rows * c // 2), pct, font=f, fill=(255, 255, 255, 22),
                                 anchor="mm")
        im.alpha_composite(txt)

        # next coin (pulsing)
        if eaten < len(self.eats) and not done:
            pos = self.eats[eaten][0]
            x, y = self._xy(pos)
            r = c * 0.36 * (1 + 0.08 * math.sin(t * 9))
            d.ellipse([x - r - 6, y - r - 6, x + r + 6, y + r + 6], fill=(255, 196, 0, 50))
            d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD + (255,), outline=(255, 236, 150, 255), width=3)
            d.text((x, y + 1), "$", font=self._font(int(c * 0.5)), fill=(120, 80, 0, 255), anchor="mm")

        # snake body: thick line through cell centres, hue sweeping from tail to head
        tail = head - length + 1
        pts_idx = [tail] + [i for i in range(math.ceil(tail), math.floor(head) + 1) if i > tail] + [head]
        if pts_idx[-2] == head:
            pts_idx.pop()
        pts = [self._xy(i) for i in pts_idx]
        width = int(c * 0.74)
        nseg = max(1, len(pts) - 1)
        snake = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(snake)
        glow = Image.new("RGBA", (self.w // 3, self.h // 3), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        flash = 0.0
        if done:
            flash = max(0.0, 1 - (t - self.t_end) / 0.6)
        for j in range(nseg):
            a, b = pts[j], pts[j + 1]
            hue = (self.hue0 + 0.55 * j / max(1, self.n)) % 1.0
            sat = 0.75 * (1 - flash)
            rgb = tuple(int(255 * v) for v in colorsys.hsv_to_rgb(hue, sat, 1.0))
            d.line([a, b], fill=rgb + (255,), width=width)
            d.ellipse([b[0] - width / 2, b[1] - width / 2, b[0] + width / 2, b[1] + width / 2], fill=rgb + (255,))
            gd.line([(a[0] / 3, a[1] / 3), (b[0] / 3, b[1] / 3)], fill=rgb + (120,), width=max(2, width // 2))
        x0, y0 = pts[0]
        rgb0 = tuple(int(255 * v) for v in colorsys.hsv_to_rgb(self.hue0, 0.75 * (1 - flash), 1.0))
        d.ellipse([x0 - width / 2, y0 - width / 2, x0 + width / 2, y0 + width / 2], fill=rgb0 + (255,))
        glow = glow.filter(ImageFilter.GaussianBlur(5)).resize((self.w, self.h), Image.BILINEAR)
        out = Image.alpha_composite(im, glow)
        out.alpha_composite(snake)
        d = ImageDraw.Draw(out)

        # head: bright cap with two eyes looking where it's going
        hx, hy = self._xy(head)
        nx, ny = self._xy(head + 0.3)
        dx, dy = nx - hx, ny - hy
        norm = math.hypot(dx, dy) or 1
        dx, dy = dx / norm, dy / norm
        hr = width * 0.6
        d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(255, 255, 255, 255))
        for side in (-1, 1):
            ex, ey = hx + dx * hr * 0.35 - dy * side * hr * 0.45, hy + dy * hr * 0.35 + dx * side * hr * 0.45
            d.ellipse([ex - 4.5, ey - 4.5, ex + 4.5, ey + 4.5], fill=(15, 15, 30, 255))

        # coin bursts: gold sparks fly out for 0.45s after each bite
        for k, te in enumerate(self.eat_times[:eaten]):
            age = t - te
            if 0 <= age < 0.45:
                x, y = self._xy(self.eats[k][0])
                prng = random.Random(self.particles_seed * 1000 + k)
                for _ in range(10):
                    ang = prng.uniform(0, 2 * math.pi)
                    sp = prng.uniform(90, 230)
                    px, py = x + math.cos(ang) * sp * age, y + math.sin(ang) * sp * age
                    s = 6 * (1 - age / 0.45)
                    d.rectangle([px - s, py - s, px + s, py + s], fill=(255, 214, 80, int(255 * (1 - age / 0.45))))

        # finish: board complete, big tick + confetti
        if done:
            age = t - self.t_end
            q = min(1.0, age / 0.18)
            size = int(150 + 60 * (1 - (1 - q) ** 3))
            cx, cy = self.w // 2, self.oy + self.rows * c // 2
            d.text((cx, cy), "100%", font=self._font(size), fill=(255, 255, 255, 255), anchor="mm",
                   stroke_width=10, stroke_fill=(10, 10, 20, 255))
            prng = random.Random(self.particles_seed)
            for _ in range(70):
                ang = prng.uniform(0, 2 * math.pi)
                sp = prng.uniform(200, 700)
                px = cx + math.cos(ang) * sp * age
                py = cy + math.sin(ang) * sp * age + 500 * age * age
                col = tuple(int(255 * v) for v in colorsys.hsv_to_rgb(prng.random(), 0.7, 1.0))
                s = prng.uniform(5, 11)
                d.rectangle([px - s, py - s * 0.6, px + s, py + s * 0.6], fill=col + (255,))
        return out


# ---------- shared bits for the other games ----------
def _ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def schedule(n, t0, t_end, slow=0.45):
    """n event times from t0 to t_end, slower at the start and quicker at the end (the last one is t_end)."""
    return [t0 + (t_end - t0) * ((1 - slow) * x + slow * (1 - (1 - x) ** 2))
            for x in ((i + 1) / n for i in range(n))]


class Panel:
    """Common canvas: dark panel, faint big number behind the play area, confetti finish."""

    BOARD = (36, 150, 1044, 840)   # play area inside the 1080 x 880 panel (captions cover the top ~130px)

    def __init__(self, dur, seed, size=(1080, 880), font_path=None, end_hold=0.9):
        self.w, self.h = size
        self.dur = dur
        self.t_end = max(10.0, dur - end_hold)
        self.seed = seed
        self.rng = random.Random(seed)
        self.font_path = font_path
        self._fonts = {}
        self.events = []

    def _font(self, size):
        if size not in self._fonts:
            try:
                self._fonts[size] = ImageFont.truetype(str(self.font_path), size)
            except Exception:
                self._fonts[size] = ImageFont.load_default()
        return self._fonts[size]

    def base(self, top=(9, 12, 26), bottom=(9, 12, 26)):
        im = Image.new("RGBA", (self.w, self.h), top + (255,))
        if top != bottom:
            a = np.linspace(0, 1, self.h)[:, None, None]
            arr = (np.array(top) * (1 - a) + np.array(bottom) * a).astype(np.uint8)
            arr = np.broadcast_to(arr, (self.h, self.w, 3))
            im = Image.fromarray(np.dstack([arr, np.full((self.h, self.w), 255, np.uint8)]), "RGBA")
        d = ImageDraw.Draw(im)
        for i in range(40):
            d.line([(0, i), (self.w, i)], fill=(0, 0, 0, int(160 * (1 - i / 40))))
        return im

    def faint(self, im, txt, size=260, y=None):
        lay = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        b = self.BOARD
        ImageDraw.Draw(lay).text((self.w // 2, y or (b[1] + b[3]) // 2), txt, font=self._font(size),
                                 fill=(255, 255, 255, 22), anchor="mm")
        im.alpha_composite(lay)

    def finish(self, d, t, label="100%", y=None):
        if t < self.t_end:
            return
        age = t - self.t_end
        q = min(1.0, age / 0.18)
        size = int(130 + 60 * (1 - (1 - q) ** 3))
        b = self.BOARD
        cx, cy = self.w // 2, y or (b[1] + b[3]) // 2
        prng = random.Random(self.seed)
        for _ in range(70):
            ang = prng.uniform(0, 2 * math.pi)
            sp = prng.uniform(200, 700)
            px = cx + math.cos(ang) * sp * age
            py = cy + math.sin(ang) * sp * age + 500 * age * age
            col = tuple(int(255 * v) for v in colorsys.hsv_to_rgb(prng.random(), 0.7, 1.0))
            s = prng.uniform(5, 11)
            d.rectangle([px - s, py - s * 0.6, px + s, py + s * 0.6], fill=col + (255,))
        d.text((cx, cy), label, font=self._font(size), fill=(255, 255, 255, 255), anchor="mm",
               stroke_width=10, stroke_fill=(10, 10, 20, 255))


def _hsv(h, s=0.75, v=1.0):
    return tuple(int(255 * x) for x in colorsys.hsv_to_rgb(h % 1.0, s, v))


class Stack(Panel):
    """Blocks slide in from alternate sides and stop on the tower; the overhang is sliced off and tumbles away.
    Perfect drops flash and win a little width back. The camera climbs with the tower; the last floor tops it out."""

    BH = 34          # block height

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        n = max(30, int(round(self.t_end / 0.95)))
        self.times = schedule(n, 1.2, self.t_end)
        self.events = self.times
        self.hue0 = rng.random()
        w, x = 440.0, self.w / 2
        self.blocks = [(x, w, None)]      # (centre x, width, sliced piece (x, width, side) or None)
        self.perfect = [False]
        for k in range(1, n + 1):
            if rng.random() < 0.3 or w < 150:
                e = 0.0
            else:
                e = rng.uniform(0.05, 0.22) * w * rng.choice((-1, 1))
            nx = x + e
            if e == 0.0:
                nw = min(440.0, w + (14 if w < 440 else 0))
                piece = None
            else:
                nw = w - abs(e)
                # kept part = overlap with the floor below; the rest falls
                left, right = max(nx - w / 2, x - w / 2), min(nx + w / 2, x + w / 2)
                cut = (right + abs(e) / 2, abs(e), 1) if e > 0 else (left - abs(e) / 2, abs(e), -1)
                nx = (left + right) / 2
                piece = cut
            self.blocks.append((nx, nw, piece))
            self.perfect.append(e == 0.0)
            x, w = nx, nw
        self.n = n
        self._bg = self.base((14, 10, 40), (8, 18, 44))
        self.stars = [(rng.uniform(0, self.w), rng.uniform(0, 4000), rng.uniform(1, 2.6)) for _ in range(160)]
        self.base_y = self.BOARD[3] - 20     # screen y of the tower's foot at camera 0
        self.target_y = self.BOARD[1] + 300  # where the tower top sits once the camera starts climbing

    def _cam(self, k_landed, t):
        def cam_for(k):
            return max(0.0, (k + 1) * self.BH - (self.base_y - self.target_y))
        if k_landed == 0:
            return 0.0
        prev, new = cam_for(k_landed - 1), cam_for(k_landed)
        return prev + (new - prev) * _ease((t - self.times[k_landed - 1]) / 0.35)

    def frame(self, t):
        im = self._bg.copy()
        k = sum(1 for x in self.times if x <= t)        # floors landed
        cam = self._cam(k, t)
        d = ImageDraw.Draw(im)
        for sx, sy, r in self.stars:                    # slow parallax stars
            y = (sy + cam * 0.3) % 4000 - 3000 + self.h
            if 0 <= y < self.h:
                d.ellipse([sx - r, y - r, sx + r, y + r], fill=(200, 210, 255, 110))
        self.faint(im, f"{k}/{self.n}", 200)
        d = ImageDraw.Draw(im)
        bh = self.BH

        def ys(level):
            return self.base_y - (level + 1) * bh + cam

        def block(xc, w, level, col, yoff=0.0):
            y = ys(level) + yoff
            if y > self.h or y + bh < 0:
                return
            d.rectangle([xc - w / 2, y, xc + w / 2, y + bh - 2], fill=col + (255,))
            light = tuple(min(255, c + 60) for c in col)
            d.rectangle([xc - w / 2, y, xc + w / 2, y + 6], fill=light + (255,))

        # base platform
        y0 = ys(0) + bh
        d.rectangle([self.w / 2 - 300, y0, self.w / 2 + 300, y0 + 400], fill=(30, 36, 70, 255))
        for lvl in range(0, k + 1):
            xc, w, _ = self.blocks[lvl]
            block(xc, w, lvl, _hsv(self.hue0 + lvl * 0.025))
        # perfect-drop flash ring + falling sliced pieces (0.9s)
        for lvl in range(max(1, k - 3), k + 1):
            age = t - self.times[lvl - 1]
            xc, w, piece = self.blocks[lvl]
            if self.perfect[lvl] and 0 <= age < 0.35:
                a = int(255 * (1 - age / 0.35))
                g = 10 + age * 60
                y = ys(lvl)
                d.rectangle([xc - w / 2 - g, y - g, xc + w / 2 + g, y + bh + g], outline=(255, 255, 255, a), width=4)
            if piece and 0 <= age < 0.9:
                px, pw, side = piece
                drop = 900 * age * age
                ang = side * age * 140
                col = _hsv(self.hue0 + lvl * 0.025, 0.6, 0.85)
                cx, cy = px + side * 60 * age, ys(lvl) + bh / 2 + drop
                c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                pts = [(cx + dx * c - dy * s_, cy + dx * s_ + dy * c)
                       for dx, dy in ((-pw / 2, -bh / 2), (pw / 2, -bh / 2), (pw / 2, bh / 2), (-pw / 2, bh / 2))]
                d.polygon(pts, fill=col + (int(255 * (1 - age / 0.9)),))
        # the moving block, sliding in from alternate sides until it stops
        if k < self.n:
            lvl = k + 1
            t0 = self.times[k - 1] if k else 0.0
            u = (t - t0) / (self.times[k] - t0)
            xc, w, piece = self.blocks[lvl]
            # where it stops (before slicing) = kept centre shifted by half the sliced piece
            stop = xc + (piece[2] * piece[1] / 2 if piece else 0.0)
            full_w = w + (piece[1] if piece else 0.0)
            side = -1 if lvl % 2 else 1
            x = stop + side * 720 * (1 - u)
            block(x, full_w, lvl, _hsv(self.hue0 + lvl * 0.025))
        else:
            xc, w, _ = self.blocks[self.n]
            y = ys(self.n)
            age = t - self.t_end
            r = 26 * _ease(age / 0.3)
            d.regular_polygon((xc, y - 34, r), 5, rotation=-90 + age * 40, fill=(255, 210, 60, 255))
        self.finish(d, t, "TOP!", y=self.BOARD[1] + 200)
        return im


class BallDrop(Panel):
    """Balls bounce down a triangle of pegs into bins. The bins are planned to end as a perfect bell curve
    (a dashed outline shows the target from the start); the last ball lands as the narration ends."""

    R = 8            # peg rows -> R + 1 bins
    S = 104          # horizontal peg spacing = bin width
    V = 36           # vertical row spacing
    BR = 11          # ball radius
    PER_ROW = 4

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        R = self.R
        m = 180
        pmf = [math.comb(R, i) / 2 ** R for i in range(R + 1)]
        counts = [int(round(p * m)) for p in pmf]
        counts[R // 2] += m - sum(counts)
        bins = [b for b, c in enumerate(counts) for _ in range(c)]
        rng.shuffle(bins)
        self.counts, self.m = counts, m
        self.cx = self.w / 2
        self.peg_y0 = 215
        self.spawn_y = 165
        self.bin_top = self.peg_y0 + (R - 1) * self.V + 40
        self.floor = self.BOARD[3] - 6
        d = 2 * self.BR + 2
        self.hop, self.drop0, self.g = 0.14, 0.18, 2600.0
        lands = schedule(m, 2.2, self.t_end, 0.5)
        filled = [0] * (R + 1)
        self.balls = []
        for i, b in enumerate(bins):
            n = filled[b]
            filled[b] += 1
            rights = [1] * b + [0] * (R - b)
            rng.shuffle(rights)
            col, row = n % self.PER_ROW, n // self.PER_ROW
            bx = self._binx(b) + (col - (self.PER_ROW - 1) / 2) * d
            by = self.floor - self.BR - row * d
            y_last = self.peg_y0 + (R - 1) * self.V - self.BR - 5
            fall = math.sqrt(2 * max(1.0, by - y_last) / self.g)
            flight = self.drop0 + (R - 1) * self.hop + fall
            self.balls.append({"rights": rights, "x": bx, "y": by, "land": lands[i], "start": lands[i] - flight,
                               "fall": fall, "hue": i / m})
        self.events = lands
        self.hue0 = rng.random()
        self._bg = self._board()

    def _binx(self, b):
        return self.cx + (b - self.R / 2) * self.S

    def _peg(self, r, j):
        return self.cx + (j - r / 2) * self.S, self.peg_y0 + r * self.V

    def _board(self):
        im = self.base()
        d = ImageDraw.Draw(im)
        for r in range(self.R):
            for j in range(r + 1):
                x, y = self._peg(r, j)
                d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(150, 165, 220, 255))
        for b in range(self.R + 2):
            x = self.cx + (b - self.R / 2 - 0.5) * self.S
            d.line([(x, self.bin_top), (x, self.floor)], fill=(60, 72, 120, 255), width=4)
        d.line([(self._binx(0) - self.S / 2, self.floor), (self._binx(self.R) + self.S / 2, self.floor)],
               fill=(60, 72, 120, 255), width=4)
        # dashed target outline: the bell curve the bins will end up as
        dd = 2 * self.BR + 2
        pts = []
        for b, c in enumerate(self.counts):
            top = self.floor - math.ceil(c / self.PER_ROW) * dd
            pts.append((self._binx(b), top))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = int(math.hypot(x1 - x0, y1 - y0) // 14)
            for k in range(0, n, 2):
                a, bq = k / n, (k + 1) / n
                d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * bq, y0 + (y1 - y0) * bq)],
                       fill=(255, 215, 90, 150), width=4)
        return im

    def _pos(self, ball, t):
        u = t - ball["start"]
        R = self.R
        if u < self.drop0:                         # drop onto the first peg
            q = u / self.drop0
            return self.cx, self.spawn_y + (self.peg_y0 - self.BR - 5 - self.spawn_y) * q * q
        u -= self.drop0
        k = int(u // self.hop)
        if k < R - 1:                              # hop from row k to row k + 1
            q = (u - k * self.hop) / self.hop
            c0 = sum(ball["rights"][:k])
            c1 = c0 + ball["rights"][k]
            x0, y0 = self._peg(k, c0)
            x1, y1 = self._peg(k + 1, c1)
            x = x0 + (x1 - x0) * q
            y = y0 + (y1 - y0) * q - 30 * 4 * q * (1 - q) - self.BR - 5
            return x, y
        u -= (R - 1) * self.hop                    # off the last row, falling into its bin slot
        c0 = sum(ball["rights"][:R - 1])
        x0, y0 = self._peg(R - 1, c0)
        y0 -= self.BR + 5
        q = min(1.0, u / ball["fall"])
        x = x0 + (ball["x"] - x0) * min(1.0, q * 1.6)
        return x, y0 + (ball["y"] - y0) * q * q

    def frame(self, t):
        im = self._bg.copy()
        landed = sum(1 for b in self.balls if b["land"] <= t)
        self.faint(im, f"{int(100 * landed / self.m)}%", 220, y=self.BOARD[1] + 210)
        d = ImageDraw.Draw(im)
        r = self.BR
        for b in self.balls:
            if t < b["start"]:
                break
            x, y = (b["x"], b["y"]) if t >= b["land"] else self._pos(b, t)
            col = _hsv(self.hue0 + 0.6 * b["hue"])
            d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,))
            d.ellipse([x - r * 0.45, y - r * 0.55, x - r * 0.05, y - r * 0.15], fill=(255, 255, 255, 150))
            age = t - b["land"]
            if 0 <= age < 0.25:
                g = r + 16 * age / 0.25
                d.ellipse([x - g, y - g, x + g, y + g], outline=col + (int(255 * (1 - age / 0.25)),), width=3)
        self.finish(d, t, "100%", y=self.BOARD[1] + 210)
        return im


class Maze(Panel):
    """A maze carves itself out (a glowing head explores and backtracks), then a gold line races from the
    entrance to the exit, arriving on the last word."""

    def __init__(self, dur, seed, cols=22, rows=15, cell=44, solve=4.5, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.cols, self.rows, self.c = cols, rows, cell
        self.ox = (self.w - cols * cell) // 2
        self.oy = self.BOARD[1] + 12
        start = (0, 0)
        seen = {start}
        stack = [start]
        self.moves = [start]                      # head position after each move (forward or back)
        self.carves = {}                          # move index -> (from, to) for forward moves
        parent = {start: None}
        n = cols * rows
        while stack:
            x, y = stack[-1]
            nbrs = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if 0 <= x + dx < cols and 0 <= y + dy < rows and (x + dx, y + dy) not in seen]
            if nbrs:
                nb = rng.choice(nbrs)
                seen.add(nb)
                parent[nb] = (x, y)
                stack.append(nb)
                self.carves[len(self.moves)] = ((x, y), nb)
                self.moves.append(nb)
            else:
                stack.pop()
                if len(seen) == n:
                    break                         # everything carved: no point walking all the way back
                if stack:
                    self.moves.append(stack[-1])
        exit_ = (cols - 1, rows - 1)
        path, p = [], exit_
        while p is not None:
            path.append(p)
            p = parent[p]
        self.path = path[::-1]
        self.t_solve = self.t_end - solve
        self.rate = (len(self.moves) - 1) / self.t_solve
        self.hue0 = rng.random()
        self._layer = None
        self._done = 0
        self._bg = self._board()
        self.events = []

    def _xy(self, cellxy):
        return self.ox + cellxy[0] * self.c + self.c / 2, self.oy + cellxy[1] * self.c + self.c / 2

    def _board(self):
        im = self.base()
        d = ImageDraw.Draw(im)
        c = self.c
        d.rounded_rectangle([self.ox - 8, self.oy - 8, self.ox + self.cols * c + 8, self.oy + self.rows * c + 8], 18,
                            outline=(46, 58, 104, 255), width=3)
        for x in range(self.cols):
            for y in range(self.rows):
                cx, cy = self._xy((x, y))
                d.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=GRID_DOT)
        return im

    def _carve_to(self, k):
        if self._layer is None or k < self._done:
            self._layer = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
            self._done = 0
        d = ImageDraw.Draw(self._layer)
        wdt = int(self.c * 0.62)
        for i in range(self._done + 1, k + 1):
            if i in self.carves:
                a, b = self.carves[i]
                # blue -> violet -> pink, never gold, so the gold solution line stands out
                col = _hsv(0.52 + 0.4 * i / len(self.moves) + 0.05 * self.hue0, 0.65, 0.95) + (255,)
                pa, pb = self._xy(a), self._xy(b)
                d.line([pa, pb], fill=col, width=wdt)
                for q in (pa, pb):
                    d.ellipse([q[0] - wdt / 2, q[1] - wdt / 2, q[0] + wdt / 2, q[1] + wdt / 2], fill=col)
        self._done = max(self._done, k)

    def frame(self, t):
        im = self._bg.copy()
        steps = min(len(self.moves) - 1, self.rate * min(t, self.t_solve))
        k = int(steps)
        carved = sum(1 for i in self.carves if i <= k) + 1
        self.faint(im, f"{int(100 * carved / (self.cols * self.rows))}%")
        self._carve_to(k)
        im.alpha_composite(self._layer)
        if t >= self.t_solve:   # dim the maze so the solution line pops
            a = int(110 * min(1.0, (t - self.t_solve) / 0.4))
            im.alpha_composite(Image.new("RGBA", im.size, (9, 12, 26, a)))
        d = ImageDraw.Draw(im)
        # entrance and exit markers
        for cell_, col in (((0, 0), (80, 230, 140)), ((self.cols - 1, self.rows - 1), (255, 200, 40))):
            x, y = self._xy(cell_)
            d.rounded_rectangle([x - 14, y - 14, x + 14, y + 14], 6, outline=col + (255,), width=4)
        if t < self.t_solve:
            a = self.moves[k]
            b = self.moves[min(k + 1, len(self.moves) - 1)]
            f = steps - k
            (ax, ay), (bx, by) = self._xy(a), self._xy(b)
            x, y = ax + (bx - ax) * f, ay + (by - ay) * f
            for rr, al in ((26, 40), (18, 80)):
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, al))
            d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(255, 255, 255, 255))
        else:
            q = min(1.0, (t - self.t_solve) / (self.t_end - self.t_solve))
            q = q * q * (3 - 2 * q)
            upto = q * (len(self.path) - 1)
            n = int(upto)
            pts = [self._xy(p) for p in self.path[:n + 1]]
            if n + 1 < len(self.path):
                (ax, ay), (bx, by) = self._xy(self.path[n]), self._xy(self.path[n + 1])
                f = upto - n
                pts.append((ax + (bx - ax) * f, ay + (by - ay) * f))
            if len(pts) > 1:
                d.line(pts, fill=(255, 190, 30, 255), width=16, joint="curve")
                d.line(pts, fill=(255, 240, 170, 255), width=6, joint="curve")
            x, y = pts[-1]
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(255, 255, 255, 255))
        self.finish(d, t, "SOLVED")
        return im


class Sort(Panel):
    """A row of rainbow bars, shuffled, gets sorted one swap at a time; the last swap lands on the last word,
    then a green sweep confirms it. The sorting method changes from video to video."""

    def __init__(self, dur, seed, n=34, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.n = n
        vals = list(range(1, n + 1))
        rng.shuffle(vals)
        self.start = vals[:]
        a = vals[:]
        ops = []
        method = rng.choice(["insertion", "cocktail", "gnome", "selection"])
        self.method = method
        if method == "insertion":
            for i in range(1, n):
                j = i
                while j > 0 and a[j - 1] > a[j]:
                    a[j - 1], a[j] = a[j], a[j - 1]
                    ops.append((j - 1, j))
                    j -= 1
        elif method == "cocktail":
            lo, hi, swapped = 0, n - 1, True
            while swapped:
                swapped = False
                for i in range(lo, hi):
                    if a[i] > a[i + 1]:
                        a[i], a[i + 1] = a[i + 1], a[i]
                        ops.append((i, i + 1))
                        swapped = True
                hi -= 1
                for i in range(hi, lo, -1):
                    if a[i - 1] > a[i]:
                        a[i - 1], a[i] = a[i], a[i - 1]
                        ops.append((i - 1, i))
                        swapped = True
                lo += 1
        elif method == "gnome":
            i = 0
            while i < n:
                if i == 0 or a[i - 1] <= a[i]:
                    i += 1
                else:
                    a[i - 1], a[i] = a[i], a[i - 1]
                    ops.append((i - 1, i))
                    i -= 1
        else:  # selection: long-distance swaps, fewer of them
            for i in range(n):
                m = min(range(i, n), key=lambda k: a[k])
                if m != i:
                    a[i], a[m] = a[m], a[i]
                    ops.append((i, m))
        self.ops = ops
        self.t_sorted = self.t_end - 0.8                  # swaps finish here; the green sweep ends on the last word
        self.times = schedule(len(ops), 0.6, self.t_sorted, 0.2)
        self.events = self.times
        self.op_dur = min(0.25, 0.8 * self.t_sorted / max(1, len(ops)))
        # array state after each op, cached sparsely for quick seeking
        self.snap = {0: self.start[:]}
        cur = self.start[:]
        for k, (i, j) in enumerate(ops, 1):
            cur[i], cur[j] = cur[j], cur[i]
            if k % 50 == 0:
                self.snap[k] = cur[:]
        self.hue0 = rng.random()
        self._bg = self.base()
        b = self.BOARD
        self.x0, self.x1 = b[0] + 20, b[2] - 20
        self.floor = b[3] - 10
        self.top = b[1] + 30

    def _state(self, k):
        base = (k // 50) * 50
        cur = self.snap[base][:]
        for i, j in self.ops[base:k]:
            cur[i], cur[j] = cur[j], cur[i]
        return cur

    def frame(self, t):
        im = self._bg.copy()
        k = sum(1 for x in self.times if x <= t)
        moving = None
        if k < len(self.ops):
            nxt = self.times[k]
            if nxt - self.op_dur <= t:
                moving = (self.ops[k], 1 - (nxt - t) / self.op_dur)
        cur = self._state(k)
        self.faint(im, f"{int(100 * k / max(1, len(self.ops)))}%", y=self.top + 140)
        d = ImageDraw.Draw(im)
        slot = (self.x1 - self.x0) / self.n
        bw = slot * 0.78
        hmax = self.floor - self.top
        sweep = (t - self.t_sorted) / 0.8 if t >= self.t_sorted else -1
        for pos, v in enumerate(cur):
            x = self.x0 + slot * (pos + 0.5)
            hi_ = False
            if moving:
                (i, j), q = moving
                q = q * q * (3 - 2 * q)
                if pos == i:
                    x += (j - i) * slot * q
                    hi_ = True
                elif pos == j:
                    x -= (j - i) * slot * q
                    hi_ = True
            h = hmax * v / self.n
            col = _hsv(self.hue0 + 0.75 * v / self.n, 0.7, 1.0)
            if sweep >= 0 and pos / self.n <= sweep:
                col = (90, 235, 140)
            if hi_:
                col = (255, 255, 255)
            d.rounded_rectangle([x - bw / 2, self.floor - h, x + bw / 2, self.floor], 6, fill=col + (255,))
        self.finish(d, t, "SORTED", y=self.top + 140)
        return im


class Dominoes(Panel):
    """A long winding line of dominoes topples from the first to the last; the last one falls on the last word."""

    def __init__(self, dur, seed, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        b = self.BOARD
        # winding path: rows joined by half-circle turns, a fresh number of rows and margins each video
        rows = rng.choice([5, 6, 7])
        x0, x1 = b[0] + 60, b[2] - 60
        y0, y1 = b[1] + 40, b[3] - 40
        gap = (y1 - y0) / (rows - 1)
        pts = []
        for r in range(rows):
            y = y0 + r * gap
            xs = (x0, x1) if r % 2 == 0 else (x1, x0)
            n = 60
            for k in range(n + 1):
                pts.append((xs[0] + (xs[1] - xs[0]) * k / n, y))
            if r < rows - 1:
                cx = xs[1]
                side = 1 if r % 2 == 0 else -1
                for k in range(1, 20):
                    a = math.pi * k / 20
                    pts.append((cx + side * math.sin(a) * gap / 2, y + gap / 2 - math.cos(a) * gap / 2))
        # resample evenly every `step` px
        step = 22.0
        dist = [0.0]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dist.append(dist[-1] + math.hypot(bx - ax, by - ay))
        self.dom = []
        s_, j = 0.0, 0
        while s_ <= dist[-1]:
            while dist[j + 1] < s_:
                j += 1
            f = (s_ - dist[j]) / max(1e-6, dist[j + 1] - dist[j])
            (ax, ay), (bx, by) = pts[j], pts[j + 1]
            ang = math.atan2(by - ay, bx - ax)
            self.dom.append((ax + (bx - ax) * f, ay + (by - ay) * f, ang))
            s_ += step
        self.n = len(self.dom)
        self.t0 = 0.8
        self.hue0 = rng.random()
        self.events = [self.t0 + (self.t_end - self.t0) * (k + 1) / self.n for k in range(self.n)]
        self._bg = self.base()

    def frame(self, t):
        im = self._bg.copy()
        front = (t - self.t0) / (self.t_end - self.t0) * self.n if t > self.t0 else 0.0
        self.faint(im, f"{int(100 * min(1.0, front / self.n))}%")
        d = ImageDraw.Draw(im)
        for k, (x, y, ang) in enumerate(self.dom):
            q = min(1.0, max(0.0, front - k))          # 0 standing .. 1 flat
            col = _hsv(self.hue0 + 0.6 * k / self.n, 0.25 + 0.5 * q, 0.75 + 0.25 * q)
            along = 7 + 11 * q                          # top-down: a thin slab that lengthens as it tips over
            across = 26
            ca, sa = math.cos(ang), math.sin(ang)
            cx, cy = x + ca * 9 * q, y + sa * 9 * q
            corners = [(cx + ca * u - sa * v, cy + sa * u + ca * v)
                       for u, v in ((-along / 2, -across / 2), (along / 2, -across / 2),
                                    (along / 2, across / 2), (-along / 2, across / 2))]
            d.polygon(corners, fill=col + (255,), outline=(20, 20, 35, 255))
        self.finish(d, t, "100%")
        return im


class Flood(Panel):
    """A board of coloured tiles; from the top-left corner one colour floods outwards, swallowing neighbours, until
    the whole board is one colour on the last word. Each flood ripples out from the corner."""

    PALETTE = [(255, 90, 95), (255, 196, 0), (46, 229, 157), (79, 195, 247), (179, 136, 255), (255, 140, 60)]

    def __init__(self, dur, seed, cols=24, rows=16, cell=42, **kw):
        super().__init__(dur, seed, **kw)
        rng = self.rng
        self.cols, self.rows, self.c = cols, rows, cell
        self.ox = (self.w - cols * cell) // 2
        self.oy = self.BOARD[1] + 8
        k = len(self.PALETTE)
        grid = [[rng.randrange(k) for _ in range(cols)] for _ in range(rows)]
        self.init = [row[:] for row in grid]
        owned = {(0, 0)}

        def grow(owned, colour):
            stack = list(owned)
            seen = set(owned)
            while stack:
                x, y = stack.pop()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in seen and grid[ny][nx] == colour:
                        seen.add((nx, ny))
                        stack.append((nx, ny))
            return seen

        owned = grow(owned, grid[0][0])
        cur = grid[0][0]
        self.moves = []                                   # colour of each flood
        self.capture = {c_: -1 for c_ in owned}           # cell -> move index that captured it (-1 = start)
        while len(owned) < cols * rows:
            best, bestset = None, None
            for colour in range(k):
                if colour == cur:
                    continue
                ns = grow(owned, colour)
                if bestset is None or len(ns) > len(bestset):
                    best, bestset = colour, ns
            for c_ in bestset - owned:
                self.capture[c_] = len(self.moves)
            owned = bestset
            cur = best
            for (x, y) in owned:
                grid[y][x] = cur
            self.moves.append(cur)
        self.ripple = 0.012
        far = (cols + rows) * self.ripple
        self.times = schedule(len(self.moves), 0.8, self.t_end - far, 0.3)
        self.events = self.times
        self._bg = self.base()

    def frame(self, t):
        im = self._bg.copy()
        d = ImageDraw.Draw(im)
        c = self.c
        owned = 0
        for y in range(self.rows):
            for x in range(self.cols):
                delay = (x + y) * self.ripple
                cap = self.capture[(x, y)]
                col_i = self.init[y][x]
                # latest flood at or after this cell's capture whose ripple has reached it
                for m in range(len(self.moves) - 1, max(cap, 0) - 1, -1):
                    if self.times[m] + delay <= t:
                        if m >= cap:
                            col_i = self.moves[m]
                            owned += 1
                        break
                if cap == -1 and col_i == self.init[y][x]:
                    owned += 1
                col = self.PALETTE[col_i]
                px, py = self.ox + x * c, self.oy + y * c
                d.rounded_rectangle([px + 2, py + 2, px + c - 2, py + c - 2], 8, fill=col + (255,))
        self.finish(d, t, "100%")
        return im


GAMES = {"snake": FillSnake, "stack": Stack, "drop": BallDrop, "maze": Maze, "sort": Sort, "dominoes": Dominoes,
         "flood": Flood}
ROTATION = ["snake", "sort", "stack", "flood", "drop", "dominoes", "maze"]


def make(name, dur, seed, size=(1080, 880), font_path=None):
    cls = GAMES[name]
    return cls(dur, seed, size=size, font_path=font_path)
