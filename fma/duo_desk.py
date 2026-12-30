"""The duo desk (5 Nov 2026): writes each Reel story as a short comedy double act. Spark, the presenter, tells the
story; a guest reacts. Pavan's notes from the samples, all built in:
- plain everyday words a 12-year-old gets on the first hear (no "allegedly", "exempt", legal or finance jargon);
- a comic angle in every Reel: setup then punchline, a pause ("beat") before the big laughs, visual gags;
- 40-45 s at most: extra lines only when the story has more worth saying;
- the sign-off: "Five Minute AI.", a guest line and Spark's last word, rotating through SIGN_OFFS (8 Nov 2026,
  Pavan: new closing lines, rotated so regular viewers don't hear the same one every time).

Honesty rules, the same as every line we publish: every fact is Spark's, with its citation, and goes through both
fact-check layers like a card line (verify.py); the guest only jokes, reacts or asks, and its lines may hold no
numbers and no names, so it can state no facts. A duo that fails any check is dropped and the story keeps its
ordinary Reel, so the desk can improve a day but never cost one."""
from __future__ import annotations

import json
import logging
import re

log = logging.getLogger(__name__)

GUESTS = ("doubt", "rex")
FX = {"beat", "confetti", "drop", "sweat"}
WORD_BUDGET = (50, 105)    # words in the story lines (the question, outro and sign-off come on top): ~40-45 s
SIGN_OFFS = [   # (the guest's line, Spark's last word, Spark's tags); the last word lands as a sticker, so keep it short
    ("Smarter than your group chat.", "Low bar.", ("beat",)),
    ("We read the news so you don't have to.", "You're welcome.", ("beat",)),
    ("Five minutes. No robots were hurt.", "So far.", ("beat", "sweat")),
    ("The future, in five minutes.", "Give or take.", ("beat",)),
    ("Shorter than your coffee break.", "Usually.", ("beat",)),
    ("Your brain's daily update.", "No restart.", ("beat",)),
]


def sign_off(pick: int = 0) -> list[tuple]:
    """The closing, with "guest" standing for the guest. Consecutive picks give different closings."""
    said, last, tags = SIGN_OFFS[pick % len(SIGN_OFFS)]
    return [("spark", "Five Minute AI.", "card"), ("guest", said, "card"), ("spark", last, "card", *tags)]


def closing_order(pick: int) -> list[int]:
    """The closing to try first, then the others shortest first: 8 Nov 2026, a longer closing put a duo 0.1 s over
    the length cap and the story lost its duo; a shorter closing would have kept it."""
    n = len(SIGN_OFFS)
    rest = sorted((i for i in range(n) if i != pick % n), key=lambda i: len(SIGN_OFFS[i][0] + SIGN_OFFS[i][1]))
    return [pick % n, *rest]


SIGN_OFF = sign_off(0)
HARD_WORDS = {"allegedly", "alleged", "exempt", "exemption", "subtle", "combustion", "litigation", "plaintiff",
              "plaintiffs", "defendant", "statutory", "moratorium", "moratoria", "jurisdiction", "pursuant",
              "aforementioned", "notwithstanding", "fiduciary", "amortise", "amortize", "ebitda", "commitments",
              "infrastructure", "leverage", "paradigm", "synergy", "operating", "revenue", "motion", "dismiss",
              "dismissal", "standing", "affirmed", "admins", "enforce", "enforcement", "regulatory", "compliance",
              "provisions", "facility", "facilities", "disable", "utilise", "utilize", "k-12",
              "proceed", "metric", "metrics", "margins", "quarterly"}   # "filing" out 10 Nov: everyday for a lawsuit
# Words people know but that read as jargon in a 40-second Reel; "sued", "court", "judge", "said no" do the same job.
# 5 Nov 2026: the first real-model run wrote "denied xAI's motion to dismiss" and "the NAACP has standing".
SWAPS = [(r"\boperating loss\b", "loss"), (r"\brevenues?\b", "sales"),
         (r"\badmins\b", "staff"), (r"\badministrators\b", "staff"), (r"\butili[sz]e\b", "use"),
         (r"\bfacilit(y|ies)\b", "site"), (r"\bquarterly\b", "this quarter's")]


def simplify(text: str) -> str:
    """Swap the jargon that has one plain, exact equivalent; anything else goes back to the writer."""
    for pat, rep in SWAPS:
        text = re.sub(pat, lambda m: rep[0].upper() + rep[1:] if m.group(0)[0].isupper() else rep, text, flags=re.I)
    return text


LIMIT_RE = re.compile(r"\b(at least|more than|over|up to|as many as|nearly|about|around|almost)\s+\$?(\d[\d,.]*)", re.I)


def ceiling_problems(lines: list[dict], source_text: str) -> list[str]:
    """A number the source gives with a limit ("at least 35") must keep it: "35 turbines" claims more than we know
    (5 Nov 2026: the writer dropped "at least" and both fact-check layers let it through)."""
    out = []
    limited = {m.group(2).rstrip(".,"): m.group(1).lower() for m in LIMIT_RE.finditer(source_text)}
    for k, ln in enumerate(lines):
        if not is_fact(ln):
            continue
        t = plain(ln.get("text", ""))
        for num, qual in limited.items():
            for m in re.finditer(r"(?<![\d,.])\$?" + re.escape(num) + r"(?![\d,])", t):
                before = t[:m.start()].lower().rstrip()
                if not re.search(r"(at least|more than|over|up to|as many as|nearly|about|around|almost)$", before):
                    out.append(f"line {k + 1}: the story says \"{qual} {num}\"; keep \"{qual}\"")
    return out


GUEST_NAMES_OK = {"Spark", "Rex", "Doubt", "AI", "I", "I'm", "I've", "I'd", "I'll", "OK", "Okay"}

# 8 Nov 2026, Pavan: the Reels lacked "banter or talk-worthy punchlines". Every guest line was a one-off quip and
# Spark never answered back. A Spark line may now be a comeback ("kind": "comeback"): a quick reply to the guest,
# with no facts, so it follows the guest's rules (no numbers, no names, no citation) and skips the fact-check.
MAX_COMEBACKS = 2
COMEBACK_WORDS = (2, 9)
# the guest's self-label, at most once a script ("I'm a box" was in four Reels in three days)
SELF_LABEL = re.compile(r"\b(i'?m|i am|i was|me,)\s+(a |an |just a |only a )?(box|fossil|dinosaur|extinct|cube)\b", re.I)


# 9 Nov 2026, Pavan: a Reel went out with Spark's comeback "At least the spy got laid", on a story about a CEO's
# affair. "I want the banter and comedy to be healthy, not mean, not violent." Two code checks on every joke line
# (the guest's and Spark's comebacks), whatever model wrote it:
# 1. INDECENT: sex and innuendo, violence, death, insults, drink and drugs, swearing. Never, on any story.
# 2. On a SENSITIVE story (someone's private life, a crime, harm to people), the jokes also stay off private life
#    entirely (PRIVATE words) and Spark makes no comebacks: the jokes tease the situation (the company, the
#    memo, the security), never the people.
INDECENT = re.compile(
    r"\b(laid|sex\w*|sexy|hook(ed)? ?up|horny|naked|nude|bed(room|ded)?|kiss\w*|make out|one night|booty|hot(tie)?s?"
    r"|seduc\w*|lover|mistress|flirt\w*|thirst\w*|steamy|spicy"
    r"|kill\w*|murder\w*|dead|die[ds]?|dying|death|shoot\w*|shot|gun\w*|bomb\w*|stab\w*|punch\w*|slap\w*|beat (him|her|them|up)"
    r"|blood\w*|weapon\w*|war|attack\w*|choke\w*|hang(ed)?|strangl\w*|burn (it|him|her|them)"
    r"|stupid|idiot\w*|dumb|moron\w*|loser\w*|ugly|fat|creep\w*|pervert\w*|slut\w*|whore\w*"
    r"|drunk|wasted|high|stoned|drugs?|cocaine|weed"
    r"|damn|hell|crap|sh[i!1]t\w*|f[u*]ck\w*|bastard\w*|bitch\w*|ass(hole)?s?|wtf|omg)\b", re.I)
PRIVATE = re.compile(
    r"\b(affair\w*|cheat\w*|unfaithful|romanc\w*|romantic|love\w*|dat(e|ing|ed)|relationship\w*|partner\w*|wife|wives"
    r"|husband\w*|marri\w*|divorc\w*|girlfriend\w*|boyfriend\w*|family|families|kids|children|son|daughter|heart\w*"
    r"|crush\w*|ex|honey|baby|darling)\b", re.I)
SENSITIVE_STORY = re.compile(
    r"\b(affair|unfaithful|infidelity|sexual\w*|harass\w*|assault\w*|abus\w*|rape\w*|suicid\w*|self-harm|died|dies|"
    r"death|killed|murder\w*|shooting|terror\w*|arrest\w*|charged with|indict\w*|convicted|lawsuit over (a )?death|"
    r"child (safety|abuse)|minors?|overdose|addiction|divorce|family tragedy)\b", re.I)


