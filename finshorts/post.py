"""Publish rendered videos through Upload-Post (an already-audited TikTok/YouTube API).

Env: UPLOAD_POST_API_KEY (required), POST_VISIBILITY = private | public (default private).
"""
import os
import time
from datetime import datetime, timezone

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


def post(vid, channel_name, visibility=None, platforms=None):
    ch = channel(channel_name)
    visibility = visibility or os.environ.get("POST_VISIBILITY", "private")
    platforms = platforms or ch["platforms"]
    meta = read_json(OUT / f"{vid}.json", None)
    mp4 = OUT / f"{vid}.mp4"
    if not meta or not mp4.exists():
        raise FileNotFoundError(f"{vid}: render it first")
    public = visibility == "public"
    data = [
        ("user", ch["upload_post_user"]),
        ("title", meta["caption_full"][:2000]),            # TikTok caption + fallback title
        ("youtube_title", meta["youtube_title"][:100]),
        ("youtube_description", f"{meta['caption_full']}\n\nSource: {meta.get('source')} — {meta.get('headline')}\n"
                                "Narration is AI-generated; commentary only, not financial advice."),
        ("privacyStatus", "public" if public else "private"),
        ("privacy_level", "PUBLIC_TO_EVERYONE" if public else "SELF_ONLY"),
        ("is_aigc", "true"),
        ("containsSyntheticMedia", "true"),
        ("selfDeclaredMadeForKids", "false"),
        ("categoryId", "25"),                               # News & Politics
        ("disable_duet", "false"), ("disable_stitch", "false"), ("disable_comment", "false"),
        ("async_upload", "true"),
        ("external_id", f"{channel_name}:{vid}"),
    ]
    data += [("platform[]", p) for p in platforms]
    data += [("tags[]", t) for t in meta.get("hashtags", [])]
    with open(mp4, "rb") as f:
        r = requests.post(f"{API}/upload", headers={**_headers(), "Idempotency-Key": f"{channel_name}-{vid}-{visibility}"},
                          data=data, files={"video": (mp4.name, f, "video/mp4")}, timeout=600)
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
    print(f"[{vid}] submitted to {platforms} ({visibility}) request_id={req}")
    status = wait(req) if req else body
    sd = state_dir(channel_name)
    posted = read_json(sd / "posted.json", {})
    results = [{k: r.get(k) for k in ("platform", "success", "platform_post_id", "post_url", "error_message")}
               for r in (status or {}).get("results", [])]
    posted[vid] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "visibility": visibility,
                   "platforms": platforms, "request_id": req, "status": (status or {}).get("status"),
                   "results": results}
    write_json(sd / "posted.json", posted)
    return status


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
