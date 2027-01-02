# FinShorts

Automated finance-news shorts for TikTok and YouTube Shorts.

## How the automation fits together
1. **GitHub Actions `ingest`** (every 2h) pulls RSS feeds from `channels.json` and commits
   `state/<channel>/candidates.json` (ranked, deduped against `state/<channel>/used.json`).
2. **A scheduled Claude session** (at :17 past 07, 08, 09, 10, 11, 16, 19, 22 London). Each video goes public at a random
   time within ±25 min of its slot in `channels.json`. YouTube gets 08:30, 12, 15, 18, 20 (5 a day since 30 Dec; 08:30, not 07,
   because the YouTube upload day resets at 08:00 UK). TikTok gets 12, 17, 20, 23 (4 a day since 28 Dec; never re-add 07:00);
   12 and 20 reuse that slot's YouTube video, 17 and 23 are TikTok-only. 07:17 makes 08:30, 11:17 makes 12, 16:17 makes 17 and
   22:17 makes 23. **08:17, 09:17 and 10:17 make 15, 18 and 20** (see "Morning runs"); 19:17 only fills 20 if a morning run failed. Each run picks one candidate and writes `scripts/<channel>/<id>.json`
   following `SCRIPT_GUIDE.md`, then commits and pushes to `main`. This is the only step that needs an LLM.
3. **GitHub Actions `produce`** fires on that push: edge-tts narration with word timings, the news globe
   (`finshorts/newsglobe.py`: satellite globe flying between places, pins, arcs, real headline cards, real Commons photos
   for named people, logos), background sound from start to finish (`finshorts/ambience.py`: waves, distant booms, a crowd, a trading floor
   and so on, picked from the script, plus music; Kieron, 30 Dec: every video must have it; no whooshes), ffmpeg render,
   then posts through Upload-Post (`UPLOAD_POST_API_KEY`), visibility from repo variable `POST_VISIBILITY` (default public).
   MP4s are kept as workflow artifacts for 30 days; `out/<id>.json` and `state/` are committed back.
   **GitHub Actions `recheck`** (hourly at :50) asks Upload-Post what actually happened to each recent post
   (a scheduled post can still be refused at publish time) and re-posts transient failures; YouTube
   "rate limit" and shared-upload-limit refusals wait until its daily reset at midnight Pacific (08:00 UK), and are only
   re-posted if the public channel page confirms the video isn't up. Delayed YouTube videos don't all go out at the reset:
   each is uploaded then but made public at its own time between two YouTube slots (`recheck.spaced_time`, Kieron 29 Dec); `produce`
   also runs this check, because GitHub skips many of the hourly runs (tests: `python -m unittest discover tests`).