def joke_problems(text: str, sensitive: bool = False) -> list[str]:
    """What makes a joke line not decent enough to air. Empty means it is fine."""
    out = []
    bad = sorted({m.group(0).lower() for m in INDECENT.finditer(text or "")})
    if bad:
        out.append(f"not decent ({', '.join(bad)}): keep the comedy kind, never sexual, violent or mean")
    if sensitive:
        priv = sorted({m.group(0).lower() for m in PRIVATE.finditer(text or "")})
        if priv:
            out.append(f"jokes about private life ({', '.join(priv)}): tease the situation, never the people")
    return out


# 8 Dec 2026: a Reel and a Short joked about a school-shooting lawsuit ("surprise fireworks"). The word list above
# catches bad words, not a bad joke, and every Reel is a comedy duo, so a story about people killed, abused or badly
# hurt gets no Reel at all (story_reel.card_stories). It stays in the post, told straight.
GRAVE_STORY = re.compile(
    r"\b(shooter\w*|gunm[ae]n|(school|mass|fatal|deadly) (shooting|attack)s?|shootings?|massacres?|murder\w*|homicides?|killed|"
    r"killings?|suicid\w*|self-harm\w*|overdos\w*|died|dies|deaths?|fatal\w*|rape[ds]?|rapists?|sexual\w*|molest\w*|"
    r"child (porn\w*|(sexual )?abuse)|csam|deepfake nudes?|terroris\w*|genocide|stabb\w*|kidnap\w*|traffick\w*|"
    r"domestic violence|funerals?|grieving|bereaved)\b", re.I)


def is_grave(section: dict) -> bool:
    """A story no one should joke about. The whole story counts: a card can leave the worst part out."""
    card = section.get("card") or {}
    return bool(GRAVE_STORY.search(" ".join([
        section.get("title", ""), *section.get("paragraphs", []), *[str(card.get(k) or "") for k in ("hook", "cover", "take", "ask")],
        *(card.get("points") or []), *[ln.get("text", "") for ln in (card.get("duo") or {}).get("lines", [])]])))


def is_sensitive(section: dict) -> bool:
    """A story about someone's private life, a crime or harm to people: one mention anywhere in the title, the
    story or its card is enough (9 Nov 2026: the affair story said "affair" once, and a two-mention rule missed it)."""
    card = section.get("card") or {}
    text = " ".join([section.get("title", ""), *section.get("paragraphs", []), card.get("hook") or "",
                     *(card.get("points") or [])])
    return bool(SENSITIVE_STORY.search(text))


def pacing(card: dict) -> dict:
    """The Reel's pace, estimated from syllables at each voice's rate (fma/manual.py, within about a second of the
    real renders): the hook line, the longest line, and the whole Reel with its question, outro and closing.
    Targets (docs/growth-strategy.md, Pacing): hook at most 4 s, no line over 5 s, the Reel 32-38 s."""
    from .manual import RATE, _syllables, duo_seconds
    from .voice import spoken
    duo = card.get("duo") or {}
    guest = duo.get("guest", "doubt")
    secs = [_syllables(spoken(plain(ln.get("text", "")))) / RATE.get("spark" if ln.get("who") == "spark" else guest, 4.8)
            for ln in duo.get("lines", [])]
    return {"hook_s": round(secs[0], 1) if secs else None, "longest_s": round(max(secs), 1) if secs else None,
            "total_s": round(duo_seconds(card), 1) if secs else None}


PACE = {"hook_s": 4.0, "longest_s": 5.0, "total_s": 38.0}


def pacing_problems(card: dict) -> list[str]:
    p = pacing(card)
    return [f"{k.replace('_s', '')} {p[k]} s, over the {lim:g} s target" for k, lim in PACE.items()
            if p[k] is not None and p[k] > lim]


def is_fact(ln: dict) -> bool:
    """A line that states facts: Spark's, unless it is a comeback. Only these are fact-checked."""
    return ln.get("who") == "spark" and ln.get("kind") != "comeback"


MIN_KEPT_FACTS = 2


# The last resort (3 Dec 2026, Pavan: "no reel should be spark only going forward, fix it permanently"). On 2 Dec the
# Muse Charm Reel went out as Spark alone: the facts step dropped an "up to", the check rightly refused that line, and
# with only two checked lines left no duo could be written. Now a card that still has no duo after every model step
# gets one built here, in code: Spark says the card's own checked lines (they passed both fact-check layers) and the
# guest answers with stock reactions from this fixed bank. Each is a reaction, not a fact: no names, numbers or
# claims, clean and gentle (they suit a private-life story too), and they pass every rule in problems().
STOCK = {
    "doubt": ["Fascinating. I'll pretend I understood that.", "Great. Another thing to worry about.",
              "I'm a box. I've seen this before.", "Wake me when it does my laundry.",
              "Interesting. Mildly. Very mildly.", "Sure. And I'm a sports car.",
              "Bold move. Let's see if it lasts.", "I have questions. Mostly groans.",
              "Noted. Filed under maybe.", "So, the usual chaos. Lovely."],
    "rex": ["Back in my day, we just roared.", "I've seen volcanoes with better plans.",
            "Even fossils are impressed. Slightly.", "That's new. And I'm very old.",
            "Big news. Bigger than my tiny arms.", "I'll add it to my extinct list.",
            "Fine. I'll allow it.", "Bold. Like a comet. Hmm.", "Noted. Roar.", "Well. Times have changed."],
}


def stock_duo(card: dict, guest: str = "doubt", seed: str = "") -> dict | None:
    """A duo made in code from the card's checked lines and stock reactions (see STOCK). None only when the card has
    fewer than two checked lines to say, which a Reel card never has (its hook and at least one point)."""
    import hashlib
    facts = [x for x in [card.get("hook"), *(card.get("points") or [])] if x][:4]
    if len(facts) < MIN_KEPT_FACTS:
        return None
    bank = STOCK.get(guest) or STOCK["doubt"]
    start = int(hashlib.md5((seed or facts[0]).encode("utf-8")).hexdigest(), 16) % len(bank)
    for shift in range(len(bank)):
        said = [bank[(start + shift + k) % len(bank)] for k in range(len(facts))]
        lines = []
        for k, (f, r) in enumerate(zip(facts, said)):
            lines += [{"who": "spark", "text": f}, {"who": "guest", "text": r, **({"fx": ["beat"]} if k == len(facts) - 1 else {})}]
        duo = {"guest": guest, "lines": lines, "stock": True, "laughs": 0, "laughs_why": "stock reactions (last resort)"}
        # 13 Dec 2026: Reel 1 went out as Spark alone because its checked lines said "revenue", a hard word. Plain
        # words are a rule for the writer; the last resort says the checked lines as they are.
        left = [p for p in problems(duo) if not re.fullmatch(r"\d+ (?:lines|words); write \d+ to \d+", p)
                and not re.match(r"line \d+: hard words ", p)]
        if not left:
            return duo
    return None


def prune(duo: dict | None, bad) -> dict | None:
    """The duo without the Spark lines in `bad` (lines the fact-check refused), each taken out together with the
    guest's answer and any comeback that follow it, so every joke left still answers the line before it.
    21 Nov 2026: the check was all or nothing. One overreaching Spark line (of three) threw the whole double act
    away, and the Reel went out as Spark alone (2 of 4 on 21 Nov). Kept when at least two checked Spark lines and
    their answers remain and the rest still passes every rule of problems() except the writer's minimum length."""
    if not duo:
        return None
    bad = set(bad)
    lines, skipping = [], False
    for ln in duo.get("lines") or []:
        if is_fact(ln):
            skipping = ln.get("text") in bad
        if not skipping:
            lines.append(ln)
    if len(lines) == len(duo.get("lines") or []):
        return duo
    if sum(1 for ln in lines if is_fact(ln)) < MIN_KEPT_FACTS or not any(ln.get("who") == "guest" for ln in lines):
        return None
    out = {**duo, "lines": lines}
    if not lines or lines[0] != duo["lines"][0]:
        out["lost_hook"] = True        # 8 Dec 2026: the opening went, so the Reel opens on the card's hook (script)
    # pruning only shortens, so the writer's minimum length (lines and words) is the one rule it may break
    left = [p for p in problems(out) if not re.fullmatch(r"\d+ (?:lines|words); write \d+ to \d+", p)]
    return None if left else out


DUO_SYSTEM = """You write a 40-second comedy news double act for Instagram Reels, for an AI news show. You are as
funny as a good sitcom writer and as strict as a newspaper fact-checker: you never add a fact, number or name that
is not in the story text. You reply with one JSON object and nothing else."""

