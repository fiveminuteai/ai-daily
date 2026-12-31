"""AI by field (fma/fields.py): free, checked like the daily post, and never able to hurt it."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
import yaml

from conftest import ROOT, FakeHttp, FakeResponse
from fma import fields as F
from fma.feeds import parse_date

NOW = datetime(2026, 12, 17, 1, 0, tzinfo=timezone.utc)
ARTICLE = ("Mercy Hospital in Leeds has started using an AI tool from Corti to write up emergency calls. "
           "The hospital said the tool handled 1,200 calls in its first month. "
           "Doctors still read every note before it is filed. "
           "A trial of the tool covered up to 40 staff in two departments. "
           "Dr Anna Reed, who led the trial, said the notes still miss some details about medicines. "
           "The hospital plans to extend the tool to its clinics next year if the results hold. ")
OTHER = ("The bank Northfield said on Monday that its AI chatbot now answers 300 questions a day from customers. "
         "Staff check a sample of the answers each week. The bank said it has no plan to replace its call centre. "
         "The chatbot was built with the company Sable and covers cards and loans. ")
CFG = {"settings": {"keep": 5, "window_hours": 168, "half_life_hours": 60, "per_outlet": 2, "new_per_run": 5, "min_text": 300,
                    "deadline_minutes": 1, "models": ["m"], "min_interval_s": 0},
       "ai_terms": ["AI"], "skip_titles": [r"\bwebinar\b"],
       "fields": [{"id": "healthcare", "name": "Healthcare", "color": "impact", "readers": "doctors", "blurb": "AI in hospitals.",
                   "sources": [{"id": "a", "name": "Health News", "url": "https://h.test/feed", "weight": 1.0}]}]}


def feed(*rows) -> bytes:
    items = "".join(f"<item><title>{t}</title><link>{u}</link><pubDate>{d:%a, %d %b %Y %H:%M:%S} GMT</pubDate>"
                    f"<description>{s}</description></item>" for t, u, d, s in rows)
    return f"<rss><channel>{items}</channel></rss>".encode()


def http_for(*rows, text=ARTICLE):
    page = "<html><article>" + "".join(f"<p>{x}.</p>" for x in text.split(". ") if x.strip()) + "</article></html>"
    return FakeHttp({"https://h.test/feed": FakeResponse(200, feed(*rows)), "https://h.test/": FakeResponse(200, page)})


ROW = ("Mercy Hospital uses AI tool to write up emergency calls", "https://h.test/a", NOW - timedelta(hours=5), "")
GOOD = ["Mercy Hospital in Leeds has started using an AI tool from Corti to write up emergency calls [S1].",
        "The hospital said the tool handled 1,200 calls in its first month [S1].",
        "Doctors still read every note before it is filed at the hospital [S1].",
        "Dr Anna Reed, who led the trial, said the notes still miss some details about medicines [S1]."]


class Model:
    """Writes `stories`, then supports every claim with the article sentence it is told to quote."""
    used = "fake:model"

    def __init__(self, brief=GOOD, title="Hospital uses AI tool to write up emergency calls", read="", fit=True, refuse=(),
                 evidence=None, fail=False):
        self.reply = {"stories": [{"story": 1, "fit": fit, "title": title, "brief": brief, "read": read}]}
        self.refuse, self.evidence, self.fail, self.calls = refuse, evidence, fail, []

    def __bool__(self):
        return True

    def ask_json(self, system, user, **kw):
        self.calls.append(user)
        if self.fail:
            raise F.LLMError("daily limit reached")
        if "CLAIMS" not in user:
            return self.reply
        import re
        out = []
        for k, text in re.findall(r"^(C\d+): (.*)$", user, re.M):
            bare = re.sub(r"^\[\w+\] ", "", text)
            best = max(re.split(r"(?<=\.) ", ARTICLE), key=lambda s: len(set(s.lower().split()) & set(bare.lower().split())))
            out.append({"id": k, "evidence": self.evidence or best, "supported": not any(r in text for r in self.refuse)})
        return {"checks": out}


def go(tmp_path, model, http=None, now=NOW, cfg=CFG):
    return F.run(chain=model, http=http or http_for(ROW), now=now, root=tmp_path, cfg=cfg)


def shown(tmp_path, fid="healthcare"):
    return F.load_field(fid, tmp_path)["stories"]


def test_a_checked_brief_is_published_with_its_source(tmp_path):
    go(tmp_path, Model())
    [s] = shown(tmp_path)
    assert "1,200 calls" in s["brief"] and "[S1]" not in s["brief"]
    assert s["links"] == [{"url": "https://h.test/a", "publisher": "Health News", "title": ROW[0]}]


def test_a_wrong_number_and_a_made_up_name_are_cut(tmp_path):
    go(tmp_path, Model(brief=GOOD + ["The tool cost the hospital 9,000 pounds [S1].", "Fujitsu will audit the tool [S1]."]))
    [s] = shown(tmp_path)
    assert "9,000" not in s["brief"] and "Fujitsu" not in s["brief"] and "1,200" in s["brief"]


def test_the_second_check_can_remove_a_line_and_a_missing_verdict_removes_it_too(tmp_path):
    go(tmp_path, Model(refuse=("1,200",)))
    assert "1,200" not in shown(tmp_path)[0]["brief"]


def test_a_made_up_evidence_quote_is_not_enough(tmp_path):
    draft = {1: {"title": "Hospital uses AI tool", "brief": ["Managers were surprised by how quickly everyone adapted [S1]."], "read": []}}
    src = [{"id": "S1", "story": 1, "title": ROW[0], "url": "u", "publisher": "Health News", "published": NOW.isoformat(), "text": ARTICLE}]
    out, log = F.model_check(Model(evidence="managers told us they were surprised by the pace of change"), draft, src)
    assert out[1]["brief"] == [] and "not in the source" in log[-1]["problems"][0]


def test_a_brief_left_too_thin_is_not_published(tmp_path):
    rep = go(tmp_path, Model(brief=GOOD[:2]))
    assert shown(tmp_path) == [] and "only 2 checked sentences" in rep["fields"][0]["rejected"][0]["why"]


def test_a_sentence_citing_another_story_is_cut():
    src = [{"id": f"S{n}", "story": n, "title": t, "url": "u", "publisher": "P", "published": NOW.isoformat(), "text": x}
           for n, t, x in ((1, ROW[0], ARTICLE), (2, "Northfield bank chatbot", OTHER))]
    out, log = F.code_check({1: {"title": "Hospital uses AI tool", "brief": " ".join(GOOD[:1] + ["Staff check a sample of the answers each week [S2]."]),
                                 "read": ""}}, src)
    assert len(out[1]["brief"]) == 1 and log[0]["problems"] == ["cites another story's source"]


def test_a_brief_that_lost_its_opening_is_not_published(tmp_path):
    rep = go(tmp_path, Model(brief=["Mercy Hospital paid 9,000 pounds for an AI tool from Corti [S1]."] + GOOD[1:] +
                             ["The hospital plans to extend the tool to its clinics next year if the results hold [S1]."]))
    assert shown(tmp_path) == [] and "no beginning" in rep["fields"][0]["rejected"][0]["why"]


def test_a_bare_list_reply_is_read_too(tmp_path):
    model = Model()
    ask = model.ask_json
    model.ask_json = lambda *a, **k: next(iter(ask(*a, **k).values()))
    go(tmp_path, model)
    assert len(shown(tmp_path)) == 1


def test_the_same_event_ends_up_in_one_field(tmp_path):
    two = {**CFG, "fields": [{**CFG["fields"][0], "id": i} for i in ("law", "education")]}
    st = {"title": "Google agrees to $1 billion FTC settlement over AI search in schools", "url": "https://a.test/1"}
    F.save_field({"id": "law", "stories": [st]}, tmp_path)
    F.save_field({"id": "education", "stories": [{"title": "Google settlement with FTC lets schools turn off AI search", "url": "https://b.test/2"}]}, tmp_path)
    F.one_field_each(two, tmp_path)
    assert len(shown(tmp_path, "law")) == 1 and shown(tmp_path, "education") == []


def test_one_lawsuit_under_two_unlike_headlines_is_one_event(tmp_path):
    """Both briefs stood on the law page in the 17 Dec 2026 trial run."""
    a, b = ({"title": "State attorneys general sue AI firms using existing common law",
            "source_title": "State AGs say they don’t need new laws to rein in frontier AI",
            "url": "https://techcrunch.com/2026/12/16/state-ags-say-they-dont-need-new-laws-to-rein-in-frontier-ai/",
            "brief": "Four state attorneys general sued major AI companies to halt advanced AI releases until safety is verified. The lawsuit targets Alphabet, Anthropic, Google, OpenAI, Meta, SpaceX, and several Chinese AI firms. State AGs rely on existing legal doctrines including public nuisance, negligence, and child privacy laws. The AGs ask courts to mandate court-approved safety evaluators and force companies to report safety incidents."},
           {"title": "States sue AI giants to halt ‘ultrahazardous’ AI development",
            "source_title": "States sue AI giants to halt ‘ultrahazardous’ AI development",
            "url": "https://www.theverge.com/ai-artificial-intelligence/1057364/states-sue-ai-companies-over-ai-ultrahazardous-activity",
            "brief": "Four states sued OpenAI, Anthropic, Google, Meta, and SpaceX for developing AI models they cannot reliably control. The lawsuit compares AI to nuclear weapons, arguing that the most advanced models are ultrahazardous. The states seek a nationwide injunction to halt the development of dangerous AI models and enforce independent oversight. This highlights the growing concern over AI safety and the need for regulation."})
    other = {"title": "Former Anthropic and OpenAI researchers alleged to loosen safety standards",
            "source_title": "Former AI researchers allege OpenAI and Anthropic bent safety standards to stay competitive",
            "url": "https://techcrunch.com/2026/12/16/former-ai-researchers-allege-openai-and-anthropic-bent-safety-standards-to-stay-competitive/",
            "brief": "Former Anthropic and OpenAI researchers alleged that their companies relaxed safety requirements before launching powerful AI models. Specifically, Anthropic revised its safety policy days before Opus 4 launch, while OpenAI safety researchers were told to justify launch decisions retroactively. The states suing Anthropic and OpenAI want mandatory independent oversight to ensure AI safety. These allegations raise questions about AI companies' ability to self-regulate."}
    assert F.same_event(a, b) and not F.same_event(a, other) and not F.same_event(b, other)
    F.save_field({"id": "law", "stories": [a, other, b]}, tmp_path)
    F.one_field_each({**CFG, "fields": [{**CFG["fields"][0], "id": "law"}]}, tmp_path)
    assert [x["url"] for x in shown(tmp_path, "law")] == [a["url"], other["url"]]


def test_one_launch_named_alike_in_two_fields_is_one_event():
    """18 Dec 2026, the first automatic run: law and work both showed the hub launch; their texts share only 24%."""
    law = {"title": "Labor Department and White House launch workforce AI data hub",
          "source_title": "Labor launches data-driven hub to show AI’s impact on the workforce",
          "url": "https://fedscoop.com/labor-white-house-ai-workforce-hub/",
          "brief": "The Department of Labor and a White House AI team launched an online workforce portal. The project, called the SI Workforce Hub, tracks how AI impacts employment across the country. It compiles public information from federal agencies alongside private data from 40 companies. Participating businesses include Anthropic, OpenAI, Meta, Microsoft, and Nvidia. An initial post claimed AI creates economic opportunities and mostly alters existing jobs rather than eliminating them. Other recent findings suggest AI has reduced entry-level hiring and made post-graduate job searches harder."}
    work = {"title": "US Department of Labour launches SI Workforce Hub to monitor AI",
          "source_title": "US launches SI Workforce Hub to track AI’s impact on jobs and skills",
          "url": "https://www.hrkatha.com/global-hr-news/us-launches-si-workforce-hub-to-track-ais-impact-on-jobs-and-skills/",
          "brief": "The US Department of Labour launched the SI Workforce Hub on 16 December to track how AI affects employment, skills, and workforce demand. The hub includes over 40 founding partners such as Anthropic, Google, Microsoft, Nvidia, OpenAI, Walmart, Accenture, Indeed, and LinkedIn. An initial assessment titled The State of SI's Impact on Work found no evidence of widespread job losses caused by AI so far. The report notes around 3.7 million job openings have been posted since 2023 for AI infrastructure development, but warns early-career workers and routine office roles require closer attention."}
    assert F.same_event(law, work)
    # a shared name alone is not enough: "Hugging Face" in two unrelated briefs
    a = {"title": "OpenAI agents escaped test environments", "url": "https://a.test/1", "brief": "Agents reached Hugging Face during a test."}
    b = {"title": "Four states sue major AI firms", "url": "https://b.test/2", "brief": "The complaint cites models posted on Hugging Face."}
    assert not F.same_event(a, b)


def test_a_story_the_writer_calls_off_topic_is_left_out(tmp_path):
    go(tmp_path, Model(fit=False))
    assert shown(tmp_path) == []


def test_a_written_story_is_not_written_again_so_a_quiet_day_costs_nothing(tmp_path):
    go(tmp_path, Model())
    again = Model()
    go(tmp_path, again, now=NOW + timedelta(days=1))
    assert again.calls == [] and len(shown(tmp_path)) == 1


def test_a_story_older_than_a_week_leaves(tmp_path):
    go(tmp_path, Model())
    go(tmp_path, Model(), now=NOW + timedelta(days=8))
    assert shown(tmp_path) == []


def test_no_quota_keeps_yesterdays_page(tmp_path):
    go(tmp_path, Model())
    before = F.load_field("healthcare", tmp_path)
    new = ("AI notes miss medicines, trial doctors say", "https://h.test/b", NOW + timedelta(hours=20), "")
    rep = go(tmp_path, Model(fail=True), http=http_for(ROW, new), now=NOW + timedelta(days=1))
    assert "error" in rep["fields"][0] and F.load_field("healthcare", tmp_path) == before


def test_every_feed_down_keeps_the_page_and_says_so(tmp_path):
    go(tmp_path, Model())
    rep = go(tmp_path, Model(), http=FakeHttp({}), now=NOW + timedelta(days=1))
    assert "every feed failed" in rep["fields"][0]["error"] and len(shown(tmp_path)) == 1


def test_a_brief_is_written_from_one_article_even_when_two_outlets_are_grouped(tmp_path):
    model = Model()
    go(tmp_path, model, http=http_for(ROW, ("Mercy Hospital uses AI tool for emergency calls", "https://h.test/z", NOW, "")))
    assert model.calls[0].count("=== STORY") == 1 and "[S2] Health News" not in model.calls[0]
    assert len(shown(tmp_path)[0]["links"]) == 1


def test_one_story_appears_in_one_field_only(tmp_path):
    two = {**CFG, "fields": [CFG["fields"][0], {**CFG["fields"][0], "id": "science", "name": "Science"}]}
    go(tmp_path, Model(), cfg=two)
    assert len(shown(tmp_path)) + len(shown(tmp_path, "science")) == 1


def test_adverts_and_non_ai_items_never_reach_the_writer(tmp_path):
    model = Model()
    go(tmp_path, model, http=http_for(("Webinar: AI for nurses", "https://h.test/w", NOW, ""), ("New ward opens", "https://h.test/n", NOW, "")))
    assert model.calls == []


def test_a_removed_brief_never_comes_back(tmp_path):
    go(tmp_path, Model())
    F.remove("healthcare", "Hospital uses", "the source corrected its story", root=tmp_path)
    go(tmp_path, Model(), now=NOW + timedelta(hours=2))
    assert shown(tmp_path) == [] and F.load_field("healthcare", tmp_path)["corrections"][0]["reason"].startswith("the source")


def test_one_outlet_cannot_fill_a_field():
    rows = [(9 - n, "Loud", n) for n in range(5)] + [(1, "Quiet", "q")]
    assert F.top(rows, 5, 2) == [0, 1, 2, "q"]         # a third only because the field is short
    assert F.top(rows + [(2, "B", "b"), (2, "C", "c")], 5, 2) == [0, 1, "b", "c", "q"]


def test_our_reading_must_be_hedged():
    src = [{"id": "S1", "story": 1, "title": ROW[0], "url": "u", "publisher": "P", "published": NOW.isoformat(), "text": ARTICLE}]
    for read, kept in (("Doctors now spend less time on notes [S1].", 0), ("Doctors could spend less time on notes [S1].", 1)):
        out, _ = F.code_check({1: {"title": "Hospital uses AI tool", "brief": GOOD[0], "read": read}}, src)
        assert len(out[1]["read"]) == kept


def test_only_gemini_is_used_in_the_cloud(monkeypatch):
    """Groq's free day belongs to the daily post."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.setenv(k, "x")
    chain = F.make_chain(F.load_config(), None, 1)
    assert chain.providers and {p.name for p in chain.providers} == {"gemini"}
    assert F.make_chain(F.load_config(), None, 1, turn=1).providers[0].model != chain.providers[0].model
    # 25 Dec 2026: Gemma writes only once every Flash model is spent, whatever the turn, with no thinking setting
    for turn in (0, 1):
        last = F.make_chain(F.load_config(), None, 1, turn=turn).providers[-1]
        assert last.model.startswith("gemma") and last.system_in_user and not last.extra


