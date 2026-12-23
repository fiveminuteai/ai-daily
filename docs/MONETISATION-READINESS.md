# Monetisation readiness: Five Minute AI (kept current by the FMA session; first written 22 Dec 2026)

Pavan, 22 Dec 2026: "take full ownership, going forward do your own research to keep the channel active and ready to be
monetized." This note tracks where the channels stand against each platform's bar, what keeps them safe, and what's next.
Thresholds come from third-party summaries where the platforms' own pages didn't show numbers, so check them in YouTube
Studio > Earn and Instagram Professional Dashboard > Monetisation before relying on them.

## Where we are (data/stats, 22 Dec 2026)
| | Now | Growth | Bar to earn |
|---|---|---|---|
| YouTube subscribers | 7 | ~1 a week since 22 Nov | 500 (fan funding) / 1,000 (ads) |
| YouTube Shorts views | single digits per Short; 678 channel views ever | | 3M (fan funding) / 10M (ads) public Shorts views in 90 days. Ads bar stricter for new members from 1 Feb 2027 |
| Instagram followers | 17 (175 posts) | ~1 a week | Gifts: 500 followers, 18+. Subscriptions: 10,000 |

**Verdict:** the channels follow the rules but are nowhere near any threshold. Reach is the gap, not policy. At this
rate neither platform pays within a year, so growth work comes first. Keeping the channels policy-clean is what makes
that growth count once it arrives.

## Safety: what YouTube's reviewers look at (CHANNEL-SAFETY-RULES.md), and our state
| Risk | State | Done / next |
|---|---|---|
| Same background music across videos | **Fixed 22 Dec (ef8f629)**: each Reel from 23 Dec gets its own palette (key rotates by date and slot, plus form, arpeggio and tone) | **Checked 23 Dec**: each Reel's sound was matched against every composed track. Reels 1 and 3 hold different tracks (each matched its own palette, 0.067 and 0.059 against at most 0.041 for any other track), and neither is the music the same slot had on 22 Dec. **24 Dec**: a screened ACE-Step 1.5 library (MIT, commercial use allowed) is wired in (fma/music_library.py) for the laptop render only; GitHub's live render keeps the synth. Used once 8+ tracks pass; 2 of 3 so far |
| Same story on more than one day | **Fixed 22 Dec (ef8f629)**: code flags, editor confirms, repeat dropped | **23 Dec**: 2 dropped. One was right (a second Opus 5.6 launch story). One was wrong: ChatGPT for Financial Services was dropped as a repeat of ChatGPT video chat, so the editor rule now says another product from the same company is new. One follow-up slipped through: a Hacker News thread on Opus 5.6 guardrails, title too short for the check. Check 24-25 Dec |
| Same layout and opening every day (all "Doubt" duo, same caption pattern) | Open | Next: rotate the opening shot and caption shape by date, as the music does; ask Pavan before changing the cast |
| AI labels | On for Instagram and YouTube | Keep |
| Sources in description (facts page) | Post links on the site; Short descriptions | Check every Short description carries its source links |
| Hundred Roots logo | Not used at the start | Keep (end sting only, if ever) |
| Hosting on GitHub (sister repo blocked 21 Dec) | Plan: Projects/AI/FMA-MOVE-OFF-GITHUB.md | Test copy live at fma-shadow.pages.dev. Laptop shadow week runs daily from 23 Dec (task FMA-Shadow-Day, posts nothing). The posting Worker is built but not deployed. DNS and live posting wait for Pavan |

## Routine (this session, daily while the app is open)
- Check the day's Reels: music and voice records, health check, and whether any story repeats.
- Weekly: followers, views and saves from data/stats, against this table. Update "Where we are".
- Monthly: re-read YouTube and Meta monetisation and spam pages, and record any changes here with the date.

## Sources (read 22 Dec 2026)
- https://support.google.com/youtube/answer/72851 (YouTube Partner Program eligibility)
- https://www.tubefilter.com/2026/08/10/youtube-partner-program-ad-eligibility-requirements-shorts/ (2027 change)
- https://www.mediapost.com/publications/article/417147/youtube-doubles-eligibility-requirements-for-creator
- https://influencermarketinghub.com/instagram-subscriptions-gifts/ (Instagram gifts and subscriptions)
- https://www.lilachbullock.com/instagram-earning-criteria-india-who-qualifies/ (India availability, unconfirmed)