4. **GitHub Actions `analytics`** (04:40 and 16:40 UTC) pulls follower counts, daily views and per-video stats
   (views, likes, watch time, retention, new followers) from Upload-Post's analytics API with the same
   `UPLOAD_POST_API_KEY`, stores them in `state/<channel>/analytics/`, and rewrites `reports/<channel>/latest.md`
   (monetisation progress + what's working) and `state/<channel>/analytics/insights.json`.
5. **A weekly Claude session** (Mondays) reads the report, writes `reports/<channel>/weekly/<date>.md`
   and updates `state/<channel>/strategy.md`, the steering notes the scheduled run follows.

The cloud session's network can't reach RSS, TTS or image hosts, which is why rendering lives in Actions.

## Scheduled run procedure (one video)
1. `git pull` on main. Read `state/finance/candidates.json` and `state/finance/used.json`.
   Also skip any id already in `scripts/finance/`. Read `state/finance/strategy.md` (if present): its
   "Lean into" / "Avoid" notes come from real performance data and should steer which story you pick and
   which hook type you use, but never override the hard rules below or the hook rotation.
   Run `python run.py plan`: it prints this run's slot, platforms and `format`. If it says no platform posts in this slot, or prints a `filled_by=` line,
   this slot already has a video (e.g. one Kieron asked for by hand): stop without writing or pushing anything. If it prints
   `length=40` or `length=60` (TikTok length test, 19 Nov to 19 Dec 2026), put `"length": 40` / `"length": 60` in the
   script; `length=40` means a 115–135 word script (SCRIPT_GUIDE.md "40-second TikTok cut"). It prints `format=newsglobe`: every video is a news-globe video since 2 Dec 2026 (Kieron), so add
   `"format": "newsglobe"`, an `intro` and a `beats` list (SCRIPT_GUIDE.md "News globe"); the animated explainer is retired. The split-screen game is retired: never add `"split"`. If it prints `opener=statement` (a TikTok-only video), add `"opener": "statement"` and open on a bold
   statement, not a question (SCRIPT_GUIDE.md "Statement opener"). Never write `"format": "asmr"` or
   `"format": "whiteboard"` (both stopped, no views).
   If it prints a `SLOT:` line, do what it says (see "Morning runs").
2. Pick the best unused candidate (high score, catchy story with a clear market angle (finance, tech CEOs, big companies, AI, world events that move markets), varied topic and source
   versus the last few files in `scripts/finance/`). Prefer stories where Trump or another major
   political figure is genuinely named in the candidate, and open on them (SCRIPT_GUIDE.md "Trump and big political names"). Trump is the anchor for
   about a third of videos (never two in a row, max 3 in any 8, always politically neutral); every other video leads with a mega name. Avoid opinion pieces, obituaries, politics or world news with no market link,
   or anything you can't explain from the headline + summary alone.
   If candidates.json is older than ~6h or empty, trigger ingest (`gh workflow run ingest` if available)
   or pick from what is there; never invent a story.
3. Write `scripts/finance/<id>.json` exactly per `SCRIPT_GUIDE.md` (id = candidate id; copy source, headline, url).
   Count words: 200–230 (115–135 when `length=40`). Include `yt_title`, `caption`, `description` and `hashtags` per the guide's
   "Upload metadata" section: casual and specific, with no stock AI phrases.
   `visuals` must be typed objects (person/gov/entity/place/thing) specific to this story: named people and
   companies first (e.g. Donald Trump, Nvidia HQ), then concrete objects matching the narration.
   Each visual has an `at` word (spoken in the script) so the picture appears exactly when it's mentioned.
   Every script is at least half analysis (SCRIPT_GUIDE.md "Analysis"): what it means for the viewer's money, an
   opinion or prediction spoken as yours, historical or scale context, and a number on screen. Set an `analysis_type`
   and a `hook_type`, each different from the last two scripts, and don't reuse the retired stock phrases. Every script also needs a face-first opening (famous name in the first words, that person as the `intro` `face`, title_card = the payoff question; no bare-number openers), and 10–16 `beats` (SCRIPT_GUIDE.md "News globe"): the camera flies to each place the narration names (`cam`, `areas`, `pins`, `arcs`), each fact beat shows a real headline card copied word for word from candidates.json/used.json with a photo, logo or number (numbers only from the headline/summary or `figures_source`), the analysis gets 2–3 `view` beats, and the last beat matches the script's `ending`.
   Set a `shape` and an `ending` too, each different from the last two scripts, and follow SCRIPT_GUIDE.md "Payout rules" (Kieron, 30 Dec 2026). On TikTok-only videos (`opener=statement`), open fast (SCRIPT_GUIDE.md "TikTok first 3 seconds"): first sentence 10 words or fewer with the stakes in it, and beat 2 starting by spoken word 10.
4. Validate: `python run.py check scripts/finance/<id>.json` (stdlib only, no install needed). Fix every ERROR line
   (word count, rotation, retired phrases, missing opinion or money line, scenes, metadata limits) and re-run
   until it prints OK. Reword any phrase a WARN line lists unless it's a name or a number.
   Then look for inconsistencies (Kieron, 30 Dec 2026). Read the finished file once from top to bottom as a viewer and,
   beat by beat, compare the words spoken from its `at` word to the next one with everything on screen at that moment:
   - the photo, flag, highlighted country, pins and arcs are the ones being talked about, with the right name on each;
   - every number, date and name is the same in the voice, cards, `view` lines, titles, caption and description, and
     matches the source;
   - the headline card is about the fact being spoken, and the opening title's promise is answered in the video;
   - the script doesn't contradict itself (who did what, up or down, before or after, million or billion).
   Fix every mismatch, run the check again, and only then push. `check` catches some of these itself (pins off screen,
   a face or figure the voice never mentions): treat those WARN lines as mismatches unless the figure is only rounded.
5. Commit "script: <title_card>" and push to `main`. The push starts the `produce` workflow. Done.

## Morning runs (Kieron, 31 Dec 2026)
All Upload-Post customers share one daily YouTube allowance. It resets at 08:00 UK and is often gone by evening, which kept
blocking our 18:00 and 20:00 videos. So the 15:00, 18:00 and 20:00 videos are made between 08:09 and 11:00
(`channels.json → early_runs`), in that order; a run takes the first one that has no video yet.
- The script needs the `"slot_date"` and `"slot"` that `plan` prints. Without them it would go out straight away.
- YouTube gets the video at once and makes it public at the slot (`youtube_publish_at`). The 20:00 TikTok is a second upload
  that Upload-Post holds until the slot; `posted.json` keeps it under `also`.
- The story goes public 7 to 10 hours later, so write it to still be true then: no "this morning", "tonight" or "right now", and no
  story whose outcome is due before the slot (a vote, a deadline, results out this afternoon).
- To replace a morning video: its YouTube copy is already on the channel as private, so it has to be deleted in YouTube Studio;
  `cancel_job` only stops the TikTok.

## Own-voice video (daily, 20:00 slot; Kieron, 30 Dec 2026)
Kieron reads one script a day himself, because both platforms want proof that a person makes the videos
(SCRIPT_GUIDE.md "Payout rules"). 20:00 goes to YouTube and TikTok.
1. Afternoon: write the 20:00 script as usual, plus `"slot_date": "<today>"` and `"slot": 20`. Check it, but
   **don't push it**: send Kieron the words to read and wait. Write numbers and names the way they're said.
2. He records it on his phone and sends the file. If he changed the wording or added his own view, edit `script` (and
   any `at` words) to what he said: his words win. Keep it to the facts; ask him if he said something the sources don't.
3. `pip install -r requirements.txt -r requirements-voice.txt`, then `python run.py voice <file> <script>`. It cleans
   the sound, cuts stumbles and retakes, and writes `voice/<id>.mp3` and `voice/<id>.json`. Read what it HEARD.
4. Run the check again, commit the script and both voice files together, and push before 19:15 London. It is booked for
   20:00 however early it is pushed, and the 19:17 run then skips the slot. The original recording never goes in the repo.
5. No recording by 19:15: push nothing. The 19:17 run fills 20:00 with an AI-voice video. Never imitate or clone his voice.

## Weekly review procedure (Mondays)
1. `git pull` on main. Read `reports/finance/latest.md`, `state/finance/analytics/insights.json`,
   the previous file in `reports/finance/weekly/`, and the last 7 days of `scripts/finance/`.
2. Write `reports/finance/weekly/<YYYY-MM-DD>.md` in plain English for the channel owner (non-technical):
   monetisation progress and pace on both platforms (with week-on-week change), best and worst videos and
   the likely reason (hook, topic, retention, title), and at most 3 concrete changes to try this week.
   Lead with progress against the short-term goals in `channels.json → targets` (shown in latest.md); if latest.md
   shows a WARNING line, put it first and make the 3 changes about hooks/format.
   Be blunt and honest. Don't call a pattern from fewer than 3 videos; say "too early" when it is.
3. Rewrite `state/finance/strategy.md` (keep it under 40 lines): "Lean into", "Avoid", "Experiments this week",
   each line backed by a number from the report. Only steer within SCRIPT_GUIDE.md's rules.
4. Commit "review: week of <date>" and push to `main`. Don't touch code, workflows or secrets.

## Faces
`assets/faces` holds free-licensed portraits of the regular names, so the opening face never depends on Wikimedia. Anyone else
comes from their Wikipedia article's picture, then Commons search. If a run page shows "opening face missing", or a new name
keeps coming up, add them with `python -m finshorts.faces "Full Name"` (look at the picture before committing).

## Previews (render without posting)
Run the `produce` workflow by hand with `preview` = a script path (e.g. `previews/asmr-sample.json`). It renders that
script and commits the MP4 and contact sheet to the `previews` branch, without posting or touching `state/`.
Keep preview scripts in `previews/`, never in `scripts/`, so they can't be posted.

## Local use
`pip install -r requirements.txt` (needs ffmpeg on PATH), then `python run.py ingest`, write a script,
`python run.py render`, and `python run.py post <id> --visibility private`. Keys go in `.env`.

## Don'ts
- Don't paste article text; headline + feed summary only.
- Don't post via browser automation.
- Never commit `.env` or API keys; they live in GitHub secrets.
