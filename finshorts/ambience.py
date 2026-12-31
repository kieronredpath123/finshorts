"""Background sound that follows the story (Kieron, 30 Dec 2026: every video needs background noise all the way through).

Each beat gets a place to "be": waves for ships and straits, distant booms for war, a murmuring crowd for politics,
a trading floor for markets, machinery for mines and factories, and a newsroom when nothing fits. Scenes cross-fade, so
there is never a silent moment. Everything is generated here in numpy: no recordings, no licences.

No whooshes, and nothing that swells quickly like one (Kieron, 25 Nov: "that's kind of annoying")."""
import random
import re

import numpy as np

from .sound import SR, _add, _highpass, _lowpass

FADE = 0.9          # seconds of cross-fade between scenes
MIN_SCENE = 4.0     # a scene holds at least this long, so the background doesn't flicker

# first match wins, so the more specific scenes come first
SCENES = [
    ("sea", r"ships?|warships?|tankers?|navy|naval|straits?|hormuz|seas?|ocean|ports?|sail\w*|shipping|vessels?|"
            r"submarines?|canal|islands?|fleet|coast|cargo|boats?"),
    ("jet", r"jets?|planes?|aircraft|airlines?|airports?|flights?|pilots?|f-?16s?|f-?35s?|boeing|airbus|rockets?|spacex|"
            r"satellites?|drones?"),
    ("war", r"wars?|strikes?|struck|missiles?|bomb\w*|blasts?|explosions?|explod\w*|attack\w*|troops?|army|soldiers?|"
            r"military|weapons?|nuclear|invasion|invade\w*|frontline|artillery|killed|ceasefire|truce"),
    ("machine", r"mines?|miners?|mining|factor(?:y|ies)|plants?|pipelines?|refiner(?:y|ies)|oil|gas|steel|cars?|drilling|"
                r"manufactur\w*|metals?|copper|nickel|cobalt"),
    ("tech", r"a ?i|chips?|nvidia|openai|data cent(?:re|er)s?|software|hack\w*|cyber\w*|servers?|robots?|grok|chatgpt|"
             r"anthropic|microsoft|google|meta|apple|algorithm\w*"),
    ("trading", r"shares?|stocks?|markets?|investors?|traders?|wall street|nasdaq|bonds?|crypto|bitcoin|soar\w*|plunge\w*|"
                r"crash\w*|rall(?:y|ied)|selloff|dollars?|bank\w*|hedge funds?"),
    ("crowd", r"elections?|votes?|voters?|parliament|congress|senate|president|white house|minister|summit|court|judge|"
              r"sued|lawsuit|protest\w*|rally|speech|campaign|kremlin|washington|sanctions?|tariffs?|law"),
    ("city", r"prices?|bills?|rent|mortgages?|petrol|shops?|shopping|supermarkets?|jobs?|wages?|tax\w*|homes?|houses?|"
             r"households?|streets?|london|new york|city"),
]
_RE = [(name, re.compile(rf"\b(?:{pat})\b", re.I)) for name, pat in SCENES]
DEFAULT = "newsroom"


def pick(text):
    """The scene this text mentions most (earlier in SCENES wins a tie), or None."""
    best, score = None, 0
    for name, rx in _RE:
        n = len(rx.findall(text))
        if n > score:
            best, score = name, n
    return best


def plan(beats, dur):
    """beats: [(start, text)]. Returns [(scene, start, end)] covering 0..dur with no holes. A beat that fits no scene
    keeps the one before it."""
    out = []
    for start, text in beats:
        name = pick(text)
        if not out:
            out.append([name or DEFAULT, 0.0])
        elif name and name != out[-1][0] and start - out[-1][1] >= MIN_SCENE and dur - start >= MIN_SCENE:
            out.append([name, float(start)])
    out = out or [[DEFAULT, 0.0]]
    ends = [s for _, s in out[1:]] + [dur]
    return [(name, s, e) for (name, s), e in zip(out, ends)]


# ---------- building blocks ----------
def _noise(rng, n, lo, hi):
    return _highpass(_lowpass(rng.standard_normal(n).astype(np.float32), hi), lo)


