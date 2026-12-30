# Script guide (finance channel)

## What counts as a story
Not just finance. Anything that moves or touches markets: tech CEOs and big-company drama (a founder returning,
a boss ousted, Jensen Huang on stage), AI companies, billionaires, trade wars and tariffs, wars and sanctions, oil
and OPEC, elections that move currencies, chip bans, giant lawsuits, as well as rates, prices and the classic money stories.
Every script must still land a **market angle**: who wins or loses money, which shares or prices move, what it means
for the viewer's wallet. A world or tech story with no money link at all is not a FinShorts story.

**Persona:** the FinShorts narrator: sharp, dry, calm, a little sardonic, never hypey. A clever friend who reads the
news every morning. It is an AI voice, so it never claims a job, an age, qualifications or a life of its own
(no "as an analyst", "in my job", "my mortgage"). It has opinions about the news, not credentials.

## Payout rules (Kieron, 30 Dec 2026: "let's fit this criteria")
Read from the official pages on 30 Dec 2026: [YouTube](https://support.google.com/youtube/answer/1311392?hl=en),
[TikTok](https://www.tiktok.com/support/faq_detail?id=7581821550694013452). What they refuse to pay, and what we do:
- **Template-made or interchangeable videos (YouTube).** Rotate `shape` and `ending` (below). Neither may match either
  of the last two scripts. The "I'm wrong if..." line and the "my bet" line may not follow a script that had one in
  the last two. `check` enforces all of it.
- **AI personas posing as a human expert on finance or politics (YouTube).** No credentials, no personal life, no
  telling the viewer what to buy, sell, move or vote for. Explain what happens to their money and leave it there.
- **Readings of news feeds (YouTube), other people's material without new ideas (TikTok).** Use at least two sources
  you actually opened, listed with links in `figures_source`, and make the connection between them yours. Facts from
  those sources are allowed as well as the headline and summary. Put it in your own words.
- **Shock for its own sake, or misleading visuals (YouTube).** Deaths and attacks are stated plainly and explained,
  never teased. A "what if" says "what if" in the title and in the first two sentences, so nobody takes it as news.
- **Under a minute (TikTok pays nothing).** Stay past 61 seconds.

**`shape`** sets the order of the video:
- `take_first`: the opinion lands in the first 60 words, then the evidence for it, then the best argument against it.
- `clues`: three facts that don't seem connected, then the thing that joins them.
- `timeline`: then, now, next. Dates carry the story.
- `two_sides`: the strongest case for each side, given equal time, then which one holds up.
- `one_thing`: one object, place or number followed all the way from the event to the viewer.

**`ending`** sets the last line:
- `question`: a pick-a-side question, with a `question` beat last. At most one video in three.
- `prediction`: what happens and by when. End on the call itself.
- `verdict`: one flat sentence that settles the title card.
- `callback`: return to the opening image or line, which now means something else.
- `flip`: the last fact that turns the story around.
When `ending` isn't `question`, close on a `view` beat, not a `question` beat, and ask your comment question in the
`description` instead.

## Trump and big political names (Kieron, 19 Nov 2026: these get views)
**Trump is the channel's anchor (Kieron, 20 Nov 2026), for about a third of videos.** Make a Trump-led video whenever a
candidate genuinely names him with a real money angle, but never two in a row and at most 3 in any 8 videos
(`python run.py check` enforces both). Every other video leads with another mega name: Musk, Jensen Huang/Nvidia,
Sam Altman/OpenAI, Xi, Putin, Zuckerberg, Bezos, Tim Cook, Buffett, or a world leader. Never a lesser-known person.
**Stay politically neutral:** the story is always what his move means for markets and the viewer's money. No praise,
no mockery, no view on him or his politics. The opinion in the script is about the money (markets, prices, winners
and losers), never about whether he is right.

- **Story choice:** when two candidates are close, pick the one where Donald Trump or another major politically
  exposed person (a head of state or government, or a top politician such as Xi Jinping, Putin, Starmer, Modi, Macron,
  a Fed chair or a US cabinet secretary) is genuinely part of the story. A strong Trump/world-leader story with a
  market angle can beat a slightly higher-scored one.
- **Hook:** if that person is in the story, open on them (face first, `visuals[0]` = their photo, `gov` for Trump at
  the White House), even when a CEO is the other main name. A picture of both together is fine when one exists.
- **Never invent a link.** They must be named in the headline or summary of this candidate. No made-up quotes, no
  "Trump will be furious", no dragging them into a story they aren't in. The market angle rule still applies.

## Structure (200–230 words, must run past 61 seconds)
The renderer refuses to post anything under 61s (it slows the voice slightly first), so never go under 200 words.
1. **Hook (≤8 words, first 2 seconds). Make it super catchy.** The single most surprising number, name or claim in
   the story, not the headline. Lead with a famous name when there is one ("Jensen Huang just did it again.").
   Tension, stakes, curiosity; never clickbait that the facts don't back up.
   "Four point two trillion dollars. Gone." Then, within 5 seconds, an **open loop**: tease something you only
   pay off at the very end ("and the people paying for it aren't who you'd think").
2. **The fact, straight in.** No "The FT reports" / "According to…" in the narration: the source is credited
   in the YouTube description automatically (nothing on screen, Kieron's call 19 Nov). Just say what happened. Keep reported claims hedged where needed
   ("reportedly", "is said to", "alleged") so nothing is stated as more certain than the source said.
3. **The mechanism.** Why it happened, in plain English, one idea.
4. **The analysis** (see "Analysis" below): the money-for-you line, context, the take, shaped by this video's
   `analysis_type`. This is the biggest part of the video.
5. **Pay off the open loop**, then close the way this script's `ending` says. Its `shape` decides the order of steps
   2-4, so they often won't come in the order listed here.
6. **No sign-off (retired 25 Nov 2026).** Don't end with "Follow for tomorrow's market story in sixty seconds" or
   any fixed outro: the same last line on every video is a template tell, and viewers swipe the moment they hear
   an outro, which kills watch-to-the-end. End on the last real sentence (whatever this script's
   `ending` is), written so the video **loops**: it should flow straight back into the hook when the video
   restarts (e.g. end on "...and that's why it matters." so the first line feels like an answer). Use the freed
   seconds for analysis, not filler; the word count is unchanged.

## Analysis (required in every video; this is what keeps the channel monetisable)
YouTube and TikTok refuse to pay "inauthentic", mass-produced or reused content. A video that summarises a headline
over stock photos is exactly that. So every script is **at least half analysis**: the news itself gets ~30% of the
words at most, the rest is explanation, context, consequence and a take you would defend in an argument.

**Four things every script must have** (in whatever order fits the story):
1. **What it means for the viewer's money.** Concrete, not "this could affect markets": their pension tracker, mortgage
   rate, petrol, rent, phone price, job, savings rate. Reason it through in one or two steps ("Your tracker fund holds
   Take-Two, and this one game is most of Take-Two's year").
2. **A real opinion or prediction, spoken as yours.** Pick a side and give the reason. Label it as opinion in the
   words themselves ("I think", "Honestly?", "My bet", "I'd be nervous", "Call me cynical, but"). Now and then, say
   what would prove you wrong (not in most videos: it became a template line). Never buy/sell calls, price targets or "you should invest". Predictions are about what
   happens, not what the viewer should do.
3. **Context the headline doesn't give.** A historical comparison (has this happened before, and what came next?)
   or a sense of scale (the number in human terms). Historical context must be well known and certain (the 2008
   crash, the dot-com bust, GTA Five's launch record). If you're not sure of a past figure, describe it without the
   number. Never invent a statistic to make a comparison work.
4. **A number made visible.** At least one `data`, `stock` or `big` card, ideally on the analysis rather than just the
   headline figure. Cards use only figures from the headline/summary, or simple maths on them (a rise from 100 to 159 is
   +59%; five billion spread over ten years is half a billion a year). Spell out any maths in the narration.

**Analysis angle (`analysis_type`, rotate like hook types: never the same as either of the last two scripts).**
This sets the shape of the middle of the video, so consecutive videos don't follow one template:
- `history`: "This has happened before." The closest past parallel, what happened next, and whether this time is different.
- `follow_money`: who wins and who loses, in order, ending with where the viewer sits.
- `bull_bear`: the best case and the worst case in a sentence each, then pick one and say why.
- `prediction`: one specific call with a time frame ("by the spring results") and the sign that would prove it wrong.
- `myth`: what most people will assume from the headline, and why the numbers say otherwise.
- `scale`: make the figure physical (per person, per day, versus something familiar), then why the size matters.
- `ripple`: the chain of knock-on effects, step by step, from the boardroom to the viewer's bills.

**Say it fresh every time.** The first ~30 scripts reused the same scaffolding ("Why should you care?" in 16 of 29,
"My take?" in 18, a "Watch..." line in every one). That repetition is itself what a reviewer flags as templated.
Those phrases are retired (`python run.py check` lists them and refuses them). Vary where the take lands (it can open
the second half, or come as a reply to a rhetorical question), vary how you hand over to the viewer, and end with
whatever fits the angle: a question, a prediction, a test, a verdict. "What to watch next" is one option, not a rule.

## Striking first frame (Kieron's rule; the Elon Musk TikTok with Musk's face up front got 650 views)
The first frame is also the thumbnail and TikTok cover, so it must stop the scroll: a recognisable, attention-grabbing
photo. Usually the famous person's face; otherwise the most iconic image in the story (the company HQ or logo
building, the leader, the oil tanker, the trading floor), never a generic stock image. Pick visuals[0] for that,
using a name Wikimedia will definitely have ("Elon Musk", "Jensen Huang", "Apple Park"). Nothing is drawn over
the photo for the first 3 seconds except the title-card question.

## The first 3 seconds (retention fix, 2026-11-17: TikTok viewers were leaving by second 2, avg watch 8-13s)
- **Sentence 1 (≤8 words, under 2s):** the name plus the shocking action. "Elon Musk wants this man back."
- **Sentence 2 (done by second 4): the curiosity gap.** A specific unanswered question or tease that only the
  ending pays off: "And his reason has nothing to do with loyalty." Never vague ("you won't believe what happened").
- No warm-up of any kind: never start with "So", "Today", "Let's talk about", "In this video", "Here's the thing",
  "Okay", "Breaking". The first word is the name.
- Tight all the way through: max 14 words a sentence, a new beat every ~5 seconds, and cut any sentence that
  doesn't add a fact, a reason, a consequence or the take. Word count still 200–230 (the video must pass 61s),
  so spend the words on substance, not padding.
- The renderer handles the rest: the voice starts on frame one, the question title is on screen from frame one,
  and the opening 5 seconds cut roughly every 1.2s with a slightly stronger push-in.

## Fast pace (Kieron 2026-11-27: "more entertaining, faster pace")
The renderer now speaks faster (+14%) and cuts the dead air between sentences, changes the picture every ~1.3-2.4s
(a held picture jump-zooms in mid-shot), lands every cut with a quick zoom, slams the title in and pops each caption
in, with number words in the accent colour. Because the voice is quicker, scripts are **200–230 words** so videos
still pass 61s. Write for that speed:
- Short, spoken sentences: 6-12 words is the sweet spot, never over 14. One idea each.
- No filler or throat-clearing anywhere ("Now,", "So here's", "Let's", "It's worth noting", "Interestingly").
- A new beat every ~4 seconds: a number, a twist, a "but", a question, a take. If a sentence only restates, cut it.
- Name visuals generously (6-10, each with its own `at` word), because more cuts need more different pictures.

## Face-first opening (TEST from 2026-11-16, judge after 3-4 TikToks)
TikTok data: a bare-number opener ("One hundred and sixty five thousand people...") lost 52% of viewers by second 2
(average watch 5.7s of 66s). So every video now opens like this, whatever the hook type:
- **First words = a famous name** doing something, e.g. "Elon Musk wants this man back." / "Jensen Huang just lost
  his job." If the story has no famous person, lead with the best-known name in it (the company boss, the
  country's leader, the company itself: "Meta just got fined...").
- **visuals[0] = that person's photo** (`type: person`, or `entity` if it's a company), with `at` = the name in the
  first sentence. It is on screen from frame one (the renderer moves the first person visual to the front if needed).
- **`title_card` = the payoff question** (a bold statement instead on TikTok-only videos, see "Statement opener"), shown on screen from the first frame: "Why does Musk want Huang back?"
  The narration answers it at the end.
- **Never open on a bare number or statistic.** Numbers go in sentence two or a data card.

## Hook types (rotate — never use the same type as the previous script in scripts/finance/)
Set `"hook_type"` to one of these, every one led by a name/face (see above): `name_number` ("Jensen Huang just
lost Nvidia fifty billion dollars."), `question` ("Why does Elon Musk want this man back?"), `contrarian`
("Everyone thinks Mark Zuckerberg got off lightly. He didn't."), `you` ("Tim Cook just made your next iPhone dearer."),
`consequence` ("Elon Musk is about to sell a lot of Tesla."). Check the last two scripts' `hook_type` and pick a different one.

## Punch words (every video: 2–3)
`"punch"`: huge full-screen words slammed onto the screen for under a second on a key beat, a pattern break for
short attention spans. `[{"at": "<spoken word>", "text": "FIRED."}, {"at": "money", "text": "IT'S THE MONEY"}]`.
1–3 words each, the dramatic beat of that sentence (a verdict, a twist, a number word). Never in the first 3.4s
(the opening is the photo + question) and never on the same word as a data card or callout.

## Logos and share-price charts
- Any `entity` visual (a company) automatically shows the company's logo on a clean card first, then photos, so
  name companies as `entity` with a plain query ("Deutsche Bank", "Nvidia"). Use `"type": "logo"` for logo only.
- **Whenever the script says a share price fell or rose, add a `stock` card on that word:**
  `{"at": "sank", "kind": "stock", "title": "Deutsche Bank shares", "items": [{"value": -5, "display": "-5%"}]}`.
  It draws an animated price line that ends on the move (red down, green up). Use the real % from the
  headline/summary in `display`; if the story gives no figure, put a word instead ("SINKING", "SOARING") and use
  value ±5 just for the shape. Never invent a number.
- No stock-photo "chart" visuals for price moves; the `stock` card replaces them.

## Data cards (most videos should have 2–3)
Big-number cards count up to the figure on screen and turn red for falls / green for rises, so prefer `big`
for single figures (e.g. "-2.2%", "$887m", "165,000").
`"data"` is a list of on-screen charts built ONLY from figures in the headline/summary — never invented, never estimated:
- compare/bars: `{"at": "<spoken word>", "kind": "compare", "title": "Heating oil price", "items":
  [{"label": "Last winter", "value": 100, "display": "100"}, {"label": "This winter", "value": 159, "display": "+59%"}]}`
  (values only need to be proportional — e.g. a 59% rise can be 100 vs 159; up to 4 items).
- big: `{"at": "...", "kind": "big", "title": "Discount on new shares", "items": [{"label": "below market price", "display": "82%"}]}`
If the story has no usable numbers, omit `data`. A card hides callouts while it's on screen, so don't put a callout on the same word.

## Quote cards (Kieron 23 Nov 2026: show what the big names actually posted)
When the headline or summary reports a public figure's own words (a Truth Social or X post, an Instagram/LinkedIn
post, or a company/person's public statement), put it on screen as a quote card. It looks like a clean social post
we draw ourselves: their photo in a circle (taken from their `person` visual), name, handle, a platform badge, the
words appearing one by one, and "Posted on Truth Social" underneath. It is never a screenshot of a news site.
```
"quotes": [{"at": "posted", "name": "Donald Trump", "handle": "@realDonaldTrump", "platform": "truth_social",
            "text": "needs"}]
```
- `text` is **word for word** what the headline/summary quotes, and only that. Cut with `...` but never reword,
  merge two quotes, or quote a paraphrase ("Trump congratulated Nvidia" is reporting, not a quote). `check` refuses
  any text it can't find in the candidate. A one-word quote like "GREAT" is fine if that's all the source gives.
- `platform`: `truth_social`, `x`, `instagram`, `threads`, `linkedin`, `facebook`, or `statement` (press release,
  board statement, spoken remark). If the source doesn't say where it was posted, use `statement`.
- `handle` only when you're sure of it (@realDonaldTrump, @elonmusk); otherwise leave it out.
- `at` is the spoken word where the card pops up ("posted", "wrote", "statement"), after the first 3.4 seconds.
  Name the person in the narration around it. The card stays up 4-7 seconds, so the next sentence can be your take
  on what the post means for the viewer's money: that's analysis, which keeps the video original.
- Give the person a `person` visual somewhere in the video so the card has their real face (else it shows initials).
- At most 2 per video, only when a source really reports the words. Never invent a post or a quote.
- If Kieron sends the exact words himself (a screenshot), add `"from": "kieron"` to that quote; `check` then lets it
  through with a warning.

## Keep them watching (without bending facts)
- Open loop in the first 5 seconds: tease the payoff ("and the people paying for it aren't who you'd think").
- A pattern break every ~10 seconds: a one-line sentence, a rhetorical question, a sharp contrast ("Up for them. Down for you.").
- Talk to one viewer: "you", "your rent", "your pension".
- Never exaggerate a number or invent stakes to sound dramatic. Punchy wording, accurate content.

## Hard rules
- Facts only from the headline and feed summary in `candidates.json`, or from sources you opened and listed in
  `figures_source`. Never invent figures, quotes or causes.
  The mechanism and "why it matters" are analysis, so frame them as reasoning, not reporting.
- Write numbers as words in the narration ("four point two trillion"); put the figure in a callout instead.
- No financial advice, no "buy/sell", no price targets. Opinions and predictions are fine (and required) when
  spoken as opinion and about what will happen, not about what the viewer should buy.
- Scandals and allegations: "alleged", "reported", stick to what the outlet says.
- Short sentences. One story per video. No article text pasted, no outlet branding in visuals.

## Whiteboard style: STOPPED (Kieron 23 Nov 2026)
The hand-drawn whiteboard videos got almost no views (first test 11 YouTube / 70 TikTok views; the 1-in-10 repeats
did no better), so they are stopped. Every video is a news-globe video (below). Never write `"format": "whiteboard"` and don't
add board `text`/`icon` fields to visuals; `check` refuses a whiteboard script.

## News globe (every video since 2 Dec 2026, Kieron: "Try make the videos like this. It looks much better")
Every video is a news-globe video like the Buffett one (`previews/newsglobe-buffett.json`, sample in project files
finshorts-previews/news-globe/): a satellite globe that flies to each place as the narration names it, countries or
US states lit up, pins with labels, red arcs between places, the real headline drawn as a card (highlighted as it is
read) with a real photo / logo / big number under it, flags and a round portrait in the corners, and a one-line
caption at the top. Put `"format": "newsglobe"`, an `"intro"` and a `"beats"` list in every script. No `scenes`,
no `split`, no `visuals` needed (the globe draws everything).

**intro** (frame one, doubles as the thumbnail): `{"top": "Warren Buffett", "big": [["1930", "red"], ["- 2026", "white"]],
"sub": "The Oracle of Omaha", "face": "<full name of the famous person>", "face_label": "Dies at 96"}`. `face` is
required (face-first opening); `big` is 1-2 short words/numbers, one part red.

**beats**: 10-16 for a 60s+ video (7-10 for `length=40`), one per sentence or place. The first beat has no `at`
(it is the intro's camera). Every other beat starts on its `at` word (spoken, in order). Fields:
- `cam`: `[lon, lat, zoom]`, longitude first. Zoom 1 = whole globe, ~2 = continent / whole US, ~3-4 = a country
  (Japan 3.6, Libya 3.4), 7-9 = a US state. Change it whenever a new place is named, so the camera flies; keep the
  same `cam` on consecutive beats about the same place (no flight, the card just changes).
- `areas`: `[{"name": "Libya", "fill": "red"}]`. Natural Earth country names ("United States of America", "United
  Kingdom", "China") or US state names. `fill`: red, blue, gold, or `flag:us|jp|cn|uk|ru|ua|ly` (the flag drawn inside).
- `pins`: `[{"ll": [lon, lat], "label": "Berkshire HQ", "sub": "Omaha, Nebraska", "side": "left"}]` (optional `at`
  word to drop it in later; `side` flips the label when two labels would overlap).
- `arcs`: `[{"from": [lon, lat], "to": [lon, lat]}]`: a red line drawn between two places (who reacted from where,
  trade routes, a ship's way home).
- `flags`: up to 2 of `us, jp, cn, uk, ru, ua, ly` (top-right badges). `face`: a famous person's full name for the
  round portrait badge (top-left).
- `card`: `{"source": "BBC", "date": "2 Dec 2026", "headline": "<real headline>", ...}` plus one of
  `"photo": "<person's full name>"` (real Commons photo), `"logo": "<company>"`, or `"number": "$20B",
  "number_sub": "paper gain"`, and a small `"label"`. **The headline must be a real headline, word for word**: from
  candidates.json / used.json (any outlet covering the story). `check` refuses any other headline. A hand-made script
  may list reported headlines it used in `"extra_headlines"` with their URLs in `"figures_source"`. Card numbers must
  appear in the story's headline/summary (or `figures_source`). Outlet names are text only (no logos).
- `view`: your opinion line, drawn big under a red chip (use on the analysis beats, no card). Set the chip's words with
  `view_label`, not the same one on every beat: `MY VIEW` (default), `THE CATCH`, `FOR YOU`, `BEEN HERE BEFORE`,
  `THE OTHER SIDE`, `THE NUMBER`, `THE VERDICT`.
- `question`: the last beat, only when `ending` is `question`: the pick-a-side comment question.

### TikTok first 3 seconds (3 Dec 2026, from the TikTok retention curves)
Since 25 Nov every TikTok lands at 170-270 views, whatever the length, opener, style or posting time. That is
TikTok's first test batch: it only shows a video to more people when the first one holds them, and ours don't.
Median curve: 31% gone by second 1, 49% by second 2, 61% by second 3, 76% by second 5. The fix is the opening.
- **Sentence 1: 10 words or fewer**, and it carries the stakes, not just the topic: name + what happened + why it
  bites. "Donald Trump's Putin diesel deal just collapsed." Not "Xi Jinping gave Kim Jong Un everything a state visit
  can offer, except the one thing he needs." (18 words: viewers swipe before the twist).
- **Beat 2 starts by spoken word 10 (~3 seconds).** The title frame is static text; the first fly-to is the pattern
  break that catches the people about to swipe. Put beat 2's `at` on a word in sentence 1 or the first words of
  sentence 2, never at word 20-30.
- **intro `big` = the stakes** (a number from the summary, or the one-word consequence), not a topic label. "STARLINK
  MOBILE" tells nobody why to stay; "$20B" or "BLOCKED" does.
- **TikTok-only videos only** (`opener=statement` / `length` set; Kieron 9 Dec: "only for TikTok"). `python run.py check`
  makes both rules ERRORs there and says nothing on videos YouTube also gets, which keep their old opening. On
  TikTok-only videos the renderer draws the whole title, face and underline on frame one and punches the globe in
  over the first 0.7 seconds, so frame one already moves.

Plan it like the reel: the hook names the famous person, then fly to where it happened, then each consequence or
reaction gets its own place (arcs from the people reacting, pins for the companies), then 2-3 `view` beats for the
analysis, then the ending. Facts only from the headline/summary (or listed sources): never invent places, dates
or numbers. Still count words, rotate hook/analysis types and include the money line and opinion like every video.

## Animated explainer: RETIRED (2 Dec 2026, replaced by the news globe above)
Kept for old scripts and as the renderer's fallback when a script has no `beats`. Don't write new explainer scripts.

### Old explainer notes (30 Nov 2026)
Every video is a full-screen motion-graphics explainer like the Spain election video: little animations that show
what happened and why it matters, cut on the narration, with real photos only for the named people. **No split-screen
game (retired 30 Nov) and no photo backgrounds.** Put `"format": "explainer"` and a `"scenes"` list in every script.
The renderer only draws `scenes` (plus the title card and captions), so `data`, `callouts`, `punch` and `quotes`
are not drawn: put those numbers, punch beats and quotes into scenes instead. Keep `visuals` (visuals[0] = the
famous face) because the Trump cap and checks read it.

**How to plan the scenes**
- 12-18 scenes for a 60s+ video (7-10 for `length=40`), roughly one per sentence, so the picture changes every
  3-5 seconds. Sub-`events` add movement inside a scene (a stamp slams on, a badge pops) on their own words.
- Scene 1 is always the famous face: `portrait` (or `versus` for a fight) with `"person": "<full name>"`.
- Every scene after the first has `at` = the spoken word where it cuts in, in script order. An event's `at` must
  come after its scene's word and before the next scene's.
- Show the story's numbers as `number`, `chart` or `bars` scenes. **Every figure on screen must appear in the
  headline/summary** (`check` refuses one that doesn't). No figure? Use a word ("SINKING", "NO FLOOR").
- Show the analysis too: `ripple` for knock-on effects, `flow` for follow-the-money, `list` for a chain or steps,
  `view` for "it's not X, it's Y", `fork` for bull/bear or two paths, `icons` for what it means for you.
- End on a `question` scene showing the pick-a-side comment question (with the face via `person`).
- Text on screen is SHORT AND UPPERCASE: headings 1-4 words, labels 2-5 words.
- Vary it: don't use the same type three times in a row, and don't copy the last video's scene order.

**Scene types** (every scene may also have `"heading": "2-4 WORDS"` and `"events": [...]`)
- `portrait`: `{"type": "portrait", "person": "Donald Trump", "name": "DONALD TRUMP", "sub": "short role line"}`.
- `versus`: `{"type": "versus", "at": "...", "left": {"person": "Elon Musk", "name": "MUSK"}, "right": {"company":
  "OpenAI", "name": "OPENAI"}}`. A side is a `person` (photo), a `company` (logo) or just a `name`.
- `logo`: `{"type": "logo", "at": "...", "company": "Nvidia", "name": "NVIDIA", "sub": "World's biggest chipmaker",
  "ticker": "NVDA"}`. Falls back to the name on a card if Commons has no logo.
- `number`: `{"type": "number", "at": "...", "value": "$4.2T", "label": "NVIDIA'S VALUE", "sub": "short line"}`.
  Counts up; a leading "-" goes red, "+" green (or set `"color"`).
- `chart`: `{"type": "chart", "at": "...", "label": "TESLA SHARES", "move": "-5%", "dir": "down"}`. A price line
  that draws itself and ends on the move. Shape only, no axes; `move` is the one real figure (or a word).
- `bars`: `{"type": "bars", "at": "...", "heading": "PROFIT", "before": ["LAST YEAR", 40, "$40bn"], "after":
  ["THIS YEAR", 61, "$61bn"], "delta": "+52%", "color": "green", "events": [{"at": "<word>"}]}`. Values only set the
  heights; the third item is the real figure shown. The first event's word grows the second bar.
- `icons`: 1-3 line icons drawn on: `{"type": "icons", "at": "...", "items": [{"icon": "chip", "label": "CHIPS",
  "at": "chips"}, {"icon": "ship", "label": "EXPORTS", "at": "exports"}]}`. Icons: bank, barrel, battery, bitcoin,
  bolt, briefcase, calendar, car, cart, cash, chart_down, chart_up, chip, clock, coin, crown, down, factory, fire,
  flag, gavel, globe, gold, handshake, house, lock, magnifier, moneybag, oilrig, people, percent, person, phone,
  piggy, pill, plane, robot, rocket, scales, server, ship, skyline, tariff, up, warning (check lists them too).
- `list`: 2-4 numbered points, each on its word: `{"type": "list", "at": "...", "items": [{"text": "PRICE DROPS",
  "at": "one"}, {"text": "HOLDERS SELL", "at": "two"}]}`.
- `flow`: money moving: `{"type": "flow", "at": "...", "from": "US TAXPAYERS", "to": "INTEL", "amount": "$8.9bn",
  "from_icon": "people", "to_icon": "chip"}` (`amount` only if the story gives it).
- `quote`: a real post, exact words from the headline/summary (same rules as "Quote cards"): `{"type": "quote",
  "at": "posted", "person": "Donald Trump", "name": "Donald Trump", "handle": "@realDonaldTrump", "platform":
  "truth_social", "text": "..."}`.
- `ripple`: knock-on rings, one scene per ring: `{"type": "ripple", "at": "...", "ring": 1, "center": "OIL SHOCK",
  "labels": ["AIRLINES", "PRICES", "YOU"]}` (ring 0 = just the splash).
- `view`: `{"type": "view", "at": "Honestly", "cards": ["WHO WON", "HOW LONG IT TAKES"], "events": [{"at": "<word
  that crosses out card 1>"}, {"at": "<word that lights card 2>"}]}`.
- `fork`: `{"type": "fork", "at": "...", "left": ["QUICK DEAL", "MARKETS SHRUG"], "right": ["LONG FIGHT",
  "PRICES JUMP"], "left_color": "green", "right_color": "red", "events": [{"at": "<left word>"}, {"at": "<right word>"}]}`.
- `timeline`: `{"type": "timeline", "at": "...", "years": [2018, 2026], "label": "MUSK AT TWITTER/X", "events":
  [{"at": "...", "stamp": "OVER"}]}` (years only from the story or plain history).
- `wobble`: a nervous line for uncertainty: `{"type": "wobble", "at": "...", "label": "BORROWING COSTS"}`.
- `coins`: a fund as coins, one lifts out: `{"type": "coins", "at": "...", "label": "YOUR INDEX FUND", "color": "blue"}`.
- `key`: `{"type": "key", "at": "...", "label": "VOX HOLDS THE KEYS"}`. `house`: `{"type": "house", "label": "..."}`.
- `question`: `{"type": "question", "at": "...", "person": "Donald Trump", "lines": ["SIGN FAST?", "OR DRAG IT OUT?"]}`.
- Election only: `seats` (350-seat parliament) and `map` (draws Spain only).

**Events** (inside any scene): `{"at": "word", "stamp": "DEFEATED"}` slams a stamp on (with a shake);
`{"at": "word", "badge": "1ST PLACE", "color": "blue"}` pops a tilted badge; `{"at": "word", "label": "WHY IT
MATTERS"}` pops a line of text; `{"at": "word", "chips": ["SANTANDER", "BBVA"]}` pops name chips. Optional `y`
(410 top of the art, 1250 bottom), `dx`, `rot`. Colours are names (red, green, blue, gold, grey, white, purple,
orange, teal) or [r, g, b].

Full worked example: `previews/explainer-wlfi.json` (and `scripts/finance/b9a47d5a05b8.json`, the Spain video).

## JSON fields
Required: `id, source, headline, url, format ("newsglobe"), intro, beats, title_card, hook_type, analysis_type, shape, ending, script, visuals, yt_title, caption, description, hashtags`.
(Since 30 Nov the explainer draws only `scenes`; the photo-style fields below still describe `visuals`, and
`data`/`callouts`/`punch`/`quotes` are optional and not drawn.)
Optional but expected in most videos: `data`, `punch`. Add `quotes` whenever the source reports a big name's own words. Visual style (colours, caption look, layout) rotates automatically.
- `title_card` ≤70 chars: the payoff question the video answers, naming the person, shown from the first frame for 3 seconds.
- `callouts` 2–4 items: `at` = a word that is actually spoken (first occurrence after the previous callout),
  `big` ≤10 chars (e.g. "-$4.2tn", "4.75%"), `small` ≤24 chars.
- `visuals` 6–10 items **in the order the script mentions them**. Every picture must be obviously about this story.
  Each item is `{"q": "<search>", "type": "person" | "gov" | "entity" | "place" | "thing", "at": "<spoken word>"}`.
  `at` is the word in the narration where this picture should appear (first occurrence after the previous visual's
  word), so the image changes exactly when the subject is mentioned. Use 8–10 visuals so cuts land every 2–3 seconds.
  - `person` — a named public figure in the story: `{"q": "Donald Trump official portrait", "type": "person"}`.
    Searched on Wikimedia Commons (free licences only, credited automatically). Use full names + "official portrait".
  - `gov` — US government subjects, which have public-domain official photos: the White House, the Federal Reserve
    (`{"q": "Federal Reserve Eccles Building", "type": "gov"}`), the Treasury, the Capitol, Jerome Powell, the
    President at an event (`{"q": "Trump signing executive order", "type": "gov"}`). Use for tariffs, Fed rates,
    budgets, sanctions and anything the White House or Congress is driving.
  - `entity` — a company/brand/building in the story: `{"q": "Bank of England building", "type": "entity"}`,
    `{"q": "Nvidia headquarters", "type": "entity"}`.
  - `place` — a city or country landmark tied to the story: `{"q": "Wall Street sign New York", "type": "place"}`.
  - `thing` — concrete objects for the concepts: "bitcoin coin", "stock market chart red", "heating oil tank",
    "dollar bills stack", "house keys sold sign". Two or three words, the object itself, no adjectives like "worried".
  Named people/companies only come from Wikimedia; if nothing relevant is found the renderer uses generic finance
  images (trading screens, charts, cash), so never pad with loosely related lifestyle searches.
  Start with the story's main entity/person, then follow the narration. No generic lifestyle shots
  (smiling people, couples, families, maps, vintage photos) — they get filtered out anyway.

## Upload metadata (must read like a person wrote it)
- `yt_title` ≤60 chars. Specific and punchy: name the thing and the number or consequence. Make it scroll-stopping: a famous name, a shock number or a sharp tension ("Jensen Huang just made Nvidia fans nervous"), but never promise something the story does not deliver.
  Good: "Heating oil is up 59% and it's hitting everyone". "Trump Media's $1bn debt problem, explained".
  Bad: generic clickbait ("You won't believe this!"), all caps, emoji spam, or just the headline copied.
- `caption` ≤150 chars, no hashtags. Used as the TikTok caption. One line in the persona's voice. Open it with the
  plain words a viewer would type into TikTok search (the country/person + the event, e.g. "Iran just shut the whole
  country down"), because TikTok search brought our biggest TikTok (11 Dec). No wordplay in the first 6 words.
- `description` 2–3 short lines for YouTube, written casually like the channel owner typed it.
  Vary the phrasing every time. A line of context, then the "so what" or a question for the comments.
  Banned AI tells: "In this video", "dive into", "delve", "let's explore", "unpack", "game-changer",
  "buckle up", "navigate", "landscape", "in today's world", em dashes, and lists. No hashtags (added automatically).
  Example: "Heating oil's up 59% on last year and some families in Maine are already asking for help.\n
  Energy costs don't stay in the boiler, they end up in your shopping. Would you cut back or ride it out?"
  Don't add a source credit or "not financial advice": post.py appends both to every YouTube description.
- `hashtags` 6–8 tags, lowercase, no #, no spaces: the people and companies by name ("elonmusk", "nvidia"), the topic
  ("ai", "chips", "inflation"), and 1–2 popular reach tags that fit ("tech", "business", "stocks", "worldnews",
  "breakingnews"). Broad tags (#finance #news #shorts #money #stockmarket) are appended automatically, max 12 total.
  They go in the YouTube description (up to 12) and the TikTok caption, never in the YouTube title.
  **TikTok gets exactly 5**: your first 4 tags + #finance, so put the 4 most specific, searchable tags first
  (the person, the company, the topic).

## Statement opener (TikTok-only videos, Kieron 20 Nov 2026)
`python run.py plan` prints `opener=statement` when only TikTok gets this video (the 17:00 and 23:00 slots; the 07:00 TikTok was
stopped on 3 Dec; 12 and 20 are shared with YouTube). TikTok loses about half its viewers by second 2 with the question title, so these videos open on a claim:
- Add `"opener": "statement"` to the script.
- `title_card` = the boldest true claim in the story as a short statement, ≤60 chars, **no question mark**:
  "Elon Musk just called himself foolish", "Trump is buying Nvidia with your pension's money" (only if the facts say so).
  It names the famous person, like every title card. It is still the payoff the video explains.
- Sentence 1 is a statement too (never a question), and `hook_type` can be anything except `question`.
- Everything else is unchanged: face first, curiosity gap by second 4, facts only, analysis, loop ending.
- `opener=question` (YouTube or shared slots) means the usual payoff-question `title_card`, with no `opener` field needed.
  `python run.py check` enforces the statement rules.

## 40-second TikTok cut (length test, 19 Nov to 19 Dec 2026)
`python run.py plan` prints `length=40` or `length=60` on TikTok-only slots while Kieron's one-month length test runs
(see `state/finance/experiments.json` → `length_test`). Always copy it into the script as `"length": 40` or `"length": 60`,
because that tag is how the report compares the two. No `length=` printed (a slot shared with YouTube, or after
the test ends) means a normal 200–230 word video with no `length` field.
- `length=60`: a normal video, exactly as above (200–230 words, past 61s).
- `length=40`: **115–135 words** (the renderer aims for 34–46 seconds and refuses anything far outside it). Same rules
  as every video: famous name in the first words, `title_card` = payoff question, curiosity gap by second 4, facts
  only, all four analysis ingredients, hook and analysis-angle rotation, loop ending. Compress, don't skip: hook + gap
  (2 sentences), the fact (1–2), then at least half the words on the analysis (money-for-you line, one piece of
  context, the opinion), then the loop ending. Use 1–2 data cards, 1–2
  punch words, 5–7 visuals. A 40s video is never posted to YouTube (post.py drops it).

## ASMR format (STOPPED 19 Nov 2026 by Kieron; never write `"format": "asmr"` again)
`python run.py plan` prints `format=asmr` when this run is one of the planned ASMR slots (see
`state/finance/experiments.json`). Then add `"format": "asmr"` to the script and write it this way. Everything above
still applies (story choice, facts only, face-first opening, `title_card` = payoff question, hook rotation, original
take, data cards, loop ending, upload metadata). Only the delivery changes. The renderer does the rest: a soft female
close-mic voice (Ava) with a breath between sentences, a quiet rain-like bed, soft mic taps in some pauses,
slow dissolves and soft lowercase captions. Write it so it sounds natural in a woman's voice (no "as a guy..." asides).
- **Finance stories only (Kieron, 2026-11-16).** Pick a story that is about money first: markets and share prices,
  company results, deals and IPOs, rates, inflation, prices, jobs, debt, crypto, a CEO's decision moving a company.
  No art, culture, sport or world stories even if they have a money angle. If no strong finance candidate is
  available, write a standard video instead and let the next slot pick up the ASMR one.
- **140–165 words** (not 200–230). The voice is slower and pauses after every sentence, so this still runs ~65–75s.
- **Calm, close, unhurried.** Like telling one friend something interesting late at night. Short sentences, one idea
  each, because every full stop becomes a pause. No exclamation marks, no shouty words ("SHOCKING", "insane").
- **Hook still lands in the first sentence**: famous name first, then the stakes, said quietly
  ("Sam Altman has a quiet problem. And it's called Anthropic.").
- **Pattern breaks come from pauses, not volume**: a two or three word sentence on its own ("In New York. Next week.").
- **Soft, concrete words** where they fit naturally (quiet, slowly, settle, hold), but no ASMR clichés: never
  "tingles", "relax", "close your eyes", "let me whisper", sleep talk, or mouth sounds. It's still a market story.
- **6–8 visuals** (pictures are held ~3–5s each, so fewer are needed); 1–2 callouts and 1 data card is plenty.
- Add `asmr` as one of the `hashtags`. Don't put "ASMR" in `yt_title` (we're testing the delivery, not the title).
