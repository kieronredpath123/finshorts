"""Pre-push check for a new script: `python run.py check scripts/finance/<id>.json`.

Catches the things that make a channel look mass-produced (same hook or analysis angle as the last two
videos, stock phrases repeated video after video, no money angle, no opinion) plus the hard rules
(word count, retired outro, title/hashtag limits). Stdlib only, so the scheduled session can run it without
installing anything. Prints ERROR lines (fix before pushing) and WARN lines (fix unless there's a reason).
"""
import json
import re
from pathlib import Path

from .config import QUOTE_PLATFORMS, read_json, scripts_dir, state_dir

HOOK_TYPES = {"name_number", "question", "contrarian", "you", "consequence"}
ANALYSIS_TYPES = {"history", "follow_money", "bull_bear", "prediction", "myth", "scale", "ripple"}
REQUIRED = ["id", "source", "headline", "url", "title_card", "hook_type", "analysis_type", "script",
            "callouts", "visuals", "yt_title", "caption", "description", "hashtags"]
SIGN_OFF = "follow for tomorrow's market story in sixty seconds"

# Phrases the first ~30 scripts leaned on so often that they became a template. Retired 19 Nov 2026.
RETIRED = ["my take", "here's why that matters", "here's where you come in", "here's why wall street cares",
           "so why should your wallet care", "so why should a money channel care", "watch two things",
           "watch for one thing", "so watch the", "here's the thing", "why should you care",
           "what happens next", "this is a warning sign"]

# A spoken label that marks the take as opinion (any one of these, or similar first-person framing).
OPINION = re.compile(r"\b(i think|i reckon|i'd|i would|i'm|i don't|i doubt|i suspect|i'll bet|i bet|my read|"
                     r"my guess|my bet|my view|honestly|if you ask me|personally|in my view|opinion|"
                     r"my money's on|call me|i'm calling)\b", re.I)


def _words(text):
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


def recent_scripts(ch, exclude, n):
    """The last n scripts in posting order (used.json order, then any not yet rendered)."""
    sd = scripts_dir(ch)
    order = [u["id"] if isinstance(u, dict) else u for u in read_json(state_dir(ch) / "used.json", [])]
    seen = set(order)
    order += sorted(p.stem for p in sd.glob("*.json") if p.stem not in seen)
    out = []
    for vid in reversed(order):
        if vid == exclude:
            continue
        sc = read_json(sd / f"{vid}.json", None)
        if sc:
            out.append(sc)
        if len(out) == n:
            break
    return out


def trump_led(sc):
    """A video whose main face is Trump: visuals[0] is Trump or the title card leads with him."""
    v0 = (sc.get("visuals") or [{}])[0]
    q = (v0.get("q", "") if isinstance(v0, dict) else str(v0)).lower()
    return "trump" in q or "trump" in " ".join(_words(sc.get("title_card", ""))[:4])


def _ngrams(text, k=4):
    w = _words(text)
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


def _in_source(text, source):
    """Every fragment of the quote (split on ...) appears word for word in the source text."""
    src = " ".join(_words(source))
    frags = [f for f in re.split(r"\.\.\.|…", text) if _words(f)]
    return bool(frags) and all(" ".join(_words(f)) in src for f in frags)


