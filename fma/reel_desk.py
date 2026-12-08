"""The Reel desk: a producer pass that decides which stories deserve a Reel and writes their script.

Until 2 Nov 2026 the blog writer also wrote the Reel lines, as an afterthought to each section. The result read like
headlines with the story taken out ("35 turbines operate without permits", when the story was that a judge let a
pollution lawsuit against Musk's xAI go ahead) and every day got three Reels, the third often weak (a hobbyist's AI
pocket watch). Pavan, 2 Nov: "you aren't choosing interesting topics for the reels".

So after the post is written and before it is fact-checked, a producer looks at each story on its own (one call per
story: a single call for all of them skipped stories when the reply ran long) and:
1. scores it on a fixed rubric for a phone viewer (stakes, surprise, names and conflict, a number, relatable), out
   of 10;
2. picks the angle and writes the Reel as a short story: hook, three beats, what it means for you, a question.

Facts come only from the section text, citations kept, so both fact-check layers check these lines exactly like any
other sentence of the post. Only stories that reach REEL_BAR become Reels (story_reel.card_stories), so a slow news
day gets fewer, better Reels instead of filler.
"""
from __future__ import annotations

import logging
import re

log = logging.getLogger(__name__)

REEL_BAR = 6              # out of 10: below this a story is not worth a viewer's 30 seconds
RUBRIC = {"stakes": 3, "surprise": 2, "names": 2, "number": 1, "relatable": 2}

PRODUCER_SYSTEM = """You are the senior producer of a short-video AI news show on Instagram. You have produced
hundreds of 30-second news Reels and you know what makes a phone viewer stop scrolling and watch to the end: real
stakes, a surprise, a famous name or a fight, one striking number, and a clear "what this means for you". You are also
a strict journalist: you never add a fact, number or name that is not in the material you are given. You reply with
one JSON object and nothing else."""

PRODUCER_RULES = """VIEWERS: working professionals aged 20 to 40, most in tech, who use AI tools but are not AI specialists.
They watch on their phones, often with the sound off, and decide in two seconds.

STEP 1. Score the story honestly with this rubric. Be harsh: most stories are not Reel material.
- stakes 0-3: real consequences for people, money, jobs, safety, health, privacy, the law (3 = many people affected
  or harmed, 0 = nothing changes for anyone)
- surprise 0-2: something the viewer would not have guessed: a first, a reversal, an irony, an AI refusing or misbehaving
- names 0-2: a name everyone knows (OpenAI, Google, Apple, Meta, Microsoft, Nvidia, Musk, a government) or a real
  conflict (a lawsuit, a ban, a fight between companies)
- number 0-1: one striking, concrete number in the text
- relatable 0-2: it could touch the viewer's own work, phone, money or safety
Low by nature: gadget previews and hobby builds, developer-tool repositories, model cards, routine rebrands and
renamings, opinion pieces with no event, papers with no plain-language result, companies agreeing on a standard, and
general warnings about AI ("could slip beyond control") where nothing has happened yet.
High by nature (our own best Reels, and the most-watched posts of the biggest AI pages, Dec 2026): a power fight with a
known name in it (a CEO ousted, caught out or back), what something costs or who gets the money, an AI doing something
strange or funny that you can picture, and something the viewer can try today.

STEP 2. Write the Reel script as a story a friend would tell, not a headline:
- angle: one sentence, why a viewer should care (for the editor, not shown)
- hook: ONE full sentence with a verb, 10 words or fewer if you can and never more than 14 (it is spoken in the
  first 3 seconds, and most viewers have decided by then). Lead with the most surprising true thing, name WHO (the
  best-known name in the text, not a minor official) and the stakes. Put the name or the number in the first four
  words. It should sound like a friend telling you something, not an announcer reading a headline. No "nobody",
  "everyone" or "most people" unless the text says so. It must make sense to someone who has never heard
  of the story. No question, no hype words, no "you won't believe".
  Bad: "35 turbines operate without permits" (no who, no stakes).
  Bad: "Zero financial payoff from AI for non-tech firms" (a label, no verb).
  Good: "A judge says villagers can sue Acme over the smoke from its AI servers[S1]."
  Good: "One AI model refused to touch the patient. A second one went ahead[S1]."
- points: exactly three beats, each at most 18 words, told from the viewer's side ("what it means for you", 3 Dec
  2026, Pavan: "Yes, switch"). Beat 1: the key fact, with its number or name. Beat 2: what changes for an ordinary
  person (someone who uses AI at work or at home), only as far as the text supports it. Beat 3: what to watch for
  next, taken from the text: a date, a condition, a limit or an open question. Never advice the text doesn't give
  ("use it more", "buy it", "switch to").
- HEDGES: keep every limit and hedge the text has, word for word: "reportedly", "plans", "may", "could", "up to",
  "as early as", "at least", "about". A plan stays a plan ("Google reportedly plans", never "Google will"). Code
  refuses a line that drops one.
- take: at most 22 words: what it means for the viewer. take_kind "do" if it is a practical step they can take,
  otherwise "read".
- ask: an opinion question for the comments, at most 10 words, stating no facts.
{AUDIENCE}- TONE (9 Nov 2026): plain and decent. On a story about someone's private life (an affair, a family, a death, a
  crime), say only what happened and why it matters to the company or the public: no wordplay, no "romance",
  no puns, nothing about the people's private feelings, and the ask is about the public question.
- cover: the Reel's thumbnail headline, 3 to 6 words, the one line that makes a scroller stop: the most surprising
  TRUE angle, in plain words, with its citation. A claim stays a claim ("Memo says ...", "Founder says ..."): if
  the hook says who said it, so does the cover. It is also the big text on the Reel's first frame while the hook
  is spoken, so do not repeat the hook word for word: give the biggest number or the best-known name and the one
  thing that happened.
  cover_hi: 1 to 3 words copied from the cover that carry the punch; they are lit up on the thumbnail.
  Good: "Microsoft's AI Frontiers team is over[S1]." with cover_hi "is over".
FACTS: use ONLY facts in the story's text below. Every sentence of hook, points and take ends with the citation
markers ([S1]) of the sentence its facts come from. Never add a number, name, date or claim that is not in the text.
Do not make the story bigger or closer to the viewer than the text does: no country, company, person or group
("Indian firms", "hundreds of companies") that the text does not name, and no rounded or invented numbers.
Keep the story's status and units (3 Nov 2026: "Apple unveils a robot" for a robot Apple only plans, and "billions
of articles" for "30 billion web pages"): a plan, report or leak is not a launch or an unveiling; pages are not
articles. A lawsuit's claims are accusations: write "sues X, saying it ..." or "accuses X of ...". No comparisons
("far more than ...") that the text does not make.
"""


