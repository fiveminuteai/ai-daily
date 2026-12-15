"""The duo desk (5 Nov 2026): the guest states no facts, plain words, length budget, all-or-nothing checks."""
from fma import duo_desk


def good():
    return {"guest": "rex", "lines": [
        {"who": "spark", "text": "xAI is accused of running at least 35 turbines without the permission it needed[S1]."},
        {"who": "guest", "text": "Turbines? The ones that burn fuel? I'm a fossil. I take that personally."},
        {"who": "spark", "text": "A group says it broke clean air rules, and it took xAI to court over it[S1]."},
        {"who": "guest", "text": "Clean air. I remember clean air.", "fx": ["beat"]},
        {"who": "spark", "text": "xAI said the turbines can move, so the rules don't apply to them at all[S1]."},
        {"who": "guest", "text": "They can move? I've seen glaciers move faster.", "fx": ["beat"]},
    ]}


def test_a_good_script_passes():
    assert duo_desk.problems(good()) == []


def test_the_guest_states_no_facts():
    d = good()
    d["lines"][1]["text"] = "Thirty-five turbines? In Memphis?"
    bad = " ".join(duo_desk.problems(d))
    assert "numbers" in bad and "Memphis" in bad
    d = good()
    d["lines"][3]["text"] = "Clean air rules matter[S1]."
    assert any("citations" in p for p in duo_desk.problems(d))


def test_hard_words_and_missing_citations_are_caught():
    d = good()
    d["lines"][0]["text"] = "xAI allegedly ran turbines and said they were exempt."
    bad = " ".join(duo_desk.problems(d))
    assert "hard words" in bad and "citation" in bad


def test_length_and_shape():
    d = good()
    d["lines"] = d["lines"][:4]
    assert any("lines" in p for p in duo_desk.problems(d))
    d = good()
    d["lines"].append({"who": "spark", "text": "And that is that[S1]."})
    assert "end on a guest punchline" in duo_desk.problems(d)


def test_script_adds_question_outro_and_sign_off():
    card = {"ask": "Should AI data centres face tougher rules?", "duo": good()}
    guest, lines = duo_desk.script(card, "Tell us in the comments.")
    assert guest == "rex"
    assert lines[0][0] == "spark" and lines[1][0] == "rex"
    assert lines[-4] == ("spark", "Should AI data centres face tougher rules? Tell us in the comments.")
    assert lines[-3] == ("spark", "Five Minute AI.", "card")
    assert lines[-2] == ("rex", "Smarter than your group chat.", "card")
    assert lines[-1] == ("spark", "Low bar.", "card", "beat")


def test_sign_off_rotates_and_never_repeats_back_to_back():
    picks = [duo_desk.sign_off(day * 5 + k)[1][1] for day in (739000, 739001) for k in range(5)]
    assert all(a != b for a, b in zip(picks, picks[1:]))
    assert len(set(picks)) == len(duo_desk.SIGN_OFFS)


def test_old_days_keep_their_reels():
    from fma import site
    sec = {"card": {"duo": good()}}
    assert not site.duo_ok({"date": "2026-11-05"}, sec)