def _unit(x):
    return x / (float(np.sqrt(np.mean(x ** 2))) or 1.0)


def _drift(rng, n, period, depth):
    """Slow random level drift between 1-depth and 1."""
    k = max(4, int(n / SR / period) + 3)
    pts = rng.uniform(1 - depth, 1, k)
    x = np.linspace(0, k - 1, n)
    i = np.minimum(x.astype(int), k - 2)
    f = (1 - np.cos((x - i) * np.pi)) / 2
    return (pts[i] * (1 - f) + pts[i + 1] * f).astype(np.float32)


def _murmur(rng, n, voices=16):
    """People talking somewhere in the room: voiced buzz through moving vowel resonances, no words."""
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    for _ in range(voices):
        f0 = rng.uniform(95, 215)
        ph = 2 * np.pi * np.cumsum(f0 * (0.9 + 0.2 * _drift(rng, n, 0.5, 1.0))) / SR
        v = np.zeros(n, np.float32)
        f1, f2 = rng.uniform(350, 750), rng.uniform(1000, 1900)
        for h in range(2, 15):
            f = f0 * h
            g = np.exp(-((f - f1) / 170) ** 2) + 0.5 * np.exp(-((f - f2) / 260) ** 2)
            if g > 0.02:
                v += g * np.sin(h * ph)
        syll = np.clip(np.sin(2 * np.pi * rng.uniform(2.4, 4.2) * t + rng.uniform(0, 6)) + 0.4, 0, None)
        out += v * syll * np.clip(_drift(rng, n, 1.3, 1.0) * 1.5 - 0.35, 0, None)
    return _unit(out)


def key_click(rng):
    n = int(0.03 * SR)
    x = np.arange(n) / SR
    c = _noise(rng, n, 900, 5000) * np.exp(-x * 190)
    return (c / (np.abs(c).max() or 1)).astype(np.float32)


