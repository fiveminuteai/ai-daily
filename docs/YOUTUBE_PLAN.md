# YouTube Shorts plan (22 Nov 2026)

Pavan: "build a strategy to push youtube views, they are dead. work on autopilot, do research and take full ownership."

## Where we start (read from the public channel page, 22 Nov 2026, 20:30 IST)

- @five_minute_ai: **4 subscribers**. Every Instagram Reel was mirrored as a Short since 8 Nov: 4 a day.
- Of the last 40 Shorts, **17 show "No views"**: the feed never showed them to anyone. Most others have 1-12.
- Best: "Levent Alpöge says Claude helped him draft a proof of the Riemann hypothesis…" (91), "How to switch off
  Google's AI Coach" (31), "Apple splits Mac permissions…" (23), "Nvidia inflated GPU prices" (23). The winners are
  specific: a named person, a how-to, a concrete number. The losers are generic headlines ("AI CEOs can't be trusted").

- **API baseline (data/stats/2026-11-22.json, read 22 Nov 22:15 IST, after the new sign-in): 42 Shorts in the
  last 28 days, 13 with zero views, median 2 views, 149 channel views, 4 subscribers.** The daily stats now record
  this every night, so the 14-day comparison reads straight from data/stats.

## What the research says (sources in the session report; YouTube's own pages first)

1. Distribution is per viewer: "viewed vs swiped away", watch time, and responses. Near-zero views means the feed is
   hardly testing the Shorts at all, not mainly a weak hook.
2. Since 1 Oct 2026 the Shorts feed favours original content. YouTube's reused/inauthentic rules name
   "readings of … news feeds" and templated, mass-produced AI content. Invented AI characters and a fixed outro are
   fine; an original angle (commentary, analysis, storytelling) is what counts. **Four look-alike AI-voiced headline
   Shorts a day fits the pattern YouTube discounts.** This is the most likely reason views are dead.
3. The AI disclosure label alone doesn't change reach. Keep it.
4. "#Shorts" in the title isn't needed; Shorts have their own search filter since 8 Jan 2026, so titles should be
   plain search phrases, key words first. Links in Shorts descriptions aren't clickable.
5. Custom Shorts thumbnails and Shorts series are Partner Program only; playlists, a first comment and stats need
   wider API permissions than our upload-only token.

## Shipped 22 Nov 2026 (fma/youtube.py, config/site.yaml)

- **2 Shorts a day, not 4** (`growth.youtube_slots: [1, 2]`, the day's two best stories). Instagram keeps all four.
- **Titles**: the Reel's short cover line as a plain phrase, no " #Shorts".
- **Descriptions**: the story's own lines, "Every claim checked against its source: fiveminuteai.net", and topic
  hashtags; no pasted Instagram lines ("link in bio", "Send this to a friend").

## Next, in order (I do these unless marked)

1. **A real take in every Short** (the biggest lever, step 2 of the research). Spark's last line before the question
   becomes the card's checked "why it matters" line, so each Short says something no feed reading does. Needs care: a
   longer script must still fit the length cap, or the Reel loses its duo. Built and tested on a trial render first.
2. ~~Numbers for decisions~~ **done 22 Nov**: Pavan re-signed in with `youtube.force-ssl`. The daily stats read
   every Short's views; each new Short joins a public topic playlist and gets its question as our first comment
   (pinning it stays a manual step in Studio: the API can't pin).
3. **A weekly long-form recap** (5-8 min, the week's best stories with the cast), linked from the Shorts as their
   related video in Studio. Linking Shorts to long-form is the funnel creators recommend; it's also original content.
4. **Measure for 14 days** (from 23 Nov): views per Short, share of Shorts with zero views, subscribers. Baseline
   above. If the two-a-day Shorts still show "No views" after a week, the cross-post itself is the problem, and we
   test YouTube-first versions (different opening frame, no Instagram-only lines in the video).

## 7 Dec 2026: YouTube gets its own loop (fma/youtube_loop.py)

**Result of the 22 Nov plan:** it did not work. 54 Shorts, median 3 views, 8 at zero, 6 subscribers. Baseline for the
new loop. For scale, vidIQ (July 2026; 367,243 channels that reached 10 Shorts in 90 days, so a flattering sample) has
a median of 1,362 views for a channel's first Short. Ours are hardly shown at all.

**Checked and ruled out:** the Shorts are public, crawlable, Shorts-eligible and open in 249 regions. No source found
shows that API uploads are held back.

**What the sources support** (official first):
- YouTube's policy page (answer/1311392): templated, mass-produced AI video and readings of news feeds lose
  monetisation; invented characters with their own narrative are allowed. It is a monetisation rule, not a reach rule.
- A reach change favouring original over re-uploaded Shorts from 1 Oct 2026 is reported by several sites; we have not
  read YouTube's own post.
- OverseerOS (Oct 2026; 18,148 Shorts, 1,221 channels): 12-48 hours between Shorts goes with more views than under 3
  hours. An association, not proof. Nothing reliable was found on length, or on news against how-to.

**Our own 50 mature Shorts:** stories a viewer can use had a median of 10 views, company and court news 2. The words
were chosen after seeing these numbers, so this is a guess to test, not a finding.

**The formula:** one Short a day, its own video (headline on screen from the first frame, YouTube's handle, no "Pinned",
which the API can't do), the most useful story. Tests, one at a time: topic (useful / strongest story), time (20:30 /
07:45), title (cover / hook). Ten Shorts an arm at least, so a test takes three weeks or more.

**If it stays stuck:** after 14 such Shorts with a median under 10 views the state says `stuck`. Then the trouble is the
channel, and the next step is a question for Pavan (a fresh channel, or a human voice).

**Waiting on Pavan:** one more sign-in, for YouTube Analytics (how long people watch, whether the Shorts feed shows us).
Public view counts of 0-10 say very little; that would say why.

## Instagram times (7 Dec 2026, 78 Reels)

Against the same day's other Reels: 13:00 x1.22 (19 Reels), 19:00 x1.13 (14), 10:00 x1.24 (3), 09:00 x0.88 (17), 16:00
x0.87 (13). Only 13:00 is anywhere near a clear result. Reels at 17:00-18:00 since 3 Dec: 13, 14, 17 and 117 views.
Set to 10:00, 13:00, 16:00, 19:00; the hour-either-way trials go on.