DUO_RULES = """THE CAST
- Spark: the presenter. Bright, quick, warm. Spark tells the story and carries EVERY fact.
- The guest reacts (chosen for you, below):
  - "rex": a grumpy old T. rex in reading glasses, for power, fuel, emissions and climate stories. Jokes about
    being old, a fossil, extinct.
  - "doubt": a dry, sceptical blue box with half-closed eyes. Unimpressed, deadpan, jokes about being a box.

THE RULES (all of them matter)
1. FACTS: every Spark line states only what the story text says, and ends with its citation, like "...[S1]."
   Never add a number, name, date or claim that is not in the text. No myths (fossil fuels are NOT "made of dinosaurs").
   Keep the text's limits and doubts: "at least 35", "up to", "says", "is accused of". A claim in a lawsuit is a
   claim, not a fact: say "is accused of" or "the group says". Never copy the headline: say the story simply.
2. GUEST LINES: jokes, reactions and questions only. NO numbers (no digits, no number words), NO names of people,
   companies, places or products. The guest never states a fact. No citations on guest lines.
3. PLAIN WORDS: everyday words a 12-year-old understands on first hearing. Say "sales" not "revenue", "losing
   money" not "operating loss", "permission" not "permits" if simpler. No legal or finance jargon, no "allegedly",
   no "exempt". Short sentences.
4. COMEDY: the guest's lines are punchlines. Setup -> punchline. Callbacks are great. At least three real laughs.
   Mark a comic pause before a big punchline with "fx": ["beat"]. Optional gags: "confetti" on a celebration line,
   then "drop" on the letdown line right after (the confetti falls flat). Use gags only when the story fits.
5. SHAPE: open with Spark's hook (the most surprising fact, first). Then alternate Spark, guest, Spark, guest.
   6 to 10 lines. Spark's story lines plus the guest's lines together: 60 to 90 words. Make it a conversation, not a
   list of one-liners: once or twice, Spark answers the guest with a quick comeback (2 to 9 words, no facts, marked
   "kind": "comeback", no citation) and the guest tops it. End on a guest punchline that calls back an earlier joke.
   The guest calls itself a box or a fossil at most once.
   Do NOT write the closing question or a sign-off: they are added for you.
6. CONTINUITY (Pavan, 10 Dec 2026: "there is no continuity"): every line answers or builds on the line just
   before it, and the lines build to one payoff at the end. No line could be moved elsewhere without breaking the
   talk. A weak or disconnected line is rewritten, never padded around.
   READ IT ALOUD: each guest joke must make sense on its own and follow from the line before it. If a friend
   would not smile, or would say "what?", rewrite it. Comparisons must point the right way ("I've seen glaciers
   move faster", never "slower").
7. TONE: HEALTHY COMEDY (Pavan, 9 Nov 2026): kind and clean, the kind a family watches together. Never sexual or suggestive, never violent, never mean or insulting, no swearing, no drink or drugs. Never joke about anyone's private life (affairs, dating, marriage, family), illness, death, crime victims, religion, nationality or any group of people. Tease the situation: the company, the product, the memo, the meeting, the tech, or the guest itself. Tease the situation, never punch down at people, groups, accents or victims. If the story is about harm
   to real people (deaths, abuse, illness), keep the guest gentle and the jokes off the victims.

Reply as {"guest": "rex", "lines": [{"who": "spark", "text": "...[S1]."}, {"who": "guest", "text": "...",
"fx": ["beat"]}, ...]}"""


REX_TOPICS = re.compile(r"\b(power|electricity|electric|energy|fuel|gas|oil|coal|nuclear|emissions?|pollut\w*|"
                        r"climate|carbon|turbines?|grid|water|megawatts?|gigawatts?|solar|wind farm)\b", re.I)


def pick_guest(section: dict) -> str:
    """Rex for power, fuel, emissions, climate and water stories (two or more mentions); Doubt for the rest."""
    text = section.get("title", "") + " " + " ".join(section.get("paragraphs", []))
    return "rex" if len(REX_TOPICS.findall(text)) >= 2 else "doubt"


# The two scripts Pavan approved (5 Nov 2026, Rex v6 and Doubt v6): the writer copies their rhythm, not their words.
EXAMPLES = {
    "rex": [("spark", "xAI is accused of running at least 35 turbines at its Memphis data centre without the "
                      "permission it needed[S1]."),
            ("guest", "Turbines? The ones that burn fuel? I'm a fossil. I take that personally."),
            ("spark", "A group says it broke clean air rules[S1]."),
            ("guest", "Clean air. I remember clean air.", "beat"),
            ("spark", "xAI said the turbines can move, so the rules don't apply[S1]."),
            ("guest", "They can move? I've seen glaciers move faster."),
            ("spark", "The judge said no. The government asked to throw the case out too. Also no[S1][S2]."),
            ("guest", "Even I did my paperwork. And I'm extinct.", "beat")],
    "doubt": [("spark", "Anthropic now spends 58 cents of every dollar it earns on computing power, up from 48 "
                        "cents[S1]."),
              ("guest", "Wait. All that? Just on computers?"),
              ("spark", "Its sales hit $17 billion this quarter, up from $11.5 billion[S1]."),
              ("guest", "We're rich! Party!", "confetti"),
              ("spark", "But it is also losing more money than before[S1].", "beat", "drop"),
              ("guest", "Cancel the party."),
              ("spark", "Half of its computing bill went on short deals, which cost a lot more[S1]."),
              ("guest", "So, like booking a taxi at midnight. In the rain."),
              ("spark", "Pretty much. Demand grew so fast, it grabbed whatever it could get[S1]."),
              ("guest", "Even I plan ahead. And I am a box.", "beat")],
}


def example(guest: str) -> str:
    rows = []
    for who, text, *fx in EXAMPLES[guest]:
        rows.append({"who": who, "text": text, **({"fx": fx} if fx else {})})
    import json
    return json.dumps({"guest": guest, "lines": rows}, ensure_ascii=False)


def duo_prompt(section: dict, card: dict, guest: str) -> str:
    return (DUO_RULES + f"\n\nTHE GUEST FOR THIS STORY IS \"{guest}\" (already chosen; keep it).\n"
            "AN APPROVED SCRIPT FOR THIS GUEST (a different story; copy its rhythm, plain words and kind of joke, never "
            "its facts):\n" + example(guest) +
            "\n\nWHAT MAKES IT WORK: every guest line is a reaction a real person would say out loud, short and "
            "specific to the fact just said, often turning it on the guest itself (the fossil, the box). The joke "
            "lands on the situation, never on people. Spark's lines are simple and clear, one fact each.\n"
            f"\nSTORY: {section.get('title', '')}\nThe Reel's hook: {card.get('hook', '')}\n"
            "Text:\n" + "\n".join(section.get("paragraphs", [])))


def plain(s: str) -> str:
    return re.sub(r"\[S\d+\]", "", s or "").strip()


NUMBER_WORDS = re.compile(r"\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|"
                          r"forty|fifty|hundred|thousand|million|billion|trillion|percent|half|dozen)\b", re.I)


def problems(duo: dict, sensitive: bool | None = None) -> list[str]:
    """Everything wrong with a duo script, in words the writer can act on. Empty means it passes the desk's checks
    (the fact-check layers still check Spark's lines afterwards)."""
    out = []
    if duo.get("guest") not in GUESTS:
        out.append(f"guest must be one of {GUESTS}")
    lines = duo.get("lines") or []
    if not 6 <= len(lines) <= 10:
        out.append(f"{len(lines)} lines; write 6 to 10")
    words = 0
    for k, ln in enumerate(lines):
        who, text = ln.get("who"), str(ln.get("text") or "")
        words += len(plain(text).split())
        if who not in ("spark", "guest"):
            out.append(f"line {k + 1}: who must be spark or guest")
            continue
        if set(ln.get("fx") or []) - FX:
            out.append(f"line {k + 1}: unknown fx {sorted(set(ln.get('fx') or []) - FX)}")
        hard = sorted({w for w in re.findall(r"[a-z0-9]+(?:[-‑][a-z0-9]+)*", plain(text).lower())
                       if w.replace("‑", "-") in HARD_WORDS})
        if hard:
            out.append(f"line {k + 1}: hard words {hard}; use plain everyday words")
        comeback = who == "spark" and ln.get("kind") == "comeback"
        if who == "spark" and not comeback and not re.search(r"\[S\d+\]", text):
            out.append(f"line {k + 1}: a Spark line needs its citation like [S1]")
        if comeback and not COMEBACK_WORDS[0] <= len(plain(text).split()) <= COMEBACK_WORDS[1]:
            out.append(f"line {k + 1}: a comeback is {COMEBACK_WORDS[0]} to {COMEBACK_WORDS[1]} words")
        if who == "guest" or comeback:
            out += [f"line {k + 1}: {p}" for p in joke_problems(text, sensitive if sensitive is not None
                                                                     else bool(duo.get("sensitive")))]
            if re.search(r"\d", text) or NUMBER_WORDS.search(text):
                out.append(f"line {k + 1}: the guest may not say numbers" if not comeback
                           else f"line {k + 1}: a comeback may not say numbers")
            if re.search(r"\[S\d+\]", text):
                out.append(f"line {k + 1}: guest lines and comebacks carry no citations (they state no facts)")
            caps = [w for i, w in enumerate(re.findall(r"[A-Za-z']+", text)) if w[0].isupper()
                    and w not in GUEST_NAMES_OK and not re.search(r"(^|[.!?]\s+|\"|“)" + re.escape(w), text)]
            # a name Spark used is a name wherever the guest puts it, even first in a sentence (6 Nov 2026: Rex
            # said "Texas? I thought I was the size of Texas.")
            spark_names = {w.lower() for ln in lines if is_fact(ln)
                           for w in re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-zA-Z]+", plain(str(ln.get("text") or "")))}
            spark_names |= {w.lower() for ln in lines if is_fact(ln)
                            for w in re.findall(r"\b[A-Z][a-z]*[A-Z][A-Za-z]*\b", str(ln.get("text") or ""))}
            caps += [w for w in re.findall(r"[A-Za-z]+", text) if w.lower() in spark_names and w not in caps
                     and w not in GUEST_NAMES_OK]
            if caps:
                out.append(f"line {k + 1}: the guest may not name anyone or anything ({', '.join(caps)})")
    if lines and not is_fact(lines[0]):
        out.append("line 1 must be Spark's hook")
    if (sensitive if sensitive is not None else duo.get("sensitive")) and any(ln.get("kind") == "comeback" for ln in lines):
        out.append("a sensitive story gets no comebacks: Spark only tells it")
    if sum(1 for ln in lines if ln.get("kind") == "comeback") > MAX_COMEBACKS:
        out.append(f"at most {MAX_COMEBACKS} comebacks")
    labels = [k + 1 for k, ln in enumerate(lines) if ln.get("who") == "guest" and SELF_LABEL.search(str(ln.get("text") or ""))]
    if len(labels) > 1:
        out.append(f"lines {labels}: the guest calls itself a box/fossil more than once; keep one, find new jokes")
    if lines and lines[-1].get("who") != "guest":
        out.append("end on a guest punchline")
    if not WORD_BUDGET[0] <= words <= WORD_BUDGET[1]:
        out.append(f"{words} words; write {WORD_BUDGET[0]} to {WORD_BUDGET[1]}")
    return out


