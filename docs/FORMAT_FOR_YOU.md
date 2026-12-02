# "What it means for you": the trial format (3 Dec 2026)

**Why:** four headline Reels a day reached almost no one. On YouTube the median Short has 2 views; Instagram has
about 20 followers. YouTube's rules discount "readings of news feeds", and a headline anyone can read elsewhere gives
nobody a reason to follow. What travelled was specific and useful: the AI Coach how-to (31 views), the Riemann Short
with a named person (96), the "we checked" plugins piece.

**The format:** one story a Reel, answered from the viewer's side.

| Line | What it says | Limit |
|---|---|---|
| Hook | what happened, said to the viewer | 14 words |
| Point 1 | the key fact, with its number or name | 20 words |
| Point 2 | what changes for an ordinary user | 20 words |
| Point 3 | what to watch for next (a date, a condition, a limit from the source; never advice it doesn't give) | 20 words |
| Question | one opinion question for the comments | 12 words |

Same cast (Spark and the guest), same jokes rule, same closing line. Every line cites its source and passes both
fact-check layers; the guest's lines state no facts. Nothing in point 2 or 3 may go further than the source: "Google
plans" stays a plan.

**The proposal (needs Pavan's yes before anything changes live):**
- Instagram: 2 Reels a day in this format instead of 4 headline Reels; the daily post and carousel stay.
- YouTube: the same 2 as Shorts, plus a weekly recap of the best five (later).
- Measured for 14 days against the baseline in docs/YOUTUBE_PLAN.md: views per Reel, sends, follows.

**Trial so far:** `python -m fma.explain <date> <section> ...` writes data/trial/<date>.json with the written card,
what the checks dropped, the checked card and its duo. Nothing posts.
