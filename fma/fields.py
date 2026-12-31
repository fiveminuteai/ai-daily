"""AI by field (17 Dec 2026, Pavan): the top five AI stories in healthcare, cybersecurity, finance and other working
fields, each a short brief at /ai-in/<field>/, written and checked the way the daily post is.

    python -m fma.fields run [--only healthcare] [--provider ollama] [--minutes 14]    update the fields
    python -m fma.fields candidates [--only healthcare]                                what each field would pick
    python -m fma.fields remove FIELD "start of the title" --reason TEXT               take a wrong brief down for good

Each brief also has its own page, /ai-in/<field>/<slug>/, so one story can be shared (31 Dec 2026, Pavan). A brief
that drops out of the top five moves to the field's "past" list instead of vanishing, so a shared link keeps working.

How it stays free: a story is written once and stays until better ones push it out or it is a week old, so a day costs
at most one writing call and one checking call per field. They run only on Gemini's free tier, after the daily post is
done; Groq's free day belongs to the post. How it stays accurate: the writer sees only the article text; every
sentence passes the same code check as the daily post (names, numbers, limits, hype), then a second model pass must
quote the source for it, and that quote must really be in that story's own article. What can't be confirmed is cut,
and a brief left too thin is not published. A field that fails keeps yesterday's page; nothing here can stop the post."""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

from . import config
from .extract import about_title, extract_item
from .feeds import Http, fetch_rss, is_ai_related
from .gate import DANGLING, calm
from .llm import Chain, LLMError, Provider, cloud_allowed, providers_from_config
from .models import Item, Story
from .rank import cluster, norm_url, same_story, score_story, stems, tokens
from .verify import (LLM_CHECK_SYSTEM, Verifier, cites, code_confirms, corpus, evidence_found, norm, plain, pub_label,
                     split_sentences, summarise)
from .write import HYPE_WORDS, fix_citations, tidy_heading

log = logging.getLogger(__name__)

MIN_WORDS, MIN_SENTENCES = 45, 3
PAST_KEEP = 120             # briefs kept per field after they leave the top five, newest first
ARTICLE_CHARS = 5000
MAYBE = re.compile(r"\b(could|may|might)\b", re.I)
NAME = re.compile(r"\b[A-Z][\w&.-]*(?:\s+(?:of\s+|for\s+|and\s+)?[A-Z][\w&.-]*)+")   # "SI Workforce Hub", "Department of Labor"
IST = timezone(timedelta(hours=5, minutes=30))

SYSTEM = """You write short news briefs on AI for people who work in one field and are not AI specialists.
Accuracy is the whole brand. You only state what the numbered sources say, in your own words.
You reply with one JSON object and nothing else."""

RULES = """Rules, all mandatory:
1. Every sentence ends with the citation of its own story's source, like [S2]. Never cite another story's source.
2. Use only facts in that story's source text. Copy every number, date, product, company and person's name exactly as
   the source writes it. If you are not sure, leave it out. Keep the source's limits and certainty: "up to 5,000" stays
   a ceiling; "could", "plans to" or "is designed to" never becomes "did"; a claim someone makes stays theirs ("X says").
3. Your own words: no direct quotations.
4. Plain, calm, short sentences (under 22 words). Write "AI", never "artificial intelligence", and never join it to a
   word ("AI tool", not "AI-powered tool"). Explain any jargon in a few words. No hype, no exclamation marks, no
   questions. Never use these words: {hype}.
5. "brief" is 4 to 6 sentences, 70 to 110 words: what happened, who did it, the detail that matters, and the limit or
   doubt the source gives. The first sentence stands alone and names who did what. Do not start it with "The article",
   "This", "It" or "They".
6. "title" is a plain sentence-case headline under 80 characters that claims no more than the source: one case is not a
   trend, a test or plan is not a launch.
7. "read" is one sentence, at most 30 words, on what it could mean for {readers}. It is our reading, not news, so it
   starts "This could", "This may" or "This might", and any fact in it must be in the source. A proposal or plan is still only that. Cite
   the source.
8. "fit" is false when the story is not really about AI in {field} (an advert, an opinion essay, a product promotion by
   its own maker with no news, or AI mentioned only in passing), or when an earlier story here already reports the same event. For those leave the
   other fields empty."""


