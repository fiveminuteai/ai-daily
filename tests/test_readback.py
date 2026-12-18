"""fma/readback.py: every spoken line is listened back to (10 Dec 2026, Pavan: wrong words, flat reads, long
pauses "change the meaning and sentence", "ensure this all the time")."""
import numpy as np

from fma import readback

SR = 24000


def tone(hz, seconds, sr=SR):
    """A voiced-like sound: a pitch track `hz` (a number or an array per sample) with harmonics."""
    n = int(seconds * sr)
    f = np.full(n, float(hz)) if np.isscalar(hz) else np.interp(np.arange(n), np.linspace(0, n - 1, len(hz)), hz)
    ph = 2 * np.pi * np.cumsum(f) / sr
    return (0.3 * (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph))).astype(np.float32)


def test_a_misheard_plain_word_is_wrong_but_a_name_number_or_near_miss_is_only_unverified():
    w = readback.words("Great. So I have to explain why I can't find my keys.",
                       "Great, so I have to explain where I can't find my keys.".split())
    assert w["wrong"] == ["why"]                       # caught on a real line, 10 Dec: the meaning changed
    w = readback.words("Meta's gadget costs $299 and saves time[S4].", ["Metas", "gadget", "cost", "$299", "and",
                                                                      "saves", "time"])
    assert w["wrong"] == [] and w["unverified"] == ["costs"]
    w = readback.words("Moonshot Kimi matches it on cyber tests.", ["Moonshot", "Kimmy", "matches", "it", "on",
                                                                    "Cybertests"])
    assert w == {"wrong": [], "unverified": ["Kimi"]}


def test_the_speech_models_own_spellings_are_not_wrong_words():
    """False alarms seen on the first real run (10 Dec): digits for number words, split or joined words."""
    for text, heard in [("Five Minute AI.", ["5", "-Minute", "AI"]),
                        ("The monthly third-party allowance.", ["The", "monthly", "third", "-party", "allowance."]),
                        ("This immediate endpoint in video-clip tools.", ["This", "immediate", "end", "point", "in",
                                                                         "video", "clip", "tools."])]:
        assert readback.words(text, heard) == {"wrong": [], "unverified": []}, text


def test_a_long_pause_inside_a_line_is_found_but_not_the_silence_around_it():
    s = np.concatenate([np.zeros(SR), tone(150, 0.5), np.zeros(int(0.6 * SR)), tone(150, 0.5), np.zeros(SR)])
    assert abs(readback.longest_pause(s, SR) - 0.6) < 0.03


def test_a_voice_that_moves_passes_and_a_monotone_fails():
    moving = tone(np.array([140, 200, 150, 230, 130, 180]), 2.0)
    flat = tone(160, 2.0)
    assert readback.spread(moving, SR) > readback.FLAT
    assert readback.spread(flat, SR) < readback.FLAT
    assert any("flat" in f for f in readback.check(flat, SR, "hello there", ["hello", "there"])["fails"])


def test_a_failing_line_gets_a_second_take_and_the_better_one_is_kept(monkeypatch):
    takes = []

    def say(text, voice=None, speed=1.0):
        takes.append(speed)
        return tone(np.array([140, 220, 150, 210]), 1.5) if speed != 1.0 else tone(160, 1.5)

    s, got, chk = readback.take(say, "hello there", "spark", listen=lambda s, sr: [("hello", 0.0), ("there", 0.4)])
    assert len(takes) == 2 and chk["fails"] == [] and chk["retake"]
    rec = readback.summary([chk])
    assert rec["ok"] and rec["lines"] == 1


def test_a_spelling_difference_is_not_a_wrong_word_but_a_different_word_is():
    assert readback.words("The deal was cancelled.", ["The", "deal", "was", "canceled"])["wrong"] == []
    assert readback.words("The deal was cancelled.", ["The", "deal", "was", "sealed"])["wrong"] == ["cancelled"]


def test_a_line_still_wrong_after_its_retake_marks_the_reel_not_ok():
    say = lambda text, voice=None, speed=1.0: tone(np.array([140, 220, 150, 210]), 1.5)  # noqa: E731
    _, _, chk = readback.take(say, "the deal was cancelled", "spark",
                              listen=lambda s, sr: [("the", 0), ("deal", .2), ("was", .4), ("sealed", .6)])
    assert chk["retake"] and chk["wrong"] == ["cancelled"]
    assert not readback.summary([chk])["ok"]


def test_the_health_check_fails_a_reel_with_a_bad_line():
    from fma import health
    r = health.Report("2026-12-10")
    health._voice_check(r, "reels/01.mp4", {"voice": {"ok": False, "bad": [{"line": 3, "text": "It knows my taste?",
                                                                            "fails": ["flat read (1.2 semitones)"]}],
                                                     "unverified": ["Nvidia"]}})
    assert r.failed
    assert any(i["level"] == "WARN" and "Nvidia" in i["msg"] for i in r.items)


def test_a_name_that_opens_a_line_is_only_unverified_but_a_plain_first_word_is_still_checked(tmp_path, monkeypatch):
    """18 Dec 2026: "Mistral 5 Nano shows..." heard as "Mr. 5" in its short clip failed Reel 3; the whole Reel was right."""
    (tmp_path / "p.json").write_text('{"intro": "That is why it matters, and why now. See mistral.ai and mistral.ai."}',
                                     encoding="utf-8")
    common = readback.common_words.__wrapped__(tmp_path)
    assert "why" in common and "mistral" not in common          # an address is not prose
    monkeypatch.setattr(readback, "common_words", lambda: common)
    heard = "Mr. 5, Nano shows highest refusal rates".split()
    assert readback.words("Mistral 5 Nano shows highest refusal rates.", heard) == {"wrong": [], "unverified": ["Mistral"]}
    assert readback.words("Why does it matter?", "Where does it matter?".split())["wrong"] == ["Why"]
