"""Hand-drawn doodle icons for the whiteboard style, drawn as pen strokes (original line art, no assets).

Each icon is a list of strokes; a stroke is a list of (x, y) points in a 0..100 box. The whiteboard renderer
wobbles them so they look drawn by hand, and draws them stroke by stroke under the marker.
`pick(text)` chooses an icon for a visual's query by keyword.
"""
import math


def arc(cx, cy, rx, ry=None, a0=0, a1=360, n=None):
    ry = rx if ry is None else ry
    n = n or max(8, int(abs(a1 - a0) / 10))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def rrect(x0, y0, x1, y1, r):
    pts = []
    for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        pts += arc(cx, cy, r, a0=a, a1=a + 90, n=5)
    return pts + [pts[0]]


def dollar(cx, cy, s):
    """An S with a bar through it."""
    top = arc(cx, cy - s * 0.25, s * 0.3, s * 0.25, -20, -270, 12)
    bot = arc(cx, cy + s * 0.25, s * 0.3, s * 0.25, -90, 160, 12)
    return [top + bot, [(cx, cy - s * 0.68), (cx, cy + s * 0.68)]]


def arrow(x0, y0, x1, y1, head=12):
    a = math.atan2(y1 - y0, x1 - x0)
    l = (x1 - head * math.cos(a - 0.5), y1 - head * math.sin(a - 0.5))
    r = (x1 - head * math.cos(a + 0.5), y1 - head * math.sin(a + 0.5))
    return [[(x0, y0), (x1, y1)], [l, (x1, y1), r]]


def _coin():
    return [arc(50, 50, 38), arc(50, 50, 30)] + dollar(50, 50, 40)


def _cash():
    out = []
    for k in range(3):
        o = k * 7
        out.append(rect(12 + o, 58 - o * 2.2, 82 + o, 88 - o * 2.2))
    out.append(arc(61, 42, 9))
    return out


def _moneybag():
    bag = [(38, 30), (30, 42), (18, 64), (20, 84), (34, 92), (66, 92), (80, 84), (82, 64), (70, 42), (62, 30)]
    return [bag, [(36, 28), (64, 28)], [(40, 28), (34, 12), (50, 18), (66, 12), (60, 28)]] + dollar(50, 66, 30)


def _chart_up():
    return [[(12, 10), (12, 88), (92, 88)], [(16, 78), (34, 60), (48, 68), (66, 40), (82, 22)]] + \
        arrow(66, 40, 86, 16, 12)[1:]


def _chart_down():
    return [[(12, 10), (12, 88), (92, 88)], [(16, 22), (34, 38), (48, 30), (66, 58), (84, 78)]] + \
        arrow(66, 58, 86, 80, 12)[1:]


def _bank():
    out = [[(10, 34), (50, 10), (90, 34), (10, 34)], [(14, 40), (86, 40)], rect(8, 84, 92, 92)]
    for x in (22, 40, 58, 76):
        out += [[(x - 4, 44), (x - 4, 80)], [(x + 4, 44), (x + 4, 80)]]
    return out


def _factory():
    return [[(8, 92), (8, 50), (28, 36), (28, 50), (48, 36), (48, 50), (66, 36), (66, 18), (78, 18), (78, 92), (8, 92)],
            rect(18, 62, 28, 72), rect(38, 62, 48, 72), rect(56, 76, 66, 92),
            arc(74, 10, 5, a0=90, a1=400), arc(84, 4, 4, a0=90, a1=400)]


def _chip():
    out = [rrect(24, 24, 76, 76, 4), rect(36, 36, 64, 64)]
    for k in (32, 44, 56, 68):
        out += [[(k, 24), (k, 12)], [(k, 76), (k, 88)], [(24, k), (12, k)], [(76, k), (88, k)]]
    return out


def _barrel():
    return [arc(50, 18, 28, 8), [(22, 18), (22, 84)], [(78, 18), (78, 84)], arc(50, 84, 28, 8, 0, 180),
            arc(50, 40, 28, 8, 0, 180), arc(50, 62, 28, 8, 0, 180),
            [(50, 46), (44, 56), (46, 62), (54, 62), (56, 56), (50, 46)]]


def _house():
    return [[(10, 48), (50, 12), (90, 48)], [(20, 40), (20, 90), (80, 90), (80, 40)],
            rect(42, 64, 58, 90), rect(28, 50, 40, 60), rect(62, 50, 74, 60)]


