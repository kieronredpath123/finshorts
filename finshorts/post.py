"""Publish rendered videos through Upload-Post (an already-audited TikTok/YouTube API).

Env: UPLOAD_POST_API_KEY (required), POST_VISIBILITY = private | public (default private).
"""
import os
import time
import random
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import OUT, channel, read_json, state_dir, write_json

API = "https://api.upload-post.com/api"


class LimitReached(RuntimeError):
    pass


def _headers():
    key = os.environ.get("UPLOAD_POST_API_KEY")
    if not key:
        raise RuntimeError("UPLOAD_POST_API_KEY is not set")
    return {"Authorization": f"Apikey {key}"}


def current_slot(ch, now=None):
    """The peak-hour slot (London time) this run is aimed at: the next slot within 90 minutes."""
    if os.environ.get("FORCE_SLOT"):
        return int(os.environ["FORCE_SLOT"])
    now = now or datetime.now(ZoneInfo("Europe/London"))
    mins = now.hour * 60 + now.minute
    slots = ch.get("slots", [])
    # prefer the next upcoming slot (17:17 run -> 18:00, not the 17:00 that just passed)
    ahead = [h for h in slots if 0 <= h * 60 - mins <= 90]
    if ahead:
        return min(ahead)
    behind = [h for h in slots if -30 <= h * 60 - mins < 0]
    return max(behind) if behind else None


def platforms_for(ch, now=None):
    """Apply per-platform schedules (enabled flag, date-based ramp of allowed slots)."""
    sched = ch.get("platform_schedule")
    if not sched:
        return ch["platforms"]
    now = now or datetime.now(ZoneInfo("Europe/London"))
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
    print(f"  slot={slot} platforms={out}")
    return out


def post(vid, channel_name, visibility=None, platforms=None):
    ch = channel(channel_name)
    visibility = visibility or os.environ.get("POST_VISIBILITY", "public")
    platforms = platforms or platforms_for(ch)
    if not platforms:
        print(f"[{vid}] no platform scheduled for this slot")
        return None
    meta = read_json(OUT / f"{vid}.json", None)
    mp4 = OUT / f"{vid}.mp4"
    if not meta or not mp4.exists():
        raise FileNotFoundError(f"{vid}: render it first")
    public = visibility == "public"
    data = [
        ("user", ch["upload_post_user"]),
        ("title", meta["caption_full"][:2000]),            # TikTok caption + fallback title
        ("youtube_title", meta["youtube_title"][:100]),
        ("youtube_description", f"{meta.get('description') or meta['caption']}\n\n"
                                f"Story via {meta.get('source')}. Not financial advice.\n"
                                + (("Photos: " + "; ".join(meta["credits"]) + ", via Wikimedia Commons.\n") if meta.get("credits") else "")
                                + "\n"
                                + " ".join("#" + h for h in meta.get("hashtags", []))),
        ("privacyStatus", "public" if public else "private"),
        ("privacy_level", "PUBLIC_TO_EVERYONE" if public else "SELF_ONLY"),
        ("is_aigc", "true"),
        ("containsSyntheticMedia", "true"),
        ("selfDeclaredMadeForKids", "false"),
        ("categoryId", "25"),                               # News & Politics
        ("disable_duet", "false"), ("disable_stitch", "false"), ("disable_comment", "false"),
        ("cover_timestamp", "1000"),                       # TikTok cover = title card + hook frame
        ("async_upload", "true"),
        ("external_id", f"{channel_name}:{vid}"),
    ]
    # irregular timing: aim each post at a random moment within ±25 min of its peak slot, like a person posting
    slot = current_slot(ch)
    if slot is not None and os.environ.get("POST_JITTER", "true") == "true":
        london = ZoneInfo("Europe/London")
        now = datetime.now(london)
        target = now.replace(hour=slot, minute=0, second=0, microsecond=0) + timedelta(minutes=random.randint(-25, 25))
        if target > now + timedelta(minutes=3):
            data.append(("scheduled_date", target.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
            print(f"[{vid}] scheduled for {target:%H:%M} London")
    data += [("platform[]", p) for p in platforms]
    data += [("tags[]", t) for t in meta.get("hashtags", [])]
    cover = OUT / f"{vid}_cover.jpg"
    with open(mp4, "rb") as f:
        files = {"video": (mp4.name, f, "video/mp4")}
        if cover.exists() and "youtube" in platforms:
            files["thumbnail"] = (cover.name, open(cover, "rb"), "image/jpeg")
        r = requests.post(f"{API}/upload", headers={**_headers(), "Idempotency-Key": f"{channel_name}-{vid}-{visibility}-{int(mp4.stat().st_mtime)}"},
                          data=data, files=files, timeout=600)
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text}
    if r.status_code == 429:
        sd = state_dir(channel_name)
        posted = read_json(sd / "posted.json", {})
        posted[vid] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": "monthly_limit",
                       "detail": str(body)[:300]}
        write_json(sd / "posted.json", posted)
        raise LimitReached(f"Upload-Post monthly limit reached: {body}")
    if r.status_code >= 400:
        raise RuntimeError(f"Upload-Post {r.status_code}: {body}")
    req = body.get("request_id")
    job = body.get("job_id")
    print(f"[{vid}] submitted to {platforms} ({visibility}) request_id={req} job_id={job}")
    scheduled = any(k == "scheduled_date" for k, _ in data)
    status = ({"status": "scheduled", "job_id": job, "request_id": req} if scheduled
              else wait(req) if req else ({"status": "scheduled", "job_id": job} if job else body))
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    results = [{k: r.get(k) for k in ("platform", "success", "platform_post_id", "post_url", "error_message")}
               for r in (status or {}).get("results", [])]
    posted[vid] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "visibility": visibility,
                   "platforms": platforms, "request_id": req, "status": (status or {}).get("status"),
                   "results": results}
    write_json(sd / "posted.json", posted)
    return status


def cancel(job_id):
    """Cancel a scheduled (not yet published) Upload-Post job."""
    r = requests.delete(f"{API}/uploadposts/schedule/{job_id}", headers=_headers(), timeout=30)
    print(f"  cancel {job_id}: HTTP {r.status_code} {r.text[:300]}")
    if r.status_code >= 400:
        raise RuntimeError(f"cancel failed for {job_id}")


def wait(request_id, timeout=900):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        r = requests.get(f"{API}/uploadposts/status", headers=_headers(), params={"request_id": request_id}, timeout=30)
        last = r.json() if r.ok else {"http": r.status_code, "text": r.text[:300]}
        st = last.get("status")
        if st in ("completed", "failed"):
            break
        time.sleep(10)
    print(f"  status: {last}")
    return last
