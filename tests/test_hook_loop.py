from pathlib import Path

from fma import duo_desk, headline, hook_loop


def duo(**more):
    s = lambda t: {"who": "spark", "text": t + "[S1]."}  # noqa: E731
    g = lambda t: {"who": "guest", "text": t}  # noqa: E731
    return {"guest": "doubt", "lines": [s("Acme's robot quit its job"), g("Same."), s("Every shop loses its robot on Monday"),
                                        g("Finally, a lie-in"), s("The robot asked for a pay rise of 40%"), g("Bold.")], **more}


def test_hook_rehook_rehook_question():
    card = {"ask": "Would you pay a robot?", "duo": duo()}
    _, plain = duo_desk.script(card, "Tell us in the comments.")
    _, lines = duo_desk.script(card, "Tell us in the comments.", loop=True)
    who = [x[0] for x in lines[:8]]
    assert who == ["spark", "doubt", "spark", "spark", "doubt", "spark", "spark", "doubt"]
    assert lines[1][1].startswith("Same. ") and lines[1][1].endswith("?")         # the joke stays, then the question
    assert lines[8][1].startswith("Would you pay a robot?")                        # and the viewer's question at the end
    facts = [x for x in plain if x[0] == "spark"]
    assert all(x in lines for x in facts)                                          # every checked line, untouched
    from fma.hush import key_line
    assert "40%" in lines[key_line(lines)][1]                                      # the music stops for the payoff


def test_a_private_life_story_gets_the_question_but_no_teasing():
    lines = hook_loop.weave(duo(sensitive=True))
    assert len(lines) == 6 and lines[1]["text"].endswith(hook_loop.GENTLE)


def test_a_story_cut_to_two_facts_still_rehooks_once():
    d = duo()
    d["lines"] = d["lines"][:4]
    lines = hook_loop.weave(d)
    assert [ln["who"] for ln in lines] == ["spark", "guest", "spark", "spark", "guest"]


def test_a_written_loop_may_claim_nothing():
    good = {"question": "So why did the robot quit?", "tease1": "Wait for this part.", "tease2": "And here's the rest."}
    assert hook_loop.ok(good, duo())
    for bad in ({"question": "Why did the robot lie?"}, {"tease1": "They hid a secret."}, {"tease2": "It cost 9 jobs."},
                {"question": "Tell me more."}, {"tease1": ""}):
        assert not hook_loop.ok({**good, **bad}, duo()), bad
    lines = hook_loop.weave(duo(loop=good))
    assert lines[1]["text"].endswith(good["question"]) and lines[2]["text"] == good["tease1"]
    assert hook_loop.weave(duo(loop={"question": "Scandal?"}))[2]["text"] in {b[1] for b in hook_loop.BANK}


def test_the_bank_passes_the_rules():
    for q, a, b in hook_loop.BANK:
        assert q.endswith("?") and not any(duo_desk.joke_problems(x) for x in (q, a, b))
        assert hook_loop._words(" ".join((q, a, b))) <= hook_loop.PLAIN | {"don't"}


def test_every_reel_ends_on_a_question():
    card = {"hook": "h[S1].", "points": ["a[S1].", "b[S1]."], "reel": 9, "ask": None, "duo": duo()}
    out = duo_desk.top_up(None, {"date": "2026-12-08", "sections": [{"title": "T", "card": card}]}, 4)
    assert out["sections"][0]["card"]["ask"].endswith("?")


def test_the_headline_check_reads_the_video(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        return
    make = lambda p, box: subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=0x120E2A:s=270x480:d=1",  # noqa: E731
                                          *(["-vf", "drawbox=25:105:220:50:0xFFD65A:fill"] if box else []), "-pix_fmt", "yuv420p", str(p)], check=True)
    make(tmp_path / "a.mp4", True)
    make(tmp_path / "b.mp4", False)
    assert headline.shown(tmp_path / "a.mp4") is True and headline.shown(tmp_path / "b.mp4") is False
    assert headline.shown(Path(tmp_path / "none.mp4")) is None


def test_a_reel_without_a_headline_fails_the_health_check():
    from fma.health import Report, check_media
    for part in ({"reels": [{"file": "reels/01.mp4", "duo": "doubt", "seconds": 35, "cover": True, "headline": False}]},
                 {"reels": [], "youtube": {"file": "youtube.mp4", "headline": False}}):
        r = Report("2026-12-08")
        check_media(r, {"voice": True, "slides": ["1"], **part}, {"sections": []})
        assert any("no headline" in str(i) for i in r.items)


