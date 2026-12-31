"""Pre-push check for a new script: `python run.py check scripts/finance/<id>.json`.

Catches the things that make a channel look mass-produced (same hook or analysis angle as the last two
videos, stock phrases repeated video after video, no money angle, no opinion) plus the hard rules
(word count, retired outro, title/hashtag limits). Stdlib only, so the scheduled session can run it without
installing anything. Prints ERROR lines (fix before pushing) and WARN lines (fix unless there's a reason).
"""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from .config import QUOTE_PLATFORMS, channel, read_json, scripts_dir, state_dir
from .schedule import LONDON, early_slot, plan

HOOK_TYPES = {"name_number", "question", "contrarian", "you", "consequence"}
ANALYSIS_TYPES = {"history", "follow_money", "bull_bear", "prediction", "myth", "scale", "ripple"}
REQUIRED = ["id", "source", "headline", "url", "title_card", "hook_type", "analysis_type", "shape", "ending", "script",
            "visuals", "yt_title", "caption", "description", "hashtags"]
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


# Payout rules (30 Dec 2026, SCRIPT_GUIDE.md "Payout rules"). YouTube won't pay a channel whose videos look "made with a
# template". Of the 40 scripts before this rule, 34 had an "I'm wrong if" line and all 30 newest ended on a question.
SHAPES = {"take_first", "clues", "timeline", "two_sides", "one_thing"}
ENDINGS = {"question", "prediction", "verdict", "callback", "flip"}
VIEW_LABELS = {"MY VIEW", "THE CATCH", "FOR YOU", "BEEN HERE BEFORE", "THE OTHER SIDE", "THE NUMBER", "THE VERDICT"}
# Allowed, but not if either of the last two scripts used it.
HABITS = {
    "\"I'm wrong if\" line": re.compile(
        r"\b(i'm|i was|i am|i got (it|this)|got it|proves? me|i called (it|this)|admit i'm) (wrong|badly|too \w+)\b"),
    "\"my bet\" line": re.compile(r"\bmy (bet|prediction|call|guess)\b|\bi'd bet\b|\bi'm calling it\b"),
}
# YouTube also refuses AI personas that present as a human expert advising on finance, law, health or politics.
PERSONA = re.compile(r"\b(as an? (\w+ )?(analyst|trader|economist|banker|adviser|advisor|expert)|i work (in|at|for)|"
                     r"i used to work|in my (job|career|line of work)|at my desk|my (clients?|colleagues|boss|portfolio|"
                     r"mortgage|pension|salary)|i (trade|invest|own shares)|trust me)\b", re.I)
ADVICE = re.compile(r"\b(you should|you need to|i'd|i would|you'd better|make sure you) "
                    r"(buy|sell|invest|short|dump|hold|put your|move your|switch your|vote)\b", re.I)


def ending_of(sc):
    """How a script closes. Scripts from before the `ending` field count as a question if they end on one."""
    return sc.get("ending") or ("question" if str(sc.get("script", "")).strip().endswith("?") else None)


