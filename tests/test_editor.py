from conftest import NOW

from fma.editor import apply_editor
from fma.models import Item, Story


class Chain:
    def __init__(self, reply=None, fail=False):
        self.reply, self.fail = reply, fail

    def __bool__(self):
        return True

    def ask_json(self, system, user, temperature=0.3, careful=False, **kw):
        if self.fail:
            raise RuntimeError("down")
        return self.reply


def stories():
    mk = lambda t, s: Story([Item("x", "X", t, f"https://x/{t}", NOW)], score=s)  # noqa: E731
    return [mk("Customer case study", 3.0), mk("Genie 4 world model launches", 2.5), mk("Niche paper", 2.0)]


AUD = {"description": "colleagues", "interests": ["launches"], "editor_weight": 1.5}


def test_editor_lifts_interesting_story_over_dull_but_important_one():
    out = apply_editor(Chain({"scores": [{"n": 1, "interest": 1}, {"n": 2, "interest": 9}, {"n": 3, "interest": 2}]}),
                       stories(), AUD)
    assert out[0].title == "Genie 4 world model launches" and out[0].interest == 9


def test_editor_failure_falls_back_to_importance():
    out = apply_editor(Chain(fail=True), stories(), AUD)
    assert [s.title for s in out] == ["Customer case study", "Genie 4 world model launches", "Niche paper"]


def test_missing_scores_count_as_neutral():
    out = apply_editor(Chain({"scores": [{"n": 2, "interest": 10}]}), stories(), AUD)
    assert out[0].title == "Genie 4 world model launches"


def test_a_repeat_goes_only_when_code_and_editor_both_say_so(tmp_path):
    """22 Dec 2026: the GPT-Live-1.2 launch led on 19 and 20 Dec under headlines sharing two words."""
    import json
    from fma.editor import covered
    (tmp_path / "2026-12-19.json").write_text(json.dumps({"sections": [{"title": "Gpt-live-1.2 adds full-duplex video to voice model",
        "paragraphs": ["OpenAI released GPT-Live-1.2, extending its voice assistant to handle live video as well as audio in ChatGPT."]}]}),
        encoding="utf-8")
    before = covered(tmp_path, "2026-12-20")
    mk = lambda t, s, summ: Story([Item("x", "X", t, f"https://x/{t}", NOW, summary=summ)], score=s)  # noqa: E731
    pool = [mk("OpenAI adds live video chat to ChatGPT", 3.0, "ChatGPT voice now handles live video with GPT-Live-1.2."),
            mk("Genie 4 world model launches", 2.5, "Google's new world model makes playable scenes."),
            mk("Mistral releases Nano 5", 2.0, "A small open model.")]
    # the editor calls both 1 and 3 repeats; only 1 resembles a story we ran, so only 1 goes
    out = apply_editor(Chain({"scores": [{"n": 1, "interest": 9, "repeat": True}, {"n": 2, "interest": 5},
                                         {"n": 3, "interest": 5, "repeat": True}]}), pool, AUD, before=before)
    assert [s.title for s in out] == ["Genie 4 world model launches", "Mistral releases Nano 5"]
    # a real development on the same story stays when the editor says it is new
    pool = [mk("OpenAI adds live video chat to ChatGPT", 3.0, "ChatGPT voice now handles live video with GPT-Live-1.2.")]
    out = apply_editor(Chain({"scores": [{"n": 1, "interest": 8, "repeat": False}]}), pool, AUD, before=before)
    assert len(out) == 1
