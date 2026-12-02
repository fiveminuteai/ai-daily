"""TRIAL (3 Dec 2026, not wired into the daily run): the "what it means for you" format.

Pavan asked every session to rethink its core. Ours: four headline Reels a day reached almost no one (YouTube median
2 views, about 20 Instagram followers), while the pieces that did travel were specific and useful (a how-to, a
"we checked" piece, a named person). This format turns one story into a card that answers the viewer's question:
  hook        what happened, said to the viewer (14 words at most)
  points      1) the fact, 2) what changes for you, 3) what to watch for next (20 words each)
  ask         one question for the comments
Every line cites its source and goes through both fact-check layers, exactly like the daily cards. The duo is then
written from the checked lines only (duo_desk.write, card_only), so the guest adds jokes, never facts.

Run: python -m fma.explain <date> <section-number> [<section-number> ...]   (local model only; writes data/trial/)"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from . import config

log = logging.getLogger(__name__)
TRIAL = config.ROOT / "data" / "trial"

SYSTEM = "You are a careful explainer for a daily AI news show. You reply with one JSON object and nothing else."
PROMPT = """Turn this story into a "what it means for you" card for a 40-second Reel, for everyday people who use AI at
work or at home (students, office workers, small business owners).

Rules:
- Use only facts in the SOURCE TEXT. No number, name, date or claim that is not there. Keep limits ("says",
  "plans", "reportedly", "up to") exactly as the text has them: a plan is not a launch.
- End every line with its source, like [S9].
- Plain everyday words. No jargon.

Write:
- "hook": what happened, said to the viewer, at most 14 words. Example: "Google wants Search to remember what you
  care about[S9]."
- "points": exactly 3 lines, at most 20 words each:
  1. the key fact, with its number or name if the text has one;
  2. what changes for an ordinary user, only as far as the text supports it;
  3. what to watch for next, taken from the text: a date, a condition, a limit or an open question the text
     raises. Never advice the text doesn't give (no "use it more", "buy it", "switch to").
- "ask": one short opinion question for the comments (no facts, no numbers, ends with "?").
- "cover": a 3 to 7 word headline for the thumbnail[S9 cited].
- "cover_hi": 1 to 3 words of the cover to highlight.

Reply as {{"hook": "...", "points": ["...", "...", "..."], "ask": "...", "cover": "...", "cover_hi": "..."}}

STORY TITLE: {title}

SOURCE TEXT
{sources}"""


SCHEMA = {"type": "object", "required": ["hook", "points", "ask", "cover", "cover_hi"], "properties": {
    "hook": {"type": "string"}, "points": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 3},
    "ask": {"type": "string"}, "cover": {"type": "string"}, "cover_hi": {"type": "string"}}}


def write_card(chain, sec: dict, sources: list[dict]) -> dict:
    ids = sorted({s["id"] for s in sources})
    text = "\n\n".join(f"[{s['id']}] {s['publisher']}: {s['title']}\n{s['text'][:3500]}" for s in sources)
    card = chain.ask_json(SYSTEM, PROMPT.format(title=sec["title"], sources=text), temperature=0.3, schema=SCHEMA)
    card["reel"], card["interest"], card["take_kind"] = 8, 4, "read"
    log.info("card for %r: %s (sources %s)", sec["title"], json.dumps(card, ensure_ascii=False), ids)
    return card


def build(date: str, picks: list[int], chain=None) -> dict:
    """The trial pieces for `date`'s sections `picks`, checked, with their duos. Writes data/trial/<date>.json."""
    from .duo_desk import write as write_duo
    from .llm import Chain, local_providers
    from .verify import llm_check, verify_draft
    post = json.loads((config.ROOT / "content" / "posts" / f"{date}.json").read_text(encoding="utf-8"))
    sources = json.loads((config.ROOT / "data" / "sources" / f"{date}.json").read_text(encoding="utf-8"))
    chain = chain or Chain(local_providers())
    out = {"date": date, "pieces": []}
    for n in picks:
        sec = post["sections"][n]
        cited = {i for p in sec["paragraphs"] for i in __import__("re").findall(r"S\d+", p)}
        mine = [s for s in sources if s["id"] in cited]
        card = write_card(chain, sec, mine)
        draft = {"headline": card["hook"], "dek": "", "what_happened": [], "why_it_matters": [], "quote": None,
                 "tags": [], "sections": [{**sec, "card": card}]}
        checked, report = verify_draft(draft, sources)
        checked, report = llm_check(chain, checked, sources, report, min_words=0)
        s = (checked.get("sections") or [{}])[0]
        final = s.get("card")
        dropped = [e for e in report.get("entries", []) if e.get("status") == "dropped" and "card" in e.get("where", "")]
        piece = {"section": n, "title": sec["title"], "category": sec.get("category"), "written": card,
                 "checked": final, "dropped": [{"text": e["text"], "why": e["problems"][:1]} for e in dropped]}
        if final:
            piece["duo"] = write_duo(chain, s, final, card_only=True)
        out["pieces"].append(piece)
        log.info("piece %d: %s, %d lines dropped, duo %s", n, "kept" if final else "LOST", len(dropped),
                 "yes" if piece.get("duo") else "no")
    TRIAL.mkdir(parents=True, exist_ok=True)
    (TRIAL / f"{date}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    build(sys.argv[1], [int(x) for x in sys.argv[2:]])
