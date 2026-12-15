"""A line the voice can't say right is reworded before the post is saved (15 Dec 2026).

Pavan, asked whether a line that fails both takes should be reworded automatically: "yes, add rewording going forward".
fma/readback.py speaks every Reel line twice if need be and flags what still fails ("Save your sigh for this one" was
heard as "side" in three Reels), but the render job has no writer, so a flagged line went out as it was. This runs in the
morning run, right after the post is written: each Reel's lines are spoken and listened to, and a line that fails both
takes gets a new wording that is spoken and listened to as well. The script itself changes, so the captions, the voice and
every later render agree.

A new wording is used only when the voice says it right AND it passes the rules the old line passed:
- a joke, a comeback: every rule of duo_desk.problems(), decency included; if the writer has nothing, a stock reaction;
- a fact: only the flagged words may change. Same citation, numbers, names, limits and "not"; the fact-checker passes it;
  and a model confirms it means the same. Otherwise the checked wording stays and the health check flags it;
- the closing question: still one question, with no new name or number.

    python -m fma.reword YYYY-MM-DD     reword the day's Reel lines in content/posts (daily.yml)
    python -m fma.reword stock          speak every fixed line in the code and list the ones the voice gets wrong
"""
from __future__ import annotations

import json
import logging
import re
import sys
import time

from .social import plain

log = logging.getLogger(__name__)

BUDGET = 10 * 60         # seconds for the whole day's lines; what isn't reached stays as written
OPTIONS = 4
SYSTEM = ("You fix single lines of a spoken news video so a text-to-speech voice can say them clearly. You never add a "
          "fact, a name or a number. You reply with one JSON object and nothing else.")
JOKE = """The text-to-speech voice says one line of this short comedy news script wrongly.

{rows}

THE LINE: "{line}"
THE VOICE GETS WRONG: {wrong}
Write {n} new versions of that line, best first. Keep the same joke and the same tone, and make it answer the line just
before it. Use other words instead of: {wrong}. At most {most} words. Plain everyday words that are easy to say aloud.
No numbers, no names of people, companies, places or products, no new facts. Kind, clean humour.
Reply as {{"options": ["...", "..."]}}"""
FACT = """The text-to-speech voice says one line of a news video wrongly.

THE LINE: "{line}"
THE VOICE GETS WRONG: {wrong}
Write {n} new versions, best first. Change ONLY the words the voice gets wrong, each for a plain word that means exactly
the same here. Keep every other word, number and name as it is. The fact must not change at all.
Reply as {{"options": ["...", "..."]}}"""
ASK = """The text-to-speech voice says the closing question of a news video wrongly.

THE QUESTION: "{line}"
THE VOICE GETS WRONG: {wrong}
Write {n} new versions, best first: the same question in other words, without: {wrong}. One short question ending in "?",
at most {most} words, with no new name, number or claim.
Reply as {{"options": ["...", "..."]}}"""
SAME = """A: "{old}"
B: "{new}"
Do A and B state exactly the same fact, with nothing added, lost, made stronger or made weaker?
Reply as {{"same": true}} or {{"same": false}}"""

CITE = re.compile(r"\[S\d+\]")
LIMITS = re.compile(r"\b(at least|at most|more than|less than|over|under|up to|as many as|nearly|about|around|almost|not|no|never|"
                    r"without|may|might|could|would|will|plans?|says?|said|claims?|alleged|accused|only)\b|n['’]t\b", re.I)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9'’]*", plain(text).lower())


def _names(text: str, story: str) -> list[str]:
    """Capitalised words the story never writes in lower case: names, not ordinary words that start a sentence."""
    ordinary = set(re.findall(r"\b[a-z][a-z'’]*\b", story))
    return sorted(w for w in re.findall(r"\b[A-Z][\w'’]*", plain(text)) if w.lower() not in ordinary)


def same_fact(old: str, new: str, wrong: list[str], story: str) -> bool:
    """By code alone: nothing but the flagged words changed, and nothing that carries the fact changed at all."""
    if CITE.findall(old) != CITE.findall(new) or re.findall(r"\d[\d.,]*", plain(old)) != re.findall(r"\d[\d.,]*", plain(new)):
        return False
    if [m.group(0).lower() for m in LIMITS.finditer(plain(old))] != [m.group(0).lower() for m in LIMITS.finditer(plain(new))]:
        return False
    if _names(old, story) != _names(new, story):
        return False
    a, b, bad = _tokens(old), _tokens(new), {t for w in wrong for t in _tokens(w)}
    lost = [t for t in a if t not in b]
    return bool(lost) and all(t in bad for t in lost) and len([t for t in b if t not in a]) <= 3 * len(lost)