# ---------------------------------------------------------------- config and storage

def load_config() -> dict:
    return config.load_yaml("fields.yaml")


def folder(root: Path | None = None) -> Path:
    return (root or config.ROOT) / "content" / "fields"


def load_field(fid: str, root: Path | None = None) -> dict:
    try:
        return json.loads((folder(root) / f"{fid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"id": fid, "updated": "", "stories": [], "removed": []}


def save_field(data: dict, root: Path | None = None) -> None:
    folder(root).mkdir(parents=True, exist_ok=True)
    (folder(root) / f"{data['id']}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                                                     encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- choosing stories

def collect(field: dict, cfg: dict, http, now: datetime) -> tuple[list[Item], dict]:
    """The field's fresh items that are about AI. One broken feed never stops the rest."""
    s = cfg["settings"]
    terms = cfg["ai_terms"] + field.get("ai_extra", [])
    skip = re.compile("|".join(cfg["skip_titles"]), re.I)
    oldest = now - timedelta(hours=s["window_hours"])
    items, stats = [], {}
    for src in field["sources"]:
        try:
            got = fetch_rss({**src, "outlet": src["name"], "max_items": 60}, http)
        except Exception as exc:  # noqa: BLE001
            log.warning("field source %s failed: %s", src["id"], exc)
            stats[src["id"]] = f"error:{type(exc).__name__}"
            continue
        n = 0
        about = re.compile(src["about"], re.I) if src.get("about") else None     # a broad feed: only its items on this field
        for it in got:
            if about and not about.search(f"{it.title} {it.summary[:300]}"):
                continue
            if not it.published or not oldest <= it.published <= now + timedelta(hours=2) or skip.search(it.title):
                continue
            if not is_ai_related(it.title, terms):
                if not is_ai_related(it.summary[:300], terms):
                    continue
                it.weight -= 0.35          # AI only in the summary: often a passing mention
            items.append(it)
            n += 1
        stats[src["id"]] = f"ok:{n}"
    return items, stats


def same_as(title: str, url: str, other: dict) -> bool:
    return norm_url(url) == norm_url(other["url"]) or same_story(tokens(title), stems(title),
                                                                 tokens(other["source_title"]), stems(other["source_title"]))


def same_event(a: dict, b: dict) -> bool:
    """Two briefs on one event, however their headlines are worded. 17 Dec 2026: "State attorneys general sue AI firms using
    existing common law" and "States sue AI giants to halt 'ultrahazardous' AI development" share two title words, so a
    trial run showed both. Their whole texts share 40% of their words; over 53 briefs no unrelated pair passed 30%."""
    if norm_url(a["url"]) == norm_url(b["url"]) or len(stems(a["title"]) & stems(b["title"])) >= 4:
        return True
    text = [" ".join((d["title"], d.get("source_title", ""), d.get("brief", ""))).replace("’", "'") for d in (a, b)]
    x, y = (stems(t) for t in text)
    if min(len(x), len(y)) >= 15 and len(x & y) >= 0.36 * min(len(x), len(y)):
        return True
    # 18 Dec 2026, first automatic run: the SI Workforce Hub launch stood on the law and the work page (24% shared). A shared
    # name of two words or more and three shared headline words; "Hugging Face" or "New South Wales" alone are not enough.
    heads = [stems(d["title"]) | stems(d.get("source_title", "")) for d in (a, b)]
    names = [{m.group(0) for m in NAME.finditer(t)} for t in text]
    return bool(names[0] & names[1]) and len(heads[0] & heads[1]) >= 3


def stored_score(st: dict, now: datetime, half_life: float) -> float:
    """A written story's score today: the same formula as a new one, from what was stored with it."""
    it = Item(source_id="", source_name=st["publisher"], title=st["source_title"], url=st["url"],
              published=datetime.fromisoformat(st["published"]), weight=float(st.get("weight", 1.0)))
    others = [Item(source_id="", source_name=o, title="", url="", published=it.published, weight=0.0)
              for o in st.get("also", [])]
    return score_story(Story(items=[it, *others]), now, half_life)


def top(rows: list[tuple[float, str, object]], n: int, per_outlet: int) -> list:
    """The n best (score, outlet, thing) with at most per_outlet from one outlet; one more each only if the field would
    otherwise come up short."""
    rows, out, seen = sorted(rows, key=lambda r: -r[0]), [], {}
    for cap in (per_outlet, per_outlet + 1):
        for _, outlet, thing in rows:
            if seen.get(outlet, 0) < cap and len(out) < n and not any(thing is x for x in out):
                seen[outlet] = seen.get(outlet, 0) + 1
                out.append(thing)
    return [t for _, _, t in rows if any(t is x for x in out)]


def choose(items: list[Item], stored: list[dict], removed: list[str], taken: list[dict], settings: dict,
           now: datetime) -> list[Story]:
    """New stories that belong in the field's top five, best first, then spares for ones that can't be read."""
    hl = float(settings["half_life_hours"])
    gone = {norm_url(u) for u in removed}
    fresh = []
    for st in cluster(items):
        if any(norm_url(i.url) in gone for i in st.items):
            continue
        if any(same_as(i.title, i.url, o) for i in st.items for o in [*stored, *taken]):
            continue
        st.score = score_story(st, now, hl)
        fresh.append(st)
    rows = [(stored_score(o, now, hl), o["publisher"], o) for o in stored]
    rows += [(st.score, st.lead.source_name, st) for st in fresh]
    wanted = [x for x in top(rows, settings["keep"], settings["per_outlet"]) if isinstance(x, Story)]
    if not wanted:
        return []
    spares = [st for st in sorted(fresh, key=lambda s: -s.score) if st not in wanted]
    return wanted + spares[:6]


def read_articles(stories: list[Story], http, settings: dict) -> list[Story]:
    """Keep stories whose article can really be read, up to new_per_run. items[0] is the one article the brief is written
    from; the others only count as coverage. First edition, 17 Dec 2026: Allstate's outage and Australia's attacks were
    grouped as one event, and the Allstate brief ended with two true sentences about Australia."""
    out = []
    for st in stories:
        if len(out) >= settings["new_per_run"]:
            break
        for it in st.items[:2]:
            it.text = extract_item(it, http)
        good = [i for i in st.items[:2] if len(i.text) >= settings["min_text"] and about_title(i.title, i.text)]
        if good:
            out.append(Story(items=[good[0], *(i for i in st.items if i is not good[0])], score=st.score))
        else:
            log.info("not readable, skipped: %s", st.title[:90])
    return out


# ---------------------------------------------------------------- writing and checking

def number(stories: list[Story]) -> tuple[list[dict], str]:
    sources, blocks = [], []
    for n, st in enumerate(stories, 1):
        it = st.items[0]
        text = it.text[:ARTICLE_CHARS]             # the checks read exactly what the writer read
        sources.append({"id": f"S{n}", "story": n, "title": it.title, "url": it.url, "publisher": it.source_name,
                        "published": it.published.isoformat(), "text": text})
        blocks.append(f"=== STORY {n} ===\n[S{n}] {it.source_name} — \"{it.title}\" ({it.published:%d %B %Y})\n{text}")
    return sources, "\n\n".join(blocks)


def write_prompt(field: dict, n: int, block: str) -> str:
    return (RULES.format(hype=", ".join(HYPE_WORDS), readers=field["readers"], field=field["name"].lower())
            + f"\n\nWrite one brief for each of the {n} stories below, for a page called \"AI in {field['name'].lower()}\".\n"
              'Reply as {"stories": [{"story": 1, "fit": true, "title": "...", "brief": ["sentence [S1]", "..."], '
              '"read": "sentence [S1]"}]}\n\nSOURCES\n' + block)


def listed(reply, key: str) -> list[dict]:
    """The entries under `key`, also when the model sent the bare list or one entry (17 Dec 2026: three fields of eight were
    lost to a bare list)."""
    if isinstance(reply, list) and len(reply) == 1 and isinstance(reply[0], dict) and key in reply[0]:
        reply = reply[0]
    rows = reply if isinstance(reply, list) else (reply.get(key) or ([reply] if len(reply) > 1 else [])) if isinstance(reply, dict) else []
    return [x for x in rows if isinstance(x, dict)] if isinstance(rows, list) else []


def drafts(reply: dict) -> dict[int, dict]:
    """The model's reply in a known shape, by story number. Anything malformed is left out."""
    out = {}
    for d in listed(reply, "stories"):
        try:
            n = int(d["story"])
        except (KeyError, TypeError, ValueError):
            continue
        if d.get("fit") is False:
            continue
        brief = d.get("brief")
        text = " ".join(str(x).strip() for x in brief if x) if isinstance(brief, list) else str(brief or "")
        if text and d.get("title"):
            out[n] = {"title": tidy_heading(calm(str(d["title"]))), "brief": calm(fix_citations(text)),
                      "read": calm(fix_citations(str(d.get("read") or "")))}
    return out


def code_check(draft: dict[int, dict], sources: list[dict]) -> tuple[dict[int, dict], list[dict]]:
    """Layer 1: each sentence against its own story's sources only, with the daily post's checks."""
    out, entries = {}, []
    for n, d in draft.items():
        own = [s for s in sources if s["story"] == n]
        ids = [s["id"] for s in own]
        if not own:
            continue
        v = Verifier(own, max_quotes=0)          # it knows no other story, so nothing can be borrowed from one

        def mine(text: str, where: str) -> str:
            keep = []
            for s in split_sentences(text):
                if all(i in ids for i in cites(s)):
                    keep.append(s)
                else:
                    v.log.append({"where": where, "text": plain(s), "sources": cites(s), "status": "dropped",
                                  "problems": ["cites another story's source"]})
            return v.paragraph(" ".join(keep), where, ids) if keep else ""

        brief = mine(d["brief"], f"story {n}")
        read = mine(d["read"], f"story {n} our read")
        if read and not MAYBE.search(plain(read)):
            # 17 Dec 2026, first edition: "students now face new testing requirements" for a proposal still open to comment
            v.log.append({"where": f"story {n} our read", "text": plain(read), "sources": ids, "status": "dropped",
                          "problems": ["our reading stated as fact"]})
            read = ""
        title = v.section_title({"title": d["title"]}, [f"x[{ids[0]}]"])
        out[n] = {"title": title, "brief": split_sentences(brief), "read": split_sentences(read)[:1]}
        entries += v.log
    return out, entries


CHECK_RULES = """Fact-check each claim against the SOURCES of its own story. For every claim, first copy the exact sentence or phrase
from the sources that supports it (word for word, at most 40 words), then decide whether that evidence says the same thing.
A claim is NOT supported if the evidence is about a different product, person, result or event, if a number, name or date
differs, if it presents an older event as new, or if no evidence exists. It is also NOT supported if it is more certain or
bigger than the evidence: a ceiling ("up to", "as many as") stated as a count, an attempt, plan or design stated as done, one
person's claim stated as fact, one case called a trend, or a "first" the sources don't state. Paraphrase is fine.
A claim starting [title] is a headline: being short is fine. A claim starting [analysis] is our commentary: an opinion or a
look ahead is allowed, but any fact it states as true now must be supported; if it states none, mark it supported and copy
the source sentence it builds on."""


def model_check(chain, checked: dict[int, dict], sources: list[dict]) -> tuple[dict[int, dict], list[dict]]:
    """Layer 2: one call for the whole field. A claim stays only if the checker supports it AND its quote is in that
    story's own article (or the code fact-checker confirms the claim by itself). No verdict means it goes."""
    by_id = {s["id"]: s for s in sources}
    claims = []                                   # (key, story, kind, text)
    for n, d in checked.items():
        for kind, texts in (("title", [d["title"]]), ("fact", d["brief"]), ("analysis", d["read"])):
            for t in texts:
                claims.append((f"C{len(claims) + 1}", n, kind, t))
    if not claims:
        return {}, []
    lines = []
    for n in checked:
        own = [s for s in sources if s["story"] == n]
        lines.append(f"=== STORY {n} ===\nCLAIMS\n" + "\n".join(
            f"{k}: {'' if kind == 'fact' else f'[{kind}] '}{plain(t)}" for k, m, kind, t in claims if m == n)
            + "\nSOURCES\n" + "\n\n".join(f"{s['publisher']} — {s['title']}{pub_label(s)}\n{s['text']}" for s in own))
    reply = chain.ask_json(LLM_CHECK_SYSTEM, CHECK_RULES + '\nReply as {"checks": [{"id": "C1", "evidence": "exact words '
                           'from the source", "supported": true, "reason": "short reason"}]} with one entry per claim.\n\n'
                           + "\n\n".join(lines), temperature=0.0, careful=True)
    verdicts = {str(c.get("id")): c for c in listed(reply, "checks")}
    bad, entries = set(), []
    for k, n, kind, text in claims:
        own = [s for s in sources if s["story"] == n]
        c, why = verdicts.get(k), None
        evidence = str((c or {}).get("evidence") or "")
        if c is None:
            why = "checker returned no verdict"
        elif c.get("supported") is not True:
            why = str(c.get("reason") or "not supported by the source")
        elif kind == "analysis" and not evidence.strip():
            pass
        elif not evidence_found(evidence, " ".join(norm(f"{s['publisher']} — {s['title']}{pub_label(s)}") + " " + corpus(s)
                                                   for s in own)) \
                and not code_confirms(text, [s["id"] for s in own], by_id):
            why = f"checker's evidence quote is not in the source: \"{evidence[:160]}\""
        if why:
            bad.add(k)
            entries.append({"where": f"story {n}", "text": plain(text), "sources": [s["id"] for s in own],
                            "status": "dropped", "problems": [f"model check: {why}"]})
    out = {}
    for n in checked:
        keep = {kind: [t for k, m, kd, t in claims if m == n and kd == kind and k not in bad]
                for kind in ("title", "fact", "analysis")}
        out[n] = {"title": (keep["title"] or [None])[0], "brief": keep["fact"], "read": keep["analysis"]}
    return out, entries


def finished(d: dict, opening: str = "") -> str | None:
    """Why a checked brief is not good enough to publish, or None. `opening` is the first sentence as drafted: it says who did
    what, so without it the rest hangs in the air ("LRVHealth led the funding round", with the round itself cut)."""
    words = sum(len(plain(s).split()) for s in d["brief"])
    if not d["title"]:
        return "its title failed the check"
    if len(d["brief"]) < MIN_SENTENCES or words < MIN_WORDS:
        return f"only {len(d['brief'])} checked sentences ({words} words)"
    first = stems(plain(d["brief"][0]))
    if DANGLING.match(plain(d["brief"][0])) or (opening and len(first & stems(opening)) < 0.8 * len(first)):
        return "its first sentence was cut, so the rest has no beginning"
    return None


def update_field(field: dict, cfg: dict, chain, http, now: datetime, taken: list[dict], root: Path | None = None) -> dict:
    """One field's update. Returns its report; the file is saved only with what passed."""
    s = cfg["settings"]
    data = load_field(field["id"], root)
    oldest = now - timedelta(hours=s["window_hours"])
    stored = [x for x in data["stories"] if datetime.fromisoformat(x["published"]) >= oldest]
    items, stats = collect(field, cfg, http, now)
    report = {"field": field["id"], "feeds": stats, "candidates": len(items), "written": 0, "rejected": [], "entries": [],
              "checked": 0, "dropped": 0}
    if not any(v.startswith("ok") for v in stats.values()):
        raise LLMError("every feed failed")
    stories = read_articles(choose(items, stored, data.get("removed", []), taken, s, now), http, s)
    new = []
    if stories:
        sources, block = number(stories)
        draft = drafts(chain.ask_json(SYSTEM, write_prompt(field, len(stories), block), temperature=0.3))
        first, entries = code_check(draft, sources)
        writer = chain.used
        final, more = model_check(chain, first, sources)
        dropped2 = {e["text"] for e in more}
        entries = [e for e in entries if not (e["status"] != "dropped" and e["text"] in dropped2)] + more
        tally = summarise(entries)
        report.update(checked=tally["checked"], dropped=tally["dropped"], entries=[e for e in entries if e["status"] == "dropped"])
        for n, st in enumerate(stories, 1):
            d = final.get(n)
            why = "not about AI in this field, or nothing usable written" if d is None \
                else finished(d, plain((split_sentences(draft[n]["brief"]) or [""])[0]))
            if why:
                report["rejected"].append({"title": st.items[0].title, "url": st.items[0].url, "why": why})
                continue
            this = {"title": d["title"], "brief": " ".join(plain(t) for t in d["brief"]), "url": st.items[0].url,
                    "source_title": st.items[0].title}
            if any(same_event(this, x) for x in [*stored, *new, *taken]):
                # the daily post's rule for a second angle on one event (fma.gate.dedupe_stories)
                report["rejected"].append({"title": st.items[0].title, "url": st.items[0].url, "why": "same event as a brief already shown"})
                continue
            lead = sources[n - 1]
            new.append({"title": d["title"], "brief": " ".join(plain(t) for t in d["brief"]),
                        "read": " ".join(plain(t) for t in d["read"]), "url": lead["url"], "publisher": lead["publisher"],
                        "source_title": lead["title"], "published": lead["published"], "weight": st.items[0].weight,
                        "also": sorted({i.source_name for i in st.items} - {lead["publisher"]}),
                        "links": [{"url": lead["url"], "publisher": lead["publisher"], "title": lead["title"]}],
                        "written": now.isoformat(timespec="seconds"), "model": writer, "checker": chain.used})
    report["written"] = len(new)
    rows = [(stored_score(x, now, float(s["half_life_hours"])), x["publisher"], x) for x in [*stored, *new]]
    data["stories"] = top(rows, s["keep"], s["per_outlet"])
    shown_now = {x["url"] for x in data["stories"]}
    retire(data, [x for x in [*load_field(field["id"], root)["stories"], *new] if x["url"] not in shown_now])
    data["updated"] = now.isoformat(timespec="seconds")
    save_field(data, root)
    return report


# ---------------------------------------------------------------- the run

def one_field_each(cfg: dict, root: Path) -> None:
    """One event, one brief, over all the pages: the higher one stays, and the field listed first. Two fields updated at the
    same moment can pick the same event."""
    seen: list[dict] = []
    for f in cfg["fields"]:
        data = load_field(f["id"], root)
        keep = []
        for x in data["stories"]:
            if not any(same_event(x, o) for o in seen):
                keep.append(x)
                seen.append(x)
        if len(keep) < len(data["stories"]):
            data["stories"] = keep
            save_field(data, root)


def make_chain(cfg: dict, provider: str | None, minutes: float, turn: int = 0) -> Chain:
    site = config.site_config()
    if provider:
        providers = [p for p in providers_from_config(site) if p.name == provider]
    else:
        s = cfg["settings"]
        base = next(p for p in site["providers"] if p["name"] == "gemini")
        providers = [Provider(name="gemini", base_url=base["base_url"], model=m, key_env=base["key_env"], timeout=180,
                              min_interval_s=float(s["min_interval_s"]), extra=s.get("extra")) for m in [*s["models"][turn:], *s["models"][:turn]]]
        # 25 Dec 2026: the Flash models' free day (about 20 calls each) was gone before this step on 23-25 Dec; Gemma has
        # its own, larger free limit, so it writes when they are spent. It takes no thinking setting and no system message.
        providers += [Provider(name="gemini", base_url=base["base_url"], model=m, key_env=base["key_env"], timeout=180,
                               min_interval_s=float(s.get("fallback_interval_s", 60)), system_in_user=True)
                      for m in s.get("fallback_models", [])]
        providers = providers if cloud_allowed() else []
    chain = Chain(providers)
    chain.ROUND_WAITS = (45,)
    chain.deadline = time.monotonic() + minutes * 60
    return chain


def run(only: str | None = None, provider: str | None = None, minutes: float | None = None, chain=None, http=None,
        now: datetime | None = None, root: Path | None = None, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    now = now or datetime.now(timezone.utc)
    root = root or config.ROOT
    minutes = minutes or cfg["settings"]["deadline_minutes"]
    picked = [f for f in cfg["fields"] if not only or f["id"] == only]
    # the field that has waited longest goes first, so a day cut short never starves the same one twice
    picked.sort(key=lambda f: load_field(f["id"], root).get("updated", ""))
    waiting, reports, lock = list(picked), {}, Lock()

    def one(f: dict, chain, http) -> None:
        # a story already on another field's page is not written again
        taken = [x for g in cfg["fields"] if g is not f for x in load_field(g["id"], root)["stories"]]
        try:
            if not chain:
                raise LLMError("no model available")
            rep = update_field(f, cfg, chain, http, now, taken, root)
        except Exception as exc:  # noqa: BLE001 - this field keeps its old page; the others go on
            log.warning("field %s not updated: %s", f["id"], exc)
            rep = {"field": f["id"], "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        reports[f["id"]] = rep
        n = len(load_field(f["id"], root)["stories"])
        print(f"{f['id']:14} {n} stories shown, " + (f"NOT UPDATED: {rep['error']}" if "error" in rep else
              f"{rep['written']} new, {rep['checked']} lines checked, {rep['dropped']} cut, {len(rep['rejected'])} briefs refused"),
              flush=True)

    def work(turn: int) -> None:
        mine, web = chain or make_chain(cfg, provider, minutes, turn), http or Http()
        while True:
            with lock:
                if not waiting:
                    return
                f = waiting.pop(0)
            one(f, mine, web)

    # The free models answer slowly (about 75 s a call), so two fields go at once, each starting on a different model:
    # that also spreads the 16 calls over two daily limits of about 20.
    with ThreadPoolExecutor(1 if chain or provider else 2) as pool:
        list(pool.map(work, range(1 if chain or provider else 2)))
    one_field_each(cfg, root)
    summary = {"at": now.isoformat(timespec="seconds"), "fields": [reports[f["id"]] for f in picked]}
    out = root / "data" / "fields"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{now.astimezone(IST):%Y-%m-%d}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return summary


def retire(data: dict, gone: list[dict]) -> None:
    """Briefs that left the top five keep their own page: newest first, no repeats, nothing removed for a mistake."""
    removed = {norm_url(u) for u in data.get("removed", [])}
    keep, seen = [], set()
    for x in [*sorted(gone, key=lambda x: x.get("published", ""), reverse=True), *data.get("past", [])]:
        u = norm_url(x["url"])
        if u in seen or u in removed:
            continue
        seen.add(u)
        keep.append(x)
    data["past"] = keep[:PAST_KEEP]


def slug(title: str) -> str:
    """A brief's address: its title in plain lower-case words, cut at a word near 60 letters."""
    words = re.sub(r"[^a-z0-9]+", " ", title.lower().replace("&", " and ")).split()
    out = ""
    for w in words:
        if out and len(out) + 1 + len(w) > 60:
            break
        out = f"{out}-{w}" if out else w
    return out or "story"


def remove(fid: str, start: str, reason: str, root: Path | None = None) -> str:
    """Take a brief down for good: it is logged and its address is never written up again in this field.
    It also leaves the past list, so its own page goes too."""
    data = load_field(fid, root)
    hit = [x for x in data["stories"] if x["title"].lower().startswith(start.lower())]
    past = [x for x in data.get("past", []) if x["title"].lower().startswith(start.lower())]
    if len(hit) + len(past) != 1:
        raise SystemExit(f"{len(hit) + len(past)} stories start with {start!r}; need exactly one")
    hit = hit or past
    if hit[0] in data["stories"]:
        data["stories"].remove(hit[0])
    else:
        data["past"].remove(hit[0])
    data["removed"] = [*data.get("removed", []), *[x["url"] for x in hit[0]["links"]]]
    data.setdefault("corrections", []).append({"date": datetime.now(IST).date().isoformat(),
                                               "title": hit[0]["title"], "reason": reason})
    save_field(data, root)
    return hit[0]["title"]


def pages(content_dir: Path, cfg: dict | None = None) -> list[dict]:
    """The fields that have stories, ready for the site templates."""
    cfg = cfg or load_config()
    out = []
    for f in cfg["fields"]:
        try:
            data = json.loads((content_dir / "fields" / f"{f['id']}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("stories"):
            path = f"ai-in/{f['id']}/"
            removed = {norm_url(u) for u in data.get("removed", [])}
            now_urls = {norm_url(x["url"]) for x in data["stories"]}
            past = [dict(x) for x in data.get("past", [])
                    if norm_url(x["url"]) not in removed and norm_url(x["url"]) not in now_urls]
            stories = [dict(x) for x in data["stories"]]
            taken: set[str] = set()
            for x in [*stories, *past]:          # current briefs claim their address first, so it never moves
                base = name = slug(x["title"])
                k = 2
                while name in taken:
                    name, k = f"{base}-{k}", k + 1
                taken.add(name)
                x["slug"], x["path"] = name, f"{path}{name}/"
            out.append({**f, "stories": stories, "past": past, "updated": data["updated"], "path": path,
                        "corrections": data.get("corrections", [])})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fma.fields")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--only")
    r.add_argument("--provider")
    r.add_argument("--minutes", type=float)
    r.add_argument("--root", type=Path, help="write somewhere else (a trial)")
    c = sub.add_parser("candidates")
    c.add_argument("--only")
    c.add_argument("--read", action="store_true", help="also try up to three articles per source: some sites block GitHub's servers")
    d = sub.add_parser("remove")
    d.add_argument("field")
    d.add_argument("title")
    d.add_argument("--reason", required=True)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "remove":
        print("removed:", remove(a.field, a.title, a.reason))
        return 0
    if a.cmd == "candidates":
        cfg, now, http = load_config(), datetime.now(timezone.utc), Http()
        for f in cfg["fields"]:
            if a.only and f["id"] != a.only:
                continue
            items, stats = collect(f, cfg, http, now)
            if a.read:
                print(f"\n## {f['id']}")
                for src in f["sources"]:
                    mine = [i for i in items if i.source_id == src["id"]]
                    sizes = [len(extract_item(i, http)) for i in mine[:3]]
                    print(f"  {src['id']:20} {stats[src['id']]:16} article sizes {sizes}", flush=True)
                continue
            got = choose(items, [], [], [], cfg["settings"], now)
            print(f"\n## {f['id']}: {len(items)} items; " + " ".join(f"{k}={v}" for k, v in stats.items()))
            for st in got:
                print(f"  {st.score:5.2f} {st.lead.published:%d %b} {st.lead.source_name}: {st.title[:110]}")
        return 0
    summary = run(a.only, a.provider, a.minutes, root=a.root)
    return 1 if all("error" in f for f in summary["fields"]) else 0


if __name__ == "__main__":
    sys.exit(main())
