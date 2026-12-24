"""Channel analytics via Upload-Post (same API key as posting; no YouTube/TikTok sign-in needed).

  collect(ch)  pulls account stats (followers, daily views) and per-video stats for everything in posted.json
  report(ch)   writes reports/<ch>/latest.md (monetisation progress + what's working) and
               state/<ch>/analytics/insights.json (what the script writer uses to steer picks)

Stored under state/<ch>/analytics/:
  account.json  daily snapshots of followers/views per platform + a merged daily-views series that keeps
                growing past the API's 30-day window (needed for YouTube's 90-day Shorts views count)
  posts.json    per video, per platform: latest metrics + a small daily history of the headline numbers
"""
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import ROOT, channel, read_json, scripts_dir, state_dir, write_json
from .post import API, _headers

# Monetisation thresholds (checked 2026-11). TikTok Creator Rewards; YouTube Partner Program via Shorts.
GOALS = {
    "tiktok": {"followers": 10_000, "views": 100_000, "window": 30,
               "label": "TikTok Creator Rewards", "followers_word": "followers"},
    "youtube": {"followers": 1_000, "views": 10_000_000, "window": 90,
                "label": "YouTube Partner Program (Shorts route)", "followers_word": "subscribers"},
}
HISTORY_KEYS = ("views", "likes", "comments", "shares", "favorites", "new_followers",
                "average_time_watched", "full_video_watched_rate", "average_view_duration_seconds",
                "average_view_percentage", "watch_time_minutes")
NAMES = {"youtube": "YouTube", "tiktok": "TikTok"}
PACE = 3.2            # seconds between live per-post calls (API allows 100 per 5 minutes)
FRESH_DAYS = 45       # posts younger than this refresh every run; older ones weekly


def _adir(ch):
    d = state_dir(ch) / "analytics"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _get(path, params=None):
    r = requests.get(f"{API}{path}", headers=_headers(), params=params or {}, timeout=60)
    try:
        body = r.json()
    except ValueError:
        body = {"text": r.text[:300]}
    if r.status_code >= 400:
        raise RuntimeError(f"{path} -> {r.status_code}: {str(body)[:300]}")
    return body


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- collect

def _uploads(info):
    """Every upload that put this video online, oldest first. A re-post of the platform that failed replaces the
    posted.json record, so the platforms that worked the first time are only in its "previous" uploads."""
    earlier = [u for u in info.get("previous") or [] if u.get("request_id")
               and (not u.get("results") or any(x.get("success") for x in u["results"]))]
    return [u for u in earlier if u["request_id"] != info["request_id"]] + [info]


