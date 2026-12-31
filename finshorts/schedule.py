"""Which slot a run is aimed at, which platforms get it, and which format (standard / experiment) it should be.

Stdlib only, so the scheduled Claude session can run `python run.py plan` without installing anything.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import os

from .config import channel, read_json, scripts_dir, state_dir

LONDON = ZoneInfo("Europe/London")


def current_slot(ch, now=None):
    """The peak-hour slot (London time) this run is aimed at: the next slot within 90 minutes."""
    if os.environ.get("FORCE_SLOT"):
        return int(os.environ["FORCE_SLOT"])
    now = now or datetime.now(LONDON)
    mins = now.hour * 60 + now.minute
    slots = ch.get("slots", [])
    # prefer the next upcoming slot (17:17 run -> 18:00, not the 17:00 that just passed)
    ahead = [h for h in slots if 0 <= h * 60 - mins <= 90]
    if ahead:
        return min(ahead)
    behind = [h for h in slots if -30 <= h * 60 - mins < 0]
    return max(behind) if behind else None


def _at(now, slot):
    return now.replace(hour=int(slot), minute=int(round(slot % 1 * 60)), second=0, microsecond=0)


def early_slot(channel_name, now=None):
    """Morning runs make the afternoon and evening videos (Kieron 31 Dec 2026), because the YouTube allowance all
    Upload-Post customers share is often gone by the evening. The slot this morning run should fill: the first of
    channels.json "early_runs" that has no video yet, the last one when all have, None outside those hours."""
    cfg = channel(channel_name).get("early_runs")
    now = now or datetime.now(LONDON)
    if not cfg or os.environ.get("FORCE_SLOT") or not cfg["from"] <= now.hour + now.minute / 60 < cfg["until"]:
        return None
    return next((s for s in cfg["slots"] if not filled_by(channel_name, _at(now, s))), cfg["slots"][-1])


def platforms_for(ch, now=None, quiet=False):
    """Apply per-platform schedules (enabled flag, date-based ramp of allowed slots)."""
    sched = ch.get("platform_schedule")
    if not sched:
        return ch["platforms"]
    now = now or datetime.now(LONDON)
    slot = current_slot(ch, now)
    out = []
    for p in ch["platforms"]:
        cfg = sched.get(p, {"enabled": True, "slots": "all"})
        if not cfg.get("enabled", True):
            continue
        allowed = cfg.get("slots", "all")
        if cfg.get("start_date"):
            age = (now.date() - date.fromisoformat(cfg["start_date"])).days
            if age < 0:
                continue
            allowed = cfg.get("then", "all")
            acc = 0
            for step in cfg.get("ramp", []):
                acc += step["days"]
                if age < acc:
                    allowed = step["slots"]
                    break
        if allowed == "all" or slot is None or slot in allowed:
            out.append(p)
    if not quiet:
        print(f"  slot={slot} platforms={out}")
    return out


def format_for(channel_name, now=None):
    """'asmr' (or another experiment name) when this run is one of state/<ch>/experiments.json's planned slots,
    else 'standard'. A planned slot that was missed is made up at the next run, until the experiment's count is hit."""
    now = now or datetime.now(LONDON)
    ch = channel(channel_name)
    slot = current_slot(ch, now)
    exps = read_json(state_dir(channel_name) / "experiments.json", {})
    made = {}
    for p in scripts_dir(channel_name).glob("*.json"):
        f = read_json(p, {}).get("format")
        if f:
            made[f] = made.get(f, 0) + 1
    for name, e in exps.items():
        if name.startswith("_") or name == "length_test" or not e.get("active", True):
            continue
        count = e.get("count", len(e.get("slots", [])))
        done = made.get(name, 0)
        if done >= count:
            continue
        planned = [(date.fromisoformat(s["date"]), s["slot"]) for s in e.get("slots", [])]
        if (now.date(), slot) in planned:
            return name
        due = sum(1 for d, h in planned if (d, h) < (now.date(), slot or 0))
        if done < due:  # catch up a missed slot
            return name
    # Kieron 2026-12-02 (Buffett globe sample): "Try make the videos like this. It looks much better". Every video
    # is a news-globe video (satellite globe + headline cards); the animated explainer (30 Nov) is retired.
    return "newsglobe"


