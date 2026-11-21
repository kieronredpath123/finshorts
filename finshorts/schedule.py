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
    # whiteboard style (Kieron 21 Nov 2026): about 1 video in every 10, the rest stay in the photo style
    every = ch.get("whiteboard_every")
    if every:
        from .check import recent_scripts
        if not any(r.get("format") == "whiteboard" for r in recent_scripts(channel_name, None, every - 1)):
            return "whiteboard"
    return "standard"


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
    plats = platforms_for(ch, now, quiet=True)
    # Kieron 2026-11-20: TikTok-only videos open on a bold statement, not a question (YouTube keeps the question)
    opener = "statement" if plats == ["tiktok"] else "question"
    return {"slot": current_slot(ch, now), "platforms": plats, "opener": opener,
            "format": format_for(channel_name, now), "length": length_for(channel_name, now), "filled_by": filled_by(channel_name, now)}