def test_remotion_timeline_and_fallback(monkeypatch, tmp_path):
    """Remotion draws from a timeline built from the audio plan; when it fails, the Python drawing is used."""
    from fma import duo_reel
    pl = {"lines": [{"who": "spark", "text": "Revenue hit $17 billion[S1].", "start": 0.0, "end": 3.0, "said": 2.5,
                     "card": False, "tags": set()},
                    {"who": "doubt", "text": "Party!", "start": 3.0, "end": 4.0, "said": 0.6, "card": False,
                     "tags": {"confetti"}}],
          "seconds": 5.0, "lead": 0.12, "guest": "doubt", "mouth": {"spark": [0.1, 0.5], "doubt": [0.0, 0.2]}}
    tl = duo_reel.timeline({"sources": []}, {"category": "products", "paragraphs": []}, pl)
    assert tl["lines"][0]["fig"] == "$17B" and tl["lines"][0]["groups"] and tl["lines"][1]["tags"] == ["confetti"]
    assert "[S1]" not in tl["lines"][0]["text"] and tl["label"] == "PRODUCTS"
    assert tl['mouth']['spark'] == [0.1, 0.5] and tl['seconds'] == 5.0
    # 15 Nov 2026: numbers are lit in the captions; the picture kicks on frame 0 and on the guest's last word
    assert any(w.get("n") for g in tl["lines"][0]["groups"] for w in g) and not any(w.get("n") for g in tl["lines"][1]["groups"] for w in g)
    assert tl["kicks"][0] == 0.0 and len(tl["kicks"]) == 2 and 3.0 < tl["kicks"][1] < 4.0
    assert "hookCard" not in tl                          # no cover on this card: no hook text
    sec = {"category": "products", "paragraphs": [], "card": {"cover": "Acme revenue hits $17 billion[S1].", "cover_hi": "$17 billion"}}
    tl = duo_reel.timeline({"sources": []}, sec, pl)
    assert tl["hookCard"] == "Acme revenue hits $17 billion" and tl["hookHi"] == "$17 billion" and tl["hookUntil"] == 3.0
    sec["card"]["hook_card"] = "Microsoft email went down"       # a hand-set hook text wins, without the lit words
    tl = duo_reel.timeline({"sources": []}, sec, pl)
    assert tl["hookCard"] == "Microsoft email went down" and "hookHi" not in tl
    sec["card"] = {"cover": "A cover line that simply goes on and on until it runs past fourteen words here[S1]."}
    assert duo_reel.timeline({"sources": []}, sec, pl)["hookCard"].startswith("A cover line")   # 8 Dec 2026: long beats none
    # real word times, when the speech clock ran, move the kick to where the word is said
    pl["lines"][1]["words"] = [("Party!", 0.5)]
    assert duo_reel.timeline({"sources": []}, sec, pl)["kicks"][1] == 3.5


def test_number_binding_flags_moves_not_rewordings():
    # 8 Nov 2026: "$1.25 trillion", a year and "50 working" were false alarms that cost two Reels their duo scripts
    from fma.duo_desk import binding_problems as b
    assert b(["Meta has 23 data centres[S6]."], "Meta has data centers in 23 states, she said.")
    assert not b(["OpenAI is valued at $1.25 trillion[S2]."], "OpenAI is valued at $1.25 trillion and raised more.")
    assert not b(["In 2026 the claim emerged[S1]."], "A 2026 report made the claim.")
    assert not b(["About 50 people were working on it[S1]."], "About 50 focused on frontier research.")


def test_metr_is_said_meter():
    from fma.voice import spoken
    assert spoken("METR's authors say") == "Meter's authors say"


def test_solo_report_signs_off_with_the_name_only():
    """8 Nov 2026: a straight report has Spark alone, no guest lines and no gag in the sign-off."""
    card = {"ask": "Should chip makers check their buyers more closely[S2]?",
            "duo": {"guest": "solo", "lines": [{"who": "spark", "text": "A memo claims X[S2]."}]}}
    guest, lines = duo_desk.script(card, "Tell us below.")
    assert guest == "solo"
    assert [ln[0] for ln in lines] == ["spark"] * 3
    assert lines[-1] == ("spark", "Five Minute AI.", "card")


def test_closing_order_tries_the_pick_then_shorter_closings():
    order = duo_desk.closing_order(7)
    assert order[0] == 7 % len(duo_desk.SIGN_OFFS) and sorted(order) == list(range(len(duo_desk.SIGN_OFFS)))
    lengths = [len(duo_desk.SIGN_OFFS[i][0] + duo_desk.SIGN_OFFS[i][1]) for i in order[1:]]
    assert lengths == sorted(lengths)


# ---- banter (8 Nov 2026): Spark's comebacks, the guest's topper and callback, worn-out lines

def banter_opt():
    return {"comeback": "Rex, you're not even on fire.", "topper": "Not yet. Give it a minute.",
            "callback": "Moving turbines. Still faster than my paperwork."}


def test_banter_puts_the_comeback_after_the_first_reaction_and_ends_on_the_callback():
    d = duo_desk.add_banter(good(), banter_opt())
    assert [ln["who"] for ln in d["lines"]] == ["spark", "guest", "spark", "guest", "spark", "guest", "spark", "guest"]
    assert d["lines"][2]["kind"] == "comeback" and d["lines"][3]["fx"] == ["beat"]
    assert d["lines"][-1]["text"].startswith("Moving turbines") and d["lines"][-1]["fx"] == ["beat"]
    assert duo_desk.problems(d) == []


