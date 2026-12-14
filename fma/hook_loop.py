"""Hook, rehook, rehook, question (8 Dec 2026). Pavan shared the pattern on 13 Nov; it was tried by hand on one Reel and
never reached the daily writer, and on 8 Dec Pavan asked why. Until now a Reel gave its one hook and then three
jokes: the second fact came at about 12 s, and the average viewer is gone in 6.

    Spark  the hook
    guest  a joke, then the question the viewer is asking       <- opens the loop
    Spark  a short tease, then the second fact                  <- rehook 1
    guest  a joke
    Spark  a short tease, then the payoff, the fact held back   <- rehook 2 (the music stopped here until 9 Dec)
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
    ("Fine. What else?", "Stay with me.", "Save your shrug for this one."),
    ("Go on, what's the rest?", "Wait for this part.", "Eyes open for the last bit."),
    ("Okay, and then what?", "Glad you asked.", "One last thing, and then you can sigh."),
]
SHORT = ("And then?", "Wait for it.", "Last part.")    # for a Reel that is over the length cap
CUTS = 5                               # how far shorten() can go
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
    # 8 Dec 2026: Reel 4 said "He warned" / "He warned unchecked AI...": a written tease only repeated the fact's first
    # words. A tease is a whole sentence of plain words, and a question really asks.
    if any(_words(loop[k]) - PLAIN or loop[k].strip()[-1] not in ".!" for k in ("tease1", "tease2")):
        return False
    return loop["question"].strip().endswith("?") and bool(re.search(r"\b(what|what's|why|how|who|who's|when|where|which)\b",
                                                                     loop["question"], re.I))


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


def _beats(lines: list[dict]) -> list[list[dict]]:
    """The lines grouped as a fact and everything that answers it."""
    from .duo_desk import is_fact
    beats: list[list[dict]] = []
    for ln in lines:
        if is_fact(ln) or not beats:
            beats.append([])
        beats[-1].append(ln)
    return beats


# a line that opens like this leans on the one before it, so that one can't be taken out
LEANS = re.compile(r"(it|its|it's|they|their|them|he|she|his|her|this|that|these|those|but|so|and|also|still|then|now|instead|"
                   r"both|however|meanwhile|because|the \w+ (also|then))\b", re.I)


def shorten(duo: dict, cut: int) -> dict:
    """The duo cut to make room for the pattern (8 Dec 2026, Pavan: "fix the long reels so all 4 get the pattern"; a
    long story used to lose the pattern instead). Each step goes further than the last, and the hook, the payoff and
    the punchline always stay. Lines are only taken out whole, never rewritten, so every fact is still the checked one.
        1  Spark's comebacks go, a fourth fact and its joke go, and the question and teases are the shortest ones
        2  + the middle fact's joke goes
        3  + the guest's first line is only the question
        4  the middle fact goes instead, if the payoff doesn't lean on it (one rehook instead of two; both jokes stay)
        5  4, with the guest's first line only the question"""
    from .duo_desk import is_fact
    if not cut:
        return duo
    beats = [[dict(ln) for ln in b] for b in _beats(duo["lines"])]
    plain = lambda b: re.sub(r"\[S\d+\]", "", b[0]["text"]).strip()  # noqa: E731

    def drop_middle(down_to: int) -> None:
        while len(beats) > down_to:
            free = [k for k in range(1, len(beats) - 1) if not LEANS.match(plain(beats[k + 1]))]
            if not free:
                return
            del beats[max(free, key=lambda k: sum(len(ln["text"]) for ln in beats[k]))]

    for b in beats:                    # a fact, then one answer
        said = [ln for ln in b if ln.get("who") == "guest"]
        b[:] = [ln for ln in b if is_fact(ln)] + said[:1]
    drop_middle(3)
    if cut >= 4:
        drop_middle(2)
    if cut >= 2:
        for b in beats[1:-1]:
            b[:] = [ln for ln in b if is_fact(ln)]
    out = {**duo, "lines": [ln for b in beats for ln in b], "loop": dict(zip(MAX_WORDS, SHORT))}
    if cut in (3, 5):
        out["only_question"] = True
    return out


def woven(duo: dict) -> bool:
    """Whether the pattern is really in: weave() can find nothing to hang it on."""
    return len(duo["lines"]) >= 2 and weave(duo) != [dict(ln) for ln in duo["lines"]]


def weave(duo: dict) -> list[dict]:
    """The duo's lines with the loop in them. The checked lines and the jokes are untouched and in order."""
    from .duo_desk import is_fact
    lines = [dict(ln) for ln in duo["lines"]]
    second = [k for k, ln in enumerate(lines) if is_fact(ln)][1:2]
    if second and lines[second[0] - 1].get("kind") == "comeback":
        del lines[second[0] - 1]       # the question takes this comeback's place
    facts = [k for k, ln in enumerate(lines) if is_fact(ln)]
    if len(facts) < 2 or lines[facts[1] - 1].get("who") != "guest":
        return lines
    loop = duo.get("loop")
    if loop not in [dict(zip(MAX_WORDS, b)) for b in (*BANK, SHORT)] and not ok(loop, duo):     # the fixed sets are trusted
        pick = int(hashlib.md5(lines[0]["text"].encode("utf-8")).hexdigest(), 16) % len(BANK)
        loop = dict(zip(MAX_WORDS, BANK[pick]))
    gentle = bool(duo.get("sensitive"))
    joke = lines[facts[1] - 1]
    said = joke["text"].strip()
    if duo.get("only_question"):
        joke["text"] = GENTLE if gentle else loop["question"]
    elif not said.endswith("?"):
        joke["text"] = said + ("" if said[-1:] in ".!…" else ".") + " " + (GENTLE if gentle else loop["question"])
    if not gentle:
        tease = lambda key: {"who": "spark", "kind": "comeback", "text": loop[key]}  # noqa: E731
        lines.insert(facts[-1], tease("tease2"))
        if len(facts) > 2:
            lines.insert(facts[1], tease("tease1"))
    return lines