def _car():
    return [[(8, 66), (12, 52), (28, 48), (38, 32), (70, 32), (82, 48), (92, 54), (92, 66), (80, 66)],
            [(64, 66), (36, 66)], [(20, 66), (8, 66)],
            arc(28, 68, 9), arc(72, 68, 9), [(42, 36), (40, 48), (76, 48), (68, 36), (42, 36)], [(56, 36), (56, 48)]]


def _phone():
    return [rrect(28, 6, 72, 94, 8), [(44, 14), (56, 14)], arc(50, 84, 4), rect(32, 22, 68, 76)]


def _globe():
    return [arc(50, 50, 40), arc(50, 50, 16, 40, -90, 270), [(10, 50), (90, 50)],
            arc(50, 50, 36, 12, 180, 360), arc(50, 50, 36, 12, 0, 180), [(50, 10), (50, 90)]]


def _rocket():
    return [[(50, 6), (64, 26), (64, 70), (36, 70), (36, 26), (50, 6)], arc(50, 38, 7),
            [(36, 54), (22, 74), (36, 70)], [(64, 54), (78, 74), (64, 70)],
            [(42, 74), (46, 92), (50, 80), (54, 94), (58, 74)]]


def _piggy():
    return [arc(48, 56, 34, 24, 200, 520), [(78, 48), (90, 46), (92, 60), (80, 62)], [(30, 36), (34, 22), (44, 33)],
            [(30, 76), (30, 90)], [(64, 76), (64, 90)], [(42, 36), (56, 36)], arc(66, 48, 2), arc(49, 14, 8)]


def _cart():
    return [[(6, 18), (20, 18), (32, 68), (82, 68)], [(24, 30), (90, 30), (82, 56), (30, 56)],
            arc(38, 80, 7), arc(76, 80, 7)]


def _gavel():
    return [[(30, 18), (58, 46), (46, 58), (18, 30), (30, 18)], [(52, 52), (86, 86)], rect(10, 84, 54, 92)]


def _ballot():
    return [rect(16, 44, 84, 92), [(36, 54), (64, 54)], [(40, 54), (40, 18), (66, 14), (66, 50)], [(46, 28), (52, 36), (60, 22)]]


def _ship():
    return [[(6, 62), (94, 62), (82, 82), (16, 82), (6, 62)], rect(20, 46, 40, 62), rect(40, 46, 60, 62),
            rect(30, 30, 50, 46), rect(60, 46, 78, 62), [(4, 92), (14, 88), (24, 92), (34, 88), (44, 92), (54, 88),
                                                         (64, 92), (74, 88), (84, 92), (94, 88)]]


def _plane():
    return [[(10, 50), (40, 46), (62, 18), (70, 18), (60, 46), (84, 44), (92, 34), (96, 36), (92, 50), (96, 64),
             (92, 66), (84, 56), (60, 54), (70, 82), (62, 82), (40, 54), (10, 50)]]


def _bolt():
    return [[(58, 6), (24, 56), (48, 56), (38, 94), (76, 40), (52, 40), (58, 6)]]


def _robot():
    return [rrect(20, 28, 80, 78, 8), arc(38, 48, 6), arc(62, 48, 6), [(36, 64), (64, 64)], [(50, 28), (50, 14)],
            arc(50, 10, 4), [(20, 50), (10, 50)], [(80, 50), (90, 50)]]


def _server():
    out = []
    for y in (12, 40, 68):
        out += [rrect(18, y, 82, y + 22, 3), arc(30, y + 11, 3), [(48, y + 11), (72, y + 11)]]
    return out


def _skyline():
    return [[(6, 92), (94, 92)], rect(10, 40, 30, 92), rect(36, 12, 58, 92), rect(64, 30, 88, 92),
            [(47, 12), (47, 4)], [(16, 52), (24, 52)], [(16, 66), (24, 66)], [(42, 26), (52, 26)], [(42, 42), (52, 42)],
            [(42, 58), (52, 58)], [(70, 44), (82, 44)], [(70, 60), (82, 60)]]


def _warning():
    return [[(50, 8), (94, 86), (6, 86), (50, 8)], [(50, 32), (50, 62)], arc(50, 74, 3)]


def _briefcase():
    return [rrect(8, 30, 92, 88, 6), [(36, 30), (38, 16), (62, 16), (64, 30)], [(8, 54), (92, 54)], rect(44, 50, 56, 60)]


def _gold():
    return [[(10, 88), (18, 66), (46, 66), (52, 88), (10, 88)], [(48, 88), (56, 66), (84, 66), (92, 88), (48, 88)],
            [(30, 66), (36, 44), (64, 44), (70, 66)]]