def typing(seed=0, keys=7):
    """A quick burst of typing, for a headline card appearing."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(0.9 * SR), np.float32)
    at = 0.0
    for _ in range(keys):
        _add(out, at, key_click(rng), rng.uniform(0.5, 1))
        at += rng.uniform(0.06, 0.12)
    return out


def _scatter(rng, n, every, make, gain):
    """make() dropped at random moments, about one each `every` seconds."""
    out = np.zeros(n, np.float32)
    at = rng.uniform(0.2, 0.6) * every
    while at < n / SR:
        _add(out, at, make(), gain * rng.uniform(0.6, 1))
        at += every * rng.uniform(0.6, 1.4)
    return out


# ---------- scenes ----------
def sea(rng, n):
    t = np.arange(n) / SR
    wave = 0.68 + 0.32 * np.sin(2 * np.pi * t / 6.5 + rng.uniform(0, 6)) * _drift(rng, n, 5, 0.4)
    return _unit(_noise(rng, n, 180, 900)) * wave + 0.5 * _unit(_noise(rng, n, 900, 3500)) * wave ** 2


def jet(rng, n):
    t = np.arange(n) / SR
    d = _drift(rng, n, 4, 0.35)
    tone = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in (212, 318, 427, 640)) / 4
    return _unit(_noise(rng, n, 200, 1600)) * d + 0.35 * tone * d


def war(rng, n):
    def boom():
        m = int(2.2 * SR)
        x = np.arange(m) / SR
        b = _unit(_noise(rng, m, 60, 700)) * np.minimum(x / 0.02, 1) * np.exp(-x * 2.6)
        return b.astype(np.float32)
    return 0.55 * _unit(_noise(rng, n, 180, 800)) * _drift(rng, n, 3, 0.5) + _scatter(rng, n, 2.6, boom, 3.2)


def machine(rng, n):
    t = np.arange(n) / SR
    hum = sum(np.sin(2 * np.pi * 100 * h * t) / h for h in (2, 3, 4, 6))
    out = 0.35 * _unit(hum) + 0.5 * _unit(_noise(rng, n, 250, 1800))
    m = int(0.25 * SR)
    x = np.arange(m) / SR
    beat, at, k = rng.uniform(0.55, 0.75), 0.1, 0
    while at < n / SR:
        clunk = sum(np.sin(2 * np.pi * f * x) for f in ((310, 520, 1130) if k % 2 else (240, 410, 890))) * np.exp(-x * 26)
        _add(out, at, clunk.astype(np.float32), 0.5)
        at, k = at + beat, k + 1
    return out


def tech(rng, n):
    t = np.arange(n) / SR
    fan = 0.7 * _unit(_noise(rng, n, 250, 2200)) + 0.25 * np.sin(2 * np.pi * 360 * t) + 0.15 * np.sin(2 * np.pi * 541 * t)

    def bleep():
        m = int(0.07 * SR)
        x = np.arange(m) / SR
        return (np.sin(2 * np.pi * rng.choice([880, 1175, 1320, 1568]) * x) * np.sin(np.pi * x * SR / m)).astype(np.float32)
    return fan * _drift(rng, n, 4, 0.2) + _scatter(rng, n, 0.9, bleep, 0.9) + _scatter(rng, n, 0.35, lambda: key_click(rng), 1.0)


def trading(rng, n):
    def phone():
        m = int(0.8 * SR)
        x = np.arange(m) / SR
        r = (np.sin(2 * np.pi * 950 * x) + np.sin(2 * np.pi * 1180 * x)) * (np.sin(2 * np.pi * 20 * x) > 0)
        return _lowpass((r * np.minimum(1, np.minimum(x, 0.8 - x) / 0.03)).astype(np.float32), 2200)
    return _murmur(rng, n, 22) + _scatter(rng, n, 0.22, lambda: key_click(rng), 1.3) + _scatter(rng, n, 5.0, phone, 0.4)


def crowd(rng, n):
    def shutter():
        out = np.zeros(int(0.12 * SR), np.float32)
        _add(out, 0, key_click(rng))
        _add(out, 0.055, key_click(rng), 0.7)
        return out
    return _murmur(rng, n, 24) + 0.25 * _unit(_noise(rng, n, 300, 1500)) + _scatter(rng, n, 0.8, shutter, 1.8)


def city(rng, n):
    def horn():
        m = int(0.45 * SR)
        x = np.arange(m) / SR
        h = sum(np.sin(2 * np.pi * f * x) for f in (392, 494, 784)) * np.minimum(1, np.minimum(x, 0.45 - x) / 0.05)
        return _lowpass(h.astype(np.float32), 1200)
    return (_unit(_noise(rng, n, 150, 1100)) * _drift(rng, n, 2.5, 0.6) + 0.4 * _murmur(rng, n, 10)
            + _scatter(rng, n, 4.5, horn, 0.45))


def newsroom(rng, n):
    return (0.8 * _murmur(rng, n, 14) + 0.3 * _unit(_noise(rng, n, 250, 1500))
            + _scatter(rng, n, 0.17, lambda: key_click(rng), 1.3))


MAKERS = {f.__name__: f for f in (sea, jet, war, machine, tech, trading, crowd, city, newsroom)}


def phone_band(x):
    """What a phone speaker actually plays: nothing much below 300 Hz."""
    return _highpass(_highpass(x, 300), 300)


def track(seed, scenes, dur):
    """One continuous background for [(scene, start, end)], every scene equally loud on a phone speaker."""
    n = int(dur * SR)
    out = np.zeros(n, np.float32)
    base = random.Random(f"amb-{seed}").randrange(1 << 30)
    for i, (name, s, e) in enumerate(scenes):
        a = max(0, int((s - FADE / 2) * SR)) if i else 0
        b = min(n, int((e + FADE / 2) * SR)) if i < len(scenes) - 1 else n
        if b - a < SR // 2:
            continue
        x = MAKERS[name](np.random.default_rng(base + i), b - a).astype(np.float32)
        x /= float(np.sqrt(np.mean(phone_band(x) ** 2))) or 1.0
        f = min(int(FADE * SR), b - a)
        ramp = np.sin(np.linspace(0, np.pi / 2, f)).astype(np.float32)
        if i:
            x[:f] *= ramp
        if i < len(scenes) - 1:
            x[-f:] *= ramp[::-1]
        out[a:b] += x
    return out
