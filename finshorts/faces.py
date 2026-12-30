"""Portraits of the people the channel covers most, kept in assets/faces so the opening face never depends on
Wikimedia being reachable. All free-licensed; each credit is in assets/faces/faces.json.

Add someone:  python -m finshorts.faces "Full Name" ["Full Name=Exact Commons file name.jpg" ...]
(takes the Wikipedia article's main picture unless a Commons file is named; look at the picture before committing it)
"""
import json
import re
import sys
import unicodedata

from PIL import Image

from .config import ROOT

DIR = ROOT / "assets" / "faces"
INDEX = DIR / "faces.json"


def key(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def _index():
    return json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}


def lookup(name):
    """(PIL image, source url, credit) for a stored portrait, or None."""
    k = key(name)
    for slug, e in _index().items():
        if k == slug or k in e.get("aliases", []):
            im = Image.open(DIR / f"{slug}.jpg").convert("RGB")
            im.info["src"] = e["url"]
            return im, e["url"], e["credit"]
    return None


def add(spec):
    from . import visuals
    name, _, fname = spec.partition("=")
    hit = visuals._commons_file(fname) if fname else visuals._wikipedia_portrait(name)
    if not hit:
        raise ValueError("no free picture on the Wikipedia article")
    im, url, credit = hit
    im = im.convert("RGB")
    im.thumbnail((900, 1200), Image.LANCZOS)
    DIR.mkdir(parents=True, exist_ok=True)
    index = _index()
    slug = key(name)
    im.save(DIR / f"{slug}.jpg", quality=88)
    index[slug] = {**index.get(slug, {}), "name": name, "url": url, "credit": credit}
    INDEX.write_text(json.dumps(dict(sorted(index.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return im.size, credit


if __name__ == "__main__":
    failed = 0
    for s in sys.argv[1:]:
        try:
            print(s.partition("=")[0], *add(s))
        except Exception as e:
            failed += 1
            print(f"! {s}: {e}")
    sys.exit(bool(failed))
