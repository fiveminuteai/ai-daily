"""The verification pass. Nothing is published that this module could not trace to the fetched source text.

Layer 1 (always, deterministic): every sentence must cite a source; every number and every proper name in
it must appear in the text of the source(s) it cites. Quotes must be verbatim. Chart values must be printed
in the chart's source. Anything that fails is dropped, and the drop is recorded in the report.

Layer 2 (optional): the model re-reads each surviving sentence next to its sources and flags anything
the sources don't actually support. Flagged sentences are dropped too.
"""
from __future__ import annotations

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from datetime import datetime

from .write import BASELINE_BLOCKS, HYPE_WORDS

CITE_RE = re.compile(r"\[(S\d+)\]")
ABBREV = ["U.S.", "U.K.", "U.N.", "e.g.", "i.e.", "Dr.", "Mr.", "Ms.", "Mrs.", "Inc.", "Corp.", "Ltd.", "vs.", "No.",
          "St.", "Jr.", "Co.", "approx.", "etc.", "Fig.", "Jan.", "Feb.", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
# Capitalised words that are fine without being in the source: generic acronyms and calendar words.
ALWAYS_OK = set(MONTHS + DAYS + """i ai a.i. us u.s. uk u.k. eu un ceo cto cfo api apis gpu gpus cpu cpus llm llms
phd ipo faq pdf html ui ux id ok tv pc pcs ios r&d hr it s&p q1 q2 q3 q4 ml nlp asr""".split())
# Ordinary words that often start a sentence; a capital letter here doesn't make them a name.
COMMON_STARTERS = set("""the a an this that these those it its they their them he she his her we our you your i in on at
for with by from as but and or so yet also still then now today tonight yesterday meanwhile however instead separately
elsewhere both each all some many most few several one two three four five six seven eight nine ten there here what when
where why how which who whose while after before since because if unless although though even only not no more less
such other another under over about according last next first second third earlier later overall together critics
experts analysts users people researchers companies developers engineers officials regulators workers customers
the investors employees governments lawmakers until within without during between among across against despite into
through toward towards per unlike like rather whether either neither nor just much any every none nothing something
someone everyone nobody this that thanks taken put asked based given by beyond behind below above near far long
offline online
they're it's we're you're there's here's that's what's i'm i've we've you've they've isn't aren't wasn't can't won't
don't doesn't didn't let's
sales staff loss site pretty demand half""".split())
# (the last row: the plain words the duo desk swaps in for jargon, fma/duo_desk.SWAPS, and its usual openers)
# Verbs that open a "Do this" line or a short takeaway ("Try the hosted API", "Scans Gmail for receipts"). At the start
# of a sentence they are instructions or actions, not names (1 Nov 2026: four card lines were dropped as "name 'Try'").
COMMON_STARTERS |= set("""try check consider focus watch use update review expect look read ask avoid compare keep plan
start stop test turn think note see learn switch protect secure delete change limit treat prepare follow verify audit
scan scans collect collects add adds let lets help helps make makes run runs send sends target targets steal steals
lower lowers raise raises build builds cut cuts give gives get gets take takes find finds show shows open opens move
moves pay pays offer offers ship ships launch launches release releases block blocks bring brings""".split())
# Question and negation openers of the Reel's lines ("Will you buy an AI pet?", "Don't count on it yet", 2 Nov 2026).
COMMON_STARTERS |= set("""will would should could can do does did is are was were has have had don't doesn't isn't
won't can't don’t doesn’t isn’t won’t can’t tech""".split())
COMMON_STARTERS |= {w.replace("'", "’") for w in COMMON_STARTERS}   # model text often uses curly apostrophes
# Endings that mark an ordinary English word ("Traditional", "Recent", "Providing") rather than a product or person.
ORDINARY_ENDINGS = ("ing", "ed", "al", "ly", "ent", "ant", "ive", "ion", "ions", "ous", "ful", "less", "able", "ible",
                    "ity", "ness", "ment", "ments", "ance", "ence", "ary", "ory", "ise", "ize", "ised", "ized")


def looks_ordinary(w: str) -> bool:
    return w.isalpha() and len(w) >= 5 and w[1:].islower() and w.lower().endswith(ORDINARY_ENDINGS)
MULTIPLIERS = {"trillion": ["trillion", "trn", "tn", "t"], "billion": ["billion", "bn", "b"],
               "million": ["million", "mn", "m"], "thousand": ["thousand", "k"]}
NUM_RE = re.compile(r"(?<![\w.])[$€£₹]?(\d+(?:[.,]\d+)*)(\s?%)?"
                    r"(?:\s?(trillion|billion|million|thousand|tn|bn|mn|[TBMK])(?![\w-]))?", re.I)
MULT_ALIAS = {"tn": "trillion", "t": "trillion", "bn": "billion", "b": "billion", "mn": "million", "m": "million",
              "k": "thousand"}
QUOTE_RE = re.compile(r"[\"“”]([^\"“”]{3,}?)[\"“”]")
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.\-+&'’]*[A-Za-z0-9+]|[A-Za-z0-9]")


# ---------------------------------------------------------------- normalisation

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[‐‑‒–—―]", "-", s)
    s = s.lower()
    s = re.sub(r"(\d),(?=\d{3}\b)", r"\1", s)            # 1,000 -> 1000
    s = re.sub(r"(\d)\s*(?:per ?cent|percent)\b", r"\1%", s)
    s = re.sub(r"(\d)\s+%", r"\1%", s)
    return re.sub(r"\s+", " ", s)


def date_words(iso: str | None) -> str:
    """Spell a source's publication date several ways so 'on October 26' can be checked against metadata."""
    if not iso:
        return ""
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return ""
    m = d.strftime("%B")
    return f" {d.day} {m} {m} {d.day} {d.year} {d.strftime('%A')} {m[:3]}. {d.day} {d.strftime('%Y-%m-%d')} "


def corpus(src: dict) -> str:
    return norm(f"{src.get('title', '')} {src.get('publisher', '')} {src.get('text', '')} {date_words(src.get('published'))}")


# ---------------------------------------------------------------- sentences and citations

def split_sentences(text: str) -> list[str]:
    protected = text
    for a in ABBREV:
        protected = protected.replace(a, a.replace(".", "\u2024"))
    # a middle initial ("Frederick P. Brooks") doesn't end a sentence
    protected = re.sub(r"\b([A-Z][a-z]+ [A-Z])\.(?= [A-Z])", "\\1\u2024", protected)
    parts = re.split(r"(?<=[.!?])\s+(?=[\[\"“(A-Z0-9])", protected.strip())
    out: list[str] = []
    for p in parts:
        p = p.replace("․", ".").strip()
        lead = re.match(r"^((?:\[S\d+\]\s*)+)(.*)$", p)
        if lead and out:          # citations written after the full stop belong to the previous sentence
            out[-1] = out[-1] + " " + lead.group(1).strip()
            p = lead.group(2).strip()
        if p:
            out.append(p)
    return out


def cites(sentence: str) -> list[str]:
    return list(dict.fromkeys(CITE_RE.findall(sentence)))


def plain(sentence: str) -> str:
    return re.sub(r"\s+([.,;:!?])", r"\1", CITE_RE.sub("", sentence)).strip()


def tidy(sentence_plain: str, ids: list[str]) -> str:
    s = sentence_plain.rstrip()
    end = ""
    if s and s[-1] in ".!?":
        s, end = s[:-1], s[-1]
    end = "." if end in ("", "!") else end
    return s + "".join(f"[{i}]" for i in ids) + end


# ---------------------------------------------------------------- checks

def numbers_in(text: str) -> list[tuple[str, str, str]]:
    out = []
    for m in NUM_RE.finditer(text):
        num = m.group(1).replace(",", "")
        mult = (m.group(3) or "").lower()
        out.append((num, (m.group(2) or "").strip(), MULT_ALIAS.get(mult, mult)))
    return out


def strip_number_units(text: str) -> str:
    """Remove the unit letter in '$18 M' / '3.1B' so it isn't mistaken for a name."""
    return re.sub(r"(\d)\s?[TBMK]\b", r"\1", text)


def number_ok(num: str, pct: str, mult: str, text_norm: str) -> bool:
    pat = r"(?<![\d.])" + re.escape(num) + r"(?![\d])"
    if pct:
        pat += r"\s?%"
    for m in re.finditer(pat, text_norm):
        if not mult:
            return True
        tail = text_norm[m.end(): m.end() + 14]
        if any(re.match(r"\s?" + re.escape(w) + r"\b", tail) for w in MULTIPLIERS[mult]):
            return True
    return bool(mult) and not pct and rounded_ok(num, mult, text_norm)


def rounded_ok(num: str, mult: str, text_norm: str) -> bool:
    """'$1.4 trillion' for a source's '$1.404 trillion' (11 Nov 2026: a duo line was dropped for it). Only a figure
    with its multiplier, rounded to the claim's own decimals and keeping at least two significant digits:
    '1.5 trillion' for 1.404 still fails, and percentages are never rounded."""
    if len(num.replace(".", "").lstrip("0")) < 2:
        return False
    places = len(num.split(".")[1]) if "." in num else 0
    words = "|".join(re.escape(w) for w in MULTIPLIERS[mult])
    for m in re.finditer(r"(?<![\d.])(\d+\.\d+)\s?(?:" + words + r")\b", text_norm):
        q = Decimal(1).scaleb(-places)            # half-up, as people round: 2.65 is 2.7, not Python's 2.6
        if m.group(1) != num and Decimal(m.group(1)).quantize(q, rounding=ROUND_HALF_UP) == Decimal(num):
            return True
    return False


CEILING_RE = re.compile(r"\b(?:up to|at most|as many as|as much as|no more than)\s+[$€£₹]?(\d[\d,]*(?:\.\d+)?)"
                        r"(?:\s*(thousand|million|billion))?", re.I)
HEDGE_RE = re.compile(r"\b(?:up to|at most|as many as|as much as|no more than|potentially|could|may|might|exposed|"
                      r"at risk|threatened|threatening|risk)\b", re.I)
SCALE_WORDS = {"hundreds": 100, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}


def ceiling_dropped(claim: str, source_raw: str) -> str:
    """'At most 5,000 users' in the source must not become 'thousands of users hit' in a headline: a stated
    limit turned into a stated fact is the most common way a true story gets an untrue headline.
    Returns the problem, or '' when the claim keeps a hedge or doesn't use the capped number."""
    if HEDGE_RE.search(claim):
        return ""
    def num(s: str) -> float | None:          # "2.1.312" is a version, not a number (6 Nov 2026: it crashed here)
        try:
            return float(s.replace(",", ""))
        except ValueError:
            return None

    claim_nums = {v * {"": 1, "thousand": 1e3, "million": 1e6, "billion": 1e9}.get(m, 1)
                  for n, _, m in numbers_in(claim) if (v := num(n)) is not None}
    scales = [v for w, v in SCALE_WORDS.items() if re.search(rf"\b{w}\b", claim, re.I)]
    for m in CEILING_RE.finditer(source_raw):
        base = num(m.group(1))
        if base is None:
            continue
        value = base * {"thousand": 1e3, "million": 1e6, "billion": 1e9}.get((m.group(2) or "").lower(), 1)
        if value in claim_nums or any(s <= value < s * 1000 for s in scales):
            return f"source gives '{m.group(0)}' as a limit; the claim states it as fact"
    return ""


def names_in(sentence_plain: str) -> list[tuple[str, bool]]:
    """Proper-name-like words: capitalised, camel-cased or alphanumeric. Returns (word, is_sentence_start)."""
    out = []
    for idx, m in enumerate(WORD_RE.finditer(sentence_plain)):
        w = m.group(0).rstrip(".'’").removesuffix("'s").removesuffix("’s")
        if not w:
            continue
        has_upper = any(c.isupper() for c in w)
        mixed = any(c.isdigit() for c in w) and any(c.isalpha() for c in w)
        if not (has_upper or mixed) or w.isdigit():
            continue
        if w.lower() in ALWAYS_OK or w.lower().rstrip("s") in ALWAYS_OK:
            continue
        out.append((w, idx == 0))
    return out


def name_ok(word: str, text_norm: str) -> bool:
    w = norm(word)
    return re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text_norm) is not None


