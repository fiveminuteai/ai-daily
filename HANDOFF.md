# Five Minute AI: hand-over (start here)

```
python ../channel-library/lib.py before writing --channel "Five Minute AI"    # also: recording, drawing, posting
python ../channel-library/lib.py add AREA "Five Minute AI" "what went wrong" "the rule" "the check, or NONE" --for all
```
Run the first before each step of a new Reel, Short or film, and give its list to whoever writes or draws. After any mistake, run the second the same day, and add a row to `docs/LESSONS.md`.
(The shared library is on the laptop, at Projects/AI/channel-library. Its rules: START-HERE.md there.)

- This channel's learnings page (rebuilt by `lib.py pages`): `../channel-library/channels/five-minute-ai.md`; every channel
  together: `../channel-library/ALL-LEARNINGS.md` (parts 1-3 first). Add lessons with `--found pavan|check|session|viewer`.
- Pavan's orders for every channel: `../channel-lead/CHANNEL-MANDATE.md`; platform rules: `../CHANNEL-SAFETY-RULES.md`.
- This channel's own lessons: `docs/LESSONS.md` (read before any build); monetisation state: `docs/MONETISATION-READINESS.md`.
- Live checks on every Reel (29 Dec 2026): sound measured line by line (`fma/bgm.per_line`), the key object on screen
  when named (`fma/duo_reel.key_object`), the studio picture check (`fma/show.py`, a copy of the library's
  showcheck.py), and the cover look-alike guard (`fma/cover.py`). The daily health check fails on any of them.
- 31 Dec 2026 (Pavan: "don't take anything for granted"): the finished file is looked at 10 times a second
  (`fma/onscreen.py`, after every Remotion render, record key `seen`): each number Spark says must be up for 3 of
  the 5 samples after its word. WARN only until a clean week of real Reels; then set `WARN_ONLY = False`.
- Site redesign "Morning Edition" (1 Jan 2027, Pavan: "easy to access and read"): paper-and-ink look that follows the
  reader's light/dark setting (toggle still there), one ~38rem text column, no animation behind text (the hero canvas is
  gone). Home = today's headline + 30-second list + "In today's post" contents with a share button per story, then a field
  picker (tabs, remembered on the device in localStorage, plain links without JS) showing three brief cards each with Share,
  then This week. Posts get an "In this post" contents list and a share strip at the end. Masthead and field bar are one
  sticky block. The old "Night Signal" design is in git history (before this commit).
  Same day, Pavan asked for the animation back: the home page's top band is now a night-to-dawn sky (always dark)
  where each of today's stories is a star in its topic colour and the streamlines swirl around the stars; pointing at a
  story in "In today's post" lights its star. The sky has its own strip above the headline on every screen size, so
  nothing moves behind text. Phone budget: no warm-up loop, ~200 particles, 30 fps, pauses while scrolling; 6x-throttled
  check showed no long tasks.
- Site, AI by field (31 Dec 2026): a field bar under the masthead on every page (the way in on a phone), fields first on
  the home page, and each brief has its own page `/ai-in/<field>/<slug>/` with its own share card. Share buttons (phone share
  sheet, or plain links on a computer; no third-party scripts) on posts, stories, fields and briefs. Briefs that leave the
  top five move to the field's `past` list so shared links keep working; `fma.fields remove` takes them off both. The
  control app's Fields screen reads the site's `fields.json`.
- Pavan's bar for new scripts (30 Dec): `../channel-lead/STORY-REEL-STANDARD.md`. Here: Spark's line 2 is the second,
  bigger hook (lands by about 8 s, never after 16 s); the key object is on screen from the first frame; every speaker
  within 2 dB, and no thump except at a real turn.
- Finished and booked videos are never changed for a new lesson.