def test_a_comeback_states_no_facts():
    d = duo_desk.add_banter(good(), {**banter_opt(), "comeback": "That was 35 turbines, Rex[S1]."})
    bad = " ".join(duo_desk.problems(d))
    assert "comeback may not say numbers" in bad and "citations" in bad
    d = duo_desk.add_banter(good(), {**banter_opt(), "comeback": "Tell it to Memphis, Rex."})
    assert any("may not name" in p for p in duo_desk.problems(d))


def test_the_guest_calls_itself_a_box_once_at_most():
    d = duo_desk.add_banter(good(), {**banter_opt(), "callback": "And I'm a fossil. Still faster."})
    assert any("more than once" in p for p in duo_desk.problems(d))      # line 2 already says "I'm a fossil"


def test_worn_out_phrases():
    stale = {"i'm a box"}
    assert duo_desk.is_stale("Even I plan ahead. I'm a box.", stale)
    assert not duo_desk.is_stale("Even I plan ahead.", stale)


def test_only_fact_lines_are_fact_checked():
    d = duo_desk.add_banter(good(), banter_opt())
    facts = [ln for ln in d["lines"] if duo_desk.is_fact(ln)]
    assert len(facts) == 3 and all("[S1]" in ln["text"] for ln in facts)


class Chain:
    def __init__(self, reply):
        self.reply = reply

    def ask_json(self, *a, **kw):
        return self.reply


def test_banter_step_keeps_a_passing_option_and_drops_a_rule_breaker(monkeypatch):
    monkeypatch.setattr(duo_desk, "stale_phrases", lambda guest, *a, **k: set())
    bad = {**banter_opt(), "comeback": "It was 35 of them[S1]."}
    out = duo_desk.banter_step(Chain({"options": [bad, banter_opt()]}), good())
    assert out and out["lines"][2]["text"] == "Rex, you're not even on fire."
    assert duo_desk.banter_step(Chain({"options": [bad]}), good()) is None


def test_a_comeback_cannot_answer_a_line_not_said_yet(monkeypatch):
    monkeypatch.setattr(duo_desk, "stale_phrases", lambda guest, *a, **k: set())
    early = {**banter_opt(), "comeback": "Clean air rules? You love those.", "topper": "Love is a strong word."}
    assert duo_desk.banter_step(Chain({"options": [early]}), good()) is None      # clean air comes in line 3


# ---- decency (9 Nov 2026): "healthy, not mean, not violent"

def test_indecent_jokes_fail_on_any_story():
    d = duo_desk.add_banter(good(), {**banter_opt(), "comeback": "At least the spy got laid."})
    assert any("not decent" in p for p in duo_desk.problems(d))
    d = good()
    d["lines"][3]["text"] = "Somebody shoot the turbines."
    assert any("not decent" in p for p in duo_desk.problems(d))


def test_a_sensitive_story_keeps_jokes_off_private_life_and_has_no_comebacks():
    d = good()
    d["lines"][1]["text"] = "Romantic, but bad security."
    assert not any("private life" in p for p in duo_desk.problems(d))           # an ordinary story
    d["sensitive"] = True
    assert any("private life" in p for p in duo_desk.problems(d))
    talk = duo_desk.add_banter(good(), banter_opt())
    talk["sensitive"] = True
    assert any("no comebacks" in p for p in duo_desk.problems(talk))


def test_sensitive_stories_are_recognised():
    assert duo_desk.is_sensitive({"title": "CEO admits affair with suspected spy", "paragraphs": []})
    assert not duo_desk.is_sensitive({"title": "OpenAI raises $11 billion", "paragraphs": ["It raised money."]})
    assert duo_desk.is_sensitive({"title": "Nvidia board probes CEO's link to suspected spy",
                                  "paragraphs": ["He admitted to an affair with a former executive[S1]."]})


def test_every_published_joke_still_passes_the_filter():
    import json
    from pathlib import Path
    rows = [json.loads(x) for x in Path("data/bank/duo_pairs.jsonl").read_text(encoding="utf-8").splitlines() if x]
    assert all(not duo_desk.joke_problems(r["joke"]) for r in rows)


