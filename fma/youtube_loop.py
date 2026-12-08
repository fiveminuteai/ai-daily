"""YouTube's own loop (7 Dec 2026, Pavan: "find a working formula and implement youtube reel loop separately").

Until now YouTube got copies of Instagram's Reels 1 and 2, and what it taught was mixed into Instagram's lean. Here it
has its own story, its own cut of the video (site.py), its own time, and its own one-question-at-a-time learning.

The formula (docs/YOUTUBE_PLAN.md): one Short a day, the story a viewer can use, said on screen from the first frame,
no Instagram furniture. Each part we can't yet prove is a test. A test gives each day an arm, balanced within every
pair of days, and ends when both arms have MIN_ARM Shorts and one is ahead by two standard errors, or at MAX_ARM with
no clear winner (the formula's own arm is kept). Then the next test starts. The outcome is log(1 + views) in the first
daily snapshot at least AGE_H old, so an old Short has no head start over a new one.

Nothing here can stop a post: any bad state means the formula's own arms."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from datetime import date as _date, datetime
from pathlib import Path
from statistics import mean, median, variance

log = logging.getLogger(__name__)
AGE_H = 72
MIN_ARM, MAX_ARM = 10, 20
# In order; the first arm is the formula's own. "time" is India time, after the last usual Instagram Reel or before it.
TESTS = [("topic", ("useful", "top")), ("time", ("20:30", "07:45")), ("title", ("cover", "hook"))]
FORMULA = {name: arms[0] for name, arms in TESTS}
STATE = "data/learning/youtube_loop.json"

# A story the viewer uses or that touches them, against company and court news. The words were chosen after looking at
# our first 50 Shorts, so their fit there proves nothing: the "topic" test above is what decides.
USES = re.compile(r"\b(you|your|how to|switch off|turn off|opt out|settings?|permissions?|passwords?|privacy|free|"
                  r"gmail|chatgpt|gemini|siri|iphone|mac|android|windows|whatsapp|search|chrome|copilot|alexa)\b", re.I)
COMPANY = re.compile(r"\b(ipo|shares?|stock|investors?|valuation|revenue|founders?|ceo|board|su(?:e|ed|es|ing)|lawsuit|"
                     r"resigns?|probe|hearing|congress\w*|senate|export|shipments?|sales|nasdaq|affair)\b", re.I)


def usefulness(text: str) -> int:
    return min(2, len({m.lower() for m in USES.findall(text)})) - 2 * bool(COMPANY.search(text))


def pick(stories: list[tuple[int, dict]], topic: str = "useful") -> int | None:
    """The section number of the story to use. `stories` is the day's Reels, strongest first (card_stories)."""
    if not stories:
        return None
    if topic != "useful":
        return stories[0][0]
    return max(stories, key=lambda ns: usefulness(f"{ns[1]['card'].get('hook', '')} {ns[1]['card'].get('cover') or ''}"))[0]


def arm_for(day: str, test: str, arms: tuple[str, str]) -> str:
    """The day's arm: each pair of days holds one of each, in an order only the date decides."""
    n = _date.fromisoformat(day).toordinal()
    flip = int(hashlib.sha256(f"{test}:{n // 2}".encode()).hexdigest(), 16) % 2
    return arms[(n + flip) % 2]


def settings(day: str, root: Path) -> tuple[dict, str | None]:
    """(the day's choices, the test running or None)."""
    try:
        state = json.loads((root / STATE).read_text(encoding="utf-8"))
        won = {k: v for k, v in state["won"].items() if v in dict(TESTS).get(k, ())}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        won = {}
    out = {**FORMULA, **won}
    test = next(((n, a) for n, a in TESTS if n not in won), None)
    if test:
        out[test[0]] = arm_for(day, *test)
    return out, test[0] if test else None


def title(card: dict, style: str) -> str:
    return (card.get("hook") if style == "hook" else card.get("cover")) or card.get("hook") or card.get("cover") or ""


