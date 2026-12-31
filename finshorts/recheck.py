"""Catch uploads that failed after they were handed to Upload-Post, and retry them.

Scheduled posts are recorded as "scheduled" the moment Upload-Post accepts them, but the platform can
still refuse them at publish time (19 Nov 2026: YouTube said "rate limit exceeded" at 06:47 and the
07:00 video never went up, with nothing noticing). This looks every recent post up by request_id,
records what actually happened, and lists the ones worth retrying.

A retry must never publish a video twice, so anything uncertain is left alone until the next run:
- the outcome is looked up again just before retrying, and an upload that Upload-Post has rescheduled itself
  (`retry_at`) or already retried (`retried_in`) is skipped;
- a YouTube retry needs the public channel page to load and not show the video;
- each retry has a fixed request id, so one whose record was lost is found and adopted, not sent again.

Delayed YouTube videos (the shared limit runs out most evenings) used to all come out just after the 08:00
reset, on top of the 08:30 video. Each now gets its own time between the normal slots (Kieron 29 Dec 2026):
uploaded early, with `youtube_publish_at` telling YouTube when to make it public.
"""
import json
import random
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import OUT, channel, read_json, state_dir, write_json
from .post import API, _headers, outcome
from .schedule import LONDON

LOOKBACK = timedelta(hours=30)
MAX_RETRIES = 2
# transient refusals; a channel's daily cap (youtube_channel_daily_limit) isn't worth retrying the same day
# youtube_project_daily_upload_limit = the allowance all Upload-Post customers share (22 Dec 2026: 3 videos lost to it)
RETRY_CODES = {"youtube_rate_limited", "rate_limited", "youtube_api_quota_exceeded", "timeout", "internal_error",
               "youtube_project_daily_upload_limit"}
# YouTube's upload budget resets at midnight Pacific (08:00 UK), so retrying these before then just fails again
WAIT_FOR_RESET = {"youtube_rate_limited", "youtube_api_quota_exceeded", "youtube_project_daily_upload_limit"}
PACIFIC = ZoneInfo("America/Los_Angeles")
MIN_GAP = timedelta(minutes=45)       # between a delayed YouTube video and any other one
UPLOAD_LEAD = timedelta(minutes=30)   # time to render, upload and process before it goes public
RETRY_WORDS = ("rate limit", "try again", "retry later", "temporarily", "timed out", "timeout")


def _retryable(res):
    if res.get("success"):
        return False
    if res.get("error_code") in RETRY_CODES:
        return True
    msg = (res.get("error_message") or "").lower()
    return any(w in msg for w in RETRY_WORDS) and "daily limit" not in msg


def _reset_passed(res, submitted, now):
    if res.get("error_code") not in WAIT_FOR_RESET:
        return True
    try:
        failed = datetime.fromisoformat(str(res.get("upload_at")).replace("Z", "+00:00"))
    except ValueError:
        failed = submitted
    return now.astimezone(PACIFIC).date() > failed.astimezone(PACIFIC).date()


def _status(request_id):
    """(HTTP status, body) of an Upload-Post request."""
    r = requests.get(f"{API}/uploadposts/status", headers=_headers(), params={"request_id": request_id}, timeout=30)
    return r.status_code, (r.json() if r.ok else {})


def retry_id(channel_name, vid, rec):
    """The fixed request id of this record's next retry."""
    return f"{channel_name}-{vid}-{rec.get('tag', '')}retry{rec.get('retries', 0) + 1}"