def test_dates_and_model_names_are_not_moved_numbers():
    src = "In an October 16 edit to its blog, Google changed the page. Claude Fable 5.2 and Mythos 5.2 solved two problems."
    assert duo_desk.binding_problems(["Google changed its blog on October 16 blog post[S1]."], src) == []
    assert duo_desk.binding_problems(["Claude Fable 5.2 solved two open problems[S1]."], src) == []
    # a real moved number is still caught
    src2 = "Meta has data centres in 23 states."
    assert duo_desk.binding_problems(["Meta has 23 data centres[S1]."], src2)


def test_a_duo_falls_back_to_the_checked_card_when_the_facts_step_gives_up():
    card = {"hook": "Google says connected Gmail files can reach human reviewers[S4].",
            "points": ["Testers found Gemini pulls files in the background, without any tags[S4].",
                       "Google's own advice is not to connect apps holding confidential files[S4].",
                       "Results vary each run, the testers found[S4]."]}
    lines = duo_desk.card_facts(card)
    assert lines and len(lines) == 3 and all("[S4]" in t for t in lines)
    assert duo_desk.card_facts({"hook": "Too short[S1].", "points": []}) is None
    # 15 Nov 2026: a line whose only jargon has an exact plain swap is swapped, not refused
    swap = {"hook": "Acme reported record revenue of 5 billion dollars this quarter[S1].",
            "points": ["Acme sold 2 million phones in India last month[S1].",
                       "Acme plans 40 new stores across the country next year[S1]."]}
    got = duo_desk.card_facts(swap)
    assert got and len(got) == 3 and "sales" in got[0] and "revenue" not in got[0]


def test_a_card_too_hard_for_a_duo_says_so_in_the_log(caplog):
    """15 Nov 2026: the top Reel went out plain and the run log said nothing about why."""
    from fma import duo_desk
    card = {"hook": "Agents allegedly moved chips to China last year[S1].", "points": ["Short[S1]."]}
    assert duo_desk.write(None, {"title": "T", "paragraphs": []}, card, card_only=True) is None
    assert any("no duo for 'T'" in r.message for r in caplog.records)


def test_duo_facts_are_fact_checked_before_the_jokes_are_written():
    """11 Nov 2026: a duo line said "a massive $1.4 trillion" for a source that never says it; layer 1 then dropped
    the whole duo after it was written. The writer now checks its facts first and falls back to the card's lines."""
    from fma.duo_desk import card_facts, prechecked
    from fma.verify import Verifier, cites
    src = [{"id": "S1", "title": "All seven Anthropic founders will each cash out about $250M in IPO", "url": "u",
            "text": "Each of the seven co-founders plans to sell 3,378,378 shares. At the midrange of $74, each founder "
                    "would receive just shy of $250 million. Collectively, the founders will control 51.1% of the votes."}]
    v = Verifier(src)
    check = lambda t: v.sentence(t, "duo pre-check", ["S1"])
    bad = ["Anthropic's IPO could value the company at a massive $1.4 trillion[S1].",
           "Each of the seven co-founders plans to sell 3,378,378 shares[S1].",
           "The founders will control 51.1% of the votes[S1]."]
    assert prechecked(bad, check) is None                      # two good lines are not a duo
    card = {"hook": "Anthropic founders will each get nearly $250 million[S1].",
            "points": ["Each of the seven co-founders plans to sell 3,378,378 shares[S1].",
                       "The founders will control 51.1% of the votes[S1]."]}
    lines = prechecked(bad, check) or prechecked(card_facts(card), check)
    assert lines and len(lines) == 3 and all(cites(t) for t in lines)
    assert prechecked(bad, None) == bad                        # no checker: unchanged (tests, local runs)


def test_gentle_mode_applies_while_jokes_are_ranked_and_source_limits_while_facts_are_checked():
    """11 Nov 2026: the Nvidia duo died three times at the final check on a 'partner' joke the ranker had picked,
    and the Google duo on 'keep nearly'. Both rules now run where a fallback still exists."""
    from fma.duo_desk import prechecked, rank_reaction
    score, why = rank_reaction("Love is complicated. So are chips.", "The board will investigate[S1].", [], [],
                               "doubt", sensitive=True)
    assert score < 0 or why, (score, why)
    lines = ["Doctors lose 28 hours a week to paperwork[S1].", "Google built a tool for it[S1].",
             "Three hospitals will try it first[S1].", "It starts next year in America[S1]."]
    kept = prechecked(lines, lambda t: t, "Doctors lose nearly 28 hours a week to paperwork.")
    assert kept and lines[0] not in kept and len(kept) == 3


