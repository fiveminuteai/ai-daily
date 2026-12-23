"""The editor pass: one model call rates the day's top candidates for how interesting they are to the readers,
and that rating is blended with the importance score before the lineup is picked."""
from __future__ import annotations

import json
import logging
from datetime import date as _date, timedelta
from pathlib import Path

from .models import Story
from .rank import stems

log = logging.getLogger(__name__)

EDITOR_SYSTEM = """You are the news editor of a daily AI briefing that also runs as short Instagram Reels. You spent
fifteen years on a consumer technology desk and you know which stories people talk about at lunch and which only
specialists read. You are hard to impress: most days, most candidates are filler. You reply with one JSON object and
nothing else."""

# Anchored scale (2 Nov 2026): without anchors the editor gave a GitHub repo 6 and "chatbots are leading hikers into
# danger" 5, and a hobbyist's AI pocket watch made the post and a Reel.
# 3 Nov 2026 (Pavan): the AI giants and the companies that challenge them are what bring readers to the page.
SCALE = """THE PLAYERS: the giants are OpenAI, Anthropic, Google (Gemini, DeepMind), Meta, Microsoft, Apple, Nvidia,
xAI and Amazon; the challengers are the labs and companies taking them on (DeepSeek, Mistral, Qwen, Kimi,
Perplexity, Cursor and the like). Our readers follow this race like sport.
Score 0 to 10 with these anchors:
9-10: a giant's big move (a new frontier model, a major outage or breach, a huge lawsuit, deal, fine or leadership
      fight), a challenger beating or undercutting a giant, or AI harming or endangering many ordinary people
7-8:  a giant or challenger in a fight, a reversal, money trouble or a striking first; a giant's feature arriving
      in apps people already use; a security threat to everyday users
5-6:  a solid industry story with a clear consequence, but no giant or challenger at its centre
3-4:  product previews and reviews from small companies, hobby builds, renamings and rebrands, opinion essays,
      single-outlet rumours
0-2:  code repositories, model cards, library releases, customer case studies, papers with no plain result"""


# 22 Dec 2026: one OpenAI launch led Reel 1 on 19 and 20 Dec, and one Anthropic rule ran on 20 and 21 Dec. Their headlines
# shared one or two words, so rank.already_covered (headline words) let them through. A candidate whose title and summary
# share this much with a story we ran in the last three days is shown to the editor next to it; it is dropped only when
# the editor also calls it the same event with nothing new. Running stories with real news (a countersuit, a ruling)
# share as much, so code alone must not decide. Measured on 232 published stories: both repeats scored 0.38 and 0.50.
REPEAT_OVERLAP = 0.3
REPEAT_DAYS = 3


def covered(posts_dir: Path, today: str, days: int = REPEAT_DAYS) -> list[dict]:
    """The stories we published in the `days` before `today`: date, title and word roots of title and text."""
    out = []
    for k in range(1, days + 1):
        d = (_date.fromisoformat(today) - timedelta(days=k)).isoformat()
        try:
            post = json.loads((posts_dir / f"{d}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for s in post.get("sections", []):
            out.append({"date": d, "title": s.get("title", ""),
                        "stems": stems(s.get("title", "") + " " + " ".join(s.get("paragraphs", [])))})
    return out


def possible_repeat(st: Story, before: list[dict]) -> dict | None:
    """The earlier story this candidate most resembles, when it shares REPEAT_OVERLAP of its words with it."""
    lead = st.lead
    mine = stems(f"{lead.title} {(lead.summary or '')[:300]}")
    if len(mine) < 6:
        return None
    best = max(before, key=lambda b: len(mine & b["stems"]), default=None)
    return best if best and len(mine & best["stems"]) >= REPEAT_OVERLAP * len(mine) else None


def editor_prompt(stories: list[Story], audience: dict, repeats: dict[int, dict] | None = None) -> str:
    lines = []
    for n, st in enumerate(stories, 1):
        lead = st.lead
        blurb = " ".join((lead.summary or "").split())[:220]
        seen = (repeats or {}).get(n)
        note = f' | MAYBE COVERED ON {seen["date"]}: "{seen["title"]}"' if seen else ""
        lines.append(f"{n}. {lead.title} | {', '.join(sorted(st.publishers))[:80]} | {blurb}{note}")
    interests = "\n".join(f"- {i}" for i in audience.get("interests", []))
    return (f"READERS: {audience.get('description', '')}\nThey care most about:\n{interests}\n\n"
            "Rate each candidate story for how much these readers would want it today, as a story they would tell "
            f"a friend.\n{SCALE}\n"
            "Give near-duplicates of the same event the same score.\n"
            "A candidate marked MAYBE COVERED looks like a story we already ran. Set \"repeat\": true when it reports "
            "the same announcement or event with nothing new. A real new development is not a repeat: a reply, a "
            "countersuit, a ruling, a launch date, new numbers or new people involved. A different product, feature, model "
            "or deal from the same company is a new story, not a repeat: \"ChatGPT for banks\" is not a repeat of "
            "\"ChatGPT adds video chat\".\n"   # 23 Dec 2026: a Financial Services launch was dropped as a repeat of video chat
            'Reply as {"scores": [{"n": 1, "interest": 7, "repeat": false}]} with one entry per candidate.\n\n'
            "CANDIDATES\n" + "\n".join(lines))


def apply_editor(chain, stories: list[Story], audience: dict, top: int = 30, before: list[dict] | None = None) -> list[Story]:
    """Re-rank the top candidates by importance + interest, and drop repeats of recent stories (both code and editor
    must say so). Falls back to importance alone on any failure."""
    pool = stories[:top]
    if not pool or not audience or not chain:
        return stories
    weight = float(audience.get("editor_weight", 1.5))
    repeats = {n: r for n, st in enumerate(pool, 1) if (r := possible_repeat(st, before or []))}
    try:
        reply = chain.ask_json(EDITOR_SYSTEM, editor_prompt(pool, audience, repeats), temperature=0.2)
        rows = [x for x in reply.get("scores", []) if isinstance(x, dict) and str(x.get("n", "")).isdigit()]
        scores = {int(x["n"]): float(x["interest"]) for x in rows}
        same = {int(x["n"]) for x in rows if x.get("repeat") is True}
    except Exception as exc:  # noqa: BLE001 - the editor is an improvement, never a point of failure
        log.warning("editor pass failed, using importance only: %s", exc)
        return stories
    kept = []
    for n, st in enumerate(pool, 1):
        if n in same and n in repeats:
            log.info("dropped as a repeat of %s \"%s\": %s", repeats[n]["date"], repeats[n]["title"], st.title)
            continue
        interest = max(0.0, min(10.0, scores.get(n, 5.0)))
        st.interest = interest
        st.score = round(st.score + weight * interest / 10 * 2, 4)   # interest 10 adds up to 2 x weight
        kept.append(st)
    return sorted(kept, key=lambda s: s.score, reverse=True) + stories[top:]