# ---------------------------------------------------------------- the writing, in small steps
# 6 Nov 2026, Pavan: "even a low level model with limits [should] produce the same output". A small model cannot
# write a whole comedy script in one go, but it does small, well-defined tasks with worked examples well. So:
#   step 1 (facts): the story as 3-4 short, plain Spark lines with citations;
#   step 2 (jokes): one guest reaction per Spark line, from approved fact -> joke pairs;
#   step 3 (code): alternate the lines, add the pauses, the question and the sign-off.
# Every step's output is checked in code and sent back once with the exact problems, as before.

FACTS_SYSTEM = """You turn a news story into short, plain lines for a video presenter. You never add a fact, number
or name that is not in the story text. You reply with one JSON object and nothing else."""

FACTS_TASK = """TASK: write the story as 4 short lines for Spark, the presenter, in the order a friend would tell it.

RULES (check every line against each rule before you reply)
1. Line 1 is the most surprising fact, at most 12 words: it is the hook and must land in the first 4 seconds.
   Line 2 is the second hook, bigger than the first: the fact a viewer would least expect, or the reason behind
   line 1. It must land by the 16th second, before anyone scrolls on, so it never waits for line 3.
   Line 3: what changes for people or who is affected, if the story text says it; otherwise the next most
   interesting fact. One fact per line. Line 4 is a spare, in case another line fails its check.
2. Each line: 8 to 15 words (about 5 seconds spoken; a longer line holds one picture too long). Plain everyday
   words a 12-year-old understands. Short sentences.
3. Only facts from the story text. Never add a number, name or date that is not there.
4. Keep every limit and doubt the text has: "at least 35" stays "at least 35"; "says", "claims", "is accused of"
   stay. A claim in a lawsuit is not a proven fact.
5. End every line with its citation from the text, like [S1] or [S1][S2].
6. Say who said or reported it, and when, as the text does: "Meta's president said on Wednesday...", "TechCrunch
   reports...", "OpenAI says...". At least two of the four lines name the person, company or outlet behind the fact.
7. Swap jargon for plain words: "sales" not "revenue", "losing money" not "operating loss", "the court said no" not
   "denied the motion to dismiss", "school staff" not "admins". Never use: allegedly, exempt, plaintiffs, standing.

EXAMPLE
Story text: "A federal judge denied xAI's motion to dismiss a lawsuit filed by the NAACP that alleges the company
operated at least 35 combustion turbines at its Colossus data centre in Memphis without required permits[S1]. xAI
argued the turbines were mobile and thus exempt, but the judge rejected both defenses[S1][S2]."
Reply: {"lines": ["xAI is accused of running at least 35 turbines at its Memphis data centre without the permission it needed[S1].",
"xAI said the turbines can move, so the rules don't apply[S1][S2].",
"The NAACP took xAI to court over it, on clean air grounds[S1].",
"The judge said no, and the case goes ahead[S1][S2]."]}

Reply as {"lines": ["...[S1].", "...[S1].", "...[S2].", "...[S1]."]}"""

JOKES_SYSTEM = """You write the punchlines for a comedy news double act. You are funny, quick and kind. You reply
with one JSON object and nothing else."""

PERSONA = {
    "rex": "Rex, a grumpy old T. rex in reading glasses. Rex is old, a fossil, extinct, slow, tired, and takes "
           "anything about burning fuel personally.",
    "doubt": "Doubt, a dry, sceptical blue box with half-closed eyes. Doubt is deadpan and unimpressed and always "
             "sees the catch. Joke angles: fake enthusiasm (\"Wow. Thrilling.\"), spotting the small print, comparing "
             "it to ordinary life (rent, group chats, Monday mornings, the office printer), predicting how it goes "
             "wrong, and only now and then being a box (no hands, lives on a shelf).",
}
# Approved fact -> joke pairs (5 Nov 2026 samples Pavan liked, plus more in the same voice). The model copies the
# kind of joke, never the words.
JOKE_PAIRS = {
    "rex": [("xAI is accused of running at least 35 turbines without the permission it needed.",
             "Turbines? The ones that burn fuel? I'm a fossil. I take that personally."),
            ("A group says it broke clean air rules.", "Clean air. I remember clean air."),
            ("xAI said the turbines can move, so the rules don't apply.", "They can move? I've seen glaciers move faster."),
            ("The judge said no, and the case goes ahead.", "Even I did my paperwork. And I'm extinct."),
            ("Data centres now use as much power as a small country.", "A small country? I used to be a small country."),
            ("The company says the new chip uses less energy.", "Less energy. Finally, something my age."),
            ("Several states are thinking about pausing new data centres.", "Pausing? I paused once. It did not go well.")],
    "doubt": [("Anthropic now spends 58 cents of every dollar it earns on computing power.", "Wait. All that? Just on computers?"),
              ("Its sales hit $17 billion this quarter.", "We're rich! Party!"),
              ("But it is also losing more money than before.", "Cancel the party."),
              ("Half of its computing bill went on short deals, which cost a lot more.",
               "So, like booking a taxi at midnight. In the rain."),
              ("Demand grew so fast, it grabbed whatever it could get.", "Even I plan ahead. And I am a box."),
              ("Google says schools that turn off its AI will also lose Search.", "So it's AI or nothing. Very relaxed."),
              ("The app can now read your bank statements.", "Great. Now my bank knows I talk to a box."),
              ("The company says the feature is safe.", "They always say that. Right before the sequel.")],
}

JOKES_TASK = """TASK: Spark, the presenter, will say the numbered lines below. After each one, {name} reacts with one
short line. Write those reactions.

WHO IS SPEAKING: {persona}

RULES (check every reaction against each rule before you reply)
1. One reaction per numbered line, in the same order. Exactly {n} reactions.
2. Each reaction: 3 to 12 words, something a real person would say out loud, reacting to THAT line.
3. Make it funny: surprise, sarcasm, or turn it back on {name} (see the examples). If a friend would say "what?",
   rewrite it. Comparisons must point the right way ("move faster", never "slower").
4. NO numbers or number words, NO names of people, companies, places or products, NO new facts. The reaction only
   reacts.
5. HEALTHY COMEDY (Pavan, 9 Nov 2026): kind and clean, the kind a family watches together. Never sexual or suggestive, never violent, never mean or insulting, no swearing, no drink or drugs. Never joke about anyone's private life (affairs, dating, marriage, family), illness, death, crime victims, religion, nationality or any group of people. Tease the situation: the company, the product, the memo, the meeting, the tech, or the guest itself.

EXAMPLES OF {name_up}'S REACTIONS (copy the kind of joke, never the words)
{pairs}

SPARK'S LINES
{lines}

Reply as {{"reactions": ["...", "..."]}}"""


def is_local(chain) -> bool:
    """True when every model in the chain runs on this machine (Ollama): the writer the tuning was done for."""
    provs = getattr(chain, "providers", None)
    return bool(provs) and all(getattr(p, "local", False) for p in provs)


def tuned_path(model: str):
    """Where a model's overnight-tuned prompts live. 19 Nov 2026: one file per model; the 7B keeps its old name."""
    import re
    from . import config
    name = "local" if model == "qwen2.5:7b" else re.sub(r"[^a-z0-9.]+", "-", model.lower()).strip("-")
    return config.ROOT / "data" / "tuned" / f"{name}.json"


def local_model(chain) -> str:
    """The local model this chain will try first."""
    provs = getattr(chain, "providers", None) or []
    return provs[0].model if provs else ""


def tuned(step: str, model: str = "qwen2.5:7b") -> dict | None:
    """The overnight-tuned prompt for a step and model (fma/tune.py), or None. 19 Nov 2026: prompts tuned on one
    model are never given to another (the 7B's were picked by scoring the 7B); a model with no file of its own
    uses the built-in prompts, which carry every current rule."""
    try:
        import json
        data = json.loads(tuned_path(model).read_text(encoding="utf-8"))
        if data.get("model") and data["model"] != model:
            return None
        t = data.get(step)
        return t if t and t.get("instructions") else None
    except (OSError, ValueError):
        return None