def test_a_script_that_lost_its_opening_starts_on_the_hook():
    d = {**duo()}
    d["lines"] = [{"who": "spark", "text": "Acme fired someone[S1]."}, {"who": "guest", "text": "Ouch."}, *d["lines"]]
    cut = duo_desk.prune(d, {"Acme fired someone[S1]."})
    assert cut["lost_hook"] and "lost_hook" not in duo_desk.prune(d, {d["lines"][4]["text"]})
    _, lines = duo_desk.script({"hook": "Acme's robots walk out[S1].", "ask": "Fair?", "duo": cut}, "", loop=True)
    assert lines[0] == ("spark", "Acme's robots walk out[S1].") and lines[1][1].startswith("Acme's robot quit")


def test_a_long_story_is_cut_before_it_loses_the_pattern():
    """8 Dec 2026: 7 Dec's fourth Reel ran over the cap and went out in the old format."""
    d = duo()
    d["lines"][4:4] = [{"who": "spark", "text": "Shops in many towns are very cross about it[S1]."}, {"who": "guest", "text": "Who isn't."}]
    card = {"ask": "Fair?", "duo": d}
    told = list(duo_desk.takes(card, "Tell us.", [0]))
    size = [sum(len(x[1].split()) for x in lines) for _, lines, _ in told]
    assert [p for *_, p in told] == [True] * (len(told) - 1) + [False]      # the old format is the last resort
    assert min(size[:-1]) < size[-1] and size[0] > size[1] > size[2] > size[3]    # and the cuts are shorter than it
    checked = {ln["text"] for ln in d["lines"]}
    for _, lines, pattern in told[:-1]:
        said = [x[1] for x in lines]
        assert said[0] == d["lines"][0]["text"] and d["lines"][-2]["text"] in said and "Bold." in said
        assert "?" in said[1] and lines[1][0] == "doubt"
        assert all(t in checked for t in said if "[S" in t)                  # only whole, checked lines
        from fma.hush import key_line
        assert "40%" in said[key_line(lines)]


def test_a_fact_the_next_line_leans_on_is_never_cut():
    d = duo()
    d["lines"][4]["text"] = "They want it back[S1]."
    assert any("every shop" in ln["text"].lower() for ln in hook_loop.shorten(d, 5)["lines"])


def test_a_comeback_before_the_second_fact_makes_way_for_the_question():
    d = duo()
    d["lines"].insert(2, {"who": "spark", "kind": "comeback", "text": "You have a job?"})
    assert hook_loop.woven(d) and "You have a job?" not in [ln["text"] for ln in hook_loop.weave(d)]


def test_the_health_check_fails_a_reel_without_the_pattern():
    from fma import health
    def fails(loop):  # noqa: E306
        r = health.Report("2026-12-08")
        media = {"date": "2026-12-08", "reels": [{"file": "reels/01.mp4", "duo": "doubt", "loop": loop, "seconds": 40}],
                 "youtube": {"file": "youtube.mp4", "loop": loop}}
        health.check_media(r, media, None)
        return [x for x in map(str, r.items) if "pattern" in x]
    assert len(fails(False)) == 2 and not fails(True)


def test_a_tease_never_just_starts_the_fact():
    """8 Dec 2026, Reel 4: "He warned" / "He warned unchecked AI could become smarter"."""
    d = duo()
    d["lines"][2]["text"] = "The robot warned every shop[S1]."
    good = {"question": "So what did the robot do?", "tease1": "Wait for this part.", "tease2": "And here's the rest."}
    assert hook_loop.ok(good, d)
    for bad in ({"tease1": "The robot warned"}, {"tease2": "Wait for this"}, {"question": "Could warned every shop?"}):
        assert not hook_loop.ok({**good, **bad}, d), bad


def test_a_grave_story_gets_no_reel():
    """8 Dec 2026: a duo joked about a school shooting."""
    from fma.story_reel import card_stories
    sec = lambda t, p="It did[S1].": {"title": t, "paragraphs": [p], "card": {"hook": t, "points": ["a[S1]."], "reel": 9}}  # noqa: E731
    secs = [sec("OpenAI argues no duty to warn in school shooting lawsuits"), sec("A chatbot is sued", "A teenager died by suicide[S1]."),
            sec("OpenAI ships a new model")]
    assert [n for n, _ in card_stories({"date": "2026-12-09", "sections": secs})] == [2]
    assert [n for n, _ in card_stories({"date": "2026-12-08", "sections": secs})] == [0, 1, 2]     # posted days don't change
    assert duo_desk.write(None, secs[0], secs[0]["card"]) is None