def length_for(channel_name, now=None):
    """TikTok length A/B test (state/<ch>/experiments.json "length_test", Kieron 2026-11-19): 40 or 60 for a
    TikTok-only slot while the test runs, else None (normal 60s+ video). A slot shared with YouTube is never in
    the test, because YouTube stays over 60s. Today's TikTok-only slots alternate short/long and the pattern
    flips every day, so both lengths get every posting hour."""
    now = now or datetime.now(LONDON)
    ch = channel(channel_name)
    t = read_json(state_dir(channel_name) / "experiments.json", {}).get("length_test") or {}
    if not t.get("active", True) or not t:
        return None
    today = now.date()
    if not (date.fromisoformat(t["start"]) <= today < date.fromisoformat(t["end"])):
        return None
    plat = t.get("platform", "tiktok")
    slot = current_slot(ch, now)
    if slot is None or platforms_for(ch, now, quiet=True) != [plat]:
        return None
    only = []
    forced = os.environ.pop("FORCE_SLOT", None)  # look at the real day's slots, not the forced one
    try:
        for h in ch.get("slots", []):
            at = now.replace(hour=int(h), minute=int(round((h % 1) * 60)), second=0, microsecond=0)
            if platforms_for(ch, at, quiet=True) == [plat]:
                only.append(h)
    finally:
        if forced is not None:
            os.environ["FORCE_SLOT"] = forced
    if slot not in only:
        return None
    short = (today.toordinal() + only.index(slot)) % 2 == 0
    return int(t.get("short", 40)) if short else 60


def _tiktok_only_index(ch, now, plat):
    """(today's platform-only slots, this run's slot) for the slot-alternating tests, or (None, slot)."""
    slot = current_slot(ch, now)
    if slot is None or platforms_for(ch, now, quiet=True) != [plat]:
        return None, slot
    only = []
    forced = os.environ.pop("FORCE_SLOT", None)  # look at the real day's slots, not the forced one
    try:
        for h in ch.get("slots", []):
            at = now.replace(hour=int(h), minute=int(round((h % 1) * 60)), second=0, microsecond=0)
            if platforms_for(ch, at, quiet=True) == [plat]:
                only.append(h)
    finally:
        if forced is not None:
            os.environ["FORCE_SLOT"] = forced
    return (only if slot in only else None), slot


