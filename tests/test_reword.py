"""fma/reword.py: a line that fails both takes is reworded before the post is saved (15 Dec 2026, Pavan: "yes, add
rewording going forward")."""
import json

from fma import reword

STORY = "Nvidia says the new chip will cut power use by 40 percent. The company reduces staff costs too."


def duo(*texts):
    return {"guest": "doubt", "lines": [{"who": "guest" if i % 2 else "spark", "text": t} for i, t in enumerate(texts)]}


def card():
    return {"duo": duo("Nvidia says the new chip will cut power use by 40 percent[S1].", "My old hinges sigh at that.",
                       "The company reduces staff costs too[S1].", "Lovely. Less of everything."), "ask": "Big deal, or not?"}


class Chain:
    """Answers in order: each reply is a list of options or a dict."""

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def ask_json(self, system, user, **kw):
        self.prompts.append(user)
        r = self.replies.pop(0)
        return {"options": r} if isinstance(r, list) else r


def voice_that_misreads(*words):
    """speak() that gets every line with one of `words` wrong."""
    def speak(who, text):
        bad = [w for w in words if w in text.lower().replace("?", " ").replace(".", " ").split()]
        return {"text": reword.plain(text), "heard": "…", "wrong": bad, "fails": [f"wrong words: {', '.join(bad)}"] if bad else []}
    return speak


def ok_check(text):
    return text


def test_a_joke_the_voice_misreads_is_reworded_and_the_rest_is_untouched():
    c = card()
    before = json.loads(json.dumps(c))
    chain = Chain(["My old hinges groan at that."])
    out = reword.reword_card(chain, c, STORY, ok_check, voice_that_misreads("sigh"))
    assert [o["new"] for o in out if o["old"] == "My old hinges sigh at that."] == ["My old hinges groan at that."]
    assert c["duo"]["lines"][1]["text"] == "My old hinges groan at that."
    assert [ln for i, ln in enumerate(c["duo"]["lines"]) if i != 1] == [ln for i, ln in enumerate(before["duo"]["lines"]) if i != 1]
    assert '"sigh"' in chain.prompts[0]


def test_a_new_joke_passes_the_same_rules_and_the_voice():
    """A number, a name Spark used, an indecent word and a second misread are all refused; then a stock reaction."""
    c = card()
    chain = Chain(["All 40 hinges groan.", "Nvidia makes me groan.", "That's a sexy chip.", "I sigh again.", "My hinges creak at that."])
    reword.reword_card(chain, c, STORY, ok_check, voice_that_misreads("sigh", "creak"))
    from fma.duo_desk import STOCK
    assert c["duo"]["lines"][1]["text"] in STOCK["doubt"]


def test_no_writer_still_fixes_a_joke_but_never_a_fact():
    c = card()
    out = reword.reword_card(None, c, STORY, ok_check, voice_that_misreads("sigh", "reduces"))
    assert "sigh" not in c["duo"]["lines"][1]["text"]
    assert c["duo"]["lines"][2]["text"] == "The company reduces staff costs too[S1]."
    assert [o["new"] for o in out if "reduces" in o["old"]] == [None]


def test_a_fact_changes_only_in_the_flagged_word_and_only_when_it_means_the_same():
    c = card()
    chain = Chain(["The company cuts staff costs too."], {"same": True})
    reword.reword_card(chain, c, STORY, ok_check, voice_that_misreads("reduces"))
    assert c["duo"]["lines"][2]["text"] == "The company cuts staff costs too[S1]."
    for replies, check in [((["The company cuts staff costs too."], {"same": False}), ok_check),      # the meaning moved
                           ((["The company cuts staff costs too."],), lambda t: None),                # the fact-check refuses it
                           ((["The company cuts jobs too."],), ok_check),                             # more than the word changed
                           ((["Nvidia cuts staff costs too."],), ok_check)]:                          # a name came in
        c = card()
        reword.reword_card(Chain(*replies), c, STORY, check, voice_that_misreads("reduces"))
        assert c["duo"]["lines"][2]["text"] == "The company reduces staff costs too[S1]."


def test_numbers_limits_and_negatives_are_never_touched():
    old = "The tool reduces costs by up to 40 percent[S1]."
    assert reword.same_fact(old, "The tool cuts costs by up to 40 percent[S1].", ["reduces"], STORY)
    assert not reword.same_fact(old, "The tool cuts costs by 40 percent[S1].", ["reduces"], STORY)
    assert not reword.same_fact(old, "The tool cuts costs by up to 50 percent[S1].", ["reduces"], STORY)
    assert not reword.same_fact(old, "The tool never cuts costs by up to 40 percent[S1].", ["reduces"], STORY)
    assert not reword.same_fact(old, "The tool cuts costs by up to 40 percent[S2].", ["reduces"], STORY)