def test_a_story_promoted_into_a_reel_slot_after_the_checks_still_gets_a_duo(monkeypatch):
    """12 Nov 2026: two scripted stories lost their cards in the fact-check; the story promoted into the third
    Reel slot had never been given a duo."""
    from fma import duo_desk
    card = lambda reel, duo=None: {"hook": "h[S1].", "points": ["a[S1].", "b[S1]."], "reel": reel,     # noqa: E731
                                   **({"duo": duo} if duo else {})}
    post = {"date": "2026-11-12", "sections": [
        {"title": "A", "card": card(6, {"guest": "doubt", "lines": []})}, {"title": "B", "card": card(8, {"guest": "doubt", "lines": []})},
        {"title": "C", "card": None}, {"title": "D", "card": card(6)}, {"title": "E", "card": card(3)}]}
    asked = []

    def fake_write(chain, section, card, check=None, card_only=False):
        asked.append((section["title"], card_only))
        return {"guest": "doubt", "lines": [{"who": "spark", "text": "h[S1]."}]}
    monkeypatch.setattr(duo_desk, "write", fake_write)
    out = duo_desk.top_up(object(), post, slots=4)
    assert asked == [("D", True)]                              # only the Reel story without one; E is under the bar
    assert out["sections"][3]["card"]["duo"]["guest"] == "doubt"

    class Late:
        def time_left(self):
            return 60.0
    post["sections"][3]["card"].pop("duo")
    asked.clear()
    duo_desk.top_up(Late(), post, slots=4)
    assert asked == [] and post["sections"][3]["card"]["duo"]["stock"]   # out of time: no model call, the stock duo
    #                                                                       (3 Dec 2026: never Spark alone)


def test_a_story_without_a_duo_gets_spark_alone_from_its_own_checked_lines():
    """15 Nov 2026: the still card Reel used for these was 38-54% still frames."""
    from fma.duo_desk import solo_script
    card = {"hook": "Acme shipped Nova on Monday[S1].", "points": ["Nova costs 5 dollars a month[S1].",
            "Acme said 2 million people signed up[S1].", "It runs on phones[S1]."], "take": "Cheaper AI is coming[S1].",
            "ask": "Would you pay?"}
    cuts = list(solo_script(card, "Follow for more."))
    said = [[t for who, t, *_ in c if who == "spark"] for c in cuts]
    assert len(cuts) == 4 and all(who == "spark" for c in cuts for who, *_ in c)       # nobody else speaks
    assert said[0][:5] == [card["hook"], *card["points"], card["take"]] and "Would you pay?" in said[0][5]
    assert said[1][:4] == [card["hook"], *card["points"]] and said[3][:2] == [card["hook"], card["points"][0]]
    assert [len(c) for c in cuts] == sorted((len(c) for c in cuts), reverse=True)        # fullest first


def test_jokes_step_skips_a_reaction_the_final_check_would_reject(monkeypatch):
    """19 Nov 2026: the guest said "Neon" (a name in Spark's line) and the final check dropped the Gemini duo.
    The jokes step now picks the next candidate that passes the final check instead."""
    monkeypatch.setattr(duo_desk, "stale_phrases", lambda guest, *a, **k: set())
    monkeypatch.setattr(duo_desk, "similar_pairs", lambda guest, line: [])
    monkeypatch.setattr(duo_desk, "rank_reaction", lambda c, *a, **k: (1.0, ""))
    lines = ["Google released Gemini 4 Neon for big office jobs [S1].",
             "It reads a whole library of files in one go [S1].",
             "Neon is aimed at companies with long reports [S1]."]
    answers = iter([["So it reads more than I do."], ["A library? I can't finish a menu."],
                    ["Neon sounds like a nightclub.", "Long reports, my favourite bedtime story."]])
    monkeypatch.setattr(duo_desk, "_ask", lambda *a, **k: {"reactions": next(answers)})
    jokes = duo_desk.jokes_step(object(), "doubt", lines, k=2)
    assert jokes is not None and "Neon" not in jokes[2]
    assert not duo_desk.problems(duo_desk.assemble("doubt", lines, jokes))