def _rules() -> str:
    from .audience import producer_brief
    return PRODUCER_RULES.replace("{AUDIENCE}", producer_brief())


def market_note() -> str:
    """This week's most-watched AI Shorts on YouTube (fma/market.py), as hook ideas only: titles are other people's
    words and claims, never facts for us, and never copied."""
    try:
        import json
        from . import config
        m = json.loads((config.ROOT / "data" / "growth" / "market.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    titles = [f'- "{t["title"][:90]}" ({t["views"]:,} views, {t["region"]})' for t in (m.get("top") or [])[:8]]
    if not titles:
        return ""
    return ("\nWHAT AI SHORTS GOT WATCHED THIS WEEK (YouTube, " + m.get("week", "") + "). Use them only to see which "
            "worries and hook shapes pull viewers; never take a fact, number or wording from them:\n" + "\n".join(titles) + "\n")


def producer_prompt(section: dict, sources: list[dict], lessons: list[dict] | None = None) -> str:
    by_id = {s["id"]: s for s in sources}
    ids = sorted({i for p in section.get("paragraphs", []) for i in re.findall(r"S\d+", p)}, key=lambda x: int(x[1:]))
    outlets = "; ".join(dict.fromkeys(f"{by_id[i].get('publisher', '')}: {by_id[i].get('title', '')}"
                                      for i in ids if i in by_id))
    taught = "".join(f"- {x['lesson']} ({'; '.join(x.get('evidence', []))})\n" for x in lessons or [])
    if taught:        # from our own Instagram numbers (fma/learn.py), each checked against the data
        taught = "\nLESSONS FROM OUR OWN REEL RESULTS (follow them; they never override the FACTS rule):\n" + taught
    return (_rules() + taught + market_note() + '\nReply as {"score": {"stakes": 2, "surprise": 1, "names": 2, "number": 1, '
            '"relatable": 1}, "angle": "...", "hook": "...[S1].", "points": ["...[S1].", "...[S2].", "...[S1]."], '
            '"take": "...[S1].", "take_kind": "read", "ask": "...?", "cover": "...[S1].", "cover_hi": "...", "pain": "job", "hook_type": "stakes"}\n\n'
            f"STORY: {section.get('title', '')}\nReported by: {outlets[:400]}\nText:\n"
            + "\n".join(section.get("paragraphs", [])))


def total(score: dict) -> int:
    """Rubric total out of 10, each part clamped to its maximum."""
    out = 0
    for k, top in RUBRIC.items():
        try:
            out += max(0, min(top, int(float(score.get(k, 0)))))
        except (TypeError, ValueError):
            pass
    return out


def script(chain, section: dict, sources: list[dict], lessons: list[dict] | None = None,
           rejected: str = "") -> dict | None:
    """The producer's card for one story, with its rubric score ("reel", 0-10) and angle; None on any failure.
    A script with a line over its word limit is sent back once: the fact-check drops an over-long line, and a hook
    over 14 words loses the whole Reel."""
    from .write import normalise_card

    base = producer_prompt(section, sources, lessons) + rejected
    prompt = base
    for _try in range(2):
        try:
            x = chain.ask_json(PRODUCER_SYSTEM, prompt, temperature=0.4)
        except Exception as exc:  # noqa: BLE001
            log.warning("Reel desk failed on %r: %s", section.get("title"), exc)
            return None
        card = normalise_card(x) if isinstance(x, dict) else None
        if not card or not card.get("hook") or len(card.get("points") or []) < 2:
            return None
        card.update(hook=tidy(card["hook"]), points=[tidy(p) for p in card["points"]][:3], take=tidy(card.get("take")))
        weak = hook_problems(card["hook"])
        stale = style_problems(card)
        if (weak or stale) and _try == 0:
            prompt = base + (("\n\nYOUR HOOK WASTES THE FIRST SECOND. Rewrite it: " + "; ".join(weak)) if weak else "") \
                + (("\n\nSOME LINES SOUND MACHINE-WRITTEN OR LIKE BAIT. Rewrite them in plain words, same facts and "
                    "citations: " + "; ".join(stale[:5])) if stale else "")
            continue
        if stale:                # still there after one rewrite: the card is kept (a Reel beats none) and it is logged
            log.warning("Reel card for %r keeps a stock phrase: %s", section.get("title"), "; ".join(stale[:3]))
        long = [f"{plain_text(w)!r} ({len(plain_text(w).split())} words, limit {lim})"
                for w, lim in [(card["hook"], 14), *[(p, 18) for p in card["points"]], (card.get("take"), 22)]
                if w and len(plain_text(w).split()) > lim]
        if not long:
            score = total(x.get("score") if isinstance(x.get("score"), dict) else {})
            card.update(reel=score, interest=max(1, min(5, round(score / 2))), angle=str(x.get("angle") or "")[:300])
            return card
        prompt = (base + "\n\nYOUR LAST SCRIPT HAD LINES OVER THE WORD LIMIT. Rewrite "
                  "them shorter, keeping the facts and citations:\n" + "\n".join(long))
    log.warning("Reel desk script for %r still too long", section.get("title"))
    return None


HOOK_OPENERS = re.compile(r"^(hey|hi|hello|welcome|so,? |okay|ok,? |guys|stop scrolling|wait|did you know|in this "
                          r"(video|reel)|today we|let'?s talk|here'?s (what|why|how)|breaking:?)\b", re.I)


STARTERS = {"The", "A", "An", "This", "That", "These", "Those", "It", "Its", "Your", "You", "We", "Our", "There",
            "Here", "Now", "New", "Why", "How", "What", "When", "If", "One", "Some", "Most"}


def hook_problems(hook: str) -> list[str]:
    """A cheap check before the fact-check (9 Nov 2026, after an MIT-licensed hook scorer by Jake Schincariol): a
    hook that opens with a greeting or filler, or keeps its news back past the first six words, loses the scroll.
    It names who or what in the first six words (a capitalised name or a number)."""
    t = plain_text(hook or "").strip()
    out = []
    if HOOK_OPENERS.search(t):
        out.append("don't open with a greeting or filler; open with the news itself")
    first = [w.strip(".,:;!?\"'()") for w in t.split()[:6]]
    if first and not any((w[:1].isupper() and w not in STARTERS) or any(ch.isdigit() for ch in w) for w in first):
        out.append("name who or what in the first six words (a company, a person, a product or a number)")
    return out


# Phrases that mark a line as machine-written or as bait (15 Nov 2026, after the "AI tells" list in
# coreyhaines31/marketingskills, MIT, and what the six Reels Pavan shared avoid). A reader who spots one stops
# trusting the line next to it. Checked on every card line; a card with one is sent back once, never lost for it.
TELLS = [(re.compile(p, re.I), why) for p, why in [
    (r"\b(it'?s|this is|that'?s) not (just |only )?[^.,;]{2,40}[,;.] ?(it'?s|this is|that'?s|but)\b", 'the "it\'s not X, it\'s Y" turn'),
    (r"\bthe (result|catch|twist|best part|kicker|bottom line|takeaway)\s*[?:]", "a reveal after a question mark or colon"),
    (r"\u2014", "an em dash"),
    (r"\b(game[- ]?chang\w+|changes everything|nobody is talking about|you won'?t believe|mind[- ]?blowing|"
     r"marks? a (pivotal|turning) (moment|point)|pave[sd]? the way|shed[s]? light on|groundbreaking|"
     r"ever[- ]evolving|in today'?s (fast[- ]paced )?world|let that sink in)\b", "a stock hype phrase"),
    (r"\b(unveil\w*|delve\w*|tapestry|testament to|supercharg\w+|turbocharg\w+|seamless\w*|revolutioni[sz]\w+)\b",
     "a press-release word"),
    (r"^(here'?s the thing|the truth is|let'?s be honest|make no mistake)\b", "a throat-clearing opener"),
    # 16 Nov 2026: the blog's list of machine phrases and model disclaimers (fma/write.HYPE_WORDS) applies here too
    (r"\b(plays? an? (key|crucial|pivotal) role|a pivotal moment|evolving landscape|sets? the stage for|"
     r"setting the stage for|at its core|the real question is|let'?s dive in|here'?s what you need to know|"
     r"based on available information|as of my last|experts argue)\b", "a stock machine phrase"),
    (r"\b(thoughts|agree)\?\s*$", 'an empty ask ("Thoughts?", "Agree?")'),
]]


def style_problems(card: dict) -> list[str]:
    """Machine-sounding or baity phrasing in any line of a card, as short instructions for a rewrite."""
    out = []
    for key in ("hook", "points", "take", "ask", "cover"):
        for text in (card.get(key) if isinstance(card.get(key), list) else [card.get(key)]):
            t = plain_text(text or "")
            for pat, why in TELLS:
                if t and pat.search(t):
                    out.append(f"{key} uses {why}; say it plainly: {t[:70]!r}")
    return list(dict.fromkeys(out))


def tidy(t: str | None) -> str | None:
    """'polluting Memphis.[S1].' -> 'polluting Memphis[S1].'"""
    return re.sub(r"[.!]\s*((?:\[S\d+\])+)\s*\.?$", r"\1.", t.strip()) if t else t


CHIEF_SYSTEM = """You are the editor-in-chief of a short-video AI news show. Each evening you choose which of the
day's scripted stories go out as Reels. You compare them side by side and you are blunt: a viewer gives a Reel two
seconds. You reply with one JSON object and nothing else."""


def chief_prompt(cards: list[tuple[int, dict]]) -> str:
    rows = [f"{n}. HOOK: {plain_text(c['hook'])}\n   WHY: {c.get('angle', '')}\n   BEATS: "
            + " / ".join(plain_text(p) for p in c.get("points", [])) for n, c in cards]
    return ("VIEWERS: working professionals in India aged 20 to 40, mostly in tech, scrolling on their phones.\n"
            "Score each script 0 to 10 for whether these viewers would stop, watch to the end and talk about it:\n"
            "9-10: everyone at the office would bring it up today (people harmed or at risk, a giant company in "
            "trouble or a fight, AI doing something startling or refusing to)\n"
            "7-8: a clear surprise or real stakes with a name viewers know\n"
            "5-6: interesting to people in the industry, little for anyone else\n"
            "0-4: previews, hobby projects, developer tools, routine company news\n"
            "Compare the scripts with each other: two stories should not get the same score unless they are equally "
            'strong.\nReply as {"scores": [{"n": 1, "score": 7, "why": "short reason"}]}\n\n' + "\n".join(rows))


def plain_text(s: str) -> str:
    return re.sub(r"\[S\d+\]", "", s or "").strip()


NL = chr(10)
REPAIR_NOTE = (NL + NL + "YOUR LAST CARD FOR THIS STORY WAS REJECTED BY THE FACT-CHECK, for these reasons:" + NL
               + "{reasons}" + NL +
               "Write it again. Say only what the story text says. No reading of what it means for the viewer, no "
               "prediction, no stronger word than the source uses, unless the story text itself says it.")


def repair_cards(chain, verified: dict, draft: dict, sources: list[dict], report: dict, check_layer2: bool = True,
                 min_seconds: float = 240.0) -> tuple[dict, dict]:
    """A Reel card the fact-check rejected gets one rewrite (14 Nov 2026: 13 Nov lost all five cards, 14 Nov four of
    five, mostly to lines that read more into the story than it says). The producer is told why, and the new card
    goes through layer 1 and layer 2 like any other; it is used only if it keeps its hook and two points. A story
    with no card had none to repair; the run's deadline is respected."""
    from .verify import Verifier, cites, llm_check
    by_story = {s.get("story"): s for s in draft.get("sections", []) if s.get("card")}
    fixed = 0
    for n, sec in enumerate(verified.get("sections", [])):
        old = (by_story.get(sec.get("story")) or {}).get("card")
        if sec.get("card") or not old:
            continue
        if hasattr(chain, "time_left") and chain.time_left() < min_seconds:
            log.warning("no time left to repair Reel cards")
            break
        lines = {plain_text(str(x)).rstrip(".?! ")[:50] for x in [old.get("hook"), *(old.get("points") or [])] if x}
        why = [f"- \"{e['text'][:140]}\": {'; '.join(e.get('problems') or [])[:220]}" for e in report.get("entries", [])
               if e.get("status") == "dropped" and any(t and t in plain_text(e.get("text", "")) for t in lines)]
        if not why:
            continue
        # 15 Nov 2026: an IndexError here crashed the 05:45 attempt and the post was skipped until a later run. A
        # repair is an extra: whatever goes wrong in it, the story simply keeps no card and the run carries on.
        try:
            new = script(chain, sec, sources, None, REPAIR_NOTE.format(reasons=NL.join(why[:6])))
            if not new:
                continue
            ids = list(dict.fromkeys(i for p in sec.get("paragraphs", []) for i in cites(p)))
            v = Verifier(sources)
            card = v.card(new, ids, n)
            sub_report = {"entries": v.log, "checked": len(v.log), "ok": 0, "repaired": 0, "dropped": 0}
            for e in v.log:
                sub_report[e["status"]] = sub_report.get(e["status"], 0) + 1
            if card and check_layer2:
                mini = {"headline": "", "dek": "", "what_happened": [], "why_it_matters": [], "quote": None,
                        "sections": [{**sec, "paragraphs": [], "card": card}]}
                mini, sub_report = llm_check(chain, mini, sources, sub_report, min_words=0)
                kept = mini.get("sections") or []       # the check can drop the mini-post's only section
                card = kept[0].get("card") if kept else None
        except Exception as exc:  # noqa: BLE001 - see above
            log.warning("Reel card repair for %r failed, the story keeps no card: %s", sec.get("title"), exc)
            continue
        for e in sub_report.get("entries", []):
            report.setdefault("entries", []).append({**e, "where": f"repair {e.get('where', '')}"})
        if card and card.get("hook") and len(card.get("points") or []) >= 2:
            sec["card"] = {**card, "repaired": True}
            fixed += 1
            log.info("Reel card for %r repaired after the fact-check", sec.get("title"))
    if fixed:
        report["cards_repaired"] = fixed
    return verified, report


from .gate import DANGLING  # noqa: E402  (the gate's own list of words that point at nothing)
THIRD_PERSON = re.compile(r"\b(she|her|hers|they|them|their|theirs)\b", re.I)


def carried_ask(old: dict, lines: list[str]) -> str | None:
    """The writer's comment question, kept on a rebuilt card when it is a plain opinion question that states nothing
    (19 Nov 2026, Pavan: the 09:00 Reel's rebuilt card had no question, so it ended on "Tell us in the comments
    below" with nothing to answer). Code only: it ends in "?", has 3-12 words, no number, no citation, and names
    nothing the card's own checked lines do not name."""
    from .verify import plain
    ask = plain_text(plain(str(old.get("ask") or ""))).strip()       # the card's citation goes, as on screen
    words = [w for w in re.findall(r"[A-Za-z'’]+", ask) if not re.fullmatch(r"[A-Z]{2,}s?", w)]   # AI, IPOs
    if not ask.endswith("?") or not 3 <= len(ask.split()) <= 12 or re.search(r"\d|\[S\d+\]", ask):
        return None
    named = {w.lower() for t in lines for w in re.findall(r"[A-Za-z'’]+", plain_text(t))} | {"ai", "i", "ceo", "ceos"}
    if any(w[0].isupper() and w.lower() not in named for w in words[1:]) or (words and words[0][0].isupper()
            and words[0].lower() not in named and words[0].lower() not in ASK_OPENERS):
        return None
    return ask


ASK_OPENERS = {"would", "will", "should", "could", "can", "do", "does", "did", "is", "are", "was", "have", "has",
               "what", "which", "who", "how", "why", "when", "where", "if", "your", "you"}


def fallback_cards(verified: dict, draft: dict, report: dict) -> tuple[dict, dict]:
    """The last resort for a story whose Reel card was rejected and could not be repaired (16 Nov 2026: the writer
    overstated 4 of 5 cards, the fact-check rejected them, repair ran out of time, and only 1 Reel of 4 was made).
    The card is rebuilt from the story's OWN blog sentences, which have already passed both fact-checks: the
    hook is the first short sentence that names someone or gives a number, the points are the next short ones.
    Plainer than the writer's card, but true, and a true Reel beats no Reel. It keeps the writer's original
    score so the story keeps its place in the Reel order, and it is marked "fallback" so the run log says so.
    Nothing new is written here, so nothing needs checking again."""
    from .verify import cites, split_sentences
    by_story = {s.get("story"): s for s in draft.get("sections", []) if s.get("card")}
    bullets = [b for b in verified.get("what_happened", []) if cites(b)]
    words = lambda s: len(plain_text(s).split())
    rebuilt = 0
    for sec in verified.get("sections", []):
        old = (by_story.get(sec.get("story")) or {}).get("card")
        if sec.get("card") or not old:
            continue
        # Blog sentences run long (median 19-26 words on 16 Nov) and are never cut here: cutting a clause can drop
        # a "not" or a "proposed". So the lines are longer than the writer's (a hook up to 22 words, points up to
        # 28), whole sentences only. The story's "what happened" bullet, the post's own summary of it, leads.
        said = [s.strip() for p in sec.get("paragraphs", []) for s in split_sentences(p) if cites(s)]
        own = set(i for s in said for i in cites(s))
        # A sentence lifted out of an article can point at someone the card never names ("confiscated her passport",
        # 16 Nov test): none that opens on a pointing word, and none with she/her/they/them/their
        said = [s for s in said if not DANGLING.match(plain_text(s)) and not THIRD_PERSON.search(plain_text(s))]
        lead = [b for b in bullets if set(cites(b)) <= own]
        hook = next((s for s in lead + said if 6 <= words(s) <= 22 and not hook_problems(s)), None)
        kept = sec.get("kept_duo")
        spark = [ln["text"] for ln in (kept or {}).get("lines", []) if ln.get("who") == "spark" and ln.get("kind") != "comeback"]
        if kept and len(spark) >= 2:     # 21 Nov 2026: a duo cut to two checked lines (duo_desk.prune) still counts
            # the duo survived both checks: its own Spark lines are the card, so the Reel stays a duo
            sec["card"] = {"hook": spark[0], "points": spark[1:4], "take": None, "take_kind": "read",
                           "ask": carried_ask(old, spark),
                           "reel": old.get("reel"), "interest": old.get("interest", 3), "fallback": True, "duo": kept,
                           **{k: old[k] for k in ("pain", "hook_type", "bonus") if k in old}}
            rebuilt += 1
            log.info("Reel card for %r rebuilt from its checked duo", sec.get("title"))
            continue
        if not hook:
            continue
        points = [s for s in said if s != hook and 6 <= words(s) <= 28]
        points = points[:3] if all(words(s) <= 20 for s in points[:3]) else points[:2]
        if len(points) < 2:
            continue
        sec["card"] = {"hook": hook, "points": points, "take": None, "take_kind": "read",
                       "ask": carried_ask(old, [hook, *points]),
                       "reel": old.get("reel"), "interest": old.get("interest", 3), "fallback": True,
                       **{k: old[k] for k in ("pain", "hook_type", "bonus") if k in old}}
        rebuilt += 1
        log.info("Reel card for %r rebuilt from its checked sentences", sec.get("title"))
    for sec in verified.get("sections", []):     # a repaired card with no duo of its own takes the kept one
        kept = sec.pop("kept_duo", None)
        if kept and sec.get("card") and not sec["card"].get("duo"):
            sec["card"]["duo"] = kept
    if rebuilt:
        report["cards_fallback"] = rebuilt
    return verified, report


def produce(chain, draft: dict, sources: list[dict], rejected: list[str] | None = None) -> dict:
    """Replace each section's card with the producer's script, then let the editor-in-chief compare the scripts. The
    card's "reel" score (0-10) is the mean of the producer's rubric and the chief's comparison, and "desk" keeps both
    with the chief's reason, for the run log. A story the desk could not script keeps the writer's card without a
    score, so the Reel desk can improve a day but never cost one. On a retry, `rejected` holds the Reel lines the
    fact-check dropped last time, with its reasons, so the producer does not write them again."""
    if not draft.get("sections") or not chain:
        return draft
    from .learn import learned_settings
    learned = learned_settings()
    back = ("\n\nTHE FACT-CHECK REJECTED THESE REEL LINES LAST TIME. Do not repeat the error:\n"
            + "\n".join(f"- {x}" for x in rejected[:8])) if rejected else ""
    out = []
    for sec in draft["sections"]:
        card = script(chain, sec, sources, learned.get("lessons"), back)
        if card:          # a bounded lean learned from our results; frozen into the card so Reels never change later
            card["bonus"] = float(learned.get("category_bonus", {}).get(sec.get("category"), 0.0))
        out.append({**sec, "card": card} if card else sec)
    scripted = [(n, s["card"]) for n, s in enumerate(out, 1) if isinstance((s.get("card") or {}).get("reel"), int)]
    chief: dict[int, tuple[float, str]] = {}
    if len(scripted) > 1:
        try:
            reply = chain.ask_json(CHIEF_SYSTEM, chief_prompt(scripted), temperature=0.2)
            for x in reply.get("scores", []) if isinstance(reply, dict) else []:
                if isinstance(x, dict) and str(x.get("n", "")).isdigit():
                    chief[int(x["n"])] = (max(0.0, min(10.0, float(x.get("score", 0)))), str(x.get("why") or "")[:200])
        except Exception as exc:  # noqa: BLE001 - without the chief, the producer's rubric alone decides
            log.warning("editor-in-chief failed, using the producer's scores: %s", exc)
    for n, card in scripted:
        rubric = card["reel"]
        c_score, why = chief.get(n, (None, ""))
        card["desk"] = {"rubric": rubric, "chief": c_score, "why": why}
        if c_score is not None:
            card["reel"] = int(round((rubric + c_score) / 2))
            card["interest"] = max(1, min(5, round(card["reel"] / 2)))
    # the duo desk (5 Nov 2026): each story that will get a Reel is also written as a Spark-and-guest comedy act;
    # the strongest story always gets one, as card_stories always gives the best story a Reel
    from .duo_desk import write as write_duo
    ranked = sorted(scripted, key=lambda nc: -nc[1]["reel"])
    from . import config
    from .social_queue import reel_slots
    from .verify import Verifier, cites
    checker = Verifier(sources)          # a scratch copy: its log is thrown away; the real check runs after
    for k, (n, card) in enumerate(ranked[:len(reel_slots(config.site_config()))]):   # one duo per Reel slot
        if k == 0 or card["reel"] >= REEL_BAR:
            ids = list(dict.fromkeys(i for t in [card.get("hook") or "", *(card.get("points") or [])] for i in cites(t)))
            duo = write_duo(chain, out[n - 1], card,
                            check=lambda t, ids=ids: checker.sentence(t, "duo pre-check", ids))
            if duo:
                card["duo"] = duo
    return {**draft, "sections": out}
