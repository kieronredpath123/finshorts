# FinShorts

Automated finance-news shorts for TikTok and YouTube Shorts.

## How the automation fits together
1. **GitHub Actions `ingest`** (every 2h) pulls RSS feeds from `channels.json` and commits
   `state/<channel>/candidates.json` (ranked, deduped against `state/<channel>/used.json`).
2. **A scheduled Claude session** (6×/day at 06:17, 11:17, 14:17, 17:17, 19:17, 21:17 London; each video is then published at a random
   time within ±25 min of the 07:00, 12:00, 15:00, 18:00, 20:00 and 22:00 viewing peaks) picks one candidate and writes `scripts/<channel>/<id>.json`
   following `SCRIPT_GUIDE.md`, then commits and pushes to `main`. This is the only step that needs an LLM.
3. **GitHub Actions `produce`** fires on that push: edge-tts narration with word timings, background
   images (Pexels if `PEXELS_API_KEY`, Pixabay if `PIXABAY_API_KEY`, else CC0 via Openverse, else generated charts), ffmpeg render,
   then posts through Upload-Post (`UPLOAD_POST_API_KEY`), visibility from repo variable `POST_VISIBILITY` (default public).
   MP4s are kept as workflow artifacts for 30 days; `out/<id>.json` and `state/` are committed back.

The cloud session's network can't reach RSS, TTS or image hosts, which is why rendering lives in Actions.

## Scheduled run procedure (one video)
1. `git pull` on main. Read `state/finance/candidates.json` and `state/finance/used.json`.
   Also skip any id already in `scripts/finance/`.
2. Pick the best unused candidate (high score, money-in-your-pocket angle, varied topic and source
   versus the last few files in `scripts/finance/`). Avoid opinion pieces, obituaries, pure politics,
   or anything you can't explain from the headline + summary alone.
   If candidates.json is older than ~6h or empty, trigger ingest (`gh workflow run ingest` if available)
   or pick from what is there; never invent a story.
3. Write `scripts/finance/<id>.json` exactly per `SCRIPT_GUIDE.md` (id = candidate id; copy source, headline, url).
   Count words: 185–210. Include `yt_title`, `caption`, `description` and `hashtags` per the guide's
   "Upload metadata" section: they must read like the channel owner wrote them, never like AI.
   `visuals` must be typed objects (person/gov/entity/place/thing) specific to this story: named people and
   companies first (e.g. Donald Trump, Nvidia HQ), then concrete objects matching the narration.
   Each visual has an `at` word (spoken in the script) so the picture appears exactly when it's mentioned.
   Every script needs an original take (opinion + why it matters + what's next), a `hook_type` different from the
   last two scripts, and usually 1–2 `data` cards built only from figures in the headline/summary.
4. Validate: `python -c "import json;d=json.load(open('scripts/finance/<id>.json'));print(len(d['script'].split()))"`.
5. Commit "script: <title_card>" and push to `main`. The push starts the `produce` workflow. Done.

## Local use
`pip install -r requirements.txt` (needs ffmpeg on PATH), then `python run.py ingest`, write a script,
`python run.py render`, and `python run.py post <id> --visibility private`. Keys go in `.env`.

## Don'ts
- Don't paste article text; headline + feed summary only.
- Don't post via browser automation.
- Never commit `.env` or API keys; they live in GitHub secrets.