def check_payout(sc, low, last2):
    """The parts of YouTube's and TikTok's payout rules a script can be checked for."""
    errors, warns = [], []
    for field, allowed in (("shape", SHAPES), ("ending", ENDINGS)):
        v = sc.get(field)
        if v and v not in allowed:
            errors.append(f"{field} `{v}` not one of {sorted(allowed)}")
        elif v and v in {(ending_of(r) if field == "ending" else r.get(field)) for r in last2}:
            errors.append(f"{field} `{v}` was used in one of the last two scripts: pick another")
    ends_q = low.strip().endswith("?")
    if sc.get("ending") == "question" and not ends_q:
        errors.append("ending is question, but the script doesn't end on one")
    elif sc.get("ending") in ENDINGS - {"question"} and ends_q:
        errors.append(f"ending is {sc['ending']}, so don't close on a question (ask it in the description instead)")
    if sc.get("shape") == "take_first" and not OPINION.search(" ".join(low.split()[:60])):
        errors.append("shape is take_first: say your opinion within the first 60 words")
    for name, rx in HABITS.items():
        if rx.search(low) and any(rx.search(r.get("script", "").lower().replace("’", "'")) for r in last2):
            errors.append(f"{name} was in one of the last two scripts: make the point another way")
    text = " ".join([low, str(sc.get("description", "")), str(sc.get("caption", ""))]).replace("’", "'")
    m = PERSONA.search(text)
    if m:
        errors.append(f"\"{m.group()}\" makes the AI narrator sound like a real person or expert; cut it")
    m = ADVICE.search(text)
    if m:
        errors.append(f"\"{m.group()}\" is advice; say what happens, never what the viewer should do")
    beats = [b for b in sc.get("beats") or [] if isinstance(b, dict)]
    asks = [k for k, b in enumerate(beats) if b.get("question")]
    if sc.get("ending") == "question" and beats and not beats[-1].get("question"):
        errors.append("ending is question: the last beat needs \"question\"")
    elif sc.get("ending") in ENDINGS - {"question"} and asks:
        errors.append(f"ending is {sc['ending']}: no \"question\" beat, close on a \"view\" beat instead")
    labels = [b.get("view_label", "MY VIEW") for b in beats if b.get("view")]
    for x in sorted(set(labels) - VIEW_LABELS):
        errors.append(f"view_label `{x}` not one of {sorted(VIEW_LABELS)}")
    if len(labels) > 1 and len(set(labels)) == 1:
        errors.append("every view beat has the same label: give each its own `view_label`")
    links = {u for u in re.findall(r"https?://[^\s\"')]+", f"{sc.get('url', '')} {sc.get('figures_source', '')}")}
    if len(links) < 2:
        warns.append("only one source: add context from a second one and list its link in `figures_source`, "
                     "so the video isn't one article read aloud")
    return errors, warns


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
    q += " " + str((sc.get("intro") or {}).get("face", "")).lower()     # news-globe style: the intro face
    return "trump" in q or "trump" in " ".join(_words(sc.get("title_card", ""))[:4])


def _trump_next_door(sc, ch, now=None):
    """Morning runs make videos out of order, so also look at what goes out just before and after this one today."""
    now = now or datetime.now(LONDON)
    today = now.date().isoformat()
    slot = sc.get("slot") if sc.get("slot_date") == today else plan(ch, now)["slot"]
    booked = {d.get("slot"): d for p in scripts_dir(ch).glob("*.json") for d in [read_json(p, {})]
              if d.get("slot_date") == today and d.get("id") != sc.get("id")}
    for cfg in (channel(ch).get("platform_schedule") or {}).values():
        order = sorted(cfg.get("then") or cfg.get("slots") or [])
        if slot in order:
            i = order.index(slot)
            if any(trump_led(booked[s]) for s in order[max(0, i - 1):i] + order[i + 1:i + 2] if s in booked):
                return True
    return False


STALE = re.compile(r"\b(this morning|tonight|right now|earlier today|this afternoon|in the last hour|minutes ago)\b", re.I)


def check_slot(sc, ch, low, now=None):
    """A morning run's script must name its slot, or the video goes out straight away instead of this afternoon."""
    now = now or datetime.now(LONDON)
    today = now.date().isoformat()
    if early_slot(ch, now) is None or sc.get("id") in read_json(state_dir(ch) / "posted.json", {}):
        return [], []
    pl = plan(ch, now)
    if sc.get("slot_date") != today or sc.get("slot") is None:
        return ([] if pl["filled_by"] else
                [f"morning run: add \"slot_date\": \"{today}\" and \"slot\": {pl['slot']}"]), []
    m = STALE.search(low)
    return [], ([f"\"{m.group()}\" will be out of date when this goes public at {sc['slot']}:00: reword it"] if m else [])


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


# Animated explainer scenes (explainer.py). Required fields per scene type; the renderer lays everything out itself.
SCENE_FIELDS = {
    "portrait": ["name"], "versus": ["left", "right"], "logo": ["company"], "number": ["value", "label"],
    "chart": ["label", "move"], "bars": ["before", "after"], "icons": ["items"], "list": ["items"],
    "flow": ["from", "to"], "quote": ["name", "platform", "text"], "timeline": ["years", "label"],
    "key": ["label"], "ripple": ["ring", "center", "labels"], "wobble": ["label"], "coins": ["label"],
    "view": ["cards"], "fork": ["left", "right"], "question": ["lines"], "house": ["label"],
    "seats": ["mode"], "map": [],
}
FACE = ("portrait", "versus")