def _pill():
    return [rrect(10, 36, 90, 64, 14), [(50, 36), (50, 64)]]


def _tariff():
    return [rect(12, 34, 88, 90), [(12, 34), (28, 16), (94, 16), (88, 34)], [(94, 16), (94, 70), (88, 90)],
            [(38, 76), (62, 46)], arc(40, 50, 5), arc(60, 72, 5)]


def _scales():
    return [[(50, 12), (50, 88)], [(30, 88), (70, 88)], [(16, 24), (84, 24)], [(16, 24), (6, 52)], [(16, 24), (26, 52)],
            arc(16, 52, 10, 4, 0, 180), [(84, 24), (74, 52)], [(84, 24), (94, 52)], arc(84, 52, 10, 4, 0, 180)]


def _fire():
    return [[(50, 6), (64, 30), (76, 22), (82, 52), (74, 78), (50, 92), (26, 78), (18, 52), (30, 32), (38, 44), (50, 6)],
            [(50, 52), (60, 66), (56, 82), (44, 82), (40, 66), (50, 52)]]


def _crown():
    return [[(12, 74), (8, 26), (32, 50), (50, 16), (68, 50), (92, 26), (88, 74), (12, 74)], [(12, 86), (88, 86)]]


def _flag():
    return [[(18, 92), (18, 8)], [(18, 12), (40, 6), (60, 16), (84, 10), (84, 48), (60, 54), (40, 44), (18, 50)]]


def _battery():
    return [rrect(8, 30, 84, 70, 6), rect(84, 42, 92, 58), rect(16, 38, 40, 62), rect(44, 38, 60, 62)]


def _person():
    return [arc(50, 30, 16), [(18, 92), (20, 70), (34, 56), (66, 56), (80, 70), (82, 92)]]


def _people():
    return [arc(26, 40, 11), [(6, 84), (8, 66), (18, 58), (34, 58), (44, 66)], arc(74, 40, 11),
            [(56, 66), (66, 58), (82, 58), (92, 66), (94, 84)], arc(50, 34, 14), [(24, 92), (26, 70), (38, 58),
                                                                                  (62, 58), (74, 70), (76, 92)]]


def _calendar():
    out = [rect(12, 18, 88, 90), [(12, 34), (88, 34)], [(30, 10), (30, 24)], [(70, 10), (70, 24)]]
    for y in (48, 62, 76):
        for x in (26, 44, 62, 78):
            out.append(rect(x - 3, y - 3, x + 3, y + 3))
    return out


def _clock():
    return [arc(50, 50, 40), [(50, 50), (50, 24)], [(50, 50), (68, 60)]]


def _up():
    return [[(50, 92), (50, 14)], [(22, 42), (50, 10), (78, 42)]]


def _down():
    return [[(50, 8), (50, 86)], [(22, 58), (50, 90), (78, 58)]]


def _percent():
    return [arc(28, 28, 13), arc(72, 72, 13), [(78, 14), (22, 86)]]


def _magnifier():
    return [arc(40, 40, 26), [(60, 60), (90, 90)]]


def _lock():
    return [rrect(18, 44, 82, 92, 6), arc(50, 44, 20, 22, 180, 360), arc(50, 64, 6), [(50, 70), (50, 80)]]


def _bitcoin():
    return [arc(50, 50, 40), [(40, 26), (40, 74)], [(40, 28), (56, 28), (64, 34), (62, 46), (52, 50), (40, 50)],
            [(52, 50), (64, 54), (66, 66), (56, 72), (40, 72)], [(46, 18), (46, 26)], [(54, 18), (54, 26)],
            [(46, 74), (46, 82)], [(54, 74), (54, 82)]]


def _handshake():
    return [[(4, 40), (24, 36), (40, 44), (56, 40), (70, 48), (96, 40)], [(24, 36), (14, 66), (4, 70)],
            [(70, 48), (82, 72), (96, 74)], [(36, 56), (48, 68), (60, 60), (66, 70)], [(30, 62), (40, 74), (52, 74)]]


def _oilrig():
    return [[(30, 92), (46, 20), (54, 20), (70, 92)], [(36, 66), (64, 66)], [(40, 46), (60, 46)], [(50, 20), (50, 8)],
            [(4, 92), (96, 92)]]