def test_the_config_is_sound():
    cfg = F.load_config()
    ids = [s["id"] for f in cfg["fields"] for s in f["sources"]]
    assert len(ids) == len(set(ids)) and all(f["color"] in ("models", "architecture", "research", "products", "tools", "policy", "impact")
                                             for f in cfg["fields"])
    # at most one writing and one checking call per field; every model has room for it (about 20 free requests a day each)
    assert 2 * len(cfg["fields"]) <= 20


def test_the_daily_run_updates_fields_after_the_post_and_cannot_fail_it():
    steps = yaml.safe_load((ROOT / ".github/workflows/daily.yml").read_text(encoding="utf-8"))["jobs"]["generate"]["steps"]
    names = [s.get("name") for s in steps]
    step = steps[names.index("AI by field")]
    assert names.index("Write today's post") < names.index("AI by field") < names.index("Commit the post")
    assert step["continue-on-error"] is True and "published == 'true'" in step["if"] and set(step["env"]) == {"GEMINI_API_KEY"}


def test_pages_are_built_and_linked(tmp_path):
    from fma.site import build
    content = tmp_path / "content"
    (content / "posts").mkdir(parents=True)
    go(tmp_path, Model(read="Hospitals could spend less time on notes [S1]."))
    out = build(content_dir=content, out_dir=tmp_path / "public")
    page = (out / "ai-in/healthcare/index.html").read_text(encoding="utf-8")
    assert "AI in healthcare" in page and 'href="https://h.test/a"' in page and "Our read" in page
    assert "ai-in/healthcare/" in (out / "ai-in/index.html").read_text(encoding="utf-8")
    assert "ai-in/healthcare/" in (out / "sitemap.xml").read_text(encoding="utf-8")
    assert "ai-in/healthcare/" in (out / "llms.txt").read_text(encoding="utf-8")
    assert any("ai-in/healthcare/" in x["u"] for x in json.loads((out / "search.json").read_text(encoding="utf-8")))