def check_quotes(sc, ch, low):
    """Quote cards (SCRIPT_GUIDE "Quote cards"): exact words a source reports, never invented or paraphrased."""
    errors, warns = [], []
    quotes = sc.get("quotes") or []
    if not quotes:
        return errors, warns
    if not isinstance(quotes, list):
        return ["`quotes` must be a list"], warns
    if len(quotes) > 2:
        errors.append(f"{len(quotes)} quote cards; max 2 per video")
    cand = next((c for c in read_json(state_dir(ch) / "candidates.json", []) if c.get("id") == sc.get("id")), None)
    source = f"{cand.get('headline', '')} {cand.get('summary', '')}" if cand else \
        f"{sc.get('headline', '')} {sc.get('summary', '')}"
    spoken = set(_words(low))
    for i, q in enumerate(quotes):
        tag = f"quote {i + 1}"
        if not isinstance(q, dict):
            errors.append(f"{tag} must be an object")
            continue
        for f in ("name", "platform", "text", "at"):
            if not q.get(f):
                errors.append(f"{tag}: missing `{f}`")
        if q.get("platform") and q["platform"] not in QUOTE_PLATFORMS:
            errors.append(f"{tag}: platform `{q['platform']}` not one of {sorted(QUOTE_PLATFORMS)}")
        text = str(q.get("text") or "")
        n = len(_words(text))
        if n > 35:
            errors.append(f"{tag}: {n} words; keep quotes to 35 words or fewer (use ... to cut)")
        if q.get("at") and _words(q["at"]) and not any(w.startswith(_words(q["at"])[0]) for w in spoken):
            errors.append(f"{tag}: `at` word \"{q['at']}\" is not spoken in the script")
        sn = (_words(q.get("name", "")) or [""])[-1]
        if sn and sn not in spoken:
            warns.append(f"{tag}: the narration never names {q.get('name')}; say who posted it")
        if text and not _in_source(text, source):
            if q.get("from") == "kieron":
                warns.append(f"{tag}: not in the headline/summary; OK only because Kieron supplied these exact words")
            else:
                errors.append(f"{tag}: \"{text[:60]}\" is not word for word in the candidate's headline/summary. "
                              "Quote only exact words a source reports (cut with ...), or drop the card")
        h = str(q.get("handle") or "")
        if h and not re.fullmatch(r"@[A-Za-z0-9_.]{1,30}", h):
            errors.append(f"{tag}: handle `{h}` should look like @name (or leave it out)")
    return errors, warns


