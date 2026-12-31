"""Publish rendered videos through Upload-Post (an already-audited TikTok/YouTube API).

Env: UPLOAD_POST_API_KEY (required), POST_VISIBILITY = private | public (default private).
"""
import os
import re
import time
import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from .config import OUT, channel, read_json, state_dir, write_json
from .schedule import current_slot, own_slot, platforms_for  # noqa: F401 (re-exported)

API = "https://api.upload-post.com/api"


PACIFIC = ZoneInfo("America/Los_Angeles")
UPLOAD_EARLY = timedelta(minutes=60)   # a YouTube video for a slot further off than this is uploaded now, public later


class LimitReached(RuntimeError):
    pass


def _headers():
    key = os.environ.get("UPLOAD_POST_API_KEY")
    if not key:
        raise RuntimeError("UPLOAD_POST_API_KEY is not set")
    return {"Authorization": f"Apikey {key}"}


def outcome(res):
    """The parts of one platform's Upload-Post result that we keep in posted.json."""
    ts = res.get("upload_timestamp")
    link = re.search(r"https?://\S+", res.get("post_url") or "")   # can be a sentence with the link in it ("Scheduled on YouTube for ...")
    return {**{k: res.get(k) for k in ("platform", "success", "platform_post_id", "post_url",
                                       "error_message", "error_code")},
            "post_url": link.group() if link else res.get("post_url"),
            "upload_at": ts.get("$date") if isinstance(ts, dict) else ts}


def _goes_early(target, now):
    """Upload to YouTube now for a later slot? Only once today's YouTube allowance has started (midnight Pacific):
    an upload before that comes out of yesterday's, which is usually used up."""
    return target - now > UPLOAD_EARLY and target.astimezone(PACIFIC).date() == now.astimezone(PACIFIC).date()


def _record(status, visibility, platforms, publish_at=None, send_at=None):
    rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "visibility": visibility,
           "platforms": platforms, "request_id": status.get("request_id"), "status": status.get("status"),
           "results": [outcome(x) for x in status.get("results", [])]}
    if publish_at:
        rec["publish_at"] = publish_at.isoformat(timespec="seconds")
    if send_at:
        rec["send_at"] = send_at.isoformat(timespec="seconds")
    return rec