def _spoken_order(words, at, after):
    """Mirror of explainer._find: index of the first spoken word at/after `after` that matches `at`."""
    t = re.sub(r"[^a-z0-9]", "", (at or "").lower().split()[0]) if (at or "").split() else ""
    if not t:
        return None
    for j in range(after, len(words)):
        w = re.sub(r"[^a-z0-9]", "", words[j])
        if w and (w.startswith(t) or t.startswith(w) and len(w) >= 3):
            return j
    return None


def _figures(text):
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*", str(text))}


def check_scenes(sc, ch, low):
    errors, warns = [], []
    scenes = sc.get("scenes")
    if sc.get("format") != "explainer":
        return errors, warns
    if not isinstance(scenes, list) or not scenes:
        return ["format explainer needs a \"scenes\" list"], warns
    from .icons import ICONS
    words = low.replace("’", "'").split()
    n = len(scenes)
    lo = 7 if sc.get("length") == 40 else 11
    if n < lo:
        errors.append(f"{n} scenes; use at least {lo} so the picture changes every few seconds (aim 12-18)")
    if n > 26:
        errors.append(f"{n} scenes; keep it to 26 or fewer")
    s0 = scenes[0] if isinstance(scenes[0], dict) else {}
    if s0.get("type") not in FACE or not (s0.get("person") or s0.get("photo") or (isinstance(s0.get("left"), dict) and s0["left"].get("person"))):
        errors.append("scenes[0] must be the famous face: a portrait (or versus) with \"person\": \"<full name>\" "
                      "(face-first opening)")
    last = scenes[-1] if isinstance(scenes[-1], dict) else {}
    if last.get("type") not in ("question", "fork"):
        warns.append("end on a \"question\" scene showing the pick-a-side comment question")
    cand = next((c for c in read_json(state_dir(ch) / "candidates.json", []) if c.get("id") == sc.get("id")), None)
    source = f"{sc.get('headline', '')} {sc.get('summary', '')} " + \
        (f"{cand.get('headline', '')} {cand.get('summary', '')}" if cand else "")
    src_figs = _figures(source)
    pos = 0
    types = []
    for k, x in enumerate(scenes):
        tag = f"scene {k + 1}"
        if not isinstance(x, dict):
            errors.append(f"{tag} must be an object")
            continue
        typ = x.get("type")
        types.append(typ)
        tag += f" ({typ})"
        if typ not in SCENE_FIELDS:
            errors.append(f"{tag}: unknown type; use one of {sorted(SCENE_FIELDS)}")
            continue
        for f in SCENE_FIELDS[typ]:
            if x.get(f) in (None, "", []):
                errors.append(f"{tag}: missing `{f}`")
        if typ == "map" and "spain" not in low:
            errors.append(f"{tag}: the map only draws Spain; use an icons scene with the globe icon instead")
        if typ == "seats" and not sc.get("figures_source"):
            warns.append(f"{tag}: the parliament chart is 350 seats (Spain); only for elections with those seats")
        if k:
            j = _spoken_order(words, x.get("at"), pos)
            if not x.get("at"):
                errors.append(f"{tag}: missing `at` (the spoken word where it cuts in)")
            elif j is None:
                errors.append(f"{tag}: `at` word \"{x['at']}\" isn't spoken after the previous scene's word")
            else:
                pos = j + 1
        ev_pos = pos
        for e in x.get("events") or []:
            if isinstance(e, dict) and e.get("at"):
                j = _spoken_order(words, e["at"], max(0, ev_pos - 1))
                if j is None:
                    warns.append(f"{tag}: event word \"{e['at']}\" not found after the scene starts; it won't fire")
                else:
                    ev_pos = j + 1
        if typ in ("icons", "list"):
            items = x.get("items") or []
            if not 1 <= len(items) <= (3 if typ == "icons" else 4):
                errors.append(f"{tag}: {len(items)} items; icons take 1-3, list 2-4")
            for it in items:
                icon = it[0] if isinstance(it, (list, tuple)) else (it.get("icon") if isinstance(it, dict) else None)
                if typ == "icons" and icon not in ICONS:
                    errors.append(f"{tag}: icon `{icon}` isn't one of: {', '.join(sorted(ICONS))}")
        if typ == "flow":
            for f in ("from_icon", "to_icon"):
                if x.get(f) and x[f] not in ICONS:
                    errors.append(f"{tag}: {f} `{x[f]}` isn't a known icon")
        # numbers on screen come only from the story (or a figures_source the author listed for hand-made scripts)
        shown = [x.get("value"), x.get("move"), x.get("amount"), x.get("delta")]
        if typ == "bars":
            shown += [x[b][2] for b in ("before", "after") if isinstance(x.get(b), list) and len(x[b]) > 2]
        for v in shown:
            if v and not sc.get("figures_source"):
                miss = _figures(v) - src_figs
                if miss:
                    errors.append(f"{tag}: figure \"{v}\" isn't in the headline/summary. Only show numbers the "
                                  "story gives (a word like \"SINKING\" is fine)")
    for a, b, c in zip(types, types[1:], types[2:]):
        if a == b == c and a not in ("ripple",):
            warns.append(f"three {a} scenes in a row; vary the animation")
            break
    return errors, warns