def _plain(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def live_titles(handle):
    """Titles on the channel's public Shorts page, or None when the page can't be read."""
    try:
        r = requests.get(f"https://www.youtube.com/@{handle}/shorts", timeout=30,
                         headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en", "Cookie": "SOCS=CAI"})
    except requests.RequestException:
        return None
    if not r.ok:
        return None
    found = re.findall(r'"accessibilityText":("(?:[^"\\\\]|\\\\.)*")', r.text)
    return [_plain(t) for t in map(json.loads, found) if t.endswith("play Short")] or None


def _safe_to_retry(channel_name, vid, rec, platforms):
    """False when the video is, or might be, up already."""
    if "youtube" in platforms:
        handle = channel(channel_name).get("youtube_handle")
        titles = live_titles(handle) if handle else None
        title = _plain((read_json(OUT / f"{vid}.json", {}).get("youtube_title") or "")[:100])
        if not titles or not title:
            print(f"  {vid}: can't confirm it is missing from YouTube, so not retrying yet")
            return False
        if any(t.startswith(title) for t in titles):
            print(f"  {vid}: already on YouTube, not retrying")
            rec["retried_ok"] = True
            return False
    rid = retry_id(channel_name, vid, rec)
    code, _ = _status(rid)
    if code == 404:
        return True
    if code == 200:
        print(f"  {vid}: this retry was already sent, following it instead")
        rec.setdefault("previous", []).append({k: rec.get(k) for k in ("at", "request_id", "results")})
        rec.update(request_id=rid, status="scheduled", results=[], platforms=platforms,
                   retries=rec.get("retries", 0) + 1)
    else:
        print(f"  {vid}: status HTTP {code}, not retrying yet")
    return False


def _when(text):
    try:
        d = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def spaced_time(channel_name, posted, now, after=None):
    """The next free time (UTC) for a delayed YouTube video: halfway between two of the day's YouTube slots, away
    from every other delayed or published one. after: when it will be uploaded, if that isn't now."""
    slots = sorted(channel(channel_name).get("platform_schedule", {}).get("youtube", {}).get("slots") or [])
    if len(slots) < 2:
        return None
    taken = [_when(rec.get("publish_at")) for rec in posted.values()]
    taken += [_when(x.get("upload_at")) for rec in posted.values() if not rec.get("publish_at")
              for x in rec.get("results") or [] if x.get("platform") == "youtube" and x.get("success")]
    taken = [t for t in taken if t]
    earliest = max(now, after or now) + UPLOAD_LEAD
    midnight = earliest.astimezone(LONDON).replace(hour=0, minute=0, second=0, microsecond=0)
    for day in range(4):
        for a, b in zip(slots, slots[1:]):
            minutes = round((a + b) * 30)
            t = (midnight + timedelta(days=day)).replace(hour=minutes // 60, minute=minutes % 60)
            t = (t + timedelta(minutes=random.randint(-7, 7))).astimezone(timezone.utc)
            if t >= earliest and all(abs(t - o) >= MIN_GAP for o in taken):
                return t
    return None


def _job_id(channel_name, vid):
    """Job id of this video's waiting YouTube upload on Upload-Post, or None."""
    r = requests.get(f"{API}/uploadposts/schedule", headers=_headers(), timeout=30)
    jobs = r.json().get("scheduled_posts", []) if r.ok else []
    ids = [j.get("job_id") for j in jobs if j.get("external_id") == f"{channel_name}:{vid}"
           and "youtube" in (j.get("platforms") or [])]
    return ids[0] if len(ids) == 1 else None


def _set_publish_time(job_id, when):
    r = requests.patch(f"{API}/uploadposts/schedule/{job_id}", headers=_headers(), timeout=30,
                       json={"fields": {"youtube_publish_at": when.strftime("%Y-%m-%dT%H:%M:%SZ")}})
    if not r.ok:
        print(f"  could not set the publish time: HTTP {r.status_code}")
    return r.ok


def _space_out(channel_name, vid, rec, posted, retry_at, now):
    """Upload-Post will upload this one itself just after the reset: keep that, but have YouTube publish it later."""
    if (_when(rec.get("publish_at")) or now) > retry_at:
        return      # already spaced out (a morning upload's own time has passed by then, so that one is set again)
    try:
        job = _job_id(channel_name, vid)
        when = spaced_time(channel_name, posted, now, retry_at)
        if job and when and _set_publish_time(job, when):
            rec["publish_at"] = when.isoformat(timespec="seconds")
            print(f"  {vid}: delayed by the shared limit, will go public {when.astimezone(LONDON):%a %H:%M} London")
        else:
            print(f"  {vid}: couldn't space this one out (job found: {bool(job)}), it goes up at Upload-Post's time")
    except (requests.RequestException, ValueError) as e:
        print(f"  {vid}: couldn't space this one out: {type(e).__name__}")


def check(channel_name, now=None):
    """Update posted.json with real outcomes. Returns [(vid, [platforms to retry])]."""
    now = now or datetime.now(timezone.utc)
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    todo = []
    # a video sent as two uploads (YouTube early, TikTok at its slot) has the second one under "also"
    uploads = [(vid, u) for vid, rec in posted.items() for u in (rec, rec.get("also")) if u]
    for vid, rec in uploads:
        try:
            at = datetime.fromisoformat(rec.get("at", ""))
        except ValueError:
            continue
        if now - at > LOOKBACK or not rec.get("request_id") or rec.get("visibility") != "public":
            continue
        results = rec.get("results") or []
        # a failure we may retry is looked up again, in case Upload-Post has picked it up since
        if rec.get("status") == "scheduled" or not results or any(_retryable(x) for x in results):
            code, body = _status(rec["request_id"])
            if code != 200:
                print(f"  {vid}: status HTTP {code}")
                if code == 404 and rec.get("unsent") and rec.get("retries", 0) < MAX_RETRIES \
                        and _safe_to_retry(channel_name, vid, rec, rec["platforms"]):
                    todo.append((vid, rec["platforms"]))     # this upload never reached Upload-Post
                continue
            raw = body.get("results") or []
            waiting = [_when(x["retry_at"]) for x in raw
                       if x.get("platform") == "youtube" and not x.get("success") and x.get("retry_at")]
            if waiting and waiting[0] and waiting[0] > now:
                _space_out(channel_name, vid, rec, posted, waiting[0], now)
            if body.get("status") not in ("completed", "failed"):
                continue  # not published yet
            if body.get("retries") or any(x.get("retry_at") or x.get("retried_in") for x in raw if not x.get("success")):
                print(f"  {vid}: Upload-Post is retrying this one itself, leaving it alone")
                continue
            results = [outcome(x) for x in raw]
            rec["results"] = results
            rec["status"] = "completed" if any(x.get("success") for x in results) else "failed"
            rec["checked_at"] = now.isoformat(timespec="seconds")
        bad = [x["platform"] for x in results if _retryable(x) and _reset_passed(x, at, now)]
        for x in results:
            if not x.get("success"):
                print(f"  {vid} {x.get('platform')}: FAILED {x.get('error_code')}: {x.get('error_message')}")
        if bad and rec.get("retries", 0) < MAX_RETRIES and not rec.get("retried_ok") \
                and _safe_to_retry(channel_name, vid, rec, bad):
            todo.append((vid, bad))
    write_json(sd / "posted.json", posted)
    return todo


def retry_part(old, platforms):
    """The upload in this record that a retry of these platforms replaces."""
    also = old.get("also")
    return also if also and platforms and set(platforms) <= set(also["platforms"]) else old


def mark_retry(channel_name, vid, old, platforms=None):
    """post() overwrites the record; keep the retry count, the failed attempt and the upload that wasn't retried."""
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    rec = posted.get(vid, {})
    part = retry_part(old, platforms)
    if part is not old:
        rec["tag"] = part.get("tag", "")
        posted[vid] = {**old, "also": rec}
    elif old.get("also"):
        rec["also"] = old["also"]
    old = part
    rec["retries"] = old.get("retries", 0) + 1
    rec.setdefault("previous", []).append({k: old.get(k) for k in ("at", "request_id", "results")})
    posted.setdefault(vid, rec)
    write_json(sd / "posted.json", posted)