def test_the_closing_question_stays_one_question_without_new_names():
    c = {**card(), "ask": "Should firms disclose this[S1]?"}
    chain = Chain(["Should Google tell us this?", "Should firms tell us this?"])
    reword.reword_card(chain, c, STORY, ok_check, voice_that_misreads("disclose"))
    assert c["ask"] == "Should firms tell us this[S1]?"


def test_a_linking_line_the_voice_misreads_is_swapped_for_another_set():
    from fma import hook_loop
    c = card()
    c["duo"]["loop"] = {"question": "So what now?", "tease1": "Wait for it.", "tease2": "Save this one."}
    reword.reword_card(None, c, STORY, ok_check, voice_that_misreads("save"))
    said = " ".join(ln["text"] for ln in hook_loop.weave(c["duo"])).lower()
    assert "save" not in said


def test_the_day_is_saved_with_the_new_words_in_the_post_and_the_log(tmp_path, monkeypatch):
    for d in ("content/posts", "content/reports", "data/sources"):
        (tmp_path / d).mkdir(parents=True)
    post = {"date": "2026-12-15", "sections": [{"title": "Nvidia", "paragraphs": [STORY + "[S1]"], "card": {**card(), "hook": "Nvidia cuts[S1].", "reel": 9}}]}
    (tmp_path / "content/posts/2026-12-15.json").write_text(json.dumps(post), encoding="utf-8")
    (tmp_path / "content/reports/2026-12-15.json").write_text(json.dumps({"entries": [
        {"where": "card[0] duo line 2", "text": "My old hinges sigh at that.", "status": "ok"}]}), encoding="utf-8")
    monkeypatch.setattr(reword, "speaker", lambda guest: voice_that_misreads("sigh"))
    out = reword.day("2026-12-15", Chain(["My old hinges groan at that."]), root=tmp_path)
    assert [o["new"] for o in out] == ["My old hinges groan at that."]
    saved = json.loads((tmp_path / "content/posts/2026-12-15.json").read_text(encoding="utf-8"))
    assert saved["sections"][0]["card"]["duo"]["lines"][1]["text"] == "My old hinges groan at that."
    entry = json.loads((tmp_path / "content/reports/2026-12-15.json").read_text(encoding="utf-8"))["entries"][0]
    assert entry["text"] == "My old hinges groan at that." and entry["before_voice"] == "My old hinges sigh at that."


def test_out_of_time_leaves_the_post_as_written(tmp_path, monkeypatch):
    c = card()
    assert reword.reword_card(Chain(), c, STORY, ok_check, voice_that_misreads("sigh"), left=lambda: 0) == []
    assert c == card()


def test_the_morning_run_rewords_before_the_queue_and_can_never_cost_the_post():
    import yaml
    from pathlib import Path
    steps = yaml.safe_load(Path(__file__).resolve().parent.parent.joinpath(".github/workflows/daily.yml").read_text(encoding="utf-8"))["jobs"]["generate"]["steps"]
    names = [s.get("name") for s in steps]
    k = names.index("Reword lines the voice gets wrong")
    assert names.index("Write today's post") < k < names.index("Social queue") < names.index("Commit the post")
    assert steps[k]["continue-on-error"] is True and steps[k]["timeout-minutes"] <= 14


def test_every_fixed_linking_set_can_be_the_one_that_replaces_a_misread_one():
    """15 Dec 2026: three of the five sets failed the check meant for written ones, so a swap to them was ignored."""
    from fma import hook_loop
    for bank in hook_loop.BANK:
        c = card()
        c["duo"]["loop"] = dict(zip(hook_loop.MAX_WORDS, bank))
        assert bank[2] in [ln["text"] for ln in hook_loop.weave(c["duo"])]


def test_a_half_translated_or_unfinished_line_is_never_used():
    """15 Dec 2026, on the real 14 Dec post: qwen2.5:7b reworded "I have questions. Mostly sighs." as "I have" plus
    Chinese, and the voice check, which compares Latin words only, passed it."""
    from fma import readback
    import numpy as np
    for t in ["I have\u7591\u8651\u3002", "I have \u7591\u8651.", "Great \U0001F600.", "So many", "Hmm.", "*Sighs* loudly."]:
        assert not reword.whole(t), t
    for t in ["I have questions. Mostly groans.", "Wow, it\u2019s \u201cnew\u201d\u2014again!", "The tool cuts costs by $5 million[S1]."]:
        assert reword.whole(t), t
    silent = np.zeros(24000)
    assert any("can't read" in f for f in readback.check(silent, 24000, "I have\u7591\u8651\u3002", ["I", "have"])["fails"])
    assert not readback.foreign("Caf\u00e9 na\u00efve")