def collect(ch_name):
    ch = channel(ch_name)
    user = ch["upload_post_user"]
    today = date.today().isoformat()
    ad = _adir(ch_name)
    errors = []

    # account level
    acct = read_json(ad / "account.json", {"snapshots": {}, "daily_views": {}})
    try:
        body = _get(f"/analytics/{user}", {"platforms": ",".join(ch["platforms"])})
        snap = {}
        for p in ch["platforms"]:
            m = body.get(p) if isinstance(body.get(p), dict) else None
            if not m:
                continue
            snap[p] = {k: m.get(k) for k in ("followers", "views", "impressions", "reach", "likes", "comments",
                                             "shares", "profileViews", "watch_time_minutes",
                                             "average_view_duration_seconds") if m.get(k) is not None}
            series = acct["daily_views"].setdefault(p, {})
            for pt in m.get("reach_timeseries") or []:
                if pt.get("date") and _num(pt.get("value")) is not None:
                    series[pt["date"]] = _num(pt["value"])     # newer reads overwrite (late-arriving counts)
        acct["snapshots"][today] = snap
        acct["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        write_json(ad / "account.json", acct)
        print(f"account: {snap}")
    except Exception as e:
        errors.append(f"account: {e}")
        print(f"!! account analytics: {e}")

    # per video
    posted = read_json(state_dir(ch_name) / "posted.json", {})
    store = read_json(ad / "posts.json", {})
    now = datetime.now(timezone.utc)
    calls = 0
    for vid, info in posted.items():
        if info.get("visibility") != "public" or not info.get("request_id"):
            continue
        # scheduled posts (most of them, because of the ±25 min jitter) stay "queued" in posted.json,
        # so look every public post up by request_id; the response says where it actually went live
        posted_at = datetime.fromisoformat(info["at"])
        if (now - posted_at).total_seconds() < 900:
            continue
        age = (now - posted_at).days
        rec = store.setdefault(vid, {"posted_at": info["at"], "platforms": {}})
        last = rec.get("fetched_at")
        if age > FRESH_DAYS and last and (now - datetime.fromisoformat(last)).days < 7:
            continue
        done = False
        for n, up in enumerate(_uploads(info)):
            if calls:
                time.sleep(PACE)
            calls += 1
            try:
                body = _get(f"/uploadposts/post-analytics/{up['request_id']}")
            except Exception as e:
                errors.append(f"{vid}: {e}")
                print(f"!! {vid}: {e}")
                continue
            live = up["at"]
            ts = (body.get("post") or {}).get("upload_timestamp")
            try:
                if ts:
                    t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                    live = (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).isoformat(timespec="seconds")
            except ValueError:
                pass
            if n == 0:
                rec["posted_at"] = live   # when the video first went up
            for p, pm in (body.get("platforms") or {}).items():
                if not isinstance(pm, dict) or not (pm.get("success") or pm.get("post_metrics") or pm.get("platform_post_id")):
                    continue
                metrics = pm.get("post_metrics") or {}
                prec = rec["platforms"].setdefault(p, {"history": {}})
                if n:
                    prec["posted_at"] = live   # this platform only got it in a later re-post
                prec["post_id"] = pm.get("platform_post_id") or prec.get("post_id")
                prec["url"] = pm.get("post_url") or prec.get("url")
                if pm.get("post_metrics_error"):
                    prec["error"] = str(pm["post_metrics_error"])[:200]
                if metrics:
                    prec["metrics"] = metrics
                    prec.pop("error", None)
                    prec["history"][today] = {k: metrics[k] for k in HISTORY_KEYS if k in metrics}
            done = True
        if not done:
            continue
        rec["fetched_at"] = now.isoformat(timespec="seconds")
    write_json(ad / "posts.json", store)
    print(f"posts: refreshed {calls}, {len(errors)} errors")
    return errors


# ---------------------------------------------------------------- report

def _views_at_48h(prec, posted_at):
    """Views around 2 days after posting, so young and old videos compare fairly."""
    hist = prec.get("history") or {}
    target = (posted_at + timedelta(days=2)).date()
    best = None
    for d, h in hist.items():
        v = _num(h.get("views"))
        if v is None:
            continue
        gap = abs((date.fromisoformat(d) - target).days)
        if best is None or gap < best[0]:
            best = (gap, v)
    if best is None:
        return _num((prec.get("metrics") or {}).get("views"))
    return best[1]


def _topics(headline, ch):
    h = f" {headline.lower()} "
    out = []
    for kws in ch.get("keywords", {}).values():
        out += [k.strip() for k in kws if k in h]
    return out[:4]


def _slot(posted_at, ch):
    """The UK peak slot a post was aimed at (posts are submitted up to ~90 min before and land within ±25 min)."""
    t = posted_at.astimezone(ZoneInfo("Europe/London"))
    mins = t.hour * 60 + t.minute
    slots = ch.get("slots") or [t.hour]
    h = min(slots, key=lambda h: abs(h * 60 - mins - 30))
    return f"{int(h):02d}:{round(h % 1 * 60):02d}"


def _fmt(n):
    if n is None:
        return "n/a"
    n = float(n)
    if n >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    if n >= 10_000:
        return f"{n/1000:.1f}k"
    return f"{n:,.0f}"


def _bar(frac, width=20):
    frac = max(0.0, min(1.0, frac or 0))
    k = round(frac * width)
    return "█" * k + "░" * (width - k)


def monetisation(ch_name):
    ch = channel(ch_name)
    ad = _adir(ch_name)
    acct = read_json(ad / "account.json", {"snapshots": {}, "daily_views": {}})
    posts = read_json(ad / "posts.json", {})
    snaps = acct.get("snapshots", {})
    latest_day = max(snaps) if snaps else None
    today = date.today()
    out = {}
    for p in ch["platforms"]:
        g = GOALS.get(p)
        if not g:
            continue
        followers = _num(((snaps.get(latest_day) or {}).get(p) or {}).get("followers")) if latest_day else None
        series = acct.get("daily_views", {}).get(p, {})
        start = today - timedelta(days=g["window"])
        window = {d: v for d, v in series.items() if date.fromisoformat(d) > start}
        covered = len(window)
        chan_views = sum(window.values()) if window else None
        # channel-level daily views lag 2-3 days (YouTube especially), so also sum this window's videos
        vs = [_num(((r["platforms"].get(p) or {}).get("metrics") or {}).get("views")) for r in posts.values()
              if datetime.fromisoformat((r["platforms"].get(p) or {}).get("posted_at", r["posted_at"])).date() > start]
        vs = [v for v in vs if v is not None]
        vid_views = sum(vs) if vs else None
        if chan_views is not None and chan_views >= (vid_views or 0):
            views, source = chan_views, f"channel daily views ({covered} of {g['window']} days recorded)"
        else:
            views, source = vid_views, "sum of our videos' views; channel totals lag a few days"
        # pace: average of the last 7 recorded days
        last7 = sorted(series.items())[-7:]
        per_day = sum(v for _, v in last7) / len(last7) if last7 else None
        f_hist = sorted((d, _num((s.get(p) or {}).get("followers"))) for d, s in snaps.items())
        f_hist = [(d, v) for d, v in f_hist if v is not None]
        f_rate = None
        if len(f_hist) >= 2:
            (d0, v0), (d1, v1) = f_hist[max(0, len(f_hist) - 8)], f_hist[-1]
            days = (date.fromisoformat(d1) - date.fromisoformat(d0)).days or 1
            f_rate = (v1 - v0) / days
        out[p] = {
            "label": g["label"], "followers": followers, "followers_goal": g["followers"],
            "followers_word": g["followers_word"], "views": views, "views_goal": g["views"],
            "window_days": g["window"], "views_source": source, "views_per_day_7d": per_day,
            "followers_per_day_7d": f_rate,
            "met": bool(followers and views and followers >= g["followers"] and views >= g["views"]),
        }
    return out


def _group(rows, key):
    agg = {}
    for r in rows:
        vals = r[key] if isinstance(r[key], list) else [r[key]]
        for v in vals:
            if v:
                agg.setdefault(v, []).append(r["score"])
    return sorted(((k, sum(v) / len(v), len(v)) for k, v in agg.items()), key=lambda t: -t[1])


def report(ch_name):
    ch = channel(ch_name)
    ad = _adir(ch_name)
    posts = read_json(ad / "posts.json", {})
    now = datetime.now(timezone.utc)
    sdir = scripts_dir(ch_name)
    rows_by_p = {}
    for vid, rec in posts.items():
        sc = read_json(sdir / f"{vid}.json", {})
        meta = read_json(ROOT / "out" / f"{vid}.json", {})
        for p, prec in rec.get("platforms", {}).items():
            m = prec.get("metrics") or {}
            if not m:
                continue
            posted_at = datetime.fromisoformat(prec.get("posted_at", rec["posted_at"]))
            age_h = (now - posted_at).total_seconds() / 3600
            score = _views_at_48h(prec, posted_at)
            fy = next((x.get("percentage") for x in m.get("impression_sources") or []
                       if x.get("impression_source") == "For You"), None)
            ret = {str(x.get("second")): _num(x.get("percentage")) for x in m.get("retention") or []
                   if isinstance(x, dict)}
            rows_by_p.setdefault(p, []).append({
                "id": vid, "title": meta.get("youtube_title") or sc.get("title_card") or sc.get("headline", vid),
                "headline": sc.get("headline", ""), "source": sc.get("source") or meta.get("source"),
                "hook_type": sc.get("hook_type") or meta.get("hook_type"),
                "analysis_type": sc.get("analysis_type") or "none", "style": meta.get("style"),
                "format": sc.get("format") or meta.get("format") or "standard",
                "length": sc.get("length") or meta.get("length"),
                "opener": sc.get("opener") or "question", "split": sc.get("split") or meta.get("split"),
                "has_data": bool(sc.get("data")), "topics": _topics(sc.get("headline", ""), ch),
                "slot": _slot(posted_at, ch), "age_h": age_h,
                "views": _num(m.get("views")), "likes": _num(m.get("likes")),
                "comments": _num(m.get("comments")), "shares": _num(m.get("shares")),
                "new_followers": _num(m.get("new_followers")),
                "avg_watch": _num(m.get("average_time_watched") or m.get("average_view_duration_seconds")),
                "full_rate": _num(m.get("full_video_watched_rate")),
                "avg_pct": _num(m.get("average_view_percentage")),
                "duration": meta.get("duration"), "url": prec.get("url"),
                "for_you": _num(fy), "kept_2s": ret.get("2"), "posted_at": posted_at,
                "score": score or 0,
            })

    mon = monetisation(ch_name)
    L = [f"# {ch['name']} analytics", "", f"_Updated {now:%Y-%m-%d %H:%M} UTC. "
         "Figures come from Upload-Post; very new videos often show few or no numbers yet._", "",
         "## Monetisation progress", ""]
    L += target_lines(ch_name, mon, md=True)
    for p, m in mon.items():
        fw = m["followers_word"]
        L.append(f"**{m['label']}** {'— threshold met' if m['met'] else ''}")
        ff = (m["followers"] or 0) / m["followers_goal"]
        vf = (m["views"] or 0) / m["views_goal"]
        L.append(f"- {fw.capitalize()}: {_fmt(m['followers'])} / {_fmt(m['followers_goal'])} `{_bar(ff)}` {ff:.1%}")
        L.append(f"- Views, last {m['window_days']} days: {_fmt(m['views'])} / {_fmt(m['views_goal'])} "
                 f"`{_bar(vf)}` {vf:.2%}  ({m['views_source']})")
        pace = []
        if m["views_per_day_7d"]:
            need = m["views_goal"] / m["window_days"]
            pace.append(f"running at {_fmt(m['views_per_day_7d'])} views/day, needs ~{_fmt(need)}/day sustained")
        if m["followers_per_day_7d"] is not None:
            left = m["followers_goal"] - (m["followers"] or 0)
            r = m["followers_per_day_7d"]
            eta = f", ~{left / r:.0f} days to go at this rate" if r > 0 and left > 0 else ""
            pace.append(f"{r:+.1f} {fw}/day{eta}")
        if pace:
            L.append(f"- Pace: {'; '.join(pace)}")
        L.append("")

    progress_email(ch_name, mon)
    insights = {"updated": now.isoformat(timespec="seconds"), "monetisation": mon, "platforms": {}}
    for p, rows in sorted(rows_by_p.items()):
        mature = [r for r in rows if r["age_h"] >= 24]
        L += [f"## {NAMES.get(p, p)}: videos", "",
              "| Video | Age | Views | Likes | Avg watch | New followers |", "|---|---|---|---|---|---|"]
        for r in sorted(rows, key=lambda r: -(r["views"] or 0)):
            aw = f"{r['avg_watch']:.0f}s" + (f" ({r['avg_watch']/r['duration']:.0%})" if r["avg_watch"] and r["duration"] else "") \
                if r["avg_watch"] else "n/a"
            title = r["title"].replace("|", "/")
            L.append(f"| [{title}]({r['url']}) | {r['age_h']/24:.1f}d | {_fmt(r['views'])} | {_fmt(r['likes'])} | {aw} | {_fmt(r['new_followers'])} |")
        L.append("")
        pi = {"videos": len(rows), "mature_videos": len(mature)}
        if len(mature) >= 3:
            avg = sum(r["score"] for r in mature) / len(mature)
            pi["avg_views_48h"] = avg
            L += [f"### What's working on {NAMES.get(p, p)} (views ~48h after posting; {len(mature)} videos, avg {_fmt(avg)})", ""]
            for key, label in (("format", "Format"), ("opener", "Opener"), ("hook_type", "Hook type"), ("analysis_type", "Analysis angle"), ("source", "Source"), ("topics", "Topic keywords"),
                               ("style", "Visual style"), ("slot", "Posting hour (UK)")):
                g = [t for t in _group(mature, key) if t[2] >= 1]
                pi[key] = [{"value": k, "avg_views": round(a), "n": n} for k, a, n in g]
                if g:
                    L.append(f"- **{label}:** " + ", ".join(f"{k} {_fmt(a)} (n={n})" for k, a, n in g[:6]))
            top = sorted(mature, key=lambda r: -r["score"])
            pi["top"] = [{"id": r["id"], "headline": r["headline"], "views_48h": r["score"]} for r in top[:5]]
            pi["bottom"] = [{"id": r["id"], "headline": r["headline"], "views_48h": r["score"]} for r in top[-3:]]
            L += ["", "Small samples (n<3) are noise; trust a pattern only once it repeats.", ""]
        else:
            L += [f"_Need at least 3 videos older than a day on {p} before comparing what works._", ""]
        exp = experiment_lines(ch_name, p, rows)
        if exp:
            L += exp["lines"]
            pi["experiments"] = exp["data"]
        sp = split_lines(ch_name, p, rows)
        if sp:
            L += sp["lines"]
            pi["split_test"] = sp["data"]
        lt = length_lines(ch_name, p, rows)
        if lt:
            L += lt["lines"]
            pi["length_test"] = lt["data"]
        insights["platforms"][p] = pi

    rdir = ROOT / "reports" / ch_name
    rdir.mkdir(parents=True, exist_ok=True)
    text = "\n".join(L) + "\n"
    (rdir / "latest.md").write_text(text)
    write_json(ad / "insights.json", insights)
    print(text)
    return text


# ---------------------------------------------------------------- format experiments (state/<ch>/experiments.json)

def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = len(xs) // 2
    return xs[k] if len(xs) % 2 else (xs[k - 1] + xs[k]) / 2


def experiment_lines(ch_name, p, rows):
    """Compare each experiment format against standard videos posted over the same days on this platform."""
    exps = read_json(state_dir(ch_name) / "experiments.json", {})
    out, data = [], {}
    for name, e in exps.items():
        if name.startswith("_") or name in ("length_test", "split_test"):
            continue
        test = [r for r in rows if r["format"] == name]
        if not test:
            continue
        first = min(r["posted_at"] for r in test) - timedelta(days=1)
        last = max(r["posted_at"] for r in test) + timedelta(days=1)
        ctrl = [r for r in rows if r["format"] == "standard" and first <= r["posted_at"] <= last]

        def summ(rs):
            settled = [r for r in rs if r["age_h"] >= 24]
            watch = [r["avg_watch"] / r["duration"] for r in rs if r["avg_watch"] and r["duration"]]
            views = sum(r["views"] or 0 for r in rs)
            fol = sum(r["new_followers"] or 0 for r in rs)
            return {"n": len(rs), "settled": len(settled),
                    "median_views_48h": _median([r["score"] for r in settled]),
                    "avg_watch_pct": sum(watch) / len(watch) if watch else None,
                    "median_avg_watch_s": _median([r["avg_watch"] for r in rs]),
                    "kept_2s": _median([r["kept_2s"] for r in rs]),
                    "for_you": _median([r["for_you"] for r in rs]),
                    "followers_per_1k": fol / views * 1000 if views and any(r["new_followers"] is not None for r in rs) else None}

        a, b = summ(test), summ(ctrl)
        data[name] = {name: a, "standard": b}
        pct = lambda x: "n/a" if x is None else f"{x:.0%}"
        num = lambda x: "n/a" if x is None else _fmt(x)
        sec = lambda x: "n/a" if x is None else f"{x:.0f}s"
        f1k = lambda x: "n/a" if x is None else f"{x:.1f}"
        out += [f"### {name.upper()} experiment on {NAMES.get(p, p)} ({a['n']} posted so far) "
                "vs standard videos from the same days", "",
                f"| | {name.upper()} | Standard |", "|---|---|---|",
                f"| Videos (older than a day) | {a['n']} ({a['settled']}) | {b['n']} ({b['settled']}) |",
                f"| Median views ~48h | {num(a['median_views_48h'])} | {num(b['median_views_48h'])} |",
                f"| Average watch (% of video) | {pct(a['avg_watch_pct'])} | {pct(b['avg_watch_pct'])} |",
                f"| Median average watch | {sec(a['median_avg_watch_s'])} | {sec(b['median_avg_watch_s'])} |"]
        if p == "tiktok":
            out += [f"| Still watching at 2s (median) | {pct(a['kept_2s'])} | {pct(b['kept_2s'])} |",
                    f"| Views from For You (median) | {pct(a['for_you'])} | {pct(b['for_you'])} |"]
        out += [f"| New followers per 1k views | {f1k(a['followers_per_1k'])} | {f1k(b['followers_per_1k'])} |", ""]
        if min(a["settled"], b["settled"]) < 3:
            out += ["_Too early to call: needs at least 3 settled videos on each side._", ""]
    return {"lines": out, "data": data} if out else None


def split_lines(ch_name, p, rows):
    """Split-screen test (Kieron 2026-11-25): split videos vs normal ones from the same TikTok-only slots
    (the ones in the length test) over the test's dates. Judged on % watched and the 2s hold, not raw views."""
    t = read_json(state_dir(ch_name) / "experiments.json", {}).get("split_test") or {}
    if not t or p != t.get("platform", "tiktok"):
        return None
    start = datetime.fromisoformat(t["start"]).replace(tzinfo=timezone.utc)
    pool = [r for r in rows if r.get("length") and r["posted_at"] >= start]
    arms = {"split": [r for r in pool if r.get("split")], "normal": [r for r in pool if not r.get("split")]}
    if not arms["split"]:
        return None

    def summ(rs):
        settled = [r for r in rs if r["age_h"] >= 24]
        watch = [r["avg_watch"] / r["duration"] for r in rs if r["avg_watch"] and r["duration"]]
        views = sum(r["views"] or 0 for r in rs)
        fol = sum(r["new_followers"] or 0 for r in rs)
        return {"n": len(rs), "settled": len(settled),
                "avg_watch_pct": sum(watch) / len(watch) if watch else None,
                "kept_2s": _median([r["kept_2s"] for r in rs]),
                "median_views_48h": _median([r["score"] for r in settled]),
                "followers_per_1k": fol / views * 1000 if views else None}

    a, b = summ(arms["split"]), summ(arms["normal"])
    games = {}
    for r in arms["split"]:
        games.setdefault(r["split"], []).append(r)
    pct = lambda x: "n/a" if x is None else f"{x:.0%}"
    num = lambda x: "n/a" if x is None else _fmt(x)
    f1k = lambda x: "n/a" if x is None else f"{x:.1f}"
    out = [f"### Split-screen game test on {NAMES.get(p, p)} ({t['start']} to {t['end']})", "",
           "| | Split screen | Normal |", "|---|---|---|",
           f"| Videos (older than a day) | {a['n']} ({a['settled']}) | {b['n']} ({b['settled']}) |",
           f"| Average watch (% of video) | {pct(a['avg_watch_pct'])} | {pct(b['avg_watch_pct'])} |",
           f"| Still watching at 2s (median) | {pct(a['kept_2s'])} | {pct(b['kept_2s'])} |",
           f"| Median views ~48h | {num(a['median_views_48h'])} | {num(b['median_views_48h'])} |",
           f"| New followers per 1k views | {f1k(a['followers_per_1k'])} | {f1k(b['followers_per_1k'])} |", ""]
    out += ["By game (average watch %): " + ", ".join(
        f"{g} {pct(summ(rs)['avg_watch_pct'])} (n={len(rs)})" for g, rs in sorted(games.items())), ""]
    if min(a["settled"], b["settled"]) < 3:
        out += ["_Too early to call: needs at least 3 settled videos on each side._", ""]
    return {"lines": out, "data": {"split": a, "normal": b}}


def length_lines(ch_name, p, rows):
    """TikTok length test (Kieron 2026-11-19): 40-second videos vs the 60s+ videos from the same alternating slots."""
    t = read_json(state_dir(ch_name) / "experiments.json", {}).get("length_test") or {}
    if not t or p != t.get("platform", "tiktok"):
        return None
    short = int(t.get("short", 40))
    arms = {f"{short}s": [r for r in rows if r.get("length") and int(r["length"]) < 60],
            "60s+": [r for r in rows if r.get("length") and int(r["length"]) >= 60]}
    if not any(arms.values()):
        return None

    def summ(rs):
        settled = [r for r in rs if r["age_h"] >= 24]
        watch = [r["avg_watch"] / r["duration"] for r in rs if r["avg_watch"] and r["duration"]]
        views = sum(r["views"] or 0 for r in rs)
        fol = sum(r["new_followers"] or 0 for r in rs)
        return {"n": len(rs), "settled": len(settled), "views": views, "followers": fol,
                "median_views_48h": _median([r["score"] for r in settled]),
                "avg_views_48h": sum(r["score"] for r in settled) / len(settled) if settled else None,
                "avg_watch_pct": sum(watch) / len(watch) if watch else None,
                "median_avg_watch_s": _median([r["avg_watch"] for r in rs]),
                "full_watch": _median([r["full_rate"] for r in rs]),
                "kept_2s": _median([r["kept_2s"] for r in rs]),
                "for_you": _median([r["for_you"] for r in rs]),
                "followers_per_1k": fol / views * 1000 if views else None}

    d = {k: summ(v) for k, v in arms.items()}
    a, b = d[f"{short}s"], d["60s+"]
    pct = lambda x: "n/a" if x is None else f"{x:.0%}"
    num = lambda x: "n/a" if x is None else _fmt(x)
    sec = lambda x: "n/a" if x is None else f"{x:.0f}s"
    f1k = lambda x: "n/a" if x is None else f"{x:.1f}"
    row = lambda label, f, k: f"| {label} | {f(a[k])} | {f(b[k])} |"
    out = [f"### {short}s vs 60s+ test on {NAMES.get(p, p)} ({t['start']} to {t['end']})", "",
           f"| | {short}s | 60s+ |", "|---|---|---|",
           f"| Videos (older than a day) | {a['n']} ({a['settled']}) | {b['n']} ({b['settled']}) |",
           row("Total views", num, "views"), row("Median views ~48h", num, "median_views_48h"),
           row("Average views ~48h", num, "avg_views_48h"),
           row("Average watch (% of video)", pct, "avg_watch_pct"), row("Median average watch", sec, "median_avg_watch_s"),
           row("Watched to the end (median)", pct, "full_watch"), row("Still watching at 2s (median)", pct, "kept_2s"),
           row("Views from For You (median)", pct, "for_you"), row("New followers", num, "followers"),
           row("New followers per 1k views", f1k, "followers_per_1k"), ""]
    if min(a["settled"], b["settled"]) < 10:
        out += ["_Too early to call: needs at least 10 settled videos on each side._", ""]
    return {"lines": out, "data": d}


# ---------------------------------------------------------------- weekly progress score + email

def _pcts(m):
    fp = min(1.0, (m["followers"] or 0) / m["followers_goal"])
    vp = min(1.0, (m["views"] or 0) / m["views_goal"])
    return {"followers_pct": round(fp * 100, 4), "views_pct": round(vp * 100, 4),
            "overall_pct": round((fp + vp) / 2 * 100, 4),
            "followers": m["followers"], "views": m["views"]}


def _pct(x):
    if x == 0:
        return "0%"
    if x < 0.01:
        return "<0.01%"
    return f"{x:.1f}%" if x >= 1 else f"{x:.2f}%"


def _delta(now, before):
    d = now - before
    return ("up " if d > 0 else "down " if d < 0 else "no change") + (_pct(abs(d)) if d else "")


def progress_email(ch_name, mon):
    """Monetisation score (average of the two requirements, each capped at 100%) logged daily, plus the
    Sunday email text comparing with a week earlier: reports/<ch>/weekly_email.md."""
    ch = channel(ch_name)
    ad = _adir(ch_name)
    prog = read_json(ad / "progress.json", {})
    today = date.today()
    prog[today.isoformat()] = {p: _pcts(m) for p, m in mon.items()}
    write_json(ad / "progress.json", prog)
    # last week's figure: the newest entry at least 6 days old
    old = [d for d in prog if (today - date.fromisoformat(d)).days >= 6]
    prev = prog[max(old)] if old else None
    lines = [f"Subject: {ch['name']} monetisation: week to {today:%d %b}", ""]
    for p, m in mon.items():
        cur = prog[today.isoformat()][p]
        name = NAMES.get(p, p)
        line = f"{name}: {_pct(cur['overall_pct'])} of the way to monetised"
        if prev and p in prev:
            line += f" (last week {_pct(prev[p]['overall_pct'])}, {_delta(cur['overall_pct'], prev[p]['overall_pct'])})"
        else:
            line += " (first week, no comparison yet)"
        lines.append(line)
        f_prev = f", was {_fmt(prev[p]['followers'])}" if prev and p in prev else ""
        v_prev = f", was {_fmt(prev[p]['views'])}" if prev and p in prev else ""
        lines.append(f"  {m['followers_word'].capitalize()}: {_fmt(m['followers'])} of {_fmt(m['followers_goal'])}"
                     f" ({_pct(cur['followers_pct'])}{f_prev})")
        lines.append(f"  Views, last {m['window_days']} days: {_fmt(m['views'])} of {_fmt(m['views_goal'])}"
                     f" ({_pct(cur['views_pct'])}{v_prev})")
        lines.append("")
    lines += target_lines(ch_name, mon, md=False)
    lines.append("The % is the average of the two requirements (followers and views), each capped at 100%. "
                 "You're monetised when both hit 100%.")
    rdir = ROOT / "reports" / ch_name
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "weekly_email.md").write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------- short-term targets (channels.json "targets")

