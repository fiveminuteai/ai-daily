import numpy as np

from fma import experiment, hush, music
from fma.pulse_reel import figure

SCRIPT = [("spark", "Google has news."), ("doubt", "Oh no."), ("spark", "It keeps your files."),
          ("spark", "It cut 40% of staff."), ("doubt", "Ouch."), ("spark", "Thoughts? Tell us 5 things."), ("spark", "Five Minute AI", "card")]


def test_the_key_line_is_a_number_then_the_last_fact_never_the_ends():
    assert hush.key_line(SCRIPT, figure) == 3
    assert hush.key_line([ln for k, ln in enumerate(SCRIPT) if k != 3], figure) == 2
    assert hush.key_line(SCRIPT[:1] + SCRIPT[-2:], figure) is None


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