def whole(text: str) -> bool:
    """A finished English line: no other alphabet, no emoji or markup, at least two words, and it ends like a sentence."""
    from .readback import foreign
    return (not foreign(text) and bool(re.fullmatch(r"[\w\s.,!?'’\"“”:;…$%&()\[\]‑–—-]+[.!?…\]]", text))
            and len(plain(text).split()) >= 2)


def _options(chain, prompt: str, temperature: float) -> list[str]:
    if not chain:
        return []
    try:
        x = chain.ask_json(SYSTEM, prompt, temperature=temperature)
    except Exception as exc:  # noqa: BLE001 - without a writer a joke still has the stock reactions
        log.warning("no rewording from the writer: %s", str(exc)[:200])
        return []
    got = x.get("options") if isinstance(x, dict) else None
    said = [t.strip().strip('"“”').strip() for t in got or [] if isinstance(t, str)]
    return [t for t in said if whole(t)]


def _wrong(chk: dict) -> str:
    return ", ".join(f'"{w}"' for w in chk["wrong"]) or "the whole line (" + "; ".join(chk["fails"]) + ")"


def _with(duo: dict, k: int, text: str) -> dict:
    return {**duo, "lines": [{**ln, "text": text} if i == k else ln for i, ln in enumerate(duo["lines"])]}


def new_joke(chain, duo: dict, k: int, chk: dict, speak) -> str | None:
    from .duo_desk import STOCK, joke_problems, problems
    ln, guest, gentle = duo["lines"][k], duo["guest"], bool(duo.get("sensitive"))
    before, old = set(problems(duo)), ln["text"]
    n = len(plain(old).split())
    rows = "\n".join(f"{'SPARK' if x['who'] == 'spark' else guest.upper()}: {plain(x['text'])}" for x in duo["lines"])
    cands = _options(chain, JOKE.format(rows=rows, line=plain(old), wrong=_wrong(chk), n=OPTIONS, most=n + 2), 0.7)
    cands = [c for c in cands if len(c.split()) <= n + 2]
    if ln["who"] == "guest":           # a stock reaction suits any line; a comeback that answers a joke has none
        cands += [t for t in STOCK.get(guest, []) if t not in {x["text"] for x in duo["lines"]}]
    bad = {t for w in chk["wrong"] for t in _tokens(w)}
    for c in cands:
        if bad & set(_tokens(c)) or joke_problems(c, gentle) or set(problems(_with(duo, k, c))) - before:
            continue
        if not speak(ln["who"], c)["fails"]:
            return c
    return None


def new_fact(chain, duo: dict, k: int, chk: dict, speak, story: str, check) -> str | None:
    from .duo_desk import ceiling_problems, problems
    old = duo["lines"][k]["text"]
    if not chk["wrong"] or check is None:
        return None
    before = set(problems(duo))
    for c in _options(chain, FACT.format(line=old, wrong=_wrong(chk), n=OPTIONS), 0.3):
        if not CITE.search(c):         # the writer often leaves the marker out; it belongs to the sentence, not the words
            c = c.rstrip(". ") + "".join(CITE.findall(old)) + "."
        if not same_fact(old, c, chk["wrong"], story) or set(problems(_with(duo, k, c))) - before:
            continue
        if ceiling_problems([{"who": "spark", "text": c}], story) or check(c) != c or speak("spark", c)["fails"]:
            continue
        try:
            same = chain.ask_json(SYSTEM, SAME.format(old=plain(old), new=plain(c)), temperature=0.0, careful=True)
        except Exception:  # noqa: BLE001 - unconfirmed means unused
            return None
        if isinstance(same, dict) and same.get("same") is True:
            return c
    return None