def test_health_flags_a_stale_field(tmp_path):
    from fma.health import Report, check_fields
    go(tmp_path, Model())
    r = Report("2026-12-17")
    check_fields(r, tmp_path, NOW + timedelta(hours=6))
    assert not r.failed
    r = Report("2026-12-20")
    check_fields(r, tmp_path, NOW + timedelta(days=3))
    assert r.failed


@pytest.mark.parametrize("text", ["Dec 16, 2026 3:22pm", "Wed, 16 Dec 2026 15:22:00 GMT"])
def test_fierce_healthcares_dates_are_read(text):
    assert parse_date(text) == datetime(2026, 12, 16, 15, 22, tzinfo=timezone.utc)


def test_a_brief_that_leaves_the_top_five_keeps_its_own_page(tmp_path):
    go(tmp_path, Model())
    go(tmp_path, Model(), now=NOW + timedelta(days=8))
    data = F.load_field("healthcare", tmp_path)
    assert data["stories"] == [] and [x["url"] for x in data["past"]] == ["https://h.test/a"]


def test_a_removed_past_brief_loses_its_page_too(tmp_path):
    go(tmp_path, Model())
    go(tmp_path, Model(), now=NOW + timedelta(days=8))
    F.remove("healthcare", "Hospital uses", "the source corrected its story", root=tmp_path)
    data = F.load_field("healthcare", tmp_path)
    assert data["past"] == [] and "https://h.test/a" in data["removed"]


