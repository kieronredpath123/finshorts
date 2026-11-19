"""Catch uploads that failed after they were handed to Upload-Post, and retry them.

Scheduled posts are recorded as "scheduled" the moment Upload-Post accepts them, but the platform can
still refuse them at publish time (19 Nov 2026: YouTube said "rate limit exceeded" at 06:47 and the
07:00 video never went up, with nothing noticing). This looks every recent post up by request_id,
records what actually happened, and lists the ones worth retrying.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import read_json, state_dir, write_json
from .post import API, _headers

LOOKBACK = timedelta(hours=30)
MAX_RETRIES = 2
# transient refusals; a channel's daily cap (youtube_channel_daily_limit) isn't worth retrying the same day
RETRY_CODES = {"youtube_rate_limited", "rate_limited", "youtube_api_quota_exceeded", "timeout", "internal_error"}
# YouTube's upload budget resets at midnight Pacific (08:00 UK), so retrying these before then just fails again
WAIT_FOR_RESET = {"youtube_rate_limited", "youtube_api_quota_exceeded"}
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
        if rec.get("status") == "scheduled" or not results:
            r = requests.get(f"{API}/uploadposts/status", headers=_headers(),
                             params={"request_id": rec["request_id"]}, timeout=30)
            if not r.ok:
                print(f"  {vid}: status HTTP {r.status_code}")
                continue
            body = r.json()
            if body.get("status") not in ("completed", "failed"):
                continue  # not published yet
            results = [{**{k: x.get(k) for k in ("platform", "success", "platform_post_id", "post_url",
                                                 "error_message", "error_code")},
                        "upload_at": (x.get("upload_timestamp") or {}).get("$date") if isinstance(x.get("upload_timestamp"), dict)
                        else x.get("upload_timestamp")}
                       for x in body.get("results", [])]
            rec["results"] = results
            rec["status"] = "completed" if any(x.get("success") for x in results) else "failed"
            rec["checked_at"] = now.isoformat(timespec="seconds")
        bad = [x["platform"] for x in results if _retryable(x) and _reset_passed(x, at, now)]
        for x in results:
            if not x.get("success"):
                print(f"  {vid} {x.get('platform')}: FAILED {x.get('error_code')}: {x.get('error_message')}")
        if bad and rec.get("retries", 0) < MAX_RETRIES and not rec.get("retried_ok"):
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