def tuned_facts_prompt(t: dict, section: dict) -> str:
    demos = "".join(f"\n\nEXAMPLE\nStory text: {d.get('story', '')[:900]}\nReply: "
                    f"{json.dumps({'lines': d.get('lines', [])}, ensure_ascii=False)}" for d in t.get("demos", [])[:2])
    return (t["instructions"] + demos + '\n\nReply as {"lines": ["...[S1].", "...[S1].", "...[S2].", "...[S1]."]}'
            + f"\n\nSTORY: {section.get('title', '')}\nStory text:\n" + "\n".join(section.get("paragraphs", [])))


def tuned_joke_prompt(t: dict, name: str, persona: str, k: int, pairs: str, said: str, line: str) -> str:
    demos = "".join(f'\nSpark: "{d.get("spark_line", "")}"\n{name}: {json.dumps(d.get("reactions", []))}'
                    for d in t.get("demos", [])[:4])
    return (t["instructions"] + f"\n\nWHO {name.upper()} IS: {persona}\n\nEXAMPLES OF {name.upper()}'S REACTIONS"
            f"\n{pairs}{demos}\n\n{name.upper()} ALREADY SAID: {said}\n\nSPARK JUST SAID: \"{line}\"\n\n"
            f'Reply as {{"reactions": [{", ".join(chr(34) + "..." + chr(34) for _ in range(k))}]}}')


def _list_schema(key: str, n: int) -> dict:
    return {"type": "object", "required": [key],
            "properties": {key: {"type": "array", "minItems": n, "maxItems": n, "items": {"type": "string"}}}}


def _ask(chain, system: str, prompt: str, temperature: float, schema: dict | None = None) -> dict | None:
    try:
        x = chain.ask_json(system, prompt, temperature=temperature, careful=True, schema=schema)
    except Exception as exc:  # noqa: BLE001
        log.warning("duo desk call failed: %s", exc)
        return None
    return x if isinstance(x, dict) else None


NUM_NOUN = re.compile(r"(?<![\w.])(\$?\d[\d,.]*%?)\s+(?:\w+\s+)?([a-z]{3,})", re.I)


MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"}
SCALE = {"percent", "per", "cent", "billion", "million", "trillion", "thousand", "hundred", "time", "times", "x",
         "year", "years", "month", "months", "week", "weeks", "day", "days", "hour", "hours", "minute", "minutes",
         "second", "seconds", "and", "or", "to", "from", "of", "in", "on", "at", "a", "an", "the"}


def binding_problems(lines: list[str], source: str) -> list[str]:
    """A number must stay with what it counts: "data centres in 23 states" must not become "23 data centres"
    (6 Nov 2026 shadow run). A line is flagged only when the word it puts after a number is a word the source uses
    elsewhere but never just after that number: the number has moved to a different thing. Scale and time words
    ("$1.25 trillion"), years, and rewordings the source doesn't contain ("50 working" for "50 focused") pass.
    8 Nov 2026: the first version flagged all of those and cost two Reels their duo scripts."""
    from .judge import _stem
    src = plain(source).replace("\u202f", " ").replace("\u00a0", " ")
    src_words = {_stem(w) for w in re.findall(r"[a-z]{3,}", src.lower())}
    after: dict[str, set[str]] = {}
    first: dict[str, str] = {}
    for m in re.finditer(r"(?<![\w.])(\$?\d[\d,.]*%?)", src):
        num = m.group(1).rstrip(".,")
        nxt = re.findall(r"[a-z]{3,}", src[m.end():m.end() + 40].lower())[:3]
        after.setdefault(num, set()).update(_stem(w) for w in nxt)
        if nxt:
            first.setdefault(num, nxt[0])
    out = []
    for k, t in enumerate(lines):
        text = plain(t).replace("\u202f", " ").replace("\u00a0", " ")
        for m in re.finditer(r"(?<![\w.])(\$?\d[\d,.]*%?)\s+([a-z]{3,})", text, re.I):
            num, word = m.group(1).rstrip(".,"), m.group(2).lower()
            if re.fullmatch(r"(19|20)\d\d", num) or word in SCALE or num not in after:
                continue
            before = text[:m.start()].rstrip().split()[-1:] or [""]
            # 10 Nov 2026: "October 16" is a date and "Fable 5.2" a name, not counts of the word after them (three
            # Reels lost their duo to these): a number right after a month or a capitalised name is skipped
            if before[0].strip(",.").lower() in MONTHS or (before[0][:1].isupper() and not before[0].endswith(".")):
                continue
            w = _stem(word)
            if w in after[num] or w not in src_words:
                continue                 # with that number in the source, or a rewording the source doesn't use
            out.append(f"line {k + 1}: the source puts {num} with '{first.get(num, '?')}', not '{word}'")
    return out


def facts_step(chain, section: dict, check_facts: bool = True) -> list[str] | None:
    """Step 1: the story as 3-4 plain Spark lines with citations, checked in code (citations, hard words, length,
    limits like "at least"), sent back once with the problems."""
    source = " ".join(section.get("paragraphs", []))
    base = FACTS_TASK + f"\n\nSTORY: {section.get('title', '')}\nStory text:\n" + "\n".join(section.get("paragraphs", []))
    t = tuned("facts", local_model(chain)) if is_local(chain) else None       # the local model gets its overnight-tuned prompt
    if t:
        base = tuned_facts_prompt(t, section)
    prompt = base
    for _try in range(3):
        x = _ask(chain, FACTS_SYSTEM, prompt, 0.3, _list_schema("lines", 4))
        lines = [simplify(str(t).strip()) for t in (x or {}).get("lines") or [] if str(t).strip()][:4]
        bad = []
        if len(lines) < 3:
            bad.append(f"write 4 lines, not {len(lines)}")
        if lines and len(plain(lines[0]).split()) > HOOK_WORDS:   # 9 Nov 2026: viewers left at a median 6.2 s
            bad.append(f"line 1 has {len(plain(lines[0]).split())} words; the hook must be {HOOK_WORDS} at most "
                       "(about 4 seconds)")
        for k, t in enumerate(lines):
            words = len(plain(t).split())
            if not 6 <= words <= LINE_WORDS:
                bad.append(f"line {k + 1} has {words} words; write 8 to 15 (about 5 seconds)")
            if not re.search(r"\[S\d+\]", t):
                bad.append(f"line {k + 1} needs its citation like [S1]")
            hard = sorted({w for w in re.findall(r"[a-z0-9]+(?:[-‑][a-z0-9]+)*", plain(t).lower())
                           if w.replace("‑", "-") in HARD_WORDS})
            if hard:
                bad.append(f"line {k + 1}: replace {hard} with plain everyday words")
        bad += ceiling_problems([{"who": "spark", "text": t} for t in lines], source)
        bad += binding_problems(lines, source)
        if not bad and check_facts and _try < 2:   # the code fact-checker in the loop (fma/judge.py), firm on the
            #                                          first two tries; an "unsure" line on the last try goes on to
            #                                          the published day's own fact-check layers
            from .judge import judge
            for k, t in enumerate(lines):
                verdict, _ev, why = judge(t, source)
                if verdict != "supported":
                    bad.append(f"line {k + 1} is not clearly backed by the story text ({why}): say it closer to the "
                               "text's own words, keeping 'will', 'says', 'at least' and any 'not'")
        if not bad:
            return lines
        prompt = base + "\n\nYOUR LAST REPLY BROKE THESE RULES. Fix every one:\n" + "\n".join(f"- {b}" for b in bad)
    log.warning("duo facts step for %r failed: %s", section.get("title"), "; ".join(bad))
    return None


JOKE_TASK = """{name} is reacting, live, to what Spark just said. Write {k} different reactions.

WHO {name_up} IS: {persona}

RULES (check every reaction against each rule)
1. React to THIS line only: what Spark just said, in its own words. Never mention anything Spark has not said yet.
2. 3 to 12 words, something a real person would say out loud. Funny: surprise, sarcasm, or turned back on {name}.
3. NO numbers or number words, NO names of people, companies, places or products, NO new facts.
4. Do not repeat a reaction {name} already gave (listed below), and do not copy the examples word for word.
5. HEALTHY COMEDY (Pavan, 9 Nov 2026): kind and clean, the kind a family watches together. Never sexual or suggestive, never violent, never mean or insulting, no swearing, no drink or drugs. Never joke about anyone's private life (affairs, dating, marriage, family), illness, death, crime victims, religion, nationality or any group of people. Tease the situation: the company, the product, the memo, the meeting, the tech, or the guest itself.

EXAMPLES OF {name_up}'S REACTIONS, to lines like this one (copy the kind of joke, never the words)
{pairs}

{name_up} ALREADY SAID: {said}

SPARK JUST SAID: "{line}"

Reply as {{"reactions": ["...", "...", "..."]}}"""


def similar_pairs(guest: str, line: str, k: int = 6) -> list[tuple[str, str]]:
    """The approved fact -> joke pairs closest in words to this line: curated ones and the bank's newest."""
    from .bank import joke_pairs
    from .judge import words
    pool = JOKE_PAIRS[guest] + [p for p in joke_pairs(guest, 40) if p[1] not in {j for _, j in JOKE_PAIRS[guest]}]
    lw = words(plain(line))
    return sorted(pool, key=lambda fj: -len(lw & words(fj[0])))[:k]


