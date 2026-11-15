# FinShorts

Finance headlines → 60-second vertical videos → TikTok + YouTube Shorts, on autopilot.
See `CLAUDE.md` for how the pieces fit, `SCRIPT_GUIDE.md` for the persona.

## One-time setup
1. **Secrets** (Settings → Secrets and variables → Actions → Secrets):
   - `UPLOAD_POST_API_KEY` — from upload-post.com (connect TikTok + YouTube to a profile first).
   - `PEXELS_API_KEY` — optional but recommended, free at pexels.com/api; much better background photos.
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
