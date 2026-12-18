"""Listen back to every spoken line before it goes in a Reel (10 Dec 2026).

Pavan, on the faceless page and for every page: "voices are expression less, there is no continuity... unnecessary
pauses in voices, also, few words pronounced wrong or with wrong expression change the meaning and sentence, ensure
this all the time". So each line, once spoken, is checked three ways:

1. words: a small speech model (fma/timing.py, faster-whisper) writes down what it hears, and every plain script
   word must be in it. A word it hears differently is a wrong word, unless it is a name or a number, which the
   model often spells its own way: those are listed as unverified, never passed silently and never failed.
2. pauses: no silence inside a line longer than MAX_PAUSE (voice.squeeze already holds it to 0.32 s).
3. expression: the pitch must move. A read whose pitch barely moves is flat. Measured as the spread of the voice's
   pitch in semitones (the middle 80% of voiced frames).

A line that fails is spoken again once at another speed (a different take); the better take is kept and what is
still wrong is written in the Reel's record, so the health check can FAIL it.
"""
from __future__ import annotations

import difflib
import functools
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

MAX_PAUSE = 0.40        # seconds of silence inside a line; voice.squeeze cuts to 0.32 s
FLAT = 2.0              # semitones; under this a line is read flat (measured on our voices, see tests/test_readback)
HOP = 0.01
NUM = re.compile(r"\d")
SMALL = {"a", "an", "the", "of", "to", "in", "on", "at", "and", "or", "is", "it", "s", "i", "im"}