def rank_reaction(cand: str, line: str, later: list[str], said: list[str], guest: str,
                  sensitive: bool = False) -> tuple[float, str]:
    """(score, problem) for one candidate reaction; a non-empty problem means it is out. Code, not a model: the
    reaction must keep the rules, must not be a copy, and must react to its own line rather than a later one."""
    from .bank import joke_pairs
    from .judge import words
    from .shadow import copied
    trial = {"guest": guest, "lines": [{"who": "spark", "text": line}, {"who": "guest", "text": cand}]}
    bad = [b for b in problems(trial) if b.startswith("line 2")]
    if bad:
        return -1, bad[0]
    n = len(cand.split())
    if not 3 <= n <= 13:
        return -1, f"{n} words"
    examples = [j for _, j in JOKE_PAIRS[guest] + joke_pairs(guest, 50)] + said
    if copied(cand, examples):
        return -1, "a copy"
    if is_stale(cand, stale_phrases(guest)):
        return -1, "a worn-out line"
    if joke_problems(cand, sensitive):      # 11 Nov 2026: the story's gentle mode applies per candidate
        return -1, "not decent"
    opening = " ".join(re.findall(r"[a-z']+", cand.lower())[:2])
    if opening and any(" ".join(re.findall(r"[a-z']+", x.lower())[:2]) == opening for x in said):
        return -1, f"starts like an earlier reaction ('{opening}...')"   # 6 Nov 2026: three "Great. Now even my..."
    cw = {w for w in words(cand) if len(w) >= 4}
    own = len(cw & words(plain(line)))
    ahead = max([len(cw & words(plain(x))) for x in later] or [0])
    if ahead > own:
        return -1, "reacts to a later line"
    score = 2.0 * own + (1.0 if cand.rstrip().endswith(("?", "!", ".")) else 0) + (0.5 if 4 <= n <= 10 else 0)
    score += 0.5 if any(w in cand.lower() for w in ("i'm", "i ", "me", "my")) else 0      # turned back on itself
    return score, ""


def jokes_step(chain, guest: str, lines: list[str], k: int = 3, sensitive: bool = False) -> list[str] | None:
    """Step 2: the guest's reactions, one Spark line at a time, in order. For each line the model sees only that
    line, its own earlier reactions and the approved pairs closest to that line, and writes k candidates; code picks
    the best one (rank_reaction). Two tries per line; a line with no good candidate fails the script."""
    name = guest.capitalize()
    out: list[str] = []
    for i, line in enumerate(lines):
        pairs = "\n".join(f'Spark: "{f}"\n{name}: "{j}"' for f, j in similar_pairs(guest, line))
        best = None
        for _try in range(2):
            said = "; ".join(f'"{x}"' for x in out) or "nothing yet"
            tj = tuned("jokes", local_model(chain)) if is_local(chain) else None
            prompt = (tuned_joke_prompt(tj, name, PERSONA[guest], k, pairs, said, plain(line)) if tj else
                      JOKE_TASK.format(name=name, name_up=name.upper(), persona=PERSONA[guest], k=k, pairs=pairs,
                                       said=said, line=plain(line)))
            x = _ask(chain, JOKES_SYSTEM, prompt, 0.9, _list_schema("reactions", k))
            cands = [simplify(str(c).strip().strip('"')) for c in (x or {}).get("reactions") or [] if str(c).strip()]
            ranked = sorted(((rank_reaction(c, line, lines[i + 1:], out, guest, sensitive), c) for c in cands),
                            key=lambda r: -r[0][0])
            ok = [(sc, c) for (sc, why), c in ranked if not why]
            # 19 Nov 2026: the ranking passed a reaction that said "Neon", a name from Spark's own line, and the final
            # check then dropped the whole Gemini duo. Each pick now also passes the final check's rules for its line.
            rejected = [(c, final_line_problems(guest, lines, out, c, sensitive)) for _, c in ok]
            for c, why in rejected:
                if why:
                    log.info("duo jokes: line %d reaction %r fails the final check: %s", i + 1, c, "; ".join(why))
            ok = [(sc, c) for (sc, c), (_, why) in zip(ok, rejected) if not why]
            if ok:
                best = ok[0][1]
                break
            log.info("duo jokes: no good reaction to line %d yet: %s", i + 1,
                     "; ".join(f"{c!r} ({why})" for (sc, why), c in ranked)[:300])
        if best is None:
            log.warning("duo jokes step failed on line %d: %r", i + 1, plain(line))
            return None
        out.append(best)
    return out


BANTER_SYSTEM = """You turn a list of one-liners into a real comedy conversation. You are quick, warm and funny,
like a good sitcom double act. You reply with one JSON object and nothing else."""

BANTER_TASK = """Below is a short news double act. Spark tells the story; {name} reacts. Right now every reaction is
a separate one-liner. Make it a conversation. Write {k} different options, each with three lines:

1. "comeback": Spark answers {name}'s FIRST reaction (line 2) with a quick, playful reply: teasing {name}, playing
   along, or turning the joke around. 2 to 8 words. It is NOT news: no facts, no numbers, no names.
2. "topper": {name} answers Spark's comeback, and it is the bigger laugh of the two. 3 to 10 words.
3. "callback": a NEW last line for {name}, replacing the final reaction. It reacts to Spark's last story line AND
   brings back a joke from earlier in the script (the running gag), so the ending pays off. 4 to 12 words.

WHO {name_up} IS: {persona}

RULES (check every line against each one)
- {name}'s lines and the comeback: NO numbers or number words, NO names of people, companies, places or products,
  NO new facts.
- Plain everyday words. Each line must make sense said out loud, straight after the line before it.
- {name} calls itself a box, fossil or dinosaur at most once in the whole script, counting the lines already there.
- HEALTHY COMEDY (Pavan, 9 Nov 2026): kind and clean, the kind a family watches together. Never sexual or suggestive, never violent, never mean or insulting, no swearing, no drink or drugs. Never joke about anyone's private life (affairs, dating, marriage, family), illness, death, crime victims, religion, nationality or any group of people. Tease the situation: the company, the product, the memo, the meeting, the tech, or the guest itself.
- Not these worn-out phrases: {stale}

AN EXAMPLE OF THE SHAPE (a different story):
SPARK: A streaming service says it will raise prices again next month.
DOUBT: Wow. Thrilling. Truly a surprise.
SPARK (comeback): You could just cancel, you know.
DOUBT (topper): And miss the next price rise? Never.
...
SPARK: It says more people signed up anyway.
DOUBT (callback): See? Nobody cancels. Thrilling.

THE SCRIPT
{rows}

Reply as {{"options": [{{"comeback": "...", "topper": "...", "callback": "..."}}, ...]}}"""


def stale_phrases(guest: str, n: int = 60, times: int = 3) -> set[str]:
    """Three-word runs the guest has used in `times` or more of its last `n` published lines: worn out for now."""
    from collections import Counter
    from .bank import joke_pairs
    seen = Counter()
    for _, joke in joke_pairs(guest, n):
        w = re.findall(r"[a-z']+", joke.lower())
        seen.update({" ".join(w[i:i + 3]) for i in range(len(w) - 2)})
    return {p for p, c in seen.items() if c >= times}


def is_stale(text: str, stale: set[str]) -> bool:
    w = re.findall(r"[a-z']+", (text or "").lower())
    return any(" ".join(w[i:i + 3]) in stale for i in range(len(w) - 2))


def add_banter(duo: dict, opt: dict) -> dict:
    """Spark's comeback and the guest's topper after the first reaction; the last reaction becomes the callback."""
    lines = [dict(ln) for ln in duo["lines"]]
    lines[-1] = {"who": "guest", "text": simplify(str(opt["callback"]).strip()), "fx": ["beat"]}
    lines[2:2] = [{"who": "spark", "kind": "comeback", "text": simplify(str(opt["comeback"]).strip())},
                  {"who": "guest", "text": simplify(str(opt["topper"]).strip()), "fx": ["beat"]}]
    for ln in lines[4:-1]:
        ln.pop("fx", None)                 # the pauses go before the topper and the callback
    return {**duo, "lines": lines}


