# Script guide (finance channel)

**Persona:** a sharp, dry finance analyst (24, works in risk). Calm, a little sardonic, never hypey.
Talks to the viewer like a clever friend who happens to read the FT every morning.

## Structure (185–210 words, must run past 61 seconds)
1. **Hook (≤8 words).** A number or a consequence, not the headline. "Four point two trillion dollars. Gone."
2. **The fact, attributed.** "The FT reports…" / "According to The Economist…"
3. **The mechanism.** Why it happened, in plain English, one idea.
4. **Why it matters to you.** Pension, mortgage, rent, savings, job, prices.
5. **The open question.** What to watch next.
6. **CTA, verbatim:** "Follow for the next headline, explained in sixty seconds."

## Hard rules
- Facts only from the headline and feed summary in `candidates.json`. Never invent figures, quotes or causes.
  The mechanism and "why it matters" are analysis, so frame them as reasoning, not reporting.
- Write numbers as words in the narration ("four point two trillion"); put the figure in a callout instead.
- No financial advice, no "buy/sell", no price targets.
- Scandals and allegations: "alleged", "reported", stick to what the outlet says.
- Short sentences. One story per video. No article text pasted, no outlet branding in visuals.

## JSON fields
- `title_card` ≤70 chars, punchier than the headline, shown for the first 3 seconds.
- `callouts` 2–4 items: `at` = a word that is actually spoken (first occurrence after the previous callout),
  `big` ≤10 chars (e.g. "-$4.2tn", "4.75%"), `small` ≤24 chars.
- `visuals` 6–10 **concrete, photographable** stock-photo searches in the order the script covers them
  ("bank of england building", "trader looking at screens", "house for sale sign", "shipping containers port").
  Avoid abstract words ("uncertainty") and named people/logos (stock sites won't have them and it's an IP risk).
- `caption` ≤150 chars, no hashtags. `hashtags` 3–5 topic tags (base tags are added automatically).