def target_lines(ch_name, mon, md=True):
    ch = channel(ch_name)
    posts = read_json(_adir(ch_name) / "posts.json", {})
    out = []
    today = date.today()
    now = datetime.now(timezone.utc)
    for p, t in (ch.get("targets") or {}).items():
        name = NAMES.get(p, p)
        start, by = date.fromisoformat(t["start"]), date.fromisoformat(t["by"])
        vids = []
        for r in posts.values():
            pr = r.get("platforms", {}).get(p)
            if not pr or not pr.get("metrics"):
                continue
            pa = datetime.fromisoformat(r["posted_at"])
            if pa.date() < start:
                continue
            m = pr["metrics"]
            fy = next((s.get("percentage") for s in m.get("impression_sources") or []
                       if s.get("impression_source") == "For You"), None)
            vids.append({"views": _num(m.get("views")) or 0, "fy": _num(fy), "age_d": (now - pa).total_seconds() / 86400})
        total = sum(v["views"] for v in vids)
        followers = (mon.get(p) or {}).get("followers")
        days_left = (by - today).days
        tiers = t["views"]
        hit = [k for k, v in sorted(tiers.items(), key=lambda kv: kv[1]) if total >= v]
        head = f"{name} goal for {by:%d %b} ({max(days_left, 0)} days left)"
        out.append(f"**{head}**" if md else head)
        tier_txt = ", ".join(f"{k} {_fmt(v)}" for k, v in sorted(tiers.items(), key=lambda kv: kv[1]))
        status = f"best tier reached: {hit[-1]}" if hit else "no tier reached yet"
        b = "- " if md else "  "
        out.append(f"{b}Views since {start:%d %b}: {_fmt(total)} across {len(vids)} videos ({tier_txt}; {status})")
        if t.get("followers"):
            out.append(f"{b}Followers: {_fmt(followers)} of {_fmt(t['followers'])}")
        elapsed = max(1, (today - start).days)
        if total and days_left > 0 and elapsed >= 3:
            proj = total / elapsed * (by - start).days
            out.append(f"{b}On current pace: about {_fmt(proj)} views by {by:%d %b}")
        a = t.get("alarm")
        if a and today >= date.fromisoformat(a["after"]):
            settled = [v for v in vids if v["age_d"] >= 2]
            if settled:
                med = sorted(v["views"] for v in settled)[len(settled) // 2]
                fys = [v["fy"] for v in settled if v["fy"] is not None]
                no_fy = bool(fys) and max(fys) == 0
                if med < a["min_views"] and (no_fy or not fys):
                    warn = (f"WARNING: typical {name} video is still on {_fmt(med)} views"
                            f"{' with 0% from For You' if no_fy else ''} after 10 days. Time to change the hooks and format.")
                    out.append(f"{b}**{warn}**" if md else f"  {warn}")
        out.append("")
    return out