def new_ask(chain, card: dict, chk: dict, speak_close, story: str) -> str | None:
    old = card["ask"]
    n = len(plain(old).split())
    bad = {t for w in chk["wrong"] for t in _tokens(w)}
    stock = ["What do you make of this?"] if (card.get("duo") or {}).get("sensitive") else ["Big deal, or not?", "What do you make of this?"]
    known = story + " " + plain(old)
    for c in _options(chain, ASK.format(line=plain(old), wrong=_wrong(chk), n=OPTIONS, most=n + 2), 0.5) + stock:
        c = CITE.sub("", c).strip()
        if not c.endswith("?") or c.count("?") != 1 or len(c.split()) > max(n + 2, 6) or bad & set(_tokens(c)):
            continue
        if set(re.findall(r"\d[\d.,]*", c)) - set(re.findall(r"\d[\d.,]*", plain(old))) or \
                any(w not in known for w in _names(c[:1].lower() + c[1:], story)):
            continue
        if c not in stock:
            c = c[:-1] + "".join(CITE.findall(old)) + "?"
        if not speak_close(c)["fails"]:
            return c
    return None


def reword_card(chain, card: dict, story: str, check, speak, left=lambda: 1.0) -> list[dict]:
    """Every line of one Reel, in place. Returns what changed and what still fails: {"old", "new" (or None), "fails"}."""
    from . import hook_loop, voice
    from .duo_desk import is_fact
    duo, out = card["duo"], []
    for k, ln in enumerate(duo["lines"]):
        if left() <= 0:
            return out
        chk = speak(ln["who"], ln["text"])
        if chk["fails"]:
            new = new_fact(chain, duo, k, chk, speak, story, check) if is_fact(ln) else new_joke(chain, duo, k, chk, speak)
            out.append({"old": ln["text"], "new": new, "fails": chk["fails"], "heard": chk.get("heard", "")})
            if new:
                ln["text"] = new

    def linking() -> list[dict]:       # the question and teases woven in at render time (fma/hook_loop.py)
        raw = {ln["text"] for ln in duo["lines"]}
        return [c for c in (speak(ln["who"], ln["text"]) for ln in hook_loop.weave(duo) if ln["text"] not in raw) if c["fails"]]

    flagged = {o["old"] for o in out if not o["new"]}
    bad = [c for c in (linking() if left() > 0 else []) if not any(c["text"].startswith(plain(t)) for t in flagged)]
    if bad:
        first, kept = duo.get("loop"), None
        for loop in [dict(zip(hook_loop.MAX_WORDS, b)) for b in hook_loop.BANK]:
            if left() <= 0:
                break
            if loop == first:
                continue
            duo["loop"] = loop
            if not linking():
                kept = loop
                break
        if not kept:
            duo.pop("loop", None)
            if first:
                duo["loop"] = first
        out += [{"old": c["text"], "new": " / ".join(kept.values()) if kept else None, "fails": c["fails"],
                 "heard": c.get("heard", "")} for c in bad]

    if (card.get("ask") or "").strip() and left() > 0:
        close = lambda a: speak("spark", a.strip() + " " + voice.outro(a))  # noqa: E731
        chk = close(card["ask"])
        if chk["fails"]:
            new = new_ask(chain, card, chk, close, story)
            out.append({"old": card["ask"], "new": new, "fails": chk["fails"], "heard": chk.get("heard", "")})
            if new:
                card["ask"] = new
    return out


def speaker(guest: str):
    """speak(who, text) -> the check of the better of two takes, in the voice the Reel will use."""
    from . import readback, timing, voice
    from .duo_reel import GUESTS, SPARK_VOICE
    done: dict[tuple, dict] = {}

    def speak(who: str, text: str) -> dict:
        key = ("spark" if who == "spark" else guest, plain(text))
        if key not in done:
            v = SPARK_VOICE if key[0] == "spark" else GUESTS[guest]["voice"]
            done[key] = readback.take(voice.say, key[1], v, timing.listen)[2]
        return done[key]
    return speak


def ready() -> str:
    """Why the lines can't be checked here, or "" when they can."""
    from . import timing, voice
    if not voice.available():
        return "the voice model isn't here"
    return "" if timing.available() else "the speech model isn't here"