def check(path, ch="finance"):
    errors, warns = [], []
    try:
        sc = json.loads(Path(path).read_text())
    except Exception as e:
        return [f"not valid JSON: {e}"], []

    for f in REQUIRED:
        if not sc.get(f):
            errors.append(f"missing field `{f}`")
    if sc.get("format") == "asmr":
        errors.append("ASMR is stopped: remove \"format\": \"asmr\"")

    if sc.get("format") == "whiteboard":
        errors.append("whiteboard style is stopped (no views): remove \"format\": \"whiteboard\"")
    if sc.get("format") == "explainer" and not (sc.get("slot_date") and sc.get("slot")):
        # one-off animated explainer (Kieron 2026-11-30, Spain 15:00 only): never the scheduled runs' default
        errors.append("explainer animation is a one-off for slots Kieron asks for by hand: remove \"format\": \"explainer\"")
    elif sc.get("format") == "explainer" and not sc.get("scenes"):
        errors.append("format explainer needs a \"scenes\" list")
    # whiteboard board scenes (SCRIPT_GUIDE "Whiteboard style")
    from .icons import ICONS
    for v in sc.get("visuals") or []:
        if isinstance(v, dict):
            if v.get("icon") and v["icon"] not in ICONS:
                errors.append(f"visual icon `{v['icon']}` is not one of the doodles listed in SCRIPT_GUIDE.md")
            if v.get("text") and len(str(v["text"]).split()) > 7:
                warns.append(f"board heading `{v['text']}` is long; keep it to 2-6 words")

    script = sc.get("script", "")
    low = script.lower().replace("’", "'")
    n = len(script.split())
    length = sc.get("length")
    lo, hi = (110, 135) if length == 40 else (195, 230)   # fast pace (27 Nov): quicker voice, so aim 200-230 words
    if not lo <= n <= hi:
        errors.append(f"script is {n} words; needs {lo}-{hi}" + (" (length 40)" if length == 40 else ""))
    if SIGN_OFF in low or "follow for tomorrow" in low:
        # retired 25 Nov: the same outro on every video is a template tell and a cue to swipe away
        errors.append("the old sign-off is retired: end on the loop line / comment question instead (SCRIPT_GUIDE step 6)")

    recent = recent_scripts(ch, sc.get("id"), 7)
    # Trump anchor (Kieron 2026-11-20): about a third of videos, never back to back, at most 3 in any 8 in a row
    if trump_led(sc):
        if recent and trump_led(recent[0]):
            errors.append("Trump led the previous video too: pick another mega-name story (never two Trump videos in a row)")
        elif sum(trump_led(r) for r in recent[:7]) >= 3:
            errors.append("already 3 Trump-led videos in the last 7: pick another mega-name story this time")
    last2 = recent[:2]
    ht, at = sc.get("hook_type"), sc.get("analysis_type")
    if ht and ht not in HOOK_TYPES:
        errors.append(f"hook_type `{ht}` not one of {sorted(HOOK_TYPES)}")
    if ht and ht in {r.get("hook_type") for r in last2}:
        errors.append(f"hook_type `{ht}` was used in one of the last two scripts: pick another")
    if at and at not in ANALYSIS_TYPES:
        errors.append(f"analysis_type `{at}` not one of {sorted(ANALYSIS_TYPES)}")
    if at and at in {r.get("analysis_type") for r in last2}:
        errors.append(f"analysis_type `{at}` was used in one of the last two scripts: pick another")

    # The analysis itself
    if not re.search(r"\b(you|your|you're)\b", low):
        errors.append("no line about the viewer's money: say what this means for *you* (pension, prices, job...)")
    if not OPINION.search(script):
        errors.append("no spoken opinion label: frame the take as yours (\"I think\", \"Honestly?\", \"My bet\"...)")
    for p in RETIRED:
        if p in low:
            errors.append(f"retired stock phrase \"{p}\": say it a fresh way")
    if not sc.get("data"):
        warns.append("no data cards: most videos should show at least one number from the story")
    e2, w2 = check_quotes(sc, ch, low)
    errors += e2
    warns += w2

    # Template check: 4-word phrases this script shares with 2+ of the last 6 (names and numbers aside)
    body = low.replace(SIGN_OFF, "")
    mine = _ngrams(body)
    counts = {}
    for r in recent[:6]:
        for g in mine & _ngrams(r.get("script", "").lower().replace(SIGN_OFF, "")):
            counts[g] = counts.get(g, 0) + 1
    stale = sorted(g for g, c in counts.items() if c >= 2)
    if stale:
        warns.append("phrases repeated from recent videos (reword unless it's a name/number): "
                     + "; ".join(f"\"{g}\"" for g in stale[:8]))

    # Upload metadata limits
    yt = sc.get("yt_title", "")
    if len(yt) > 60:
        errors.append(f"yt_title is {len(yt)} chars (max 60)")
    if "#" in yt:
        errors.append("no hashtags in yt_title")
    tags = sc.get("hashtags") or []
    if not 6 <= len(tags) <= 8:
        errors.append(f"{len(tags)} hashtags; needs 6-8 (TikTok gets the first 4 + #finance = exactly 5)")
    if len(sc.get("caption", "")) > 150:
        errors.append("caption over 150 chars")
    if len(sc.get("title_card", "")) > 70:
        errors.append("title_card over 70 chars")
    if sc.get("split"):
        from .gamelist import BANNED, NO_REPEAT, PRIORITY, ROTATION, kind, next_kind
        from .schedule import recent_games
        everything = recent_games(ch, exclude=sc.get("id") or Path(path).stem)
        recent = everything[-NO_REPEAT:]
        due = next_kind(everything)
        if sc["split"] in BANNED:
            errors.append(f"split \"{sc['split']}\" is banned (Kieron found it below standard); use the game plan prints")
        elif sc["split"] not in ROTATION:
            errors.append(f"split \"{sc['split']}\" isn't a split-screen game; "
                          "only set split to what `python run.py plan` prints")
        elif sc["split"] in recent:
            errors.append(f"split \"{sc['split']}\" was used in the last {NO_REPEAT} videos ({', '.join(recent)}); "
                          "use the game `python run.py plan` prints")
        elif kind(sc["split"]) != due and not (sc["split"] in PRIORITY and sc["split"] not in everything):
            errors.append(f"split \"{sc['split']}\" is a {kind(sc['split'])}, but this video is due a {due} "
                          "(cycle: game, brainrot, stick figure); use the one `python run.py plan` prints")
    if sc.get("opener") == "statement":
        if "?" in sc.get("title_card", ""):
            errors.append("opener is statement: title_card must be a bold statement, not a question")
        if sc.get("hook_type") == "question":
            errors.append("opener is statement: hook_type can't be \"question\"")
        first = re.split(r"(?<=[.!?])\s", script.strip(), maxsplit=1)[0] if script.strip() else ""
        if first.endswith("?"):
            errors.append("opener is statement: the first sentence must not be a question")
    return errors, warns


def main(paths, ch="finance"):
    bad = False
    for p in paths:
        errors, warns = check(p, ch)
        for e in errors:
            print(f"ERROR {p}: {e}")
        for w in warns:
            print(f"WARN  {p}: {w}")
        if not errors:
            print(f"OK    {p}" + (" (with warnings)" if warns else ""))
        bad = bad or bool(errors)
    return 1 if bad else 0