def split_for(channel_name, now=None):
    """Split-screen test (state/<ch>/experiments.json "split_test", Kieron 2026-11-25): the game name for about every
    other TikTok-only slot while the test runs, else None. The on/off pattern flips every two days, so against the
    length test's daily flip each length arm gets both split and normal videos. Games rotate in order, counted from the
    split scripts already made."""
    now = now or datetime.now(LONDON)
    ch = channel(channel_name)
    t = read_json(state_dir(channel_name) / "experiments.json", {}).get("split_test") or {}
    if not t or not t.get("active", True):
        return None
    today = now.date()
    if not (date.fromisoformat(t["start"]) <= today < date.fromisoformat(t["end"])):
        return None
    games = t.get("games")       # None: every game in gamelist.ROTATION
    if t.get("all"):   # Kieron 2026-11-25 13:17: every video, both platforms, gets the split screen
        return next_game(channel_name, games)
    only, slot = _tiktok_only_index(ch, now, t.get("platform", "tiktok"))
    extra = {(e["date"], e["slot"]) for e in t.get("extra", [])}   # one-off slots Kieron asked for by hand
    if (today.isoformat(), slot) not in extra and (not only or (today.toordinal() // 2 + only.index(slot)) % 2):
        return None
    return next_game(channel_name, games)


def recent_games(channel_name, exclude=None):
    """Split games of the scripts made so far, oldest first (both platforms). Posted scripts are ordered by when they
    were posted; scripts not posted yet (just written, still rendering) count as the newest, ordered by commit time."""
    import subprocess
    import time
    sd = scripts_dir(channel_name)
    posted = read_json(state_dir(channel_name) / "posted.json", {})
    committed = {}
    try:   # first commit time of each script (shallow clones only know the last commit: then file times decide)
        out = subprocess.run(["git", "log", "--format=@%ct", "--name-only", "--", str(sd)], capture_output=True,
                             text=True, timeout=20, cwd=str(sd)).stdout
        ts = 0
        for line in out.splitlines():
            if line.startswith("@"):
                ts = int(line[1:])
            elif line.endswith(".json"):
                committed[line.rsplit("/", 1)[-1][:-5]] = ts    # git log is newest first: keep the oldest
    except Exception:
        pass
    rows = []
    for p in sd.glob("*.json"):
        if p.stem == exclude:
            continue
        g = read_json(p, {}).get("split")
        if not g:
            continue
        at = (posted.get(p.stem) or {}).get("at")
        when = committed.get(p.stem) or p.stat().st_mtime
        if not at and time.time() - when > 6 * 3600:
            continue   # never posted and >6h old (e.g. a render that keeps failing): it isn't "the latest video"
        rows.append((0 if at else 1, at or "", when, p.stem, g))
    return [r[4] for r in sorted(rows)]


def next_game(channel_name, games=None, exclude=None):
    """Least recently used game across both platforms (Kieron 2026-11-26: no game again within 3-4 videos; with 50
    games each one comes round about every 50 videos). Games never used yet go first, in rotation order."""
    from .gamelist import BANNED, NO_REPEAT, PRIORITY, ROTATION, next_kind, pool
    recent = recent_games(channel_name, exclude)
    for g in PRIORITY:      # a brand-new one Kieron asked to see next
        if g not in recent and g not in BANNED:
            return g
    # strict cycle (Kieron 2026-11-27): game, brainrot animation, stick figure animation, repeat
    due = set(pool(next_kind(recent)))
    games = [g for g in (games or ROTATION) if g not in BANNED and g in due] or [g for g in ROTATION if g in due]
    last = {g: i for i, g in enumerate(recent)}
    pick = min(games, key=lambda g: (last.get(g, -1), games.index(g)))
    assert pick not in recent[-NO_REPEAT:] or len(games) <= NO_REPEAT, "rotation too small for the no-repeat window"
    return pick


def split_default(channel_name, now=None):
    """Game for a script that didn't ask for one while every video is split screen (render-time safety net)."""
    now = now or datetime.now(LONDON)
    t = read_json(state_dir(channel_name) / "experiments.json", {}).get("split_test") or {}
    if not (t.get("all") and t.get("active", True) and date.fromisoformat(t["start"]) <= now.date()):
        return None
    return next_game(channel_name, t.get("games"))


def own_slot(channel_name, vid, now=None):
    """The slot a script names for itself today ("slot_date" + "slot"), while that slot is still ahead."""
    now = now or datetime.now(LONDON)
    d = read_json(scripts_dir(channel_name) / f"{vid}.json", {})
    slot = d.get("slot")
    if os.environ.get("FORCE_SLOT") or slot is None or d.get("slot_date") != now.date().isoformat():
        return None
    return slot if slot * 60 > now.hour * 60 + now.minute else None


def filled_by(channel_name, now=None):
    """Id of a video already made for this run's slot today, else None, so a slot is never posted twice.
    A slot counts as filled when a script names it ("slot_date" + "slot", used for hand-made requests) or
    when state/<ch>/posted.json shows a post submitted today that was aimed at the same slot."""
    ch = channel(channel_name)
    now = now or datetime.now(LONDON)
    slot = current_slot(ch, now)
    if slot is None:
        return None
    today = now.date().isoformat()
    for p in scripts_dir(channel_name).glob("*.json"):
        d = read_json(p, {})
        if d.get("slot_date") == today and d.get("slot") == slot:
            return p.stem
    for vid, rec in read_json(state_dir(channel_name) / "posted.json", {}).items():
        if rec.get("retries"):
            continue   # a late re-post of an older slot's video, not this slot's own
        own = read_json(scripts_dir(channel_name) / f"{vid}.json", {})
        if own.get("slot_date") == today and own.get("slot") not in (None, slot):
            continue   # posted early for a later slot it names, so this slot is still free
        try:
            at = datetime.fromisoformat(rec.get("at", "")).astimezone(LONDON)
        except (TypeError, ValueError):
            continue
        if at.date() == now.date() and current_slot(ch, at) == slot:
            return vid
    return None


def plan(channel_name, now=None):
    ch = channel(channel_name)
    now = now or datetime.now(LONDON)
    early = early_slot(channel_name, now)
    if early is not None:
        now = _at(now, early)
    plats = platforms_for(ch, now, quiet=True)
    # Kieron 2026-11-20: TikTok-only videos open on a bold statement, not a question (YouTube keeps the question)
    opener = "statement" if plats == ["tiktok"] else "question"
    return {"slot": current_slot(ch, now), "early": early is not None, "date": now.date().isoformat(), "platforms": plats, "opener": opener,
            "format": format_for(channel_name, now), "length": length_for(channel_name, now), "split": split_for(channel_name, now), "filled_by": filled_by(channel_name, now)}