def _save(path, data) -> None:
    """Whole or not at all: the step can be stopped at its time limit, and the post must still be readable."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def day(date: str, chain, root=None, budget: float = BUDGET) -> list[dict]:
    """Reword the day's Reel lines in its post file. Saved story by story, so a run cut short keeps what it did."""
    from . import config
    from .pipeline import load_json
    from .social_queue import reel_slots
    from .story_reel import card_stories
    from .verify import Verifier, cites
    root = root or config.ROOT
    path, rep_path = root / "content/posts" / f"{date}.json", root / "content/reports" / f"{date}.json"
    post, report = load_json(path, None), load_json(rep_path, None)
    if not post:
        raise SystemExit(f"no post for {date}")
    sources = load_json(root / "data/sources" / f"{date}.json", [])
    end, changes = time.monotonic() + budget, []
    if chain is not None and hasattr(chain, "deadline"):
        chain.deadline = end
    left = lambda: end - time.monotonic()  # noqa: E731
    for n, sec in card_stories(post, limit=len(reel_slots(config.site_config()))):
        card = sec.get("card") or {}
        if not card.get("duo"):
            continue
        if left() <= 0:
            print("::warning::Rewording ran out of time: some Reel lines were not checked")
            break
        ids = list(dict.fromkeys(i for t in [*sec.get("paragraphs", []), *[ln["text"] for ln in card["duo"]["lines"]]] for i in cites(t)))
        checker = Verifier(sources) if sources else None
        check = (lambda t, c=checker, i=ids: c.sentence(t, "reworded for the voice", i)) if checker else None
        found = reword_card(chain, card, " ".join(sec.get("paragraphs", [])), check, speaker(card["duo"]["guest"]), left)
        for c in found:
            c["story"] = n
            if c["new"] and report:           # the public verification log shows the words that are published
                for e in report.get("entries", []):
                    if e.get("text") == plain(c["old"]) and "duo" in str(e.get("where")):
                        e.update(text=plain(c["new"]), before_voice=plain(c["old"]))
        if any(c["new"] for c in found):
            _save(path, post)
            if report:
                _save(rep_path, report)
        changes += found
    return changes


def stock_lines() -> list[tuple[str, str, str]]:
    """(guest or "spark", text, where) for every line the code itself can put in a Reel."""
    from . import voice
    from .duo_desk import SIGN_OFFS, STOCK
    from .hook_loop import BANK, GENTLE, SHORT
    out = [(g, t, "duo_desk.STOCK") for g, ts in STOCK.items() for t in ts]
    out += [(g, s[0], "duo_desk.SIGN_OFFS") for g in STOCK for s in SIGN_OFFS] + [("spark", s[1], "duo_desk.SIGN_OFFS") for s in SIGN_OFFS]
    out += [("spark", "Five Minute AI.", "duo_desk.sign_off")]
    for q, t1, t2 in [*BANK, SHORT]:
        out += [(g, q, "hook_loop") for g in STOCK] + [("spark", t1, "hook_loop"), ("spark", t2, "hook_loop")]
    out += [(g, GENTLE, "hook_loop.GENTLE") for g in STOCK]
    return out + [("spark", "Big deal, or not? " + voice.OUTRO, "outro"), ("spark", "What do you make of this? " + voice.OUTRO, "outro"),
                  ("spark", voice.OUTRO_NO_ASK, "outro")]


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 1:
        print(__doc__)
        return 2
    why = ready()
    if why:
        print(f"::warning::Reel lines not checked for rewording: {why}")
        return 0
    if argv[0] == "stock":
        speak, bad = {g: speaker(g) for g in ("doubt", "rex")}, 0
        for who, text, where in stock_lines():
            c = speak["doubt" if who == "spark" else who]("spark" if who == "spark" else "guest", text)
            bad += bool(c["fails"])
            print(f"{'FAIL' if c['fails'] else 'ok  '} {who:5} {text!r} heard {c['heard']!r} {'; '.join(c['fails'])} [{where}]", flush=True)
        print(f"{bad} failing")
        return 1 if bad else 0
    from . import config
    from .llm import Chain, providers_from_config
    changes = day(argv[0], Chain(providers_from_config(config.site_config())))
    print(f"Reel lines checked with the voice: {len(changes)} needed new words")     # a clean day says so too
    for c in changes:
        print(f"{'reworded' if c['new'] else 'STILL FAILS'}: {plain(c['old'])!r} (heard {c['heard']!r})" + (f" -> {plain(c['new'])!r}" if c["new"] else ""))
        if not c["new"]:
            print(f"::warning::The voice still gets a Reel line wrong: {plain(c['old'])[:120]} ({'; '.join(c['fails'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