def banter_step(chain, duo: dict, k: int = 3) -> dict | None:
    """Step 2b: turn the one-liners into a conversation (a comeback, a topper and a callback ending). The model writes
    k options; code keeps the one that passes every rule, isn't worn out, and calls back the most of what came
    before. None when no option passes: the caller keeps the script without banter."""
    from .judge import words
    guest = duo["guest"]
    name = guest.capitalize()
    stale = stale_phrases(guest)
    rows = "\n".join(f"{i + 1}. {'SPARK' if ln['who'] == 'spark' else name.upper()}: {plain(ln['text'])}"
                     for i, ln in enumerate(duo["lines"]))
    prompt = BANTER_TASK.format(name=name, name_up=name.upper(), persona=PERSONA[guest], k=k, rows=rows,
                                stale="; ".join(f'"{p}"' for p in sorted(stale)[:12]) or "none")
    for _try in range(2):
        x = _ask(chain, BANTER_SYSTEM, prompt, 0.9)
        opts = [o for o in (x or {}).get("options") or [] if isinstance(o, dict)
                and all(str(o.get(f) or "").strip() for f in ("comeback", "topper", "callback"))]
        why, scored = [], []
        for o in opts:
            trial = add_banter(duo, o)
            bad = problems(trial)
            if any(is_stale(o[f], stale) for f in ("topper", "callback")):
                bad.append("a worn-out line")
            # the comeback answers what was just said, not a fact still to come (8 Nov 2026: the 7B's "Yeah,
            # secrets are great." answered a line about secrets that Spark had not said yet)
            said = words(" ".join(plain(ln["text"]) for ln in duo["lines"][:2]))
            later = words(" ".join(plain(ln["text"]) for ln in duo["lines"][2:] if is_fact(ln)))
            cw = {w for w in words(o["comeback"] + " " + o["topper"]) if len(w) >= 4}
            if len(cw & later - said) > len(cw & said):
                bad.append("the comeback answers a line not said yet")
            if bad:
                why.append(f"{o.get('callback')!r}: {bad[0]}")
                continue
            earlier = set().union(*[words(plain(ln["text"])) for ln in trial["lines"][1:-2] if not is_fact(ln)])
            back = len({w for w in words(o["callback"]) if len(w) >= 4} & earlier)
            scored.append((back, o, trial))
        if scored:
            scored.sort(key=lambda s: -s[0])
            return scored[0][2]
        log.info("duo banter: no option passed: %s", "; ".join(why)[:300])
    return None


def final_line_problems(guest: str, lines: list[str], said: list[str], reaction: str, sensitive: bool) -> list[str]:
    """What problems() would say about `reaction` as the guest's answer to Spark's next line (lines[len(said)]),
    with the whole of Spark's script in view (a name Spark says anywhere is one the guest may not say)."""
    i = len(said)
    jokes = said + [reaction] + ["Oh good."] * (len(lines) - i - 1)
    tag = f"line {2 * i + 2}:"
    return [p[len(tag):].strip() for p in problems(assemble(guest, lines, jokes), sensitive) if p.startswith(tag)]


def assemble(guest: str, lines: list[str], jokes: list[str]) -> dict:
    """Step 3, in code: Spark, guest, Spark, guest...; a comic pause before the last two punchlines."""
    out = []
    for k, (f, j) in enumerate(zip(lines, jokes)):
        out.append({"who": "spark", "text": f})
        out.append({"who": "guest", "text": j, **({"fx": ["beat"]} if k >= len(lines) - 2 else {})})
    return {"guest": guest, "lines": out}


def prechecked(lines: list[str] | None, check, source: str = "") -> list[str] | None:
    """Spark's fact lines that pass the post's own fact-check (fma/verify.Verifier.sentence), repaired as it
    repairs them; None when fewer than three survive. 11 Nov 2026: a duo line said "a massive $1.4 trillion" and
    layer 1 dropped the whole duo after it was written, too late for any fallback; checked here, a failed line is
    left out or the card's own lines are used instead."""
    if not lines or check is None:
        return lines
    kept = [t for t in (check(x) for x in lines) if t]
    if source:          # the final check's own source rules ("the story says 'nearly 28'; keep 'nearly'")
        kept = [t for t in kept if not ceiling_problems([{"who": "spark", "text": t}], source)]
    if len(kept) < len(lines):
        log.info("duo pre-check kept %d of %d fact lines", len(kept), len(lines))
    return kept if len(kept) >= 3 else None


def top_up(chain, post: dict, slots: int, min_seconds: float = 300.0) -> dict:
    """After the fact-check: every story that will get a Reel has a duo. 12 Nov 2026: duos are written before the
    checks, for the best-scored stories; two of those lost their cards in the checks, a fifth story was promoted
    into a Reel slot, and it had no duo. Spark's lines here are the card's own, which both check layers have
    already passed; the guest's jokes state no facts and are checked in code like any others. Skipped when the
    run is nearly out of time: a plain Reel beats a lost post."""
    from .story_reel import card_stories
    for _n, sec in card_stories(post, limit=slots):
        card = sec.get("card") or {}
        if not (card.get("ask") or "").strip():      # 8 Dec 2026: every Reel ends on a question (7 Dec's Reel 2 had none)
            card["ask"] = "What do you make of this?" if is_sensitive(sec) else "Big deal, or not?"
        if card.get("duo"):
            continue
        duo = None
        if hasattr(chain, "time_left") and chain.time_left() < min_seconds:
            log.warning("no time left to write a duo for %r", sec.get("title"))
        else:
            try:
                duo = write(chain, sec, card, card_only=True)
            except Exception as exc:  # noqa: BLE001 - a missing duo never costs the post
                log.warning("duo top-up for %r failed: %s", sec.get("title"), exc)
        if not duo:
            duo = stock_duo(card, pick_guest(sec))     # 3 Dec 2026: never Spark alone
            if duo:
                log.warning("stock duo for %r (no written duo passed)", sec.get("title"))
        if duo:
            card["duo"] = duo
            log.info("duo written after the checks for %r", sec.get("title"))
    return post


def write(chain, section: dict, card: dict, check=None, card_only: bool = False) -> dict | None:
    """The duo script for one story, or None: facts, then jokes, then assembly; the whole script must pass
    problems() and the comedy editor's bar (punch_up). With `check`, Spark's facts are fact-checked first."""
    if is_grave(section):
        log.warning("no duo for %r: people were killed, abused or badly hurt", section.get("title"))
        return None
    guest = pick_guest(section)
    story = " ".join(section.get("paragraphs", []))
    lines = card_facts(card) if card_only else         (prechecked(facts_step(chain, section), check, story) or prechecked(card_facts(card), check, story))
    if not lines:
        # 15 Nov 2026: this exit was silent, so a plain Reel left no reason in the run log
        log.warning("no duo for %r: %s", section.get("title"),
                    "fewer than 3 card lines are 6-16 plain words with a citation" if card_only
                    else "neither the facts step nor the card gave 3 checked lines")
        return None
    lines = lines[:STORY_FACTS]        # 8 Nov 2026: three facts leave room for the banter in 45 s
    gentle = is_sensitive(section)       # 9 Nov 2026: jokes stay off private life; Spark makes no comebacks
    jokes = jokes_step(chain, guest, lines, sensitive=gentle)   # 11 Nov: known before the jokes, not after
    if not jokes:
        return None
    duo = assemble(guest, lines, jokes)
    if gentle:
        duo["sensitive"] = True
    bad = problems(duo) + ceiling_problems(duo["lines"], " ".join(section.get("paragraphs", [])))
    guest_lines = {f"line {k + 1}:" for k, ln in enumerate(duo["lines"]) if ln.get("who") == "guest"}
    if bad and all(any(p.startswith(t) for t in guest_lines) for p in bad):
        # 19 Nov 2026: one bad joke line cost the lead story its duo; only the guest's lines failed, so the jokes
        # get one more try before the duo is given up
        log.info("duo script for %r: only guest lines failed (%s); writing the jokes once more",
                 section.get("title"), "; ".join(bad))
        jokes = jokes_step(chain, guest, lines, sensitive=gentle)
        if not jokes:
            return None
        duo = assemble(guest, lines, jokes)
        if gentle:
            duo["sensitive"] = True
        bad = problems(duo) + ceiling_problems(duo["lines"], " ".join(section.get("paragraphs", [])))
    if bad:
        log.warning("duo script for %r failed the final check: %s", section.get("title"), "; ".join(bad))
        return None
    # 8 Dec 2026: the hook loop (fma/hook_loop.py) takes the banter's place: the comeback and topper held the second
    # fact back to about 12 s, twice as long as the average viewer stays. The banter is only for a script the editor
    # doesn't find funny enough without it.
    done = punch_up(chain, duo, section)
    if done:
        from . import hook_loop
        loop = hook_loop.write(chain, done)
        return {**done, "loop": loop} if loop else done
    talk = None if duo.get("sensitive") else banter_step(chain, duo)
    if not talk:
        return None
    if talk and fits(talk, card):
        duo = talk
    else:
        log.info("duo banter for %r would run too long", section.get("title"))
        return None
    return punch_up(chain, duo, section)


def card_facts(card: dict) -> list[str] | None:
    """The fallback when the facts step gives up (10 Nov 2026: false alarms cost three of four stories their duo):
    Spark's lines from the Reel card's own hook and points, which carry their citations and go through both
    fact-check layers like any duo line. Only lines that keep the duo's own limits are used; fewer than three, None."""
    out = []
    for t in [card.get("hook") or "", *(card.get("points") or [])]:
        t = simplify(t)        # 15 Nov 2026: swap first, then judge; "revenue" has an exact plain swap ("sales")
        n = len(plain(t).split())
        if re.search(r"\[S\d+\]", t) and 6 <= n <= LINE_WORDS and not any(
                w.replace("‑", "-") in HARD_WORDS for w in re.findall(r"[a-z0-9]+(?:[-‑][a-z0-9]+)*", plain(t).lower())):
            out.append(t)
    if out and len(plain(out[0]).split()) > HOOK_WORDS:
        out = out[1:] if len(out) > 3 else out
    return out[:STORY_FACTS] if len(out) >= 3 else None


STORY_FACTS = 3
HOOK_WORDS = 12          # Spark's first line: about 4 s at the locked voice's pace
SAFE_SECONDS = 40.5      # pacing target 32-38 s; the estimate ran up to 1.8 s short on 8 Nov 2026; render cap 45 s
LINE_WORDS = 16          # 9 Nov 2026 pacing: no spoken fact longer than about 5 s


