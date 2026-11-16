"""Pull RSS headlines, dedupe, score for shareability, write state/<channel>/candidates.json."""
import hashlib
import html
import re
import time
from datetime import datetime, timezone

import feedparser
import requests

from .config import channel, read_json, state_dir, write_json

UA = "Mozilla/5.0 (compatible; FinShortsBot/1.0; RSS reader)"
MAX_AGE_H = 36


def _clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def _cid(url, title):
    base = re.sub(r"\?.*$", "", url or "") or title
    return hashlib.sha1(base.encode()).hexdigest()[:12]


def score(ch, title, summary):
    text = f" {title} {summary} ".lower()
    s = 0
    for weight, words in ch["keywords"].items():
        for w in words:
            if w in text:
                s += int(weight)
    if re.search(r"\d", title):
        s += 2  # numbers in the headline make good hooks
    if "?" in title:
        s -= 1
    # every story needs a market angle: world/tech items with no money link sink
    terms = ch.get("market_terms")
    if terms and not any(t in text for t in terms):
        s -= 5
    # catchy: a named person or a dramatic verb in the headline itself
    if re.search(r"\b(ousted|fired|returns|comeback|bans?|sues|collapse|plunge|soar|surge|tumble|record|biggest|worst|richest)\b", title.lower()):
        s += 2
    if any(a in text for a in ch["avoid"]):
        s -= 10
    return s


def ingest(name):
    ch = channel(name)
    sd = state_dir(name)
    used = {u["id"] if isinstance(u, dict) else u for u in read_json(sd / "used.json", [])}
    old = {c["id"]: c for c in read_json(sd / "candidates.json", [])}
    now = time.time()
    found = {}
    for source, urls in ch["feeds"].items():
        for url in urls:
            try:
                r = requests.get(url, headers={"User-Agent": UA}, timeout=20)
                r.raise_for_status()
                feed = feedparser.parse(r.content)
            except Exception as e:  # one dead feed shouldn't kill the run
                print(f"  ! {source} {url}: {e}")
                continue
            n = 0
            for e in feed.entries:
                title = _clean(e.get("title"))
                link = e.get("link", "")
                if not title:
                    continue
                ts = None
                for k in ("published_parsed", "updated_parsed"):
                    if e.get(k):
                        ts = time.mktime(e[k])
                        break
                if ts and now - ts > MAX_AGE_H * 3600:
                    continue
                cid = _cid(link, title)
                if cid in used or cid in found:
                    continue
                summary = _clean(e.get("summary") or e.get("description"))[:400]
                found[cid] = {
                    "id": cid,
                    "source": source,
                    "headline": title,
                    "summary": summary,
                    "url": link,
                    "published": datetime.fromtimestamp(ts or now, timezone.utc).isoformat(timespec="minutes"),
                    "score": score(ch, title, summary),
                    "first_seen": old.get(cid, {}).get("first_seen")
                    or datetime.now(timezone.utc).isoformat(timespec="minutes"),
                }
                n += 1
            print(f"  {source}: {n} fresh from {url}")
    # keep still-fresh old candidates the feeds have rotated out
    for cid, c in old.items():
        if cid not in found and cid not in used:
            try:
                age = now - datetime.fromisoformat(c["published"]).timestamp()
            except Exception:
                age = 0
            if age < MAX_AGE_H * 3600:
                found[cid] = c
    cands = sorted(found.values(), key=lambda c: c["published"], reverse=True)
    cands.sort(key=lambda c: -c["score"])
    write_json(sd / "candidates.json", cands)
    print(f"{len(cands)} candidates -> state/{name}/candidates.json")
    for c in cands[:15]:
        print(f"  [{c['score']:>2}] {c['id']} {c['source']}: {c['headline']}")
    return cands