ICONS = {
    "coin": _coin, "cash": _cash, "moneybag": _moneybag, "chart_up": _chart_up, "chart_down": _chart_down,
    "bank": _bank, "factory": _factory, "chip": _chip, "barrel": _barrel, "house": _house, "car": _car,
    "phone": _phone, "globe": _globe, "rocket": _rocket, "piggy": _piggy, "cart": _cart, "gavel": _gavel,
    "ballot": _ballot, "ship": _ship, "plane": _plane, "bolt": _bolt, "robot": _robot, "server": _server,
    "skyline": _skyline, "warning": _warning, "briefcase": _briefcase, "gold": _gold, "pill": _pill,
    "tariff": _tariff, "scales": _scales, "fire": _fire, "crown": _crown, "flag": _flag, "battery": _battery,
    "person": _person, "people": _people, "calendar": _calendar, "clock": _clock, "up": _up, "down": _down,
    "percent": _percent, "magnifier": _magnifier, "lock": _lock, "bitcoin": _bitcoin, "handshake": _handshake,
    "oilrig": _oilrig,
}

# keyword -> icon, checked in order against a visual's query (first hit wins)
KEYWORDS = [
    ("bitcoin", "bitcoin crypto cryptocurrency ethereum token"),
    ("chip", "chip chips semiconductor gpu wafer processor silicon"),
    ("server", "data center datacenter server servers cloud rack"),
    ("robot", "ai artificial robot chatbot model openai"),
    ("barrel", "oil barrel crude opec petrol gasoline fuel"),
    ("oilrig", "rig drilling refinery"),
    ("piggy", "pension savings jar piggy isa retirement nest"),
    ("bank", "bank banks lender reserve treasury federal bond bonds"),
    ("percent", "rate rates interest inflation mortgage percent yield"),
    ("house", "house housing home homes property rent landlord mortgage"),
    ("car", "car cars dealership vehicle ev tesla model driver drivers"),
    ("phone", "phone iphone smartphone app apps mobile"),
    ("factory", "factory plant manufacturing steel industry production"),
    ("ship", "ship shipping container port cargo trade freight"),
    ("tariff", "tariff tariffs customs import imports export duty"),
    ("plane", "plane airline airlines flight aircraft boeing airport"),
    ("rocket", "rocket spacex space launch satellite"),
    ("bolt", "energy electricity power grid nuclear"),
    ("battery", "battery batteries lithium charging"),
    ("gold", "gold bullion silver metal"),
    ("pill", "drug drugs pharma medicine pill vaccine health weight"),
    ("gavel", "court lawsuit judge law legal trial antitrust regulator ruling"),
    ("scales", "justice fine fined penalty"),
    ("ballot", "ballot vote voting election elections polls midterms"),
    ("cart", "shop shopping shoppers retail supermarket store stores consumer prices groceries"),
    ("chart_down", "crash fall falls drop slump plunge sell-off selloff loss losses"),
    ("chart_up", "stock stocks shares market markets index rally surge record trading screen exchange"),
    ("skyline", "wall street city skyline skyscraper financial district headquarters office"),
    ("globe", "world global china beijing shanghai europe asia country countries summit"),
    ("flag", "flag nation government"),
    ("crown", "king queen royal power"),
    ("handshake", "deal merger takeover acquisition agreement partnership"),
    ("briefcase", "job jobs ceo boss boardroom executive work workers"),
    ("people", "people voters customers workers staff crowd buyers investors"),
    ("calendar", "year deadline date"),
    ("lock", "security hack cyber"),
    ("fire", "fire burn crisis"),
    ("cash", "cash money dollars pounds spending budget"),
    ("moneybag", "profit profits revenue earnings bonus pay salary fortune billion billionaire"),
    ("coin", "coin coins price cost"),
]


def pick(text, avoid=()):
    words = {w.strip(".,'’s").lower() for w in str(text).replace("-", " ").split()}
    for name, kws in KEYWORDS:
        if name not in avoid and words & set(kws.split()):
            return name
    for name in ("chart_up", "coin", "moneybag", "cash"):
        if name not in avoid:
            return name
    return "coin"


def pick_all(text, avoid=()):
    """Every icon the text names, in the order they're mentioned."""
    toks = [w.strip(".,'’s?!").lower() for w in str(text).replace("-", " ").split()]
    out = []
    for tok in toks:
        for name, kws in KEYWORDS:
            if tok in kws.split() and name not in out and name not in avoid:
                out.append(name)
                break
    return out


def strokes(name):
    return [list(s) for s in ICONS.get(name, _coin)() if s and len(s) >= 2]