FIRST_CUT_WORD = 10        # beat 2 must start by this spoken word (~3s at the fast-pace voice, ~3.4 words a second)
FIRST_SENTENCE_MAX = 10


def check_beats(sc, ch, low):
    """News-globe style (default since 2 Dec 2026, Kieron: "Try make the videos like this. It looks much better")."""
    errors, warns = [], []
    if sc.get("format") != "newsglobe":
        return errors, warns
    beats = sc.get("beats")
    if not isinstance(beats, list) or not beats:
        return ["format newsglobe needs an \"intro\" and a \"beats\" list (SCRIPT_GUIDE.md \"News globe\")"], warns
    from .newsglobe import FLAG_NAMES, shape
    words = low.replace("’", "'").split()
    n = len(beats)
    lo = 7 if sc.get("length") == 40 else 10
    if n < lo:
        errors.append(f"{n} beats; use at least {lo} so the globe moves every few seconds (aim 11-16)")
    if n > 22:
        errors.append(f"{n} beats; keep it to 22 or fewer")
    intro = sc.get("intro") or {}
    if not intro.get("face"):
        errors.append("intro needs \"face\": \"<full name>\" (face-first opening: the famous person's photo on frame one)")
    if not intro.get("big"):
        errors.append("intro needs a \"big\" title line, e.g. [[\"1930\", \"red\"], [\"- 2026\", \"white\"]]")
    # every headline card must be a real headline as published (from the feed), never written by us
    known = {sc.get("headline", "")}
    for f in ("candidates.json", "used.json"):
        for c in read_json(state_dir(ch) / f, []):
            if isinstance(c, dict) and c.get("headline"):
                known.add(c["headline"])
    known |= set(sc.get("extra_headlines") or [])
    canon = lambda h: re.sub(r"[^a-z0-9]", "", str(h).lower().replace("’", "'"))
    known_c = {canon(h) for h in known if h}
    cand = next((c for c in read_json(state_dir(ch) / "candidates.json", []) if c.get("id") == sc.get("id")), None)
    src = f"{sc.get('headline', '')} {sc.get('summary', '')} " + (f"{cand.get('headline', '')} {cand.get('summary', '')}" if cand else "")
    pos, cams, first_cut = 0, set(), None
    for k, b in enumerate(beats):
        tag = f"beat {k + 1}"
        if not isinstance(b, dict):
            errors.append(f"{tag} must be an object")
            continue
        if k:
            j = _spoken_order(words, b.get("at"), pos)
            if not b.get("at"):
                errors.append(f"{tag}: missing `at` (the spoken word where it starts)")
            elif j is None:
                errors.append(f"{tag}: `at` word \"{b['at']}\" isn't spoken after the previous beat's word")
            else:
                pos = j + 1
                if k == 1:
                    first_cut = j
        cam = b.get("cam")
        if cam is not None:
            ok = isinstance(cam, list) and len(cam) == 3 and all(isinstance(v, (int, float)) for v in cam)
            if not ok or not (-180 <= cam[0] <= 180 and -80 <= cam[1] <= 80 and 0.8 <= cam[2] <= 12):
                errors.append(f"{tag}: cam must be [lon, lat, zoom] with zoom 0.8-12 (1 globe, 2 continent, 4 country, 7-9 a US state)")
            else:
                cams.add(tuple(cam))
        elif not b.get("areas") and k:
            warns.append(f"{tag}: no cam and no areas; the camera stays where it was")
        for a in b.get("areas") or []:
            if not isinstance(a, dict) or not shape(a.get("name", "")):
                errors.append(f"{tag}: area `{a.get('name') if isinstance(a, dict) else a}` isn't a country/US state name the map knows "
                              "(Natural Earth names, e.g. \"United States of America\", \"Libya\", \"Nebraska\")")
            elif str(a.get("fill", "red")).startswith("flag:") and a["fill"][5:] not in FLAG_NAMES:
                errors.append(f"{tag}: flag fill `{a['fill']}` unknown; use one of {sorted('flag:' + c for c in FLAG_NAMES)} or red/blue/gold")
        for p in b.get("pins") or []:
            ll = p.get("ll") if isinstance(p, dict) else None
            if not (isinstance(ll, list) and len(ll) == 2 and -180 <= ll[0] <= 180 and -90 <= ll[1] <= 90):
                errors.append(f"{tag}: pin needs \"ll\": [lon, lat] (longitude first)")
        for a in b.get("arcs") or []:
            if not (isinstance(a, dict) and isinstance(a.get("from"), list) and isinstance(a.get("to"), list)):
                errors.append(f"{tag}: arc needs \"from\" and \"to\" as [lon, lat]")
        for f in b.get("flags") or []:
            if f not in FLAG_NAMES:
                errors.append(f"{tag}: flag `{f}` unknown; drawn flags: {sorted(FLAG_NAMES)}")
        card = b.get("card")
        if card:
            if not card.get("source") or not card.get("headline"):
                errors.append(f"{tag}: card needs `source` and `headline`")
            elif canon(card["headline"]) not in known_c:
                errors.append(f"{tag}: card headline isn't a real headline from candidates.json/used.json. Copy one word "
                              "for word (any outlet covering this story), or drop the card")
            if card.get("number") and not sc.get("figures_source"):
                miss = _figures(card["number"]) - _figures(src + " " + card.get("headline", ""))
                if miss:
                    errors.append(f"{tag}: number \"{card['number']}\" isn't in the story's headline/summary or the card's headline")
    if len(cams) < 3:
        warns.append(f"only {len(cams)} different camera positions; fly to each place the narration names")
    # TikTok first 3 seconds (3 Dec 2026, TikTok stats since 25 Nov: 31% of viewers gone by second 1, 49% by second 2,
    # 61% by second 3, and every video stalls near 190 views). The title frame must give way to the first fly-to by
    # about second 3, and the first sentence must land the stakes fast. Hard rule on TikTok-only videos, advice elsewhere.
    # Kieron 9 Dec: "merge only for TikTok": videos YouTube also gets are left as they were (no warning either).
    tiktok_only = sc.get("opener") == "statement" or sc.get("length") in (40, 60)
    rule = errors if tiktok_only else []
    if first_cut is not None and first_cut >= FIRST_CUT_WORD:
        rule.append(f"beat 2 starts on spoken word {first_cut + 1}; start it by word {FIRST_CUT_WORD} (~3 seconds) so "
                    "the title frame gives way to the first fly-to before viewers swipe (SCRIPT_GUIDE.md \"TikTok first 3 seconds\")")
    first = re.split(r"(?<=[.!?])\s", low.strip(), maxsplit=1)[0] if low.strip() else ""
    if len(first.split()) > FIRST_SENTENCE_MAX:
        rule.append(f"first sentence is {len(first.split())} words; keep it to {FIRST_SENTENCE_MAX} or fewer: name + "
                    "what happened + the stakes (SCRIPT_GUIDE.md \"TikTok first 3 seconds\")")
    return errors, warns


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()