NUMBERS = {w: str(k) for k, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def _norm(w: str) -> str:
    n = re.sub(r"[^a-z0-9]", "", w.lower())
    return NUMBERS.get(n, n)          # the model writes "Five Minute AI" as "5 Minute AI"


def _words(text: str) -> list[tuple[str, str]]:
    """(as written, normalised) for each word of a line, citation marks gone; "third-party" is two words, as the
    speech model writes it."""
    text = re.sub(r"\[S\d+\]", "", text)
    return [(w.strip(".'’"), _norm(w)) for w in re.findall(r"[\w$%'’.]+", text) if _norm(w)]


def foreign(text: str) -> bool:
    """Letters outside the Latin alphabet (15 Dec 2026: a small model reworded a joke as "I have" plus two Chinese
    characters, and the check heard "I have" and passed it)."""
    return any(c.isalpha() and ord(c) > 0x24F for c in text)


def _close(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


CLOSE = 0.6     # a heard word this close to the script word may be the model's spelling ("Kimi" / "Kimmy",
                # "assistants" / "assistance"): a human checks it. Further off ("why" / "where") is a wrong word.


@functools.lru_cache(maxsize=1)
def common_words(folder: Path | None = None) -> frozenset[str]:
    """Words our own posts write in lower case, at least twice, outside web addresses. A capital on a line's first word
    only starts the sentence when the word is one of these. 18 Dec 2026: "Mistral 5 Nano shows..." was heard as "Mr. 5"
    in its own short clip and failed the Reel as a wrong word, while every name later in a line is only unverified; the
    same speech model heard "Mistral" right across the whole Reel."""
    if folder is None:
        from .config import ROOT
        folder = ROOT / "content" / "posts"
    seen: Counter = Counter()

    def prose(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k not in ("url", "urls", "slug", "image", "id", "links", "sources", "source_id"):
                    yield from prose(v)
        elif isinstance(o, list):
            for v in o:
                yield from prose(v)
        elif isinstance(o, str) and " " in o:
            yield o

    for p in sorted(Path(folder).glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for s in prose(data):
            s = re.sub(r"\S*(?:://|/|\.[a-z]{2,}\b)\S*", " ", s)          # addresses: "mistral.ai", "a/b"
            seen.update(re.findall(r"(?<![\w.-])([a-z][a-z'’]+)(?![\w-])", s))
    return frozenset(w for w, n in seen.items() if n >= 2)


def _starts_with_name(w: str) -> bool:
    common = common_words()
    return bool(common) and w[:1].isupper() and _norm(w) not in common and w.lower().strip("'’s") not in common


def words(text: str, heard: list[str]) -> dict:
    """Which script words the model did not hear as written. A word it heard as a clearly different word, or not at
    all, is wrong. A near miss, a name or a number is only unverified: listed for a human ear, never passed silently.
    Words split or joined differently ("endpoint" / "end point", "cyber tests" / "Cybertests") are the same."""
    script = _words(text)
    got = [_norm(w) for w in re.findall(r"[\w$%'’.]+", " ".join(heard)) if _norm(w)]
    a = [n for _, n in script]
    wrong, unsure = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, got, autojunk=False).get_opcodes():
        if op in ("equal", "insert") or "".join(a[i1:i2]) == "".join(got[j1:j2]):
            continue
        for i in range(i1, i2):
            w, n = script[i]
            if n in SMALL:
                continue
            near = max((_close(n, g) for g in got[j1:j2]), default=0.0)
            joined = any(n in g and len(g) > len(n) for g in got[j1:j2])
            name = (i > 0 and w[:1].isupper()) or (i == 0 and _starts_with_name(w)) or bool(re.search(r"[a-z][A-Z]", w)) or w.isupper()
            ok_ish = name or NUM.search(w) or "$" in w or near >= CLOSE or joined
            (unsure if ok_ish else wrong).append(w)
    return {"wrong": wrong, "unverified": unsure}


def longest_pause(s: np.ndarray, sr: int, floor: float = 0.012) -> float:
    """The longest silence inside the line (leading and trailing silence don't count)."""
    hop = int(sr * HOP)
    n = len(s) // hop
    if n < 3:
        return 0.0
    quiet = np.sqrt(np.mean(s[: n * hop].reshape(n, hop) ** 2, axis=1)) < floor
    loud = np.flatnonzero(~quiet)
    if not len(loud):
        return 0.0
    best = run = 0
    for q in quiet[loud[0]:loud[-1] + 1]:
        run = run + 1 if q else 0
        best = max(best, run)
    return best * HOP


def pitch(s: np.ndarray, sr: int, lo: float = 70.0, hi: float = 400.0) -> np.ndarray:
    """Pitch in Hz of each voiced 40 ms frame (plain autocorrelation; enough to tell a moving voice from a flat one)."""
    n, hop = int(0.04 * sr), int(0.01 * sr)
    a, b = int(sr / hi), int(sr / lo)
    out = []
    for i in range(0, len(s) - n, hop):
        f = s[i:i + n].astype(np.float64)
        if np.sqrt(np.mean(f * f)) < 0.02:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] <= 0:
            continue
        k = a + int(np.argmax(ac[a:b]))
        if ac[k] / ac[0] > 0.5:            # clearly periodic: a voiced sound
            out.append(sr / k)
    return np.array(out)


def spread(s: np.ndarray, sr: int) -> float | None:
    """How far the pitch moves, in semitones, across the middle 80% of voiced frames. None when too short to tell."""
    f = pitch(s, sr)
    if len(f) < 10:
        return None
    st = 12 * np.log2(f / np.median(f))
    lo, hi = np.percentile(st, [10, 90])
    return round(float(hi - lo), 2)


def check(s: np.ndarray, sr: int, text: str, heard: list[str] | None) -> dict:
    """The three checks on one spoken line. `heard` None means the speech model wasn't there: words unchecked."""
    w = words(text, heard) if heard is not None else {"wrong": [], "unverified": ["(not listened)"]}
    p, e = longest_pause(s, sr), spread(s, sr)
    fails = []
    if foreign(text):      # the comparison below only knows Latin letters, so it would pass these unheard
        fails.append("letters an English voice can't read")
    if w["wrong"]:
        fails.append("wrong words: " + ", ".join(w["wrong"]))
    if p > MAX_PAUSE:
        fails.append(f"a {p:.2f} s pause")
    if e is not None and e < FLAT:
        fails.append(f"flat read ({e} semitones)")
    return {"text": text, "heard": " ".join(heard or [])[:120], **w, "pause": round(p, 2), "spread": e, "fails": fails}


def better(a: dict, b: dict) -> bool:
    """Is take `b` better than take `a`: fewer problems, then fewer wrong words, then more expression."""
    key = lambda c: (len(c["fails"]), len(c["wrong"]), -(c["spread"] or 0))  # noqa: E731
    return key(b) < key(a)


def summary(lines: list[dict]) -> dict:
    """The Reel's record: ok only when every line passes."""
    bad = [{"line": i + 1, "text": c["text"][:60], "heard": c.get("heard", "")[:80], "fails": c["fails"]} for i, c in enumerate(lines) if c["fails"]]
    unsure = sorted({w for c in lines for w in c["unverified"]})
    spreads = [c["spread"] for c in lines if c["spread"] is not None]
    return {"ok": not bad, "lines": len(lines), "bad": bad, "unverified": unsure,
            "flattest": min(spreads) if spreads else None, "longest_pause": max((c["pause"] for c in lines), default=0)}


def take(say, text: str, who: str | None, listen=None) -> tuple[np.ndarray, list | None, dict]:
    """Speak a line, listen to it and check it; a failing line gets one more take at another speed and the better
    take is kept. Returns (samples, heard words with start times or None, the check). `listen` is the speech model
    (fma/timing.listen); None or a model that isn't there leaves the words unchecked."""
    from . import voice
    s = say(text, voice=who)
    got = listen(s, voice.SR) if listen else None
    chk = check(s, voice.SR, text, [w for w, _ in got] if got is not None else None)
    if chk["fails"]:
        s2 = say(text, voice=who, speed=voice.SPEED * 0.92)
        got2 = listen(s2, voice.SR) if listen else None
        chk2 = check(s2, voice.SR, text, [w for w, _ in got2] if got2 is not None else None)
        if better(chk, chk2):
            s, got, chk = s2, got2, chk2
        chk["retake"] = True
    return s, got, chk


def write(path, lines: list[dict]) -> dict:
    """Write the Reel's record next to the video (the site reads and removes it, like fma/bgm.py's)."""
    import json
    from pathlib import Path
    rec = summary(lines)
    Path(path).write_text(json.dumps(rec), encoding="utf-8")
    return rec


def record_for(video):
    return video.with_suffix(".voice.json")