def in_vocab(w: str, vocab: set[str]) -> bool:
    """Is this an ordinary word from the day's sources, allowing simple endings (reveal/reveals/revealed/revealing)?"""
    bases = {w}
    for suf in ("ing", "ies", "es", "ed", "s", "d"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            bases.add(w[: -len(suf)] + ("y" if suf == "ies" else ""))
    forms = set()
    for b in bases:
        forms |= {b, b + "s", b + "es", b + "d", b + "ed", b + "ing", b + "e", b + "er"}
        if b.endswith("e"):
            forms.add(b[:-1] + "ing")
        if b.endswith("y"):
            forms |= {b[:-1] + "ies", b[:-1] + "ied"}
    return bool(forms & vocab)


def is_title_case(text: str) -> bool:
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'’\-]*", text) if len(w) > 3]
    return len(words) >= 3 and sum(w[0].isupper() for w in words) / len(words) > 0.6


def check_sentence(sentence: str, ids: list[str], corpora: dict[str, str], vocab: set[str]) -> list[str]:
    """Return a list of problems; empty means verified."""
    if not ids:
        return ["no citation"]
    missing = [i for i in ids if i not in corpora]
    if missing:
        return [f"cites unknown source {','.join(missing)}"]
    text = " ".join(corpora[i] for i in ids)
    p = plain(sentence)
    titled = is_title_case(p)            # "Anthropic Files IPO, Revealing High Costs": capitals aren't names here
    problems = []
    for num, pct, mult in numbers_in(p):
        if not number_ok(num, pct, mult, text):
            problems.append(f"number '{num}{pct}{(' ' + mult) if mult else ''}' not in cited source")
    for word, at_start in names_in(strip_number_units(p)):
        if name_ok(word, text):
            continue
        if (at_start or titled) and (in_vocab(word.lower(), vocab) or word.lower() in COMMON_STARTERS
                                     or (at_start and looks_ordinary(word))) \
                and not any(c.isdigit() for c in word) and not any(c.isupper() for c in word[1:]):
            continue                      # ordinary word that just starts the sentence
        problems.append(f"name '{word}' not in cited source")
    low = norm(p)
    for hw in HYPE_WORDS:
        if re.search(r"(?<![a-z])" + re.escape(hw) + r"(?![a-z])", low):
            problems.append(f"hype word '{hw}'")
    # 10 Nov 2026: cards said shares "tumble" (the source: "slid more than 4%") and costs fell "dramatically" ($10
    # to $8). A word that makes a change sound bigger is allowed only when the cited source uses it too.
    src_low = norm(text)
    for w in STRONGER_WORDS:
        if re.search(r"(?<![a-z])" + w + r"(?![a-z])", low) and not re.search(r"(?<![a-z])" + w + r"(?![a-z])", src_low):
            problems.append(f"overstates: '{re.search(w, low).group(0)}' is not in the source")
    return problems


STRONGER_WORDS = [r"tumbl\w*", r"plung\w*", r"plummet\w*", r"soar\w*", r"crash\w*", r"slash\w*", r"dramatic\w*",
                  r"massive\w*", r"huge", r"skyrocket\w*", r"collaps\w*", r"surg\w*", r"spik\w*", r"tank\w*",
                  r"slump\w*", r"crushes", r"destroy\w*", r"shock\w*", r"bombshell", r"meltdown"]


CASE_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-'’][A-Za-z0-9]+)*")


class SourceCasing:
    """How the sources spell names mid-sentence, read from article bodies only (headlines are often Title Case).
    restore() puts the capitals back on a lower-cased name: 'Claude code ... cursor' becomes 'Claude Code ...
    Cursor' when the sources always write it that way (31 Oct 2026). Words the sources also use in lower case
    ('code' in 'source code') are left alone."""

    def __init__(self, texts: list[str]):
        self.one: dict[str, dict[str, int]] = {}
        self.two: dict[str, dict[str, int]] = {}
        for text in texts:
            words = [(m.group(0), m.start()) for m in CASE_WORD_RE.finditer(text)]
            for n, (w, at) in enumerate(words):
                if re.fullmatch(r"[a-z0-9,;:)] ", text[max(0, at - 2):at]):      # mid-sentence only
                    forms = self.one.setdefault(w.lower(), {})
                    forms[w] = forms.get(w, 0) + 1
                if n + 1 < len(words) and text[at + len(w):words[n + 1][1]] == " ":
                    pair = f"{w} {words[n + 1][0]}"
                    forms = self.two.setdefault(pair.lower(), {})
                    forms[pair] = forms.get(pair, 0) + 1

    @staticmethod
    def _dominant(forms: dict[str, int] | None, share: float) -> str | None:
        if not forms:
            return None
        best, n = max(forms.items(), key=lambda kv: kv[1])
        return best if n >= 2 and n / sum(forms.values()) >= share else None

    def restore(self, text: str) -> str:
        words = list(CASE_WORD_RE.finditer(text))
        out, last, n = [], 0, 0
        while n < len(words):
            m = words[n]
            w = m.group(0)
            nxt = words[n + 1] if n + 1 < len(words) and text[m.end():words[n + 1].start()] == " " else None
            if nxt:
                pair = f"{w} {nxt.group(0)}"
                best = self._dominant(self.two.get(pair.lower()), 0.75)
                if best and best != pair and sum(c.isupper() for c in best) > sum(c.isupper() for c in pair):
                    out += [text[last:m.start()], best]
                    last, n = nxt.end(), n + 2
                    continue
            # after "could", "may"... the word is a verb: "could face risks" became "could Face risks" on 17 Dec 2026,
            # because the source only ever wrote "Hugging Face"
            verb = n > 0 and words[n - 1].group(0).lower() in {"could", "may", "might", "can", "will", "would", "should", "must", "cannot"}
            if w.islower() and len(w) >= 3 and m.start() > 0 and not verb:
                best = self._dominant(self.one.get(w), 1.0)
                if best and best[0].isupper():
                    out += [text[last:m.start()], best]
                    last = m.end()
            n += 1
        return "".join(out) + text[last:]


# 3 Dec 2026 (the "what it means for you" trial): rewriting a story from the viewer's side kept dropping its hedges,
# and both check layers let three through: "Search will" for "Google reportedly plans", "on Thursday" for "as early
# as Thursday", "24-hour battery" for "up to 24 hours". A card line that drops a hedge its sources have is refused.
NUM_LIMIT = re.compile(r"\b(at least|more than|over|up to|as many as|nearly|about|around|almost|as early as|as soon as)"
                       r"\s+(\$?\d[\d,.]*|monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|next \w+)",
                       re.I)
TITLE_HEDGE = re.compile(r"\b(reportedly|plans?|planning|may|might|could|considers?|weighs?|rumou?r\w*|report|leak\w*|"
                         r"would|aims?|wants?|is said to|expected)\b", re.I)
LINE_HEDGE = re.compile(r"\b(reportedly|reports?|plans?|planning|planned|may|might|could|would|aims?|wants?|considers?|"
                        r"weighs?|says?|said|according|expected|expects?|rumou?r\w*|leak\w*|document|roadmap|proposal|"
                        r"proposed|hopes?|intends?|if)\b", re.I)


def hedge_problems(line: str, sources: list[dict], headline: bool = True) -> list[str]:
    """What hedge `line` drops that its cited `sources` keep: a limit on a number or a day ("up to 24", "as early as
    Thursday"), or, for a headline-like line (hook, cover) when every source's own headline hedges ("reportedly plans",
    "may", "could"), any hedge at all. A point states one specific fact and may be certain where the headline isn't
    (replayed on every published card: "Apple posted a job" under "Apple may be developing")."""
    t = plain(line)
    out = []
    for src in sources:
        for m in NUM_LIMIT.finditer(f"{src.get('title', '')}. {src.get('text', '')}"):
            qual, what = m.group(1).lower(), m.group(2).lower().rstrip(".,")
            # not part of a model name or a longer number: "LTX-2.5" holds no "5", "12.4" no "12"
            for hit in re.finditer(r"(?<![\w$.\-‑])" + re.escape(what) + r"(?!\w|[.,]\d)", t, re.I):
                before = t[:hit.start()].lower()
                if not re.search(r"(at least|more than|over|up to|as many as|nearly|about|around|almost|as early as|"
                                 r"as soon as|from|by|starting|expected|plans?|aims?|would|could|may)\s*\$?$", before.rstrip()):
                    out.append(f'the source says "{qual} {what}"; keep "{qual}"')
    titles = [s.get("title", "") for s in sources if s.get("title")]
    predicts = re.search(r"\b(will|won't|is going to|are going to|is set to|launches|launched)\b", t, re.I)
    if (headline or predicts) and titles and all(TITLE_HEDGE.search(x) for x in titles) and not LINE_HEDGE.search(t):
        out.append(f'every source hedges ("{titles[0][:60]}"); say it is a plan or a report')
    return list(dict.fromkeys(out))


class Verifier:
    def __init__(self, sources: list[dict], max_quotes: int = 1):
        self.sources = {s["id"]: s for s in sources}
        self.corpora = {s["id"]: corpus(s) for s in sources}
        self.vocab = set(re.findall(r"[a-z][a-z'\-]+", " ".join(self.corpora.values())))
        self.raw = " ".join(f"{s.get('title', '')}. {s.get('text', '')}" for s in sources)   # original capitalisation
        self.casing = SourceCasing([s.get("text", "") for s in sources])
        self.max_quotes = max_quotes
        self.quotes_used = 0
        self.log: list[dict] = []

    def story_ids(self, sid: str) -> list[str]:
        story = self.sources.get(sid, {}).get("story")
        return [k for k, s in self.sources.items() if s.get("story") == story]

    def auto_cite(self, s: str) -> list[str]:
        """For an uncited sentence with checkable facts, find the one story whose sources contain all of them."""
        p = plain(s)
        if not numbers_in(p) and not [w for w, start in names_in(p) if not start]:
            return []                     # nothing checkable: don't guess a source
        stories = list(dict.fromkeys(src.get("story") for src in self.sources.values()))
        for st in stories:
            ids = [k for k, src in self.sources.items() if src.get("story") == st]
            if not check_sentence(s, ids, self.corpora, self.vocab):
                cur = []
                for k in ids:               # smallest prefix of the story's sources that covers the facts
                    cur.append(k)
                    if not check_sentence(s, cur, self.corpora, self.vocab):
                        return cur
                return ids
        return []

    def sentence(self, s: str, where: str, fallback_ids: list[str]) -> str | None:
        ids = cites(s) or list(fallback_ids) or self.auto_cite(s)
        problems = check_sentence(s, ids, self.corpora, self.vocab)
        repaired = False
        if problems and ids and not problems[0].startswith(("no citation", "cites unknown")) \
                and not any(p.startswith("hype") for p in problems):
            # the fact may sit in a sibling source of the same story: widen and re-cite
            wider = list(dict.fromkeys(ids + [k for i in ids for k in self.story_ids(i)]))
            if not check_sentence(s, wider, self.corpora, self.vocab):
                cur = list(ids)
                for k in wider:
                    if k in cur:
                        continue
                    cur.append(k)
                    if not check_sentence(s, cur, self.corpora, self.vocab):
                        break
                ids, problems, repaired = cur, [], True
        own = [i for i in dict.fromkeys(fallback_ids) if i in self.corpora]
        if problems and own and set(own) != set(ids) and not any(p.startswith("hype") for p in problems)                 and not check_sentence(s, own, self.corpora, self.vocab):
            # 10 Nov 2026: a writer numbered a story's card sources from S1 (the Apple card cited S1-S3, its story's
            # source was S4) and three cards were lost. A line that fails against what it cites but passes every
            # check against its own story's sources is re-cited to them, never kept as it was.
            ids, problems, repaired = own, [], True
        quote_problem = self._inline_quotes(plain(s), ids)
        if quote_problem:
            problems.append(quote_problem)
        status = "dropped" if problems else ("repaired" if repaired or not cites(s) else "ok")
        self.log.append({"where": where, "text": plain(s), "sources": ids, "status": status, "problems": problems})
        return None if problems else self.casing.restore(tidy(plain(s), ids))

    def _inline_quotes(self, p: str, ids: list[str]) -> str | None:
        for q in QUOTE_RE.findall(p):
            if len(q.split()) < 4:
                continue                      # a quoted term or title, not a quotation
            if norm(q) not in " ".join(self.corpora.get(i, "") for i in ids):
                return "quotation not verbatim in source"
            if self.quotes_used >= self.max_quotes:
                return "more than one quotation"
            self.quotes_used += 1
        return None

    def card(self, c: dict | None, ids: list[str], n: int) -> dict | None:
        """Layer 1 for a story's Instagram card. Every line is checked like a sentence of the post (names, numbers,
        citations, hype). A line over its word limit is dropped. A card needs its hook and two takeaways."""
        if not c:
            return None

        def one(text, where, limit):
            if not text:
                return None
            words = len(plain(text).split())
            if words > limit:
                self.log.append({"where": where, "text": plain(text), "sources": cites(text), "status": "dropped",
                                 "problems": [f"{words} words, card limit is {limit}"]})
                return None
            cited = [self.sources[i] for i in (cites(text) or ids) if i in self.sources]
            bad = hedge_problems(text, cited, headline=where.endswith(("hook", "cover")))
            if bad:
                self.log.append({"where": where, "text": plain(text), "sources": cites(text), "status": "dropped",
                                 "problems": bad[:3]})
                return None
            return self.sentence(text, where, ids)

        hook = one(c.get("hook"), f"card[{n}] hook", 14)
        points = [x for x in (one(p, f"card[{n}] point", 20) for p in (c.get("points") or [])[:4]) if x][:3]
        take = one(c.get("take"), f"card[{n}] take", 24)
        ask = one(c.get("ask"), f"card[{n}] ask", 12) if "?" in (c.get("ask") or "") else None   # must be a question
        cover = one(c.get("cover"), f"card[{n}] cover", 8)        # the thumbnail headline (8 Nov 2026)
        hi = str(c.get("cover_hi") or "").strip()
        if cover and hook and loses_attribution(hook, cover):
            # 15 Nov 2026: "Helen Toner says we cannot trust AI CEOs" had the cover "AI CEOs can't be trusted":
            # someone's claim shown as ours, large, on the thumbnail and the Reel's first frame
            self.log.append({"where": f"card[{n}] cover", "text": plain(cover), "sources": cites(cover), "status": "dropped",
                             "problems": ["the hook attributes this claim to someone; the cover states it as fact"]})
            cover = None
        if not hook or len(points) < 2:
            return None
        return {"hook": hook, "points": points, "take": take, "take_kind": c.get("take_kind", "read"), "ask": ask,
                "interest": c.get("interest", 3),
                **{k: c[k] for k in ("reel", "angle", "desk", "bonus", "pain", "hook_type") if k in c},   # the Reel desk
                **({"cover": cover, "cover_hi": hi if hi and hi.lower() in plain(cover).lower() else ""} if cover else {}),
                **({"duo": d} if (d := self.duo(c.get("duo"), ids, n)) else {})}

    def duo(self, d: dict | None, ids: list[str], n: int) -> dict | None:
        """Layer 1 for the duo Reel script (fma/duo_desk.py). Each Spark line is checked like a sentence of the post;
        the guest's lines are re-checked for no numbers, names or citations. A Spark line that fails goes out with
        the guest's answer to it (duo_desk.prune, 21 Nov 2026); if too little is left, the duo is dropped and the
        story keeps its ordinary Reel."""
        if not d:
            return None
        from .duo_desk import problems, prune
        bad = problems(d)
        if bad:
            self.log.append({"where": f"card[{n}] duo", "text": "; ".join(bad)[:300], "sources": [],
                             "status": "dropped", "problems": bad[:5]})
            return None
        lines, failed = [], set()
        for k, ln in enumerate(d["lines"]):
            if ln["who"] == "spark" and ln.get("kind") != "comeback":     # a comeback states no facts
                text = self.sentence(ln["text"], f"card[{n}] duo line {k + 1}", ids)
                if not text:
                    failed.add(ln["text"])
                    lines.append(ln)
                    continue
                ln = {**ln, "text": text}
            lines.append(ln)
        return prune({"guest": d["guest"], "lines": lines,
                      **{k: d[k] for k in ("laughs", "laughs_why", "sensitive", "loop") if k in d}}, failed)

    def paragraph(self, text: str, where: str, story_ids: list[str] | None = None) -> str:
        """A paragraph's sentences, each checked; an uncited sentence is checked against the paragraph's citations,
        then its own story's sources (11 Nov 2026: two of five stories were cut for "no citation" on sentences
        the writer left bare, though their story's sources were known)."""
        sents = split_sentences(text)
        para_ids = list(dict.fromkeys([*(i for s in sents for i in cites(s)), *(story_ids or [])]))
        kept = [self.sentence(s, where, para_ids) for s in sents]
        return " ".join(k for k in kept if k)

    def quote(self, q: dict | None) -> dict | None:
        if not q:
            return None
        sid = q.get("source")
        ok = sid in self.corpora and norm(q.get("text", "")) in self.corpora[sid] and len(q.get("text", "").split()) <= 25
        speaker_ok = not q.get("speaker") or all(name_ok(w, self.corpora.get(sid, "")) for w, _ in names_in(q["speaker"]))
        if ok and speaker_ok and self.quotes_used < self.max_quotes:
            self.quotes_used += 1
            self.log.append({"where": "quote", "text": q["text"], "sources": [sid], "status": "ok", "problems": []})
            return q
        self.log.append({"where": "quote", "text": q.get("text", ""), "sources": [sid], "status": "dropped",
                         "problems": ["quotation not verbatim in source" if not ok else "speaker or quota check failed"]})
        return None

    def chart(self, c: dict | None) -> dict | None:
        if not c:
            return None
        sid = c.get("source")
        text = self.corpora.get(sid, "")
        bars = []
        for b in c.get("bars", []):
            try:
                val = float(b.get("value"))
            except (TypeError, ValueError):
                continue
            num = f"{val:g}"
            label_names = [w for w, _ in names_in(str(b.get("label", "")))] or str(b.get("label", "")).split()
            label_hit = any(name_ok(w, text) for w in label_names)
            value_hit = number_ok(num, "", "", text)
            status = "ok" if (label_hit and value_hit) else "dropped"
            self.log.append({"where": "chart", "text": f"{b.get('label')}: {num}", "sources": [sid], "status": status,
                             "problems": [] if status == "ok" else ["value or label not in chart source"]})
            if status == "ok":
                bars.append({"label": str(b["label"]), "value": val})
        if len(bars) < 2:
            return None
        title_ok = not check_sentence(c.get("title", "") + f" [{sid}]", [sid], self.corpora, self.vocab)
        return {"title": c.get("title", "") if title_ok else "Figures reported in the source", "unit": c.get("unit", ""),
                "source": sid, "bars": bars}

    def diagram(self, d: dict | None) -> dict | None:
        if not d:
            return None
        sid = d.get("source")
        steps = [str(x) for x in d.get("steps", [])][:5]
        good = [st for st in steps if not check_sentence(st + f" [{sid}]", [sid], self.corpora, self.vocab)]
        status = "ok" if len(good) == len(steps) and len(good) >= 3 else "dropped"
        self.log.append({"where": "diagram", "text": " → ".join(steps), "sources": [sid], "status": status,
                         "problems": [] if status == "ok" else ["a step could not be traced to the source"]})
        if status != "ok":
            return None
        out = {"title": d.get("title", ""), "source": sid, "steps": good, "kind": "flow"}
        if d.get("kind") == "compare":
            allowed = {b.lower(): b for b in BASELINE_BLOCKS}
            base = [allowed[str(b).strip().lower()] for b in d.get("baseline", []) if str(b).strip().lower() in allowed][:5]
            if len(base) >= 2:
                out.update(kind="compare", baseline=base)
            else:
                self.log.append({"where": "diagram", "text": "standard-transformer side", "sources": [], "status": "dropped",
                                 "problems": ["baseline blocks not from the allowed list; drawn as a plain flow"]})
        return out

    def section_title(self, section: dict, paras: list[str]) -> str:
        """Titles must use only names found in that section's sources; otherwise fall back to the lead source's title."""
        ids = list(dict.fromkeys(i for p in paras for i in cites(p)))
        ids = list(dict.fromkeys(ids + [k for i in ids for k in self.story_ids(i)]))
        title = self.casing.restore(self.sentence_case(plain(section.get("title", ""))))
        problems = check_sentence(title + "".join(f"[{i}]" for i in ids), ids, self.corpora, self.vocab) if title else ["empty"]
        self.log.append({"where": "section title", "text": title, "sources": ids,
                         "status": "dropped" if problems else "ok", "problems": problems})
        if not problems:
            return title
        lead = self.sources.get(ids[0], {}).get("title", "") if ids else ""
        return (lead[:90].rsplit(" ", 1)[0] + "…") if len(lead) > 90 else lead

    def sentence_case(self, text: str) -> str:
        """Turn 'Anthropic's IPO Filing Reveals High Costs' into 'Anthropic's IPO filing reveals high costs'.
        A capitalised word is lowered only if it is an ordinary word in today's sources and the sources never
        capitalise it mid-sentence. Anything else keeps its capital and must pass the name check."""
        if not is_title_case(text):
            return text
        words = text.split(" ")
        for n, w in enumerate(words[1:], 1):
            core = re.sub(r"[^\w'’\-]", "", w).removesuffix("'s").removesuffix("’s")
            if not core or not core[0].isupper() or any(c.isupper() or c.isdigit() for c in core[1:]):
                continue
            low = core.lower()
            ordinary = in_vocab(low, self.vocab) or low in COMMON_STARTERS
            capitalised_in_sources = re.search(r"[a-z,;] " + re.escape(core) + r"\b", self.raw) is not None
            if ordinary and not capitalised_in_sources:
                words[n] = w.replace(core, low, 1)
        return " ".join(words)

    def headline(self, h: str) -> tuple[str, list[str]]:
        all_ids = list(self.corpora)
        problems = []
        p = self.casing.restore(self.sentence_case(plain(h)))
        text = " ".join(self.corpora.values())
        for num, pct, mult in numbers_in(p):
            if not number_ok(num, pct, mult, text):
                problems.append(f"number '{num}' not in any source")
        for word, start in names_in(p):
            if name_ok(word, text) or (start and (in_vocab(word.lower(), self.vocab) or word.lower() in COMMON_STARTERS)):
                continue
            problems.append(f"name '{word}' not in any source")
        self.log.append({"where": "headline", "text": p, "sources": all_ids,
                         "status": "dropped" if problems else "ok", "problems": problems})
        return p, problems


def verify_draft(draft: dict, sources: list[dict], max_quotes: int = 1) -> tuple[dict, dict]:
    """Run layer 1. Returns the cleaned post body and a report."""
    v = Verifier(sources, max_quotes=max_quotes)
    headline, head_problems = v.headline(draft.get("headline", ""))
    post = {"headline": headline, "tags": draft.get("tags", [])}
    post["quote"] = v.quote(draft.get("quote"))
    post["dek"] = v.paragraph(draft.get("dek", ""), "dek")
    post["what_happened"] = [x for x in (v.paragraph(b, f"what_happened[{n}]") for n, b in enumerate(draft.get("what_happened", []))) if x]
    post["sections"] = []
    for n, s in enumerate(draft.get("sections", [])):
        story_ids = [x["id"] for x in sources if s.get("story") is not None and x.get("story") == s.get("story")]
        paras = [x for x in (v.paragraph(p, f"sections[{n}]", story_ids) for p in s.get("paragraphs", [])) if x]
        words = sum(len(plain(x).split()) for x in paras)
        if words >= 80:
            ids = list(dict.fromkeys(i for p in paras for i in cites(p)))
            card = v.card(s.get("card"), ids, n)
            kept = {}
            if card is None and (s.get("card") or {}).get("duo"):
                # 18-19 Nov 2026: a card that lost its hook took a good duo down with it (the Reel is spoken from
                # the duo's lines, not the hook). The duo is checked on its own and kept for the rebuilt card.
                duo = v.duo(s["card"]["duo"], ids, n)
                if duo:
                    kept = {"kept_duo": duo}
            post["sections"].append({**s, "title": v.section_title(s, paras), "paragraphs": paras, "card": card, **kept})
        else:
            v.log.append({"where": f"sections[{n}]", "text": s.get("title", ""), "sources": [], "status": "dropped",
                          "problems": [f"only {words} verified words left in section"]})
    post["why_it_matters"] = []
    for n, w in enumerate(draft.get("why_it_matters", [])):
        t = v.paragraph(w.get("text", ""), f"why_it_matters[{n}]")
        if t:
            # "why it matters" is analysis by nature: always shown labelled as our read; its names and numbers
            # were still checked above
            post["why_it_matters"].append({"text": t, "speculative": True})
    post["chart"] = v.chart(draft.get("chart"))
    post["diagram"] = v.diagram(draft.get("diagram"))
    report = summarise(v.log)
    report["headline_problems"] = head_problems
    return post, report


def summarise(log: list[dict]) -> dict:
    counts = {"ok": 0, "repaired": 0, "dropped": 0}
    for e in log:
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    return {"checked": len(log), **counts, "entries": log, "layer1_done": True, "layer2_done": False}


def mark_unused(report: dict, post: dict) -> dict:
    """A sentence that passed the checks but is not in the final post (an extra summary bullet, a replaced dek, a
    section cut for length) is marked "unused", not "ok": the public log must never call text "confirmed" that the
    reader can't see. Unused entries are left out of checked/ok/repaired, so confirmed + re-cited + removed = checked
    counts only what is in the post. Chart and diagram entries are left alone."""
    shown = [post.get("headline", ""), post.get("dek", ""), *post.get("what_happened", [])]
    for sec in post.get("sections", []):
        shown += [sec.get("title", ""), *sec.get("paragraphs", [])]
        card = sec.get("card") or {}
        shown += [card.get("hook") or "", *card.get("points", []), card.get("take") or "", card.get("ask") or ""]
        shown += [ln["text"] for ln in (card.get("duo") or {}).get("lines", []) if ln.get("who") == "spark"]
    shown += [w.get("text", "") for w in post.get("why_it_matters", [])]
    if post.get("quote"):
        shown.append(post["quote"].get("text", ""))
    hay = " ".join(norm(plain(t)) for t in shown)
    report.setdefault("unused", 0)
    for e in report.get("entries", []):
        if e.get("where") in ("chart", "diagram") or e.get("status") not in ("ok", "repaired"):
            continue
        if norm(plain(e.get("text", ""))) not in hay:
            report[e["status"]] = report.get(e["status"], 0) - 1
            report["checked"] = report.get("checked", 0) - 1
            e["status"] = "unused"
            report["unused"] += 1
    return report


# ---------------------------------------------------------------- layer 2

LLM_CHECK_SYSTEM = """You are a strict fact-checker. You compare sentences with the source text they cite.
You reply with one JSON object and nothing else."""


TOKEN_RE = re.compile(r"[a-z0-9]+")


ATTRIBUTION = re.compile(r"\b(says?|said|warns?|warned|claims?|claimed|accus\w+|alleg\w+|argues?|argued|according to|"
                         r"sues?|sued|suing|reports?|reported|reportedly|believes?|thinks?|predicts?|memo|lawsuit|"
                         r"testif\w+|told|tells)\b", re.I)


def loses_attribution(hook: str, cover: str) -> bool:
    """True when the hook reports a claim as someone's ("X says ...", "sues, saying ...") and the cover does not."""
    return bool(ATTRIBUTION.search(plain(hook))) and not ATTRIBUTION.search(plain(cover))


def evidence_found(quote: str, corpus_norm: str, need: float = 0.85, cover: float = 0.6) -> bool:
    """The checker's quote must really be in the source. The quote is cut into clauses (at '...', semicolons, commas,
    quote marks, sentence ends and joining 'and'/'but'), because checkers often stitch two source sentences together,
    sometimes out of order. A clause counts as found when at least 85% of its words sit together in one short stretch
    of the source, so punctuation, quote marks or a dropped word don't matter. Found clauses must make up at least 60%
    of the quote's words: a sentence assembled from scattered words or invented outright doesn't pass."""
    corpus_norm = re.sub(r"\]\([^)\s]*\)", "]", corpus_norm)        # markdown [text](url) -> [text]
    corpus_norm = re.sub(r"https?://\S+", " ", corpus_norm)
    ctoks = TOKEN_RE.findall(corpus_norm)
    pieces = [TOKEN_RE.findall(norm(p)) for p in
              re.split(r"\.\.\.|…|;|,\s+|[\"“”]|\s(?:and|but|while)\s|(?<=[.!?])\s+", quote)]
    pieces = [p for p in pieces if len(p) >= 4] or [TOKEN_RE.findall(norm(quote))]
    total = sum(len(p) for p in pieces)
    if not total:
        return False

    def found(q: list[str]) -> bool:
        span = int(len(q) * 1.3) + 2
        starts = set(q[:3])
        for i, t in enumerate(ctoks):
            if t not in starts:
                continue
            pool: dict[str, int] = {}
            for w in ctoks[i:i + span]:
                pool[w] = pool.get(w, 0) + 1
            hit = 0
            for w in q:
                if pool.get(w, 0):
                    pool[w] -= 1
                    hit += 1
            if hit / len(q) >= need:
                return True
        return in_order(q)

    def in_order(q: list[str], share: float = 0.8) -> bool:
        # 20 Nov 2026: true lines were dropped because the checker quoted loosely. It left out an aside ("the
        # company's Public Benefit Fund, or PBF (analogous to ...), was allotted 5%" quoted as "The Public Benefit
        # Fund was allotted 5%") or added a frame ("The Verge article published 19 November 2026 reports Anthropic
        # began trading..."). So a clause also counts when 80% of its words appear IN ORDER within a stretch about
        # two and a half times its length. Order keeps out sentences built from scattered words.
        span = int(2.5 * len(q)) + 4
        firsts = set(q[:3])
        for i, t in enumerate(ctoks):
            if t not in firsts:
                continue
            win = ctoks[i:i + span]
            prev = [0] * (len(win) + 1)               # longest common subsequence of q and the window
            for w in q:
                cur = [0] * (len(win) + 1)
                for j, c in enumerate(win, 1):
                    cur[j] = prev[j - 1] + 1 if w == c else max(prev[j], cur[j - 1])
                prev = cur
            if prev[-1] / len(q) >= share:
                return True
        return False

    return sum(len(q) for q in pieces if found(q)) / total >= cover


def pub_label(src: dict) -> str:
    """' (published 27 October 2026)': lets the checker confirm a date that comes from the feed, not the article."""
    try:
        d = datetime.fromisoformat(src.get("published") or "")
    except ValueError:
        return ""
    return f" (published {d.day} {d.strftime('%B %Y')})"


def mark_dropped(report: dict, text: str, sources: list[str], problem: str) -> None:
    """Record a later removal on the sentence's existing log entry, so a removed sentence never also shows as
    confirmed and the totals still add up (confirmed + re-cited + removed = checked)."""
    entry = next((e for e in report["entries"] if e["text"] == text and e["status"] in ("ok", "repaired")), None)
    if entry is None:
        report["entries"].append({"where": "layer2", "text": text, "sources": sources, "status": "dropped",
                                  "problems": [problem]})
        report["checked"] = report.get("checked", 0) + 1
    else:
        report[entry["status"]] -= 1
        entry["status"] = "dropped"
        entry["problems"] = entry.get("problems", []) + [problem]
    report["dropped"] += 1


def code_confirms(claim: str, ids: list[str], by_id: dict) -> bool:
    """The code fact-checker's verdict on a claim against the given sources: True only for "supported"."""
    from .judge import judge
    text = " ".join(f"{by_id[i].get('title', '')}. {by_id[i].get('text', '')}" for i in ids if i in by_id)
    try:
        return bool(text) and judge(plain(claim), text)[0] == "supported"
    except Exception:  # noqa: BLE001 - no confirmation means the drop stands
        return False


def llm_check(chain, post: dict, sources: list[dict], report: dict, min_words: int = 80) -> tuple[dict, dict]:
    """Ask the model which sentences their cited sources don't support, and drop those. A section left with fewer
    than `min_words` words of story is removed; a one-card mini-post (reel_desk.repair_cards) passes 0, as it
    carries no story text (19 Nov 2026: with the default, every repaired card was deleted here since 14 Nov)."""
    by_id = {s["id"]: s for s in sources}
    sentences: list[tuple[str, str, str]] = []   # (key, sentence, kind): fact | analysis | headline | title | quote
    tags = {"fact": "", "analysis": "[analysis] ", "headline": "[headline] ", "title": "[title] ", "quote": "[quote] ",
            "ask": "[question] "}

    def collect(text: str, kind: str = "fact"):
        for s in split_sentences(text):
            sentences.append((f"C{len(sentences) + 1}", s, kind))

    collect(post["dek"])
    for b in post["what_happened"]:
        collect(b)
    for s in post["sections"]:
        for p in s["paragraphs"]:
            collect(p)
    for w in post["why_it_matters"]:
        # "why it matters" may judge or look ahead, but any fact it states must still be in the sources
        collect(w["text"], "analysis" if w.get("speculative") else "fact")
    # Section titles and the quote's speaker were only name-checked in layer 1, so on 31 Oct 2026 "launches first
    # AI satellite data centre" and a haiku written by Gemma 4 credited to "Google spokesperson" both got through.
    title_of: dict[str, int] = {}
    for n, sec in enumerate(post["sections"]):
        ids = list(dict.fromkeys(i for para in sec["paragraphs"] for i in cites(para)))
        if sec.get("title") and ids:
            key = f"C{len(sentences) + 1}"
            title_of[key] = n
            sentences.append((key, sec["title"] + "".join(f"[{i}]" for i in ids), "title"))
    # Instagram card lines are public claims too: hook and takeaways as facts, the take as commentary
    for sec in post["sections"]:
        c = sec.get("card") or {}
        duo_facts = [(ln["text"], "fact") for ln in ((c.get("duo") or sec.get("kept_duo")) or {}).get("lines", [])
                     if ln.get("who") == "spark" and ln.get("kind") != "comeback"]
        # 15 Nov 2026: the cover is also the hook text on the Reel's first frame, so it gets the second check too
        # ("AI CEOs can't be trusted" had dropped its "Helen Toner says" and only the code check had seen it)
        for text, kind in [(c.get("hook"), "fact"), *[(p, "fact") for p in c.get("points", [])], (c.get("take"), "analysis"),
                           (c.get("ask"), "ask"), (c.get("cover"), "fact"), *duo_facts]:
            if text:
                sentences.append((f"C{len(sentences) + 1}", text, kind))
    q = post.get("quote")
    if q and q.get("source") in by_id:
        sentences.append((f"C{len(sentences) + 1}",
                          f"{q.get('speaker') or 'Someone'} said or wrote: \"{q.get('text', '')}\"[{q['source']}]", "quote"))
    # The headline is checked on its own, against the lead story's sources only, so names and numbers from two
    # different stories can't be stitched into one false headline. A headline that already failed layer 1 is
    # failing anyway and isn't sent.
    lead_ids: list[str] = []
    if post.get("headline") and not report.get("headline_problems"):
        # the headline's own story: the first section, in post order, whose sources carry its names and numbers
        # (11 Nov 2026: an Anthropic headline was checked against the Google lead section and dropped)
        stories = list(dict.fromkeys(by_id.get(c, {}).get("story") for s in post["sections"] for p in s["paragraphs"]
                                     for c in cites(p)[:1] if c in by_id))
        ids_of = {st: [i for i, src in by_id.items() if src.get("story") == st] for st in stories}
        want = {w for w in re.findall(r"[a-z0-9][a-z0-9'\-]{2,}", norm(post["headline"]))}

        def overlap(st) -> int:          # how many of the headline's words the story's sources use
            text = " ".join(corpus(by_id[i]) for i in ids_of[st])
            return sum(1 for w in want if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", text))
        lead = max(stories, key=lambda st: (overlap(st), -stories.index(st))) if stories else None
        lead_ids = ids_of.get(lead, [])
        lead_raw = " ".join(f"{by_id[i].get('title', '')}. {by_id[i].get('text', '')}" for i in lead_ids)
        if lead_ids and (capped := ceiling_dropped(post["headline"], lead_raw)):
            # plain code, not the model: the checker model let "at most 5,000" become "thousands hit" (31 Oct 2026)
            report.setdefault("headline_problems", []).append(capped)
            mark_dropped(report, post["headline"], lead_ids, capped)
        elif lead_ids:
            sentences.append((f"C{len(sentences) + 1}", post["headline"] + "".join(f"[{i}]" for i in lead_ids),
                              "headline"))
    kind_of = {k: kind for k, _, kind in sentences}
    # One check per story, with only that story's sources: small prompts fit tight per-minute token limits and
    # keep the checker focused. Claims citing several stories go with the first story they cite.
    groups: dict = {}
    for k, s, kind in sentences:
        ids = cites(s)
        story = by_id.get(ids[0], {}).get("story") if ids else None
        groups.setdefault(("headline",) if kind == "headline" else story, []).append((k, s))
    bad: dict[str, str] = {}
    for story, items in groups.items():
        used = sorted({i for _, s in items for i in cites(s)}, key=lambda x: int(x[1:]))
        room = max(2600, 7000 // max(1, len(used)))    # a fixed text budget shared out; fits per-minute limits
        src_block = "\n\n".join(f"[{i}] {by_id[i]['publisher']} — {by_id[i]['title']}{pub_label(by_id[i])}\n"
                                f"{by_id[i]['text'][:room]}" for i in used if i in by_id)
        # the header line exactly as the prompt shows it, then the body: on 1 Nov 2026 a checker quoting
        # "WIRED — <title> (published 31 October 2026) ... <text>" was dropped as "not in the source"
        corpus_here = " ".join(norm(f"{by_id[i]['publisher']} — {by_id[i]['title']}{pub_label(by_id[i])}") + " "
                               + corpus(by_id[i]) for i in used if i in by_id)
        for start in range(0, len(items), 6):          # small batches keep each reply short
            batch = items[start:start + 6]
            claims = "\n".join(f"{k}: {tags[kind_of[k]]}{plain(s)}" for k, s in batch)
            kinds = {kind_of[k] for k, _ in batch}
            extra = ""
            if "headline" in kinds:
                extra += ("A claim starting [headline] is the post's headline: being short is fine, but every fact in it "
                          "(who, what, which product, any number) must be supported by these sources, and it must not "
                          "combine facts from different events.\n")
            if "title" in kinds:
                extra += ("A claim starting [title] is a section title: being short is fine, but it must not claim more "
                          "than the sources: a test, prototype or first step called a launch, one case called a trend, "
                          "or a 'first' the sources don't state.\n")
            if "quote" in kinds:
                extra += ("A claim starting [quote] says the named speaker said or wrote those exact words. It is NOT "
                          "supported if the source shows the words came from someone or something else, for example "
                          "text written by an AI model credited to a company or its spokesperson, even when the words "
                          "themselves are in the source. The evidence must show who produced them.\n")
            if "analysis" in kinds:
                extra += ("A claim starting [analysis] is our commentary: a judgement, opinion or forward-looking "
                          "statement (what could or may happen) is allowed and needs no evidence. But any fact it states "
                          "as true now (who did what, numbers, names, dates) must be supported; copy the evidence for "
                          "that fact. If it states no fact at all, mark it supported and copy the source sentence it "
                          "builds on.\n")
            if "ask" in kinds:
                extra += ("A claim starting [question] is a question we ask viewers for their opinion. It is supported "
                          "unless it slips in a fact that the sources contradict or don't state (for example 'Would you "
                          "pay $2...' when no price is given). It needs no evidence; leave evidence empty if there is "
                          "none.\n")
            prompt = (
                "Fact-check each claim against the SOURCES. For every claim, first copy the exact sentence or phrase from "
                "the sources that supports it (word for word, at most 40 words), then decide whether that evidence says "
                "the same thing. A claim is NOT supported if the evidence is about a different product, version, person, "
                "result or event than the claim says (for example the source's maths result described as the physics "
                "result, or a version 1 date or feature given to version 2), if a number, name or date differs, if it "
                "presents an older event as new, or if no evidence exists. It is also NOT supported if it is more "
                "certain or bigger than the evidence: a ceiling ('up to', 'at most', 'as many as') stated as a count "
                "that happened, an attempt or design ('tried to', 'could', 'is designed to') stated as done, or "
                "exposure ('at risk', 'threatened') stated as harm done. Paraphrase is fine.\n"
                f"{extra}"
                "Reply as {\"checks\": [{\"id\": \"C1\", \"evidence\": \"exact words from the source\", "
                "\"supported\": true, \"reason\": \"short reason\"}]} with one entry per claim.\n\n"
                f"CLAIMS\n{claims}\n\nSOURCES\n{src_block}")
            try:
                result = chain.ask_json(LLM_CHECK_SYSTEM, prompt, temperature=0.0, careful=True)
            except Exception as exc:  # noqa: BLE001
                # 11 Nov 2026 audit: one failed batch (every provider out, the run's deadline) crashed the attempt
                # and threw away a post layer 1 had passed. Unchecked claims are removed, never published; removing
                # adds no claim, and the gate still judges what is left.
                for k, _ in batch:
                    bad[k] = f"model check unavailable, removed unchecked ({type(exc).__name__})"
                continue
            checks = {str(c.get("id")): c for c in (result or {}).get("checks", []) if isinstance(c, dict)}
            for k, claim in batch:
                c = checks.get(k)
                if c is None:
                    bad[k] = "checker returned no verdict"
                elif not c.get("supported", False):
                    bad[k] = str(c.get("reason") or "not supported by the source")
                elif kind_of[k] == "ask":
                    pass        # an opinion question has nothing to quote (2 Nov 2026: all four were dropped for that)
                elif kind_of[k] == "analysis" and not str(c.get("evidence") or "").strip():
                    pass        # a pure judgement states no fact to quote (2 Nov 2026: "Consider the Muse Charm a
                    #             niche experiment" was dropped for an empty quote the checker had marked supported)
                elif not evidence_found(str(c.get("evidence", "")), corpus_here) and not code_confirms(claim, cites(claim) or used, by_id):
                    # 14 Nov 2026: the checker marked the line supported but paraphrased its quote. The line is kept
                    # only when the code fact-checker (fma/judge.py) independently confirms it from the same sources
                    bad[k] = f"checker's evidence quote is not in the source: \"{str(c.get('evidence', ''))[:200]}\""
    head_bad = [bad[k] for k, _, kind in sentences if kind == "headline" and k in bad]
    drop = {s: bad[k] for k, s, kind in sentences if k in bad and kind not in ("headline", "title", "quote")}

    def filt(text: str) -> str:
        return " ".join(s for s in split_sentences(text) if s not in drop)

    post = {**post}
    post["sections"] = [dict(sec) for sec in post["sections"]]
    side_flagged = 0
    for k, s, kind in sentences:
        if k not in bad or kind not in ("title", "quote"):
            continue
        side_flagged += 1
        if kind == "title":        # same fallback as layer 1: the lead source's own title
            sec = post["sections"][title_of[k]]
            mark_dropped(report, sec["title"], cites(s), f"model check: {bad[k]}")
            lead = by_id.get(cites(s)[0], {}).get("title", "")
            sec["title"] = (lead[:90].rsplit(" ", 1)[0] + "…") if len(lead) > 90 else lead
        else:
            mark_dropped(report, post["quote"]["text"], cites(s), f"model check (speaker): {bad[k]}")
            post["quote"] = None
    from .duo_desk import prune
    for sec in post["sections"]:
        if sec.get("kept_duo"):
            sec["kept_duo"] = prune(sec["kept_duo"], drop)      # a refused line goes with its answer (21 Nov 2026)
            if not sec["kept_duo"]:
                sec.pop("kept_duo")
        c = sec.get("card")
        if c:
            c = {**c, "points": [p for p in c["points"] if p not in drop],
                 "take": None if c.get("take") in drop else c.get("take"),
                 "ask": None if c.get("ask") in drop else c.get("ask")}
            if c.get("duo"):
                c["duo"] = prune(c["duo"], drop)   # a refused line goes with its answer, as in layer 1
                if not c["duo"]:
                    c.pop("duo")
            if c.get("cover") in drop:  # the Reel keeps its hook; only the thumbnail line and the frame-1 text go
                c.pop("cover")
                c.pop("cover_hi", None)
            sec["card"] = None if c["hook"] in drop or len(c["points"]) < 2 else c
            if sec["card"] is None and c.get("duo"):
                sec["kept_duo"] = c["duo"]       # every line of it passed this check: kept for the rebuilt card
    post["dek"] = filt(post["dek"])
    post["what_happened"] = [x for x in (filt(b) for b in post["what_happened"]) if x]
    post["sections"] = [{**s, "paragraphs": [x for x in (filt(p) for p in s["paragraphs"]) if x]} for s in post["sections"]]
    post["sections"] = [s for s in post["sections"] if sum(len(plain(p).split()) for p in s["paragraphs"]) >= min_words]
    post["why_it_matters"] = [{**w, "text": filt(w["text"])} for w in post["why_it_matters"] if filt(w["text"])]
    for s, reason in drop.items():
        mark_dropped(report, plain(s), cites(s), f"model check: {reason}")
    for reason in head_bad:
        # the gate fails this attempt on any headline problem; the retry gets the reason as feedback
        report.setdefault("headline_problems", []).append(f"model check: {reason}")
        mark_dropped(report, post["headline"], lead_ids, f"model check: {reason}")
    report["layer2_done"] = True
    report["layer2_flagged"] = len(drop) + len(head_bad) + side_flagged
    return post, report
