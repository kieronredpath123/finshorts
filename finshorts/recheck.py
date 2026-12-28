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
"""
import json
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import OUT, channel, read_json, state_dir, write_json
from .post import API, _headers, outcome

LOOKBACK = timedelta(hours=30)
MAX_RETRIES = 2
# transient refusals; a channel's daily cap (youtube_channel_daily_limit) isn't worth retrying the same day
# youtube_project_daily_upload_limit = the allowance all Upload-Post customers share (22 Dec 2026: 3 videos lost to it)
RETRY_CODES = {"youtube_rate_limited", "rate_limited", "youtube_api_quota_exceeded", "timeout", "internal_error",
               "youtube_project_daily_upload_limit"}
# YouTube's upload budget resets at midnight Pacific (08:00 UK), so retrying these before then just fails again
WAIT_FOR_RESET = {"youtube_rate_limited", "youtube_api_quota_exceeded", "youtube_project_daily_upload_limit"}
PACIFIC = ZoneInfo("America/Los_Angeles")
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
    return f"{channel_name}-{vid}-retry{rec.get('retries', 0) + 1}"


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


def check(channel_name, now=None):
    """Update posted.json with real outcomes. Returns [(vid, [platforms to retry])]."""
    now = now or datetime.now(timezone.utc)
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    todo = []
    for vid, rec in posted.items():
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
                continue
            if body.get("status") not in ("completed", "failed"):
                # not finished yet: say what each platform has reported so far (codes only, Actions logs are public)
                parts = [f"{x.get('platform')}: success={x.get('success')} code={x.get('error_code')} "
                         f"retry_at={x.get('retry_at') or x.get('retried_in')}" for x in body.get("results") or []]
                print(f"  {vid}: Upload-Post status {body.get('status')} ({'; '.join(parts) or 'no results yet'})")
                continue
            raw = body.get("results", [])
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


def mark_retry(channel_name, vid, old):
    """post() overwrites the record; keep the retry count and the failed attempt."""
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    rec = posted.get(vid, {})
    rec["retries"] = old.get("retries", 0) + 1
    rec.setdefault("previous", []).append({k: old.get(k) for k in ("at", "request_id", "results")})
    posted[vid] = rec
    write_json(sd / "posted.json", posted)