def post(vid, channel_name, visibility=None, platforms=None, request_id=None, publish_at=None, slot=None, send_at=None):
    """request_id: our own id for this upload, so a retry can be looked up even if its record was lost.
    publish_at: upload to YouTube now but have YouTube make it public at this time (UTC datetime).
    send_at: have Upload-Post hold the video and send it at this time (UTC datetime).

    A video made in the morning for a later slot is sent as two uploads: YouTube now with publish_at (its shared
    allowance is often gone by the evening), the other platforms held until the slot. The second one is kept in
    posted.json under "also"."""
    ch = channel(channel_name)
    visibility = visibility or os.environ.get("POST_VISIBILITY", "public")
    if slot is None:
        slot = own_slot(channel_name, vid)     # a script made for a later slot today is booked for that slot
    if slot is not None and not platforms:
        platforms = platforms_for(ch, datetime.now(ZoneInfo("Europe/London")).replace(hour=int(slot), minute=round(slot % 1 * 60)))
    platforms = platforms or platforms_for(ch)
    if not platforms:
        print(f"[{vid}] no platform scheduled for this slot")
        return None
    meta = read_json(OUT / f"{vid}.json", None)
    mp4 = OUT / f"{vid}.mp4"
    if not meta or not mp4.exists():
        raise FileNotFoundError(f"{vid}: render it first")
    if int(meta.get("length") or 0) and int(meta["length"]) < 60 and "youtube" in platforms:
        # 40s cuts are a TikTok-only test (Kieron 2026-11-19); YouTube videos stay over 60s
        platforms = [p for p in platforms if p != "youtube"]
        print(f"[{vid}] {meta['length']}s cut: not posting to YouTube")
        if not platforms:
            return None
    public = visibility == "public"
    data = [
        ("user", ch["upload_post_user"]),
        ("title", meta["caption_full"][:2000]),            # TikTok caption + fallback title
        ("youtube_title", meta["youtube_title"][:100]),
        ("youtube_description", f"{meta.get('description') or meta['caption']}\n\n"
                                f"Story via {meta.get('source')}. News commentary, not financial advice. "
                                + ("Read by the person who runs this channel.\n" if meta.get("own_voice")
                                   else "The narrator is an AI voice, not a real person.\n")
                                + (("Photos: " + "; ".join(c for c in meta["credits"] if "Solar System Scope" not in c)
                                    + ", via Wikimedia Commons.\n") if any("Solar System Scope" not in c for c in meta.get("credits") or []) else "")
                                + "".join(c + ".\n" for c in meta.get("credits") or [] if "Solar System Scope" in c)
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
    slot = current_slot(ch) if slot is None else slot
    if slot is not None and os.environ.get("POST_JITTER", "true") == "true":
        london = ZoneInfo("Europe/London")
        now = datetime.now(london)
        target = now.replace(hour=int(slot), minute=round(slot % 1 * 60), second=0, microsecond=0) + timedelta(minutes=random.randint(-25, 25))
        if send_at or publish_at:
            pass   # the caller has set the time
        elif public and "youtube" in platforms and _goes_early(target, now):
            publish_at = target.astimezone(timezone.utc)
        elif target > now + timedelta(minutes=3):
            send_at = target.astimezone(timezone.utc)
    data += [("tags[]", t) for t in meta.get("hashtags", [])]
    split = [p for p in platforms if p != "youtube"] if publish_at else []
    if not split:
        status = _submit(vid, channel_name, data, platforms, visibility, request_id, publish_at, send_at)
        rec = _record(status, visibility, platforms, publish_at, send_at)
        _save(channel_name, vid, rec)
        return status
    status = _submit(vid, channel_name, data, ["youtube"], visibility, request_id, publish_at, None)
    rec = _record(status, visibility, ["youtube"], publish_at)
    _save(channel_name, vid, rec)      # saved before the next upload, so a failure there can't send YouTube again
    own_id = f"{channel_name}-{vid}-{'-'.join(split)}"
    try:
        other = _submit(vid, channel_name, data, split, visibility, own_id, None, publish_at)
    except Exception as e:
        # recheck looks this id up, and sends it again only if Upload-Post never got it
        print(f"!! {vid} {split}: {e}")
        other = {"request_id": own_id, "status": "scheduled", "unsent": True}
    rec["also"] = {**_record(other, visibility, split, send_at=publish_at), "tag": "-".join(split) + "-"}
    if other.get("unsent"):
        rec["also"]["unsent"] = True
    rec["also"]["request_id"] = rec["also"]["request_id"] or own_id
    _save(channel_name, vid, rec)
    return status


def _save(channel_name, vid, rec):
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    posted[vid] = rec
    write_json(sd / "posted.json", posted)


def _submit(vid, channel_name, data, platforms, visibility, request_id=None, publish_at=None, send_at=None):
    """Send one upload to Upload-Post and return its status."""
    mp4, cover = OUT / f"{vid}.mp4", OUT / f"{vid}_cover.jpg"
    data = data + [("platform[]", p) for p in platforms]
    if publish_at:
        data.append(("youtube_publish_at", publish_at.strftime("%Y-%m-%dT%H:%M:%SZ")))   # YouTube keeps it private until then
        print(f"[{vid}] uploading to YouTube now, public at {publish_at.astimezone(ZoneInfo('Europe/London')):%H:%M} London")
    if send_at:
        data.append(("scheduled_date", send_at.strftime("%Y-%m-%dT%H:%M:%SZ")))
        print(f"[{vid}] {','.join(platforms)} scheduled for {send_at.astimezone(ZoneInfo('Europe/London')):%H:%M} London")
    with open(mp4, "rb") as f:
        files = {"video": (mp4.name, f, "video/mp4")}
        if cover.exists() and "youtube" in platforms:
            files["thumbnail"] = (cover.name, open(cover, "rb"), "image/jpeg")
        own_id = {"X-Request-Id": request_id} if request_id else {}
        r = requests.post(f"{API}/upload", headers={**_headers(), **own_id, "Idempotency-Key": f"{channel_name}-{vid}-{visibility}-{'-'.join(platforms)}-{int(mp4.stat().st_mtime)}"},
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
    status = ({"status": "scheduled", "job_id": job} if send_at
              else wait(req) if req else ({"status": "scheduled", "job_id": job} if job else body))
    return {**(status or {}), "request_id": req}



_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def _redact(obj):
    """Logs are public: drop account emails from anything Upload-Post sends back before printing it."""
    if isinstance(obj, dict):
        return {k: _redact(v) for k, v in obj.items() if k != "user_email"}
    if isinstance(obj, list):
        return [_redact(v) for v in obj]
    return _EMAIL.sub("<email>", obj) if isinstance(obj, str) else obj


def cancel(job_id):
    """Cancel a scheduled (not yet published) Upload-Post job."""
    r = requests.delete(f"{API}/uploadposts/schedule/{job_id}", headers=_headers(), timeout=30)
    print(f"  cancel {job_id}: HTTP {r.status_code} {_redact(r.text[:300])}")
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
    print(f"  status: {_redact(last)}")
    return last
