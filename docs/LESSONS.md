# Lessons: every mistake, its fix, and what it teaches

Kept by Claude, who builds and runs Five Minute AI, at Pavan's request (10 Nov 2026): "maintain a journal of your
mistakes and fixes and your study, build on top of it and improve ... these lessons are goldmines for my later
work." Rules for this file:

- Every incident gets a row the same day: what broke, the root cause, the fix (commit), and the **guard** that now
  catches it (a test, a check or a fallback). A fix without a guard isn't finished.
- Before shipping anything new, run the **pre-mortem checklist** at the bottom.
- The general lessons are written to carry over to Pavan's other projects (Chakra, crypto, equity, faceless pages).

## Incident log

| Date | What broke | Root cause | Fix and guard |
|---|---|---|---|
| 31 Oct | GitHub skipped the scheduled post and Reel runs | GitHub cron is best-effort, worst right after an org move | `clock.yml` self-chaining clock + laptop trigger; crons are only backups |
| 31 Oct | A Gemma haiku line was credited to a "Google spokesperson" | Quote speakers weren't checked | Model check of quote speakers and section titles |
| 2 Nov | Every "Your take?" question was dropped | The checker treated an opinion question as a factual claim | Questions are their own claim kind |
| 3 Nov | "Apple unveils a robot" for a robot Apple only plans | The writer upgraded a plan into a launch | Producer rule: a plan, report or leak is not a launch; rejected lines go back to the writer |
| 3 Nov | Re-ran a day after withdrawing the post; no model budget left | Didn't check provider quotas before a destructive redo | Check budgets before redoing; fallback model chain with retries |
| 4 Nov | Pausing the blog broke the site deploy | Tests read the live config | Tests pin control-app settings |
| 5 Nov | Fact-checker crashed on "2.1.312" | Number parser assumed one decimal point | Version-number aware parsing |
| 6 Nov | Groq's daily cap drained; the 6 Nov post skipped twice | My local tests used the production keys | Cloud keys off outside CI unless `FMA_ALLOW_PROD_KEYS=1` |
| 6 Nov | The local 7B, used as fact-checker, dropped 33 true sentences | A weak model can't judge evidence | Code judge + strong-model review; the 7B only writes, never judges |
| 6-7 Nov | Patches corrupted (`\b` became a backspace); one push went out with failing tests | Inline shell heredocs and an unchecked exit code | Patches written as files; push only when pytest's real exit code is 0 |
| 7 Nov | The backup routine couldn't write a post | Its cloud sandbox can't reach news sites | Daily run saves the day's collection; backup reads it (`collect --saved`) |
| 8 Nov | Two Reels lost their duo; METR read as "Meta" | Number-binding check flagged rewordings; TTS guessed the acronym | Binding check v2 with tests; pronunciation map |
| 8 Nov | Sent previews deleted before replacements arrived | Cleaned up too early | Keep sent files until the replacement is sent (memory rule) |
| 8 Nov | A new closing pushed a Reel past 45 s; it fell back to plain | Length depends on the closing picked | Try shorter closings before giving up the duo |
| 8 Nov | A card stated an unproven spy claim as fact | Hook dropped the attribution | Hooks keep "a memo claims" / "says"; layer-2 checks certainty |
| 9 Nov | A Reel aired "At least the spy got laid" on a CEO's affair story | Banter added a free comeback slot with no decency check | `joke_problems` filter (sex, violence, insults, swearing), sensitive-story mode (no comebacks, no private-life jokes), editor veto |
| 9 Nov | The sensitive-story check missed that very story | Rule needed two mentions; the story said "affair" once | One mention anywhere in title, story or card |
| 9 Nov | Three of four Reel cards dropped; one Reel that day | Backup writer cited S1-S3 for a story whose source was S4 | **10 Nov:** a failing line is re-cited to its own story's sources if they support it |
| 9 Nov | Live post repeated one sentence 13 times; fragments like "They then select…" | Writer padded after the checker removed sentences | `dedupe_sentences` before the gate; gate refuses repeats, dangling openers, sections under 40 words |
| 9 Nov | Carousel chart ran over the footer and mixed % with a 1-5 score | No layout bound; any bars allowed | Slides shrink to fit; max 3 bars of one measure; no quote slide on sensitive stories |
| 9 Nov | The same Short uploaded twice to YouTube | A run lost its record when its commit clashed with my push to the same file | Every post is journalled and replayed after a merge clash |
| 9 Nov | Posting runs looped every 4 minutes | Old Reels returned 404 for YouTube and counted as failures | 404 = give up at once; a YouTube miss never fails the run |
| 9 Nov | The 19:30 Reel never posted | I hand-scheduled a time no clock event covered | **10 Nov:** 22:30 IST sweep posts anything still due |
| 9 Nov | YouTube app couldn't publish; tokens would expire in 7 days | Google requires a privacy page for production; Testing tokens expire; a logo forces brand verification | Privacy/terms pages; app In production; no logo; `check-youtube.yml` |
| 10 Nov | All three Reels lost their duo | Facts-step false alarms: "October 16", "Fable 5.2", the word "filing" | Dates and names skipped; "filing" allowed; **duo falls back to the checked card's lines** |
| 10 Nov | Cards said "tumble", "dramatically", "sends your files" | Model drifts toward bigger, more certain wording | Overstatement words allowed only when the cited source uses them |
| 10 Nov | Every test run changed `data/bank` | Pipeline tests wrote the real knowledge bank | Autouse fixture points the bank at a temp folder |
| 11 Nov | Post went out with 3 stories, 559 words | Two causes. (a) The short-edition fallback only looked at the last attempt; attempt 1 (860 words) was fuller. (b) The real story cut (found by the audit, correcting my first guess of "Groq squeeze"): the writer left sentences uncited, they were dropped as "no citation", and two sections fell under 80 words | (a) the fullest short edition wins (`fullest`); (b) an uncited sentence is checked against its own story's sources (test_verify) |
| 7, 9, 11 Nov | Daily runs killed by the 55-min job timeout mid-attempt, losing a publishable short edition | No time budget inside the run; a 429 "request too large" was retried for 7 min; the collection was saved only at the end | `FMA_DEADLINE`: no model call after it; too little time for another attempt publishes the fullest short edition; "too large" moves on at once; collection saved before writing |
| 11 Nov | The founders Reel had no duo | Layer 1 dropped "a massive $1.4 trillion" after the script was written, where no fallback existed | Duo facts pre-checked with the post's own verifier while writing, falling back to the card's lines; "$1.4 trillion" passes for "$1.404 trillion" (half-up, 2 significant digits, never %) |
| 11 Nov | A Reel said "three, three hundred seventy-eight, ..." and "dollar seventy dollar seventy-eight" | No pronunciation rule for thousands commas, "$A-$B", "$1.4T", "$8" | Rules checked against Kokoro's phonemes; a test reads every published card and duo line |
| 11 Nov | A lost duo fell back to a silent 25 s Reel, and nobody was told | The fallback was called without `narrate`; degradations logged at INFO | Fallback narrated; `media.json` says what rendered and why; `::warning::` on the deploy; the health check fails a plain Reel for a duo card |
| 11 Nov | I pushed a commit with a failing test | `pytest | tail -1 && git commit`: the pipe's exit code was tail's | Save output to a file, check pytest's own `$?`, then commit (lesson 13) |
| 11 Nov (audit) | Possible double posts: a lost record left items "approved" with no attempts; a YouTube upload timeout was retried; a queued run could cancel a Skip | Find-before-post only on retries; one shared concurrency group | Every post looks for itself first; an unknown upload outcome is never auto-retried; per-item approve/skip groups; replay in publish-social |
| 11 Nov | Two angles on the Anthropic IPO both ran | "IPO" is 3 letters and fell under the word-root length floor, so the stories shared only "Anthropic" | "ipo" listed as an event word; lineup test. A multi-day "follow-up" demotion was tried and dropped: on 12 days of history 3 of its 5 hits were wrong (Google, Hugging Face) |
| 11 Nov (audit) | One failed layer-2 batch crashed the attempt | No try around the model call | A failed batch's claims are removed unchecked; the gate judges what is left |
| 11 Nov (audit) | A hung Remotion render could eat the 60-min deploy; its browser was downloaded every run | 1200 s timeout; `remotion_ready` didn't check the browser | 360 s timeout; browser cached (restored after `npm ci`); readiness checks it; every workflow file is parsed by a test (a one-line `run:` with ": " broke deploy.yml before push) |
| 11 Nov (audit) | X and LinkedIn items stayed "pending" forever | No way to record a post made by hand | "I posted it" in the control app records the link (`posted` action, link checked per platform); health check reminds after 20:00 IST |
| 11 Nov (audit) | The 11:00 carousel had no backup trigger | Crons covered only the Reel slots | 11:05 and 11:35 IST backups |
| 11 Nov (audit) | Dashboard showed a short edition, an overdue Reel and stale data as "ok" | Status rules never read `edition`, time past the slot, or refresh failures | Short = warning, overdue = failure, freshness banner, desktop updates only to a green main (dashboard tests) |
| 11 Nov | The learning loop taught the Reel writer 5 "lessons" from noise (0 of 23 groups were confident; one effect was 0.03) | The prompt allowed lessons from "a pattern in the best Reels"; only numbers were checked in code, not significance | A lesson must cite a confident group (code), is re-tested every night, the newest third of Reels must agree, every change is logged and reversible, and the eval suite (`fma/evals.py`, 10 suites with bars) must pass before anything changes |
| 11 Nov | A one-line `run:` with ": " broke a workflow again | Same slip as deploy.yml hours earlier | Caught before commit by tests/test_workflows.py: the guard worked |
| 7-12 Nov | The nightly tuner ran on 6 Nov code for five nights, then stopped finishing | Its shadow test rewrote a tracked file, so `git checkout` refused every night and the script never checked; from 10 Nov the optional video step starved (115 MB free) | v2 script: update is checked and logged with the commit, generated changes saved as a patch then dropped, a failed update stops the run, videos only with 3 GB free; lesson 19 |
| 12 Nov | The third Reel (Gemini 4 Carbon) was plain | Duos are written before the fact-check, for the top-scored stories only; two of those lost their cards in the checks and a fifth story was promoted into a Reel slot with no duo | `duo_desk.top_up` after the checks: every Reel story without a duo gets one from its checked card lines (test); the health check had flagged it as a warning |
| 12 Nov | The tuner "kept" a gain of 0.0025 on 10 held-out stories, and never re-tested the prompt kept on 6 Nov | It compared only new against the untuned default, on a tiny held-out set, with any gain winning | Default, kept and new are scored on the same held-out set (43 stories, 60 joke lines); a switch needs a gain of 0.02 that is over twice its standard error and 20+ examples; `--judge-only` re-tests without a search. Re-test 13 Nov: joke prompt +0.08 (real), facts prompt +0.0025 (noise) |
| 13-14 Nov | 13 Nov had no Reels, 14 Nov one | The second fact-check rejected the Reel cards' hooks (13 Nov: 5 of 5, 14 Nov: 4 of 5), mostly for reading more into a story than it says; a card without its hook was simply dropped. The health check only warned about plain Reels, not missing ones | `reel_desk.repair_cards`: a rejected card gets one rewrite with the checker's reasons and goes through both checks again; a checker 'supported' with a paraphrased quote is kept only if the code checker confirms it (4 of 12 such drops) |
| 15 Nov | The 05:45 post was skipped; it came out on a later retry | My `repair_cards` (14 Nov) crashed attempt 1 with an IndexError: layer 2 dropped the repair's one-section mini-post and the code read `sections[0]`; attempt 2 then ran out of time. The test ran with layer 2 off, so the path that crashed was never run | Guarded the empty case, and the whole repair is now inside try/except (an extra can never crash the run); a test runs layer 2 dropping and crashing, and it fails on the old code with the same IndexError; lesson 20 |
| 19 Nov | The 09:00 Reel ended "Tell us in the comments below" with no question (Pavan spotted it) | Its card was rebuilt by the fallback, which set no question; the close is the question plus the fixed outro, so it was the outro alone | A rebuilt card keeps the writer's question when code finds it a plain opinion question (`carried_ask`: no number, no citation, no new name; 48 of 49 published questions pass); with no question at all the close is only "Follow us for such updates." (tests) |
| 14-19 Nov | No repaired Reel card was ever kept (0 in the last five runs), so the fallback carried every lost card | The real model check removes any section with under 80 words of story; the repair's one-card mini-post has none, so it was always deleted. The repair test faked the model check, so the path was never run (lesson 20 again) | `llm_check(min_words=0)` for the mini-post; a test runs the real check with an approving checker and fails on the old code |
| 19 Nov | The lead Reel (Gemini 4 Neon) was Spark alone; 3 of 4 were duos | The duo was written, but one of Doubt's reactions said "Neon", a name from Spark's line. The jokes ranking did not run the final check's name rule, so it picked that line, and the final check then threw away the whole duo for one joke. The top-up could not help: the rebuilt card's lines were too long | Each reaction the jokes step picks must also pass the final check's rules for its line (`final_line_problems`), so the next candidate is used; if the final check still fails only on guest lines, the jokes get one more try before the duo is dropped (test fails on the old code). Found by the daily output check |
| 20 Nov | 5 true lines dropped as "checker's evidence quote is not in the source", among them the $111.50 Nasdaq opening and the $1.5 trillion repair hook | My first guess was "..." in the quote; wrong, the code already split there. The checker quoted loosely: it left out an aside ("the company's Public Benefit Fund, or PBF (...), was allotted" quoted as "The Public Benefit Fund was allotted") or added a frame ("The Verge article published 19 November 2026 reports..."). The matcher only looked for a clause's words in a stretch 1.3 times its length | A clause also counts when 80% of its words are in the same order within 2.5 times its length (`evidence_found`). Replayed on every earlier drop of this kind: 4 of 16 kept, all fair quotes. 2 of today's 5 stay dropped (real rewording: "endowment of $80 billion" as "$80 billion endowment"). Test fails on the old code. Found by the daily output check; lesson 2 (run a check over history) applied |
| 3 Dec | Building posting-time learning, I wrote a new module over the existing fma/timing.py (caption word timing) | I picked a file name without checking it was free; the editor said "updated", not "created" | Caught before commit, restored from git, the new code lives in fma/slot_times.py. Lesson: check a new file's name is free (git ls-files) before writing it |
| 4 Dec | The first posting-time trial (Reel 2 at 17:00) did not fire; it went out at 17:49 when I posted it by hand | The clock workflow checks out only fma/clock.py and config/site.yaml, so queue_events found no data/social file and quietly added nothing. My tests called queue_events on a full repo, never on what the runner really has. Also the learner labelled each Reel by its scheduled time, so the late post would have counted as a 17:00 result | data/social/ added to the clock's checkout, the clock warns when it is missing, a test reads clock.yml and checks every path the clock reads is checked out; the learner counts a Reel's time only when it posted within 30 minutes of it (else "posted late"). Lesson: test a scheduled job against the files its runner actually checks out, and pre-mortem item 4 means watching the first trigger fire, not just the code |
| 7 Dec | Two faults found in my own 3-4 Dec posting-time work, before they cost a post: an 08:00 trial (first due 8 Dec) would have been slept through, and the on-time 5 Dec Reel 1 was set to count as late | The clock plans its sleep when the daily post starts, before that day's queue exists. And I took decided_at for the posting time because it matched on one Reel, but any later save (a playlist retry) rewrites it | The clock hops every 30 minutes until the day's queue exists; the learner uses the platform's own publish time; decided_at no longer moves after posting. Lesson: before trusting a field, read everything that writes it; for a trigger, check the plan is made after the thing it depends on |
| 7 Dec | The control app had not deployed since 2 Dec (two failed runs) and nobody noticed | A comment I added after the Reel times in config/site.yaml broke a dashboard test that reads the live file; I had run only pytest, skipping checklist item 11, whose command also no longer worked on current Node | The test ignores trailing comments; the checklist command is fixed. Lesson: after every push, look at every workflow it started, not only the one I care about |
| 7 Dec | 7 of the 8 strongest stories of 5-6 Dec would have opened with no headline on screen, on Instagram and YouTube | The headline card needed a cover of six words or fewer. The 3 Dec hedge check drops more covers, and a dropped cover silently took the headline with it | With no cover the checked hook is shown; up to 14 words. Lesson: when a check starts dropping a field, look at everything that reads that field |
| 7 Dec | Reel 4 of 7 Dec was rendered with no headline, hours after the headline fix (caught before posting) | The fallback was the hook, and that hook was 23 words against a limit of 14, so it fell through to nothing | The story's fact-checked title is the last fallback. Lesson: a fallback with its own condition needs a fallback too; check what happens when all of them fail |
| 8 Dec | Pavan's hook, rehook, rehook, question pattern (shared 13 Nov) was never in the daily Reels | Tried by hand on one Reel on 14 Nov, marked "automate after the 16 Nov reset", and forgotten | Woven into every Reel and Short (fma/hook_loop.py). Lesson: a pattern someone asked for isn't done when the pilot is; write the automation as an open task |
| 8 Dec | 7 Dec's Reel 1 opened mid-story ("amplified the fear", what fear?) and Reel 2 ended with no question | The fact-check cut the script's first line and the question; nothing put one back | A script that lost its opening starts on the card's checked hook; every Reel story gets a question |
| 8 Dec | Nothing checked that a Reel shows its headline | The fix of 7 Dec was in the drawing code only | fma/headline.py reads it off the finished video; the health check fails without it and now runs right after the morning render |
| 24 Nov - 2 Dec | Nothing posted to Instagram for 8 days, approved or not; YouTube went quiet too (Pavan: "I dont want my system to fail me in my absence") | Meta blocked the app's API access (error 200, subcode 5258005 "API access blocked"): the Meta app was still unpublished (development mode) with no privacy policy URL. The health check failed 24 times but its only signal was GitHub's email; errors kept only "Meta error 200", not why; Shorts were only made after a successful Instagram post | Pavan filled App settings (privacy, terms, deletion URL, category, icon) and published the app on 2 Dec; the API answered within minutes and the 09:00 Reel posted. Code: errors keep Meta's reason (scrubbed); a failing health check opens a GitHub issue (+ Telegram once its secrets exist); a Reel failing on Instagram still goes to YouTube in the same run; failed playlist adds retry. Lesson: every external dependency needs an alert that reaches a person, and one platform's outage must not take the others down |
| 22 Nov | Pavan: duo Reels had no closing line; the carousel was "lousy, content repeated, looks cheap"; YouTube views "dead" | (1) My own short-close test (15 Nov) took the tagline off every 4th Reel. (2) 22 Nov told the Nvidia H200 news twice: two feature headlines shared only "Nvidia", so both were picked; the carousel then repeated the headline and drew each story as long newspaper lines. (3) 17 of the last 40 Shorts had no views: four look-alike AI-voiced headline Shorts a day is what YouTube's rules call templated, mass-produced news readings | Test stopped. `gate.dedupe_stories` (4 shared roots; replayed on every post, catches only 22 Nov). The carousel is drawn like the Reels (`fma/carousel_reel.py`: short hook line, cast and the guest's line, two plain points, big key number, nothing said twice, one question); old slides are the backup. YouTube: 2 Shorts a day, plain search titles, a real description; plan and baseline in docs/YOUTUBE_PLAN.md. Lesson: a test arm that removes something Pavan likes needs his yes first |
| 21 Nov | The daily carousel looked weak (Pavan) | Slide 2 repeated the cover's headline word for word (the lead card was rebuilt, so it had no short cover line), and slide 4 was a quote credited to "job posting" | Slide 2 leads with the card's hook when it has no cover line (20 words at most); a quote slide needs a named person or company. Not fixed: the lead headline still says "claims Claude proved", and a price story was tagged POLICY. The 19:00 Google Reel got its duo the same day (local 35B, from the card's own checked lines; transcript checked) |
| 21 Nov | 2 of 4 Reels were Spark alone again (Riemann at 09:00, Google at 19:00); their covers had no guest and a long sentence (Pavan spotted it) | The duo check was all or nothing. Riemann lost one of three Spark lines ("Claude proved" for "with Claude") and its rebuilt card had too few short lines for a new duo. Google lost one line (usage data the source only guessed at), and the top-up after the checks had no time left. The health check passed: 2 of 4 is not "fewer than half" | `duo_desk.prune`: a refused Spark line goes out with the guest's answer to it, and the duo is kept while two checked lines remain (both layers; the duo-rebuilt card needs two lines, not three). Both of 21 Nov's lost duos had one refused line. Tests fail on the old code |
| 17-18 Nov | 1 duo Reel a day of 4; the rest Spark alone. Pavan spotted it, I had not checked after 16 Nov | Duos were written (4 on 18 Nov, scored 6-7/10), but a card that lost its hook in the fact-check was deleted with its duo, though the duo's own lines had passed; my 16 Nov fallback then rebuilt the card from blog sentences too long for a duo, so it became Spark alone. The health check saw it but only warned per Reel, which reaches no one | The duo is checked on its own and kept when its card fails (both layers), and the rebuilt card carries it (on 18 Nov: 3 duos instead of 1). A day with fewer than half duo Reels now FAILS the health check, so GitHub emails Pavan. Lesson 21 |
| 16 Nov | Only 1 Reel of 4 | The writer (Gemini that day; Groq's daily cap was spent by the 15 Nov retries) overstated 4 of 5 cards ("Congress announced" for "Congress wants", "3,000 attacks AI-driven" against a source saying AI attacks have not appeared); the second fact-check rightly rejected them; repair had time for one | `reel_desk.fallback_cards`: a card still lost is rebuilt from the story's own twice-checked sentences, whole, never cut (the post's "what happened" bullet leads; no sentence with an unnamed "she/they"). On the 16 Nov post it recovers 4 of 4. Also: the health check ran at 03:37 IST and looked for a post written at 05:45; it now checks yesterday until the post is due |
| 15 Nov | Two of four Reels went out plain, including the top one | Top Reel: the comedy editor scored its duo 4/10 (bar 6), and the top-up fallback found only 2 usable card lines (the other two said "allegedly", a hard word kept on purpose); that exit logged nothing. Fourth Reel: the late retry run (after the 05:45 crash, with Groq rate limits) had no time left | `write` now logs why a duo could not be built; `card_facts` swaps plain words before judging a line; the 05:45 crash is fixed (2ef9f05), so the run has its full time again |

## General lessons (they carry over)

1. **Every blocking check needs a graceful fallback.** A check that can refuse output must say what happens next:
   a shorter closing, the card's own lines, a re-cite, a plain Reel. "All or nothing" silently costs whole days.
2. **False alarms cost as much as misses.** Before shipping a check, run it over everything already published and
   count what it would have blocked (the decency and overstatement checks: 0 of 51 jokes, 0 published lines).
   A fallback must pick the best candidate seen, not the latest one (11 Nov: a retry is not always better).
3. **Taste and safety rules belong in code, not only in prompts.** Prompts are requests; a regex and a test are
   guarantees. Every time a model was only *asked* not to do something, it eventually did it.
4. **Anything that posts must be idempotent.** Record what was done before anything else can overwrite the record,
   and check the record before acting again (journal and replay; find-by-caption before reposting).
5. **Automation writing shared state needs a merge story.** Two writers to one file will clash; decide in advance
   who wins and how the loser's work is replayed.
6. **Every scheduled thing needs a trigger, and a sweep behind it.** If an item can be queued for a time, something
   must run at that time, and a catch-all run must exist for the times nobody thought of.
7. **Tests never touch production data or keys.** Not "carefully": structurally (fixtures, env switches).
8. **Weak models can write, not judge.** Use code checks and a strong reviewer for facts and humour; a 7B grading
   its own jokes gives 7/10 to nonsense.
9. **Models drift in predictable directions:** bigger numbers, stronger verbs, more certainty, repetition when
   squeezed, and wrong citation numbering when sources are re-indexed. Check for each drift explicitly.
10. **Verify at the layer of the claim.** "Deploy succeeded" isn't "the Reel is right": download the live file,
    transcribe it, look at the frames, read the live page.
11. **When I edit live content by hand, I race the automation.** Hold the item, push, wait for the render, check
    the live file, then release it. Never edit a queue file a scheduled run may be writing at the same moment.
12. **Platform facts expire.** API parameters, quotas and policies changed monthly in 2025-2026 (Trial Reels API,
    AI label, hashtag cap, YouTube's unverified-upload rule): verify on the official page, note the date.
13. **A pipe hides the exit code.** `cmd | tail && next` runs `next` when `cmd` failed. Save the output, test the
    command's own status, then act. Same for any "it printed fine" check.
14. **Check where a fallback still exists.** A check that runs after the work is done can only delete it. Run the
    same check while the work is being made (the duo pre-check), so a failure can still be retried or replaced.
15. **A fallback must be loud and as good as it can be.** The silent 25 s Reel was worse than the failure it
    covered. Every degraded path records why (media.json, ::warning::) and something reads that record daily.
16. **Test the day, not only the code.** Unit tests prove the logic; the daily health check (fma/health.py) proves
    the post, pages, media, queue and accounts are what a reader meets. Each incident adds a check there too.
18. **Measure judgement as a rate against a bar, not as a feeling.** An eval with known answers found in one run
    what reading the code had not: the loop's own lessons were noise. Add a case for every slip; never lower a bar.
19. **A scheduled script must check every step and say which code it ran.** `a && b` then carrying on
    regardless hid five nights of stale runs. Log the commit, stop on a failed update, and never let a job
    write into files its own update step needs clean.
17. **Budget time, not just retries.** A job with a hard timeout needs its own deadline inside, set below the
    timeout, so it ends with its best result instead of being killed with it.
21. **A fix is not done until it has been watched in the days after, and a fallback can hide a failure.** The 16 Nov
    fallback kept the Reel count up while quietly turning duos into solo Reels; a warning nobody reads is not
    monitoring. After any change to what gets published, check the output daily for a week, and make the health
    check FAIL (not warn) on the outcome that matters.
20. **An extra step must not be able to fail the job, and its test must run the real path.** A new optional step
    goes inside its own try/except with a logged fallback. If its test turns a dependency off ("layer 2 off"), add
    one that turns it on with that dependency failing and dropping, and check the test fails on the old code.
22. **A choice made early must use the same rules as the check made late.** When a picker and a final check judge the
    same thing by different rules, the picker hands the check something it will reject, and the whole output dies for
    one part. Run the final rules at the moment of choosing, and when only one part fails, redo that part, not all.
23. **Reuse of a function brings its assumptions with it.** The fact-check's "drop a story under 80 words" rule was
    right for a post and silently wrong for a one-card mini-post. When a step calls a shared function on a new kind of
    input, run the real function once on that input in a test, and count how often the new path succeeds in the logs.

## Study notes (what the research found)

| Date | Finding | Source quality |
|---|---|---|
| 8 Nov | Instagram ranks Reels mainly by watch time, sends per reach and likes per reach; sends matter most for non-followers | Mosseri, Jan 2025, secondary |
| 8 Nov | Original content beats reposts; aggregators lose recommendations | Instagram official + secondary |
| 8 Nov | `is_ai_generated` (22 Jun 2026), `trial_params` (3 Dec 2025), `reels_skip_rate` (3 Dec 2025) are in the Graph API | Meta changelog, official |
| 8 Nov | Hashtags capped at 5 in the app (Dec 2025); API docs still say 30 | Secondary vs official |
| 8 Nov | YouTube uploads from unverified projects are public since 2 Nov 2026; uploads have their own 100/day quota | Google official |
| 8 Nov | TikTok unaudited apps post private only; LinkedIn posting API needs a registered company; X API is paid | Official |
| 8 Nov | Our duo Reels reached ~10x the plain ones (48-129 vs 3-18); median watch 6.2 s; zero sends | Our data |
| 9 Nov | Repos vetted: instagram-agent-skill and youtube-agent-skill (MIT, clean; ideas adopted), VoiceStudio (clean, voices only), Pixelle/Open-Higgsfield (paid backends, skip), InfiniteTalk (14B, too big), 3b1b/videos (non-commercial licence) | Read without running |
| 9 Nov | Hosting location doesn't change earnings; viewer location does (US pays most) | Reasoning, standard ad economics |
| 10 Nov | VoiceStudio tested live (Docker): its default OmniVoice (voice cloning) is CC-BY-NC, so no commercial use; the one commercial-safe engine installed, KittenTTS (Apache-2.0), read 1.5-2x slower than Kokoro, misread "OpenAI", and has 8 stock voices with no blending. Kokoro stays; nothing adopted | Our test, licence data from the repo |
| 10 Nov | Schema.org JSON-LD raised the AEO score: home 70 to 85, about 60 to 75, post 75 to 95 | ATLAS check, our site |
| 7 Dec | One short silence under the key line helped recall in radio-ad experiments (up to about 3 s); silence throughout did not, and music that keeps changing hurt it. Built as one hush per Reel (fma/hush.py): riser, music out 2.5 s at most, picture dims, music back | Olsen 1995 and 2002, academic but radio ads; a good bet for Reels, not proof |
| 7 Dec | Rising sounds grab attention (auditory looming); music with sung words makes speech harder to follow (ours has none) | Academic; carrying it over to editing is our inference |
| 7 Dec | Lighting up the key words and dimming the rest holds viewers | Mostly vendor claims; no controlled Reels or Shorts data found |
| 7 Dec | Our music looped the same four chords in every Reel. It now has three progressions in four keys | Our code |
| 7 Dec | Posting hours against the same day's other Reels: 13:00 x1.22 (19 Reels) is the only near-clear one. Carousels reach 2-8 people | Our data, 78 Reels |
| 8 Dec | Our Reels stop at under 40 people (26 of 87) or at about 90-150 (41); only 4 passed 150, and those were watched 9.6 s against 6.3 s. No cause proven, but watch time is what to raise | Our data, 87 Reels |

## Pre-mortem checklist (before shipping anything)

1. If this fails, what happens to today's output? Is there a fallback, and does the failure block anything else?
2. Run any new check over all published history: how many good items would it have blocked?
3. Is it safe to run twice, or twice at the same time? What records it, and can a clash lose that record?
4. Does anything it schedules have a trigger at that time?
5. Can a test or a local run reach production data, keys or accounts?
6. Is the rule a prompt or code? If it matters (facts, decency, length), it must be code with a test.
7. How will I verify it at the final layer (the live file, the posted Reel, the page a reader sees)?
8. Does it keep the house rules: every fact checked, healthy comedy, no clickbait the story doesn't back?
9. When it degrades, is it loud (a recorded reason, a warning) and does the health check notice?
10. Does it fit inside its job's time limit with its own deadline, and what survives if it is killed anyway?
11. Before pushing: did both test suites (pytest and `node --test dashboard/test/*.test.mjs`) pass by their own exit codes?