def item(post: dict, stories: list[tuple[int, dict]], site: dict, root: Path) -> dict | None:
    """The day's YouTube entry for the queue (fma/social_queue.py), or None when there is no Reel story."""
    from .social import reel_caption
    from .social_queue import slot_utc
    day = post["date"]
    chosen, test = settings(day, root)
    n = pick(stories, chosen["topic"])
    if n is None:
        return None
    # on a day when both topic arms would pick the same story, it can't tell them apart: not part of the test
    if test == "topic" and pick(stories, "useful") == pick(stories, "top"):
        test = None
    sec = dict(stories)[n]
    k = [x for x, _ in stories].index(n)
    share = f"{site['base_url']}share/{day}/"
    return {"id": f"{day}-youtube", "platform": "youtube", "kind": "short", "posting": "api",
            "note": "The day's YouTube Short: its own story, cut and time (fma/youtube_loop.py)",
            "story": n, "hook": sec["card"]["hook"], "cover": title(sec["card"], chosen["title"]),
            "text": reel_caption(sec, site, tags=True), "edited_text": None,
            "status": "approved" if site.get("auto_post_reels") else "pending", "decided_at": None, "posted_url": None,
            "media": [f"{share}youtube.mp4", f"{share}reels/{k + 1:02d}.mp4"],
            "scheduled_at": slot_utc(day, chosen["time"]), "choices": chosen, "test": test}


# ---------------------------------------------------------------- learning

def early_views(root: Path) -> dict[str, int]:
    """Each Short's views in the first snapshot at least AGE_H after it was published."""
    out: dict[str, int] = {}
    for path in sorted((root / "data/stats").glob("20*.json")):
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
            at = datetime.fromisoformat(snap["collected_at"])
            shorts = (snap.get("youtube") or {}).get("shorts") or {}
        except (OSError, ValueError, KeyError):
            continue
        for vid, v in shorts.items():
            if vid in out or not v.get("published"):
                continue
            if (at - datetime.fromisoformat(v["published"])).total_seconds() >= AGE_H * 3600:
                out[vid] = int(v.get("viewCount", 0))
    return out


def rows(root: Path) -> list[dict]:
    from .youtube import video_id
    views = early_views(root)
    out = []
    for path in sorted((root / "data/social").glob("20*.json")):
        try:
            items = json.loads(path.read_text(encoding="utf-8")).get("items", [])
        except (OSError, ValueError):
            continue
        for it in items:
            vid = video_id(it.get("youtube_url") or "")
            if it.get("platform") == "youtube" and vid in views:
                out.append({"date": path.stem, "id": vid, "views": views[vid], "test": it.get("test"),
                            "choices": it.get("choices") or {}, "own_cut": it.get("own_cut")})
    return out


def judge(name: str, arms: tuple[str, str], data: list[dict]) -> dict:
    """The test so far, with "winner" once it is decided."""
    got = {a: [math.log1p(r["views"]) for r in data if r["test"] == name and r["choices"].get(name) == a] for a in arms}
    n = {a: len(v) for a, v in got.items()}
    out = {"test": name, "n": n, "median_views": {a: round(median(map(math.expm1, v))) if v else None for a, v in got.items()}}
    if min(n.values()) < MIN_ARM:
        return out
    a, b = (got[x] for x in arms)
    gap, se = mean(a) - mean(b), math.sqrt(variance(a) / len(a) + variance(b) / len(b))
    out.update(gap=round(gap, 3), se=round(se, 3))
    if abs(gap) > 2 * se:
        out.update(winner=arms[0] if gap > 0 else arms[1], why="ahead by two standard errors")
    elif min(n.values()) >= MAX_ARM:
        out.update(winner=arms[0], why="no clear difference; the formula's own arm stays")
    return out


def update(root: Path, now: datetime, allow_changes: bool = True) -> dict:
    """Nightly: score the Shorts, settle the running test, write the state."""
    data = rows(root)
    path = root / STATE
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    won, results = dict(old.get("won") or {}), list(old.get("results") or [])
    running = None
    for name, arms in TESTS:
        if name in won:
            continue
        running = judge(name, arms, data)
        if running.get("winner") and allow_changes:
            won[name] = running["winner"]
            results.append({**running, "decided": now.isoformat(timespec="seconds")})
            running = None
            continue
        break
    last = [r["views"] for r in data][-14:]
    state = {"updated": now.isoformat(timespec="seconds"), "won": won, "running": running, "results": results,
             "shorts": len(data), "median_last_14": round(median(last)) if last else None,
             # two weeks of the new Shorts and still unseen: the trouble is the channel, not any choice tested here
             "stuck": len(last) >= 14 and median(last) < 10}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    return state