def fits(duo: dict, card: dict) -> bool:
    """True when the Reel, with its question, outro and the longest closing, should come in under the cap."""
    from .manual import duo_seconds
    longest = max(range(len(SIGN_OFFS)), key=lambda i: len(SIGN_OFFS[i][0] + SIGN_OFFS[i][1]))
    return duo_seconds({**card, "duo": duo}, pick=longest) <= SAFE_SECONDS


def script(card: dict, outro: str, pick: int = 0, loop: bool = False) -> tuple[str, list[tuple]]:
    """The duo as duo_reel takes it: (guest, [(who, text, *tags)]), with the card's question, the outro and the
    sign-off added (pick chooses which one: see sign_off). Citations stay in the text; the Reel strips them for
    speech and captions."""
    duo = card["duo"]
    guest = duo["guest"]
    from .hook_loop import weave         # 8 Dec 2026: hook, rehook, rehook, question
    lines = [(guest if ln["who"] == "guest" else "spark", ln["text"], *ln.get("fx", []))
             for ln in (weave(duo) if loop else duo["lines"])]
    hook = plain(card.get("hook") or "")
    if loop and duo.get("lost_hook") and hook and len(hook.split()) <= HOOK_WORDS + 2:
        # 7 Dec's Reel 1 opened "Musk and Prince amplified the fear" and never said what fear: the fact-check had cut
        # its first line. The card's hook has passed both checks.
        lines.insert(0, ("spark", card["hook"]))
    if not (card.get("ask") or "").strip():
        from .voice import OUTRO, OUTRO_NO_ASK
        outro = OUTRO_NO_ASK if outro == OUTRO else outro    # no question: nothing to "tell us in the comments"
    close = ((card.get("ask") or "").strip() + " " + outro).strip()
    lines.append(("spark", close))
    if card.get("arm") == "short-close":
        # A test arm (15 Nov 2026, config "experiment"): the Reel ends on the question and the name, without the
        # tagline and comeback. Every source we read says end on the payoff with one ask; ours ends with three
        # more lines. Measured against the normal close by the learning loop's "test arm" feature.
        lines.append(SIGN_OFF[0])
        return guest, lines
    if guest == "solo":                  # 8 Nov 2026, Pavan: a straight report, Spark alone, no jokes: just the name
        lines.append(SIGN_OFF[0])
    else:
        lines += [tuple(guest if x == "guest" else x for x in s[:1]) + s[1:] for s in sign_off(pick)]
    return guest, lines


def takes(card: dict, outro: str, order: list[int]):
    """(guest, lines, pattern) for each way to tell this story, best first; the caller takes the first that fits the
    length cap. 8 Dec 2026, Pavan: every Reel gets the hook, rehook, rehook, question pattern, so a long story is cut
    (hook_loop.shorten) before the pattern is dropped. `pattern` says whether it is really in."""
    from .hook_loop import CUTS, shorten, woven
    seen = []
    for cut in range(CUTS + 1):
        duo = shorten(card["duo"], cut)
        if duo in seen:
            continue
        seen.append(duo)
        pattern = woven(duo)
        if not pattern and cut:
            continue
        for pick in order:
            yield *script({**card, "duo": duo}, outro, pick=pick, loop=True), pattern
    for pick in order:
        yield *script(card, outro, pick=pick), False


def solo_script(card: dict, outro: str):
    """Spark reports the card alone, for a story with no duo (15 Nov 2026: the still card Reel used for these was
    38-54% still frames, and still Reels are the ones viewers leave). Every line is one of the card's own checked
    lines. Yields scripts from fullest to shortest, so the caller can take the first that fits the length cap."""
    facts = [t for t in [card.get("hook"), *(card.get("points") or [])] if t]
    seen = []
    for body in ([*facts, card["take"]] if card.get("take") else None, facts, facts[:3], facts[:2]):
        if not body or len(body) < 2 or body in seen:
            continue
        seen.append(body)
        duo = {"guest": "solo", "lines": [{"who": "spark", "text": t} for t in body]}
        yield script({**card, "duo": duo}, outro)[1]


EDITOR_SYSTEM = """You are the head comedy writer on a short-video news show. You punch up jokes and you are honest
about whether they are funny. You reply with one JSON object and nothing else."""


def editor_prompt(duo: dict, section: dict) -> str:
    rows = "\n".join(f"{k + 1}. {('SPARK' if is_fact(ln) else 'SPARK (comeback)' if ln['who'] == 'spark' else duo['guest'].upper())}: "
                     f"{plain(ln['text'])}" for k, ln in enumerate(duo["lines"]))
    persona = ("a grumpy old T. rex in reading glasses: jokes about being old, a fossil, extinct" if duo["guest"] == "rex"
               else "a dry, sceptical blue box: deadpan, unimpressed, jokes about being a box")
    return f"""A 40-second news double act. Spark tells the story (those SPARK lines are fixed: they are fact-checked).
A "SPARK (comeback)" line is Spark answering the guest: no facts, and you may rewrite it.
The guest is {persona}.

{rows}

YOUR JOB
1. Rewrite the GUEST lines and any comebacks to make them genuinely funny, in the same places. It should feel
   like two characters talking to each other, not a list of one-liners: a reaction follows from the line just
   before it, a comeback answers it, and the last guest line pays off an earlier joke. Plain everyday words. NO
   numbers, NO names of people, companies, places or products, NO new facts. The guest calls itself a box or a
   fossil at most once. Never punch down at people. Comparisons must point the right way. HEALTHY COMEDY (Pavan, 9 Nov 2026): kind and clean, the kind a family watches together. Never sexual or suggestive, never violent, never mean or insulting, no swearing, no drink or drugs. Never joke about anyone's private life (affairs, dating, marriage, family), illness, death, crime victims, religion, nationality or any group of people. Tease the situation: the company, the product, the memo, the meeting, the tech, or the guest itself.
   A line that is already
   funny, keep it.
2. DECENCY VETO: if any line is sexual or suggestive, violent, mean, or jokes about someone's private life,
   score 0 whatever else is good.
3. Then score the WHOLE script, honestly, 1 to 10: would a 25-year-old scrolling Instagram laugh at least twice,
   and would they quote a line to a friend? (5 = mildly amusing, 7 = good, 9 = would share it.) Approved example
   for scale, scored 8: "They can move? I've seen glaciers move faster." / "Even I did my paperwork. And I'm extinct."
   Real lines for scale, scored 4 (they react, but nobody laughs or would repeat them): "So the model does the work,
   huh?" / "Improving that fast? Even I can't keep up." / "Printer jams. Thrilling." / "Still no hands, same old
   box." A line that only restates the fact with a question mark, or a joke that needs explaining, is a 4.
   CONTINUITY (Pavan, 10 Dec 2026): a script whose lines don't each follow from the one before, or that doesn't
   build to a payoff, scores at most 5, however good its single jokes. Example of a break, scored 4: Spark "It
   handles the heavy lifting for you." / guest "It knows my taste?" (nobody said taste).

Reply as {{"guest_lines": ["...", "..."], "comebacks": ["..."], "score": 7, "why": "one sentence"}}
("comebacks" has one entry per comeback line, in order; leave it [] if there are none.)"""


EDITOR_BAR = 6     # out of 10: below this the story keeps its ordinary Reel


def punch_up(chain, duo: dict, section: dict) -> dict | None:
    """The comedy editor's pass: rewrite the guest's lines and score the script. Returns the duo with the better
    guest lines and the editor's score, or None when the script is still not funny enough (under EDITOR_BAR)."""
    try:
        x = chain.ask_json(EDITOR_SYSTEM, editor_prompt(duo, section), temperature=0.8, careful=True)
    except Exception as exc:  # noqa: BLE001 - without the editor the writer's own script is not trusted to be funny
        log.warning("comedy editor failed on %r: %s", section.get("title"), exc)
        return None
    if not isinstance(x, dict):
        return None
    new = [str(t).strip() for t in x.get("guest_lines") or [] if str(t).strip()]
    backs = [str(t).strip() for t in x.get("comebacks") or [] if str(t).strip()]
    slots = [k for k, ln in enumerate(duo["lines"]) if ln["who"] == "guest"]
    cslots = [k for k, ln in enumerate(duo["lines"]) if ln.get("kind") == "comeback"]
    out = duo
    if len(new) == len(slots):
        trial = {**duo, "lines": [dict(ln) for ln in duo["lines"]]}
        for k, t in zip(slots, new):
            trial["lines"][k]["text"] = simplify(t)
        if len(backs) == len(cslots):
            for k, t in zip(cslots, backs):
                trial["lines"][k]["text"] = simplify(t)
        stale = stale_phrases(duo["guest"])
        worn = any(is_stale(trial["lines"][k]["text"], stale) and not is_stale(duo["lines"][k]["text"], stale)
                   for k in slots)
        if not problems(trial) and not worn:   # the editor's lines must pass every rule the writer's did
            out = trial
    try:
        score = int(round(float(x.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    log.info("comedy editor scored %r %d/10: %s", section.get("title"), score, str(x.get("why") or "")[:160])
    if score < EDITOR_BAR:
        return None
    return {**out, "laughs": score, "laughs_why": str(x.get("why") or "")[:200]}
