# FinShorts

Finance headlines → 60-second vertical videos → TikTok + YouTube Shorts, on autopilot.
See `CLAUDE.md` for how the pieces fit, `SCRIPT_GUIDE.md` for the persona.

## One-time setup
1. **Secrets** (Settings → Secrets and variables → Actions → Secrets):
   - `UPLOAD_POST_API_KEY` — from upload-post.com (connect TikTok + YouTube to a profile first).
   - `PIXABAY_API_KEY` (pixabay.com/api/docs) or `PEXELS_API_KEY` — free; much better background photos.
2. **Variables** (same page → Variables):
   - `POST_VISIBILITY` = `private` while testing, `public` when live.
   - `POSTING_ENABLED` = `false` to render without posting.
3. In `channels.json`, set `upload_post_user` to your Upload-Post profile name.

## Adding a channel
Add an entry to `channels.json` (feeds, keywords, voice, accent colour, Upload-Post profile),
create `state/<name>/` and `scripts/<name>/`, and add a guide section for its persona.

## Commands
```
python run.py ingest  --channel finance
python run.py render  --channel finance [scripts/finance/<id>.json]
python run.py post    --channel finance --visibility private <id>
python run.py produce --channel all        # what CI runs
```
Offline renderer test: `FINSHORTS_FAKE_TTS=1 python run.py render scripts/finance/<id>.json`.

## Per-platform schedule
`channels.json → platform_schedule` controls which platforms get each slot (London peak hours in `slots`).
TikTok is off until the Upload-Post plan is upgraded: then set `"enabled": true` and `"start_date": "YYYY-MM-DD"`.
For the first 14 days it posts only at 07:00, 12:00 and 20:00, then every slot. YouTube posts every slot.

## Analytics
`analytics.yml` runs twice a day and needs nothing beyond `UPLOAD_POST_API_KEY`. Results:
`reports/finance/latest.md` (monetisation progress, per-video table, what's working) and weekly reviews in
`reports/finance/weekly/`. Run it any time from Actions → analytics → Run workflow, or locally with
`python run.py analytics`.
