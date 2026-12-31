#!/usr/bin/env python3
"""FinShorts CLI.

  python run.py ingest  [--channel finance]
  python run.py pending [--channel finance]          # scripts not yet rendered
  python run.py render  [--channel finance] [scripts/finance/<id>.json ...]
  python run.py post    [--channel finance] [--visibility private|public] <id> [...]
  python run.py produce [--channel finance]          # render + post everything pending (used by CI)
  python run.py analytics [--channel finance]        # pull channel + per-video stats, write reports/<ch>/latest.md
  python run.py report  [--channel finance]          # rebuild the report from stored stats (no API calls)
  python run.py plan    [--channel finance]          # this run's slot, platforms and format and TikTok length test arm
  python run.py check   [--channel finance] scripts/finance/<id>.json   # pre-push check of a new script
  python run.py voice   <recording> scripts/finance/<id>.json           # use a real recording instead of the AI voice
  python run.py recheck [--channel finance]          # record real outcomes of recent posts; retry transient failures
"""
import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from finshorts.config import OUT, ROOT, channels, load_env, read_json, scripts_dir, state_dir


def pending(ch):
    return [p for p in sorted(scripts_dir(ch).glob("*.json")) if not (OUT / f"{p.stem}.json").exists()]


def unposted(ch):
    posted = read_json(state_dir(ch) / "posted.json", {})
    return [p.stem for p in sorted(OUT.glob("*.json"))
            if read_json(p, {}).get("channel") == ch and (OUT / f"{p.stem}.mp4").exists() and p.stem not in posted]


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ingest", "pending", "render", "post", "produce", "analytics", "report", "plan", "recheck", "check", "voice"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--channel", default="finance")
    ap.add_argument("--visibility", default=None)
    a = ap.parse_args()
    chans = list(channels()) if a.channel == "all" else [a.channel]

    for ch in chans:
        if a.cmd == "ingest":
            from finshorts.ingest import ingest
            ingest(ch)
        elif a.cmd == "plan":
            from finshorts.schedule import plan
            pl = plan(ch)
            print(f"slot={pl['slot']} platforms={','.join(pl['platforms']) or 'none'} format={pl['format']} opener={pl['opener']}"
                  + (f" length={pl['length']}" if pl.get("length") else "")
                  + (f" split={pl['split']}" if pl.get("split") else ""))
            if pl["early"] and pl["platforms"] and not pl["filled_by"]:
                print(f"SLOT: made this morning, goes public around {pl['slot']}:00 today. Add \"slot_date\": \"{pl['date']}\" and "
                      f"\"slot\": {pl['slot']} to the script (CLAUDE.md \"Morning runs\"), and write it so it's still true then.")
            if pl.get("opener") == "statement" and pl["platforms"] and not pl["filled_by"]:
                print("OPENER: TikTok-only video. Add \"opener\": \"statement\": title_card is a bold statement (no question "
                      "mark), the first sentence is a statement, and hook_type is not \"question\" (SCRIPT_GUIDE.md \"Statement opener\").")
            if pl.get("format") == "explainer" and pl["platforms"] and not pl["filled_by"]:
                print("FORMAT: animated explainer (every video since 30 Nov). Add \"format\": \"explainer\" and a \"scenes\" "
                      "list that animates what happened and why it matters (SCRIPT_GUIDE.md \"Animated explainer\"). "
                      "No split screen: never add \"split\".")
            if pl.get("split") and pl["platforms"] and not pl["filled_by"]:
                print(f"SPLIT TEST: add \"split\": \"{pl['split']}\" to the script (story on top, game below). "
                      "Nothing else changes: write the script exactly as usual.")
            if pl.get("length") and pl["length"] < 60 and pl["platforms"] and not pl["filled_by"]:
                print(f"LENGTH TEST: this video is a {pl['length']}-second TikTok cut. Write 115-135 words and add "
                      f"\"length\": {pl['length']} to the script. This overrides any 200-230 word count in your instructions.")
            elif pl.get("length") and pl["platforms"] and not pl["filled_by"]:
                print(f"LENGTH TEST: this video is the 60s+ arm. Write the usual 200-230 words and add \"length\": 60 to the script.")
            if not pl["platforms"]:
                print("No platform posts in this slot today. Stop: don't write or push a script.")
            elif pl["filled_by"]:
                print(f"filled_by={pl['filled_by']}: this slot already has a video today. Stop: don't write or push a script.")
        elif a.cmd == "check":
            from finshorts.check import main as check_main
            sys.exit(check_main(a.args, ch))
        elif a.cmd == "recheck":
            from finshorts.recheck import check
            todo = check(ch)
            print(f"retry: {todo or 'nothing'}")
            if todo and "dry" not in a.args:
                from finshorts.post import post
                from finshorts.recheck import UPLOAD_LEAD, _when, mark_retry, retry_id, retry_part, spaced_time
                from finshorts.render import render
                os.environ["POST_JITTER"] = "false"  # the slot has passed: post straight away
                for vid, plats in todo:
                    posted = read_json(state_dir(ch) / "posted.json", {})
                    old = posted.get(vid, {})
                    part, now = retry_part(old, plats), datetime.now(timezone.utc)
                    # a morning upload that failed still goes out at its own time if that hasn't passed
                    later = _when(part.get("publish_at") or part.get("send_at"))
                    later = later if later and later > now + UPLOAD_LEAD else None
                    try:
                        if not (OUT / f"{vid}.mp4").exists():
                            render(scripts_dir(ch) / f"{vid}.json", ch)
                        # YouTube catch-ups get their own time between the slots, not one straight after another
                        when = later or spaced_time(ch, {k: v for k, v in posted.items() if k != vid},
                                                    now) if plats == ["youtube"] else None
                        res = post(vid, ch, "public", plats, request_id=retry_id(ch, vid, part), publish_at=when,
                                   send_at=later if plats != ["youtube"] else None)
                    except Exception as e:
                        print(f"!! retry {vid}: {e}")
                        res = None
                    if res is not None:
                        mark_retry(ch, vid, old, plats)
            elif todo and os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                    f.write("retry=1\n")
        elif a.cmd == "voice":
            from finshorts.ownvoice import prepare
            prepare(a.args[0], a.args[1])
        elif a.cmd == "pending":
            for p in pending(ch):
                print(p.relative_to(ROOT))
        elif a.cmd == "render":
            from finshorts.render import render
            for p in ([Path(x) for x in a.args] or pending(ch)):
                render(p, ch)
        elif a.cmd == "post":
            from finshorts.post import post
            for vid in a.args:
                post(vid, ch, a.visibility)
        elif a.cmd in ("analytics", "report"):
            from finshorts import analytics
            errs = analytics.collect(ch) if a.cmd == "analytics" else []
            analytics.report(ch)
            if errs:
                print(f"!! {len(errs)} analytics errors, e.g. {errs[:3]}")
                sys.exit(1)
        elif a.cmd == "produce" and os.environ.get("CANCEL_JOB") and not os.environ.get("_CANCELLED"):
            from finshorts.post import cancel
            for j in os.environ["CANCEL_JOB"].split(","):
                cancel(j.strip())
            os.environ["_CANCELLED"] = "1"
            if os.environ.get("REPOST_ID"):
                sys.stdout.flush()
                os.execv(sys.executable, [sys.executable] + sys.argv)
        elif a.cmd == "produce" and os.environ.get("REPOST_ID"):
            # re-render an existing script and post it to specific platforms (e.g. TikTok-only catch-up)
            from finshorts.render import render
            from finshorts.post import post
            from finshorts.recheck import mark_retry, retry_id
            vid = os.environ["REPOST_ID"]
            old = read_json(state_dir(ch) / "posted.json", {}).get(vid)
            late = old and not os.environ.get("CANCEL_JOB")  # a missed post going out late, not a booked one replaced
            plats = [p.strip() for p in os.environ.get("REPOST_PLATFORMS", "").split(",") if p.strip()] or None
            render(scripts_dir(ch) / f"{vid}.json", ch)
            res = post(vid, ch, a.visibility, plats, request_id=retry_id(ch, vid, retry_part(old, plats)) if late else None)
            if late and res is not None:
                mark_retry(ch, vid, old, plats)
            ok = res and (res.get("status") == "scheduled"
                          or (res.get("status") == "completed" and all(r.get("success") for r in res.get("results", []))))
            if not ok:
                print(f"!! repost {vid} was not accepted by every platform (see status above)")
                sys.exit(1)
        elif a.cmd == "produce":
            from finshorts.render import render
            from finshorts.post import LimitReached, post
            failed = False
            for p in pending(ch):
                try:
                    render(p, ch)
                except Exception as e:
                    print(f"!! render {p.name}: {e}")
                    failed = True
            if os.environ.get("UPLOAD_POST_API_KEY") and os.environ.get("POSTING_ENABLED", "true") == "true":
                for vid in unposted(ch):
                    try:
                        post(vid, ch, a.visibility)
                    except LimitReached as e:
                        print(f"!! {e} (video kept as artifact; upgrade the plan to resume)")
                        failed = True
                        break
                    except Exception as e:
                        print(f"!! post {vid}: {e}")
                        (OUT / f"{vid}.json").unlink(missing_ok=True)  # MP4 isn't kept, so re-render next run
                        failed = True
            else:
                print("Posting skipped (no UPLOAD_POST_API_KEY or POSTING_ENABLED=false)")
            if failed:
                sys.exit(1)


if __name__ == "__main__":
    main()