def test_a_reel_with_no_question_never_says_tell_us_in_the_comments():
    """19 Nov 2026, Pavan: the 09:00 Reel ended "Tell us in the comments below" with no question before it."""
    from fma.voice import OUTRO, OUTRO_NO_ASK
    duo = {"guest": "doubt", "lines": [{"who": "spark", "text": "A fact[S1]."}, {"who": "guest", "text": "Oh no."}]}
    _g, lines = duo_desk.script({"duo": duo, "ask": None}, OUTRO)
    closes = [t for who, t, *_ in lines if who == "spark" and "follow us" in t.lower()]
    assert closes == [OUTRO_NO_ASK] and not any("comments" in t.lower() for _w, t, *_ in lines)
    _g, lines = duo_desk.script({"duo": duo, "ask": "Would you use it?"}, OUTRO)
    assert any(t == "Would you use it? " + OUTRO for _w, t, *_ in lines)


def test_tuned_prompts_belong_to_the_model_they_were_tuned_on(tmp_path, monkeypatch):
    """19 Nov 2026: the 7B's tuned prompts were applied to any local model; the 35B now starts from the built-in."""
    import json
    from fma import config, duo_desk
    monkeypatch.setattr(config, "ROOT", tmp_path)
    (tmp_path / "data" / "tuned").mkdir(parents=True)
    t = {"instructions": "Do it like this.", "demos": []}
    (tmp_path / "data/tuned/local.json").write_text(json.dumps({"model": "qwen2.5:7b", "facts": t}), encoding="utf-8")
    assert duo_desk.tuned("facts", "qwen2.5:7b") == t
    assert duo_desk.tuned("facts", "qwen3.6-35b-a3b") is None                 # no file of its own: built-in prompts
    assert duo_desk.tuned_path("qwen3.6-35b-a3b").name == "qwen3.6-35b-a3b.json"
    (tmp_path / "data/tuned/qwen3.6-35b-a3b.json").write_text(json.dumps({"model": "qwen2.5:7b", "facts": t}), encoding="utf-8")
    assert duo_desk.tuned("facts", "qwen3.6-35b-a3b") is None                 # a file tuned on another model is ignored


def test_a_card_with_no_written_duo_still_gets_one_never_spark_alone():
    """3 Dec 2026, Pavan: "no reel should be spark only". 2 Dec's Muse Charm Reel had two checked lines and no duo."""
    from fma.duo_desk import STOCK, joke_problems, problems, stock_duo, top_up
    card = {"hook": "Meta launches Muse Charm for $299[S3].",
            "points": ["It comes with 12 months of Verizon 5G at no extra cost[S4].", "It offers up to 24 hours of battery[S4]."]}
    for guest in STOCK:
        d = stock_duo(card, guest)
        assert d and d["guest"] == guest and d["stock"]
        assert [ln["text"] for ln in d["lines"] if ln["who"] == "spark"] == [card["hook"], *card["points"]]   # checked lines only
        assert all("; write " in p for p in problems(d))        # only the writer's minimum length, by design
    assert all(not joke_problems(r) for b in STOCK.values() for r in b)
    assert stock_duo({"hook": "Only a hook[S1]."}) is None                                  # nothing to say

    class NoTime:
        def time_left(self):
            return 0
    post = {"date": "2026-12-02", "sections": [{"title": "Meta releases Muse Charm", "paragraphs": ["x[S3]."],
                                                "card": dict(card)}]}
    out = top_up(NoTime(), post, 4)
    assert out["sections"][0]["card"]["duo"]["stock"]


def test_the_last_resort_duo_is_never_refused_over_a_hard_word():
    """13 Dec 2026: Reel 1 went out as Spark alone: its checked lines said "revenue", and stock_duo() returned None."""
    from fma.duo_desk import GUESTS, stock_duo
    card = {"hook": "OpenAI's November revenue fell short, with enterprise sales down 42%[S1].",
            "points": ["OpenAI allegedly missed its quarterly revenue targets[S1]."]}
    for guest in GUESTS:
        duo = stock_duo(card, guest)
        assert duo and [ln["text"] for ln in duo["lines"] if ln["who"] == "spark"] == [card["hook"], *card["points"]]
