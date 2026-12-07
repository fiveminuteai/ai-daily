"""Hook, rehook, rehook, question (8 Dec 2026). Pavan shared the pattern on 13 Nov; it was tried by hand on one Reel and
never reached the daily writer, and on 8 Dec Pavan asked why. Until now a Reel gave its one hook and then three
jokes: the second fact came at about 12 s, and the average viewer is gone in 6.

    Spark  the hook
    guest  a joke, then the question the viewer is asking       <- opens the loop
    Spark  a short tease, then the second fact                  <- rehook 1
    guest  a joke
    Spark  a short tease, then the payoff, the fact held back   <- rehook 2 (the music stops here: fma/hush.py)
    guest  the punchline
    Spark  the question to the viewer

It is woven in when the Reel is made, after every fact-check, so it can never cost a fact or a duo. The added lines state
nothing: they come from the fixed bank below, or from the model and then may only use the story's own words."""
from __future__ import annotations

import hashlib
import re

BANK = [  # (the guest's question, Spark's first tease, Spark's second tease)
    ("And why should I care?", "Oh, hold that sigh.", "Now the part to remember."),
    ("Okay, so what now?", "Don't shrug just yet.", "And here's the last piece."),
    ("Fine. What else?", "Stay with me.", "Save your sigh for this one."),
    ("Go on, what's the rest?", "Wait for this part.", "Eyes open for the last bit."),
    ("And then what?", "Glad you asked.", "One last thing, and then you can sigh."),
]
GENTLE = "And what happens now?"       # a private-life story: no teasing, only the question
MAX_WORDS = {"question": 8, "tease1": 7, "tease2": 8}
# the words a written question or tease may use besides the story's own: none of them can claim anything
PLAIN = set("""a about actually all and any are ask asked at be bit but can care come comes did do does else end ever
eyes fine for get gets glad go goes going good guess happen happens hang has have hear hello here here's hold how i i'm if
in is it it's its just know last left let listen me mean means more my no not now of oh ok okay on one open or our part
piece question ready really remember rest right same save see should shrug sigh so stay still sure tell that that's the them then
there there's they thing this to us wait want was we what what's when where which who why will with would yes yet you you'd
your""".split())

SYSTEM = "You write short linking lines for a news video. You never state a fact. You reply with one JSON object and nothing else."
TASK = """A presenter (Spark) tells a news story in three lines. {name}, a dry sidekick, reacts. Keep viewers watching by
opening a question and answering it.

{rows}

Write 3 options. Each has:
- "question": what a curious viewer asks right after line 1, at most 8 words, ending in "?". Line 2 or 3 must answer it.
- "tease1": Spark's short lead-in to line 2, at most 7 words. It points ahead and states nothing.
- "tease2": Spark's short lead-in to line 3, at most 8 words. It points ahead and states nothing.
Use only everyday words and words from the three lines. No names, no numbers, no new claims, no hype.
EXAMPLE: {{"question": "So what does that mean for me?", "tease1": "Wait for this part.", "tease2": "And here's why."}}

Reply as {{"options": [{{"question": "...", "tease1": "...", "tease2": "..."}}]}}"""


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z']+", re.sub(r"\[S\d+\]", "", text).lower().replace("’", "'")))


def ok(loop, duo: dict) -> bool:
    """A written loop is used only when it is short, names and counts nothing, and adds no word the story lacks."""
    from .duo_desk import NUMBER_WORDS, is_fact, joke_problems
    if not isinstance(loop, dict):
        return False
    story = set().union(*[_words(ln["text"]) for ln in duo["lines"] if is_fact(ln)], set())
    for key, most in MAX_WORDS.items():
        t = str(loop.get(key) or "").strip()
        if not 1 < len(t.split()) <= most or re.search(r"\d|\[S", t) or NUMBER_WORDS.search(t) or joke_problems(t):
            return False
        if re.search(r"(?<=[a-z,;] )(?!I\b|I')[A-Z]", t) or _words(t) - PLAIN - story:
            return False
    return loop["question"].strip().endswith("?")


def write(chain, duo: dict) -> dict | None:
    """The model's own question and teases for this story, or None (the bank is used)."""
    from .duo_desk import _ask, is_fact, plain
    facts = [plain(ln["text"]) for ln in duo["lines"] if is_fact(ln)]
    if len(facts) < 3 or duo.get("sensitive"):
        return None
    try:
        x = _ask(chain, SYSTEM, TASK.format(name=duo["guest"].capitalize(),
                                            rows="\n".join(f"{k + 1}. {t}" for k, t in enumerate(facts[:3]))), 0.7)
    except Exception:  # noqa: BLE001 - the bank is always there
        return None
    options = (x or {}).get("options") if isinstance(x, dict) else None
    return next(({k: str(o[k]).strip() for k in MAX_WORDS} for o in options or [] if ok(o, duo)), None)


def weave(duo: dict) -> list[dict]:
    """The duo's lines with the loop in them. The checked lines and the jokes are untouched and in order."""
    from .duo_desk import is_fact
    lines = [dict(ln) for ln in duo["lines"]]
    facts = [k for k, ln in enumerate(lines) if is_fact(ln)]
    if len(facts) < 2 or lines[facts[1] - 1].get("who") != "guest":
        return lines
    loop = duo.get("loop")
    if not ok(loop, duo):
        pick = int(hashlib.md5(lines[0]["text"].encode("utf-8")).hexdigest(), 16) % len(BANK)
        loop = dict(zip(MAX_WORDS, BANK[pick]))
    gentle = bool(duo.get("sensitive"))
    joke = lines[facts[1] - 1]
    said = joke["text"].strip()
    if not said.endswith("?"):
        joke["text"] = said + ("" if said[-1:] in ".!…" else ".") + " " + (GENTLE if gentle else loop["question"])
    if not gentle:
        tease = lambda key: {"who": "spark", "kind": "comeback", "text": loop[key]}  # noqa: E731
        lines.insert(facts[-1], tease("tease2"))
        if len(facts) > 2:
            lines.insert(facts[1], tease("tease1"))
    return lines
