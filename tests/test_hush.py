import numpy as np

from fma import experiment, hush, music

SCRIPT = [("spark", "Google has news."), ("doubt", "Oh no."), ("spark", "It keeps your files."),
          ("spark", "It cut 40% of staff."), ("doubt", "Ouch."), ("spark", "Thoughts? Tell us 5 things."), ("spark", "Five Minute AI", "card")]


def test_the_key_line_is_the_payoff_never_the_ends():
    assert hush.key_line(SCRIPT) == 3
    assert hush.key_line([ln for k, ln in enumerate(SCRIPT) if k != 3]) == 2
    assert hush.key_line(SCRIPT[:1] + SCRIPT[-2:]) is None


def test_the_music_stops_for_the_window_only_and_never_over_three_seconds(tmp_path):
    a, z = hush.window({"start": 4.0, "end": 12.0})
    assert a == 4.0 - hush.PAUSE and 1 < z - a <= 3
    path, _ = music.write_wav(tmp_path / "m.wav", bars=4, varied=True)
    hush.quiet(path, a, z)
    import wave
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(float)
        sr = w.getframerate()
    rms = lambda p, q: np.sqrt((x[int(p * sr):int(q * sr)] ** 2).mean())  # noqa: E731
    assert rms(a, z) == 0 and rms(a - 1, a - 0.1) > 200 and rms(z + 0.3, z + 1.2) > 200


def test_the_riser_ends_exactly_as_the_music_stops():
    sr = 24000
    out = hush.riser(np.zeros(sr * 6, np.float32), sr, 4.0)
    assert not out[: int(2.7 * sr)].any() and not out[int(4.001 * sr):].any()
    assert np.abs(out[int(3.8 * sr):int(3.98 * sr)]).max() > 3 * np.abs(out[int(2.9 * sr):int(3.2 * sr)]).max()
    assert not hush.riser(np.zeros(sr, np.float32), sr, 0.1).any()          # no room: no riser


def test_the_new_music_moves_and_the_control_keeps_the_old_sound():
    old, _ = music.compose(8, seed=7)
    new, _ = music.compose(8, seed=7, varied=True)
    assert old.shape == new.shape and not np.allclose(old, new) and np.abs(new).max() <= 1
    for chords, bass in music.PROGRESSIONS:
        assert len(chords) == len(bass) == 4


def test_the_control_rotates_through_the_slots():
    seen = set()
    for d in range(7, 11):
        post = {"date": f"2026-12-{d:02d}", "sections": [{"category": "products", "card": {"hook": "h", "reel": 9}} for _ in range(4)]}
        experiment.assign(post, {"experiment": {"arm": "old-sound", "reel": "rotate", "until": "2026-12-31"}}, 4)
        got = [k for k, s in enumerate(post["sections"]) if s["card"].get("arm") == hush.CONTROL]
        assert len(got) == 1
        seen |= set(got)
    assert seen == {0, 1, 2, 3}


def test_the_hush_is_off():
    """9 Dec 2026, Pavan: "it suddenly went silent in the background"."""
    from pathlib import Path
    assert hush.ON is False
    assert "hushed = hush.ON and varied" in Path("fma/duo_reel.py").read_text(encoding="utf-8")


def test_a_music_gap_is_measured_and_fails_the_health_check(tmp_path):
    import shutil
    import pytest
    from fma import health, sound
    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    path, _ = music.write_wav(tmp_path / "m.wav", bars=8, varied=True)
    assert sound.gap(path) <= sound.MOST
    hush.quiet(path, 9.0, 11.5)
    assert sound.gap(path) > sound.MOST
    for secs, want in ((2.25, 2), (0.25, 0), (None, 0)):
        r = health.Report("2026-12-09")
        health.check_media(r, {"date": "2026-12-09", "reels": [{"file": "reels/01.mp4", "duo": "doubt", "seconds": 40, "music_gap": secs}],
                               "youtube": {"file": "youtube.mp4", "music_gap": secs}}, None)
        assert sum("music stops" in x["msg"] for x in r.items) == want
