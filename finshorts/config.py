import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "out"
CACHE = ROOT / "cache"

W, H, FPS = 1080, 1920, 30


def load_env():
    """Minimal .env loader (KEY=VALUE lines) so local runs work without extra deps."""
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def channels():
    return json.loads((ROOT / "channels.json").read_text())


def channel(name):
    ch = channels()[name]
    ch["key"] = name
    return ch


def state_dir(name):
    d = ROOT / "state" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def scripts_dir(name):
    d = ROOT / "scripts" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# Quote cards (Kieron 23 Nov 2026): a public figure's post shown on screen, styled by us (never a screenshot of a
# news site). Key -> (label shown on the card, badge colour, badge letter). Stdlib only so check.py can use it.
QUOTE_PLATFORMS = {
    "truth_social": ("Truth Social", (84, 72, 238), "T"),
    "x": ("X", (15, 20, 25), "X"),
    "instagram": ("Instagram", (225, 48, 108), "IG"),
    "threads": ("Threads", (15, 20, 25), "@"),
    "linkedin": ("LinkedIn", (10, 102, 194), "in"),
    "facebook": ("Facebook", (24, 119, 242), "f"),
    "statement": ("Statement", (90, 96, 110), "“"),
}