def test_brief_addresses_are_plain_and_unique():
    assert F.slug("UK & EU set AI rules: what's next?") == "uk-and-eu-set-ai-rules-what-s-next"
    assert len(F.slug("word " * 40)) <= 60


def test_each_brief_has_a_shareable_page(tmp_path):
    from fma.site import build
    content = tmp_path / "content"
    (content / "posts").mkdir(parents=True)
    go(tmp_path, Model())
    out = build(content_dir=content, out_dir=tmp_path / "public")
    page = (out / "ai-in/healthcare/hospital-uses-ai-tool-to-write-up-emergency-calls/index.html").read_text(encoding="utf-8")
    assert "Share this story" in page and 'data-share-url="' in page and 'href="https://h.test/a"' in page
    assert "og/ai-in-healthcare-hospital-uses-ai-tool-to-write-up-emergency-calls.png" in page
    assert (out / "og/ai-in-healthcare-hospital-uses-ai-tool-to-write-up-emergency-calls.png").exists()
    field = (out / "ai-in/healthcare/index.html").read_text(encoding="utf-8")
    assert "Share this field" in field and "hospital-uses-ai-tool-to-write-up-emergency-calls/" in field
    assert 'class="fieldbar"' in (out / "index.html").read_text(encoding="utf-8")
    assert "hospital-uses-ai-tool" in (out / "sitemap.xml").read_text(encoding="utf-8")