def _say(n):
    """Whole number -> the ways it can be spoken ("2014" is "twenty fourteen" or "two thousand and fourteen")."""
    def small(k):
        if k < 20:
            return _ONES[k]
        if k < 100:
            return _TENS[k // 10] + (f" {_ONES[k % 10]}" if k % 10 else "")
        return f"{_ONES[k // 100]} hundred" + (f" {small(k % 100)}" if k % 100 else "")
    if n < 1000:
        ways = {small(n)}
        if 100 <= n < 200:
            ways |= {w.replace("one hundred", "a hundred") for w in ways}
        return ways
    if n < 1_000_000:
        rest = f" {small(n % 1000)}" if n % 1000 else ""
        ways = {f"{small(n // 1000)} thousand{rest}"}
        if n < 10000 and n % 1000 and n % 100 == 0:
            ways.add(f"{small(n // 100)} hundred")
        if 1100 <= n < 2100 and n % 100:
            ways |= {f"{small(n // 100)} {small(n % 100)}", f"{small(n // 100)} oh {small(n % 100)}"}
        return ways
    return set()


def _spoken_figure(fig, low):
    """Is this on-screen figure ("75", "0.6", "4,500") said in the narration, as digits or as words?"""
    fig = fig.replace(",", "").rstrip(".")
    fig = re.sub(r"[.]0+$", "", fig)
    plain = " ".join(w for w in re.findall(r"[a-z0-9.]+", low.replace(",", "").replace("-", " ")) if w != "and")
    plain = f" {re.sub(r'[.](?![0-9])', '', plain)} "
    if f" {fig} " in plain:
        return True
    whole, _, dec = fig.partition(".")
    ways = _say(int(whole or 0))
    if dec:
        tail = " ".join(_ONES[int(d)] for d in dec)
        ways = {f"{w} point {tail}" for w in ways} | ({f"point {tail}"} if whole in ("", "0") else set())
        if dec == "5":
            ways |= {f"{w} a half" for w in _say(int(whole or 0))}
    return any(f" {w} " in plain for w in ways) or not ways


def check_match(sc, low):
    """Does what's on screen match what's being said? (Kieron, 30 Dec 2026: "look for inconsistencies".)
    The clear mismatches a program can catch; the scheduled run reads the rest through by eye (CLAUDE.md step 4)."""
    errors, warns = [], []
    beats = [b for b in sc.get("beats") or [] if isinstance(b, dict)]
    if sc.get("format") != "newsglobe" or not beats:
        return errors, warns
    from .newsglobe import cam_px, project
    intro = sc.get("intro") or {}

    def plain(text):   # Erdoğan -> erdogan
        return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    said = _words(plain(low))
    spoken = set(said) | {w[:-2] for w in said if w.endswith("'s")}

    def named(person):
        return any(w in spoken for w in _words(plain(person)) if len(w) > 1)
    if intro.get("face") and not named(intro["face"]):
        errors.append(f"the opening shows {intro['face']}, but the script never names them")
    pos, words = 0, low.split()
    for k, b in enumerate(beats):
        tag = f"beat {k + 1}"
        j = _spoken_order(words, b.get("at"), pos) if k else 0
        pos = pos if j is None else j + (1 if k else 0)
        if b.get("face") and not named(b["face"]):
            warns.append(f"{tag} shows {b['face']}, but the script never names them: name them or drop the photo")
        cam = b.get("cam")
        if isinstance(cam, list) and len(cam) == 3 and all(isinstance(v, (int, float)) for v in cam):
            for p in b.get("pins") or []:
                ll = p.get("ll") if isinstance(p, dict) else None
                if isinstance(ll, list) and len(ll) == 2:
                    x, y, vis = project(ll[0], ll[1], cam_px(cam))
                    if not vis or not (0 <= x <= 1080 and 0 <= y <= 1920):
                        errors.append(f"{tag}: pin \"{p.get('label', '')}\" at {ll} is off screen for cam {cam}: "
                                      "check the coordinates (longitude first) or the camera")
        for p in b.get("pins") or []:
            if isinstance(p, dict) and p.get("at") and _spoken_order(words, p["at"], max(0, pos - 1)) is None:
                warns.append(f"{tag}: pin word \"{p['at']}\" isn't spoken after the beat starts, so it shows too early")
        shown = [("number", (b.get("card") or {}).get("number")), ("view", b.get("view")), ("question", b.get("question"))]
        for what, text in shown:
            for fig in sorted(_figures(text or "")):
                if not _spoken_figure(fig, low):
                    warns.append(f"{tag}: the {what} on screen shows {fig.rstrip('.')}, but the voice never says it (rounding is fine, a different "
                                 "number isn't)")
    big = " ".join(str(x[0]) for x in intro.get("big") or [] if isinstance(x, list) and x)
    for what, text in (("opening title", big), ("title_card", sc.get("title_card")), ("yt_title", sc.get("yt_title")),
                       ("caption", sc.get("caption"))):
        for fig in sorted(_figures(text or "")):
            if not _spoken_figure(fig, low):
                warns.append(f"{what} says {fig.rstrip('.')}, but the voice never does: make them agree")
    return errors, warns


def check(path, ch="finance"):
    errors, warns = [], []
    try:
        sc = json.loads(Path(path).read_text())
    except Exception as e:
        return [f"not valid JSON: {e}"], []

    for f in REQUIRED:
        if f == "visuals" and sc.get("format") == "newsglobe":
            continue   # the globe style draws its own pictures from "beats"
        if not sc.get(f):
            errors.append(f"missing field `{f}`")
    if sc.get("format") == "asmr":
        errors.append("ASMR is stopped: remove \"format\": \"asmr\"")

    if sc.get("format") == "whiteboard":
        errors.append("whiteboard style is stopped (no views): remove \"format\": \"whiteboard\"")
    # Kieron 2026-12-02 (after the Buffett globe sample): "Try make the videos like this. It looks much better".
    # Every new video is a news-globe video; the animated explainer, photo style and split-screen game are retired.
    if sc.get("format") != "newsglobe":
        errors.append("every video is a news-globe video now: add \"format\": \"newsglobe\", an \"intro\" and a "
                      "\"beats\" list (SCRIPT_GUIDE.md \"News globe\")")
    if sc.get("split"):
        errors.append("the split-screen game is retired (Kieron 30 Nov): remove \"split\"")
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
        elif _trump_next_door(sc, ch):
            errors.append("a Trump-led video already goes out right before or after this one today: pick another story")
    e2, w2 = check_slot(sc, ch, low)
    errors += e2
    warns += w2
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

    e2, w2 = check_payout(sc, low, last2)
    errors += e2
    warns += w2

    # The analysis itself
    if not re.search(r"\b(you|your|you're)\b", low):
        errors.append("no line about the viewer's money: say what this means for *you* (pension, prices, job...)")
    if not OPINION.search(script):
        errors.append("no spoken opinion label: frame the take as yours (\"I think\", \"Honestly?\", \"My bet\"...)")
    for p in RETIRED:
        if p in low:
            errors.append(f"retired stock phrase \"{p}\": say it a fresh way")
    e2, w2 = check_scenes(sc, ch, low)
    errors += e2
    warns += w2
    e2, w2 = check_beats(sc, ch, low)
    errors += e2
    warns += w2
    e2, w2 = check_match(sc, low)
    errors += e2
    warns += w2
    e2, w2 = check_quotes(dict(sc, quotes=(sc.get("quotes") or []) + [x for x in sc.get("scenes") or []
                                                                      if isinstance(x, dict) and x.get("type") == "quote"]),
                          ch, low)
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
    if sc.get("split") and False:   # split screen retired 30 Nov (error above); kept for old scripts' history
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
