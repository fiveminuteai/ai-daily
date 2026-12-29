"""10 Dec 2026, Pavan: "bgm is dominating character voices". The music bed and its measure (fma/bgm.py)."""
import json

import numpy as np

from fma import bgm, health, music, voice


def speech(seconds=20, level=0.09, seed=1):
    rng, sr = np.random.default_rng(seed), voice.SR
    t = np.zeros(int(seconds * sr), np.float32)
    for a in np.arange(0.5, seconds - 3, 3.2):
        n = int(2.6 * sr)
        s = rng.normal(0, 1, n) * (0.5 + 0.5 * np.sin(np.arange(n) / sr * 2 * np.pi * 4)) ** 2
        t[int(a * sr):int(a * sr) + n] = s / np.sqrt(np.mean(s ** 2)) * level
    return t


def test_the_ducked_bed_passes_and_is_recorded(tmp_path):
    m, _ = music.write_wav(tmp_path / "m.wav", bars=12, seed=8)
    vo = voice.write_wav(tmp_path / "v.wav", speech())
    q = bgm.duck(m, vo, 1.6, tmp_path / "r.json")
    assert q["ok"] and q["median"] >= 26 and q["worst10"] >= 20
    assert json.loads((tmp_path / "r.json").read_text())["ok"]
    x = bgm.read(m, mono=False)
    assert x.shape[1] == 2                                     # still stereo
    gaps = bgm.gain(bgm.read(vo) * 1.6) == 1.0
    assert gaps.any()                                          # the music comes back up between lines


def test_a_quiet_voice_gets_a_deeper_duck(tmp_path):
    m, _ = music.write_wav(tmp_path / "m.wav", bars=12, seed=8)
    vo = voice.write_wav(tmp_path / "v.wav", speech(level=0.03))
    q = bgm.duck(m, vo, 1.6)
    assert q["duck"] < bgm.DUCK


def test_the_old_loud_music_fails_the_measure():
    v = np.tile(np.r_[np.full(2400, 0.1), np.zeros(2400)], 50).astype(np.float32)
    assert not bgm.measure(v, np.full(len(v), 0.02, np.float32))["ok"]       # 14 dB under: too loud
    assert bgm.measure(v, np.full(len(v), 0.002, np.float32))["ok"]          # 34 dB under


def test_health_fails_a_reel_whose_music_is_too_loud():
    r = health.Report("2026-12-10")
    health._bgm_check(r, "reels/01.mp4", {"bgm": {"median": 14.0, "worst10": 9.0, "ok": False}})
    health._bgm_check(r, "reels/02.mp4", {"bgm": {"median": 29.0, "worst10": 25.0, "ok": True}})
    health._bgm_check(r, "reels/03.mp4", {})
    assert [i["level"] for i in r.items] == ["FAIL"] and "01" in r.items[0]["msg"]


def test_every_line_is_measured_on_its_own():
    import numpy as np
    from fma import bgm
    sr = bgm.SR
    t = np.arange(sr * 4) / sr
    loud, quiet = 0.3 * np.sin(2 * np.pi * 220 * t[:sr]), 0.03 * np.sin(2 * np.pi * 220 * t[:sr])
    voice = np.concatenate([loud, np.zeros(sr), quiet, np.zeros(sr)])
    music = np.full(len(voice), 0.004)
    q = bgm.per_line(voice, music, None, [("spark", 0, 1), ("doubt", 2, 3)])
    assert q["lines"] == 2 and not q["ok"] and q["cast_spread"] == 20.0          # the quiet character fails
    q = bgm.per_line(voice, music, None, [("spark", 0, 1)])
    assert q["ok"] and q["worst_music"] > 30


def test_a_loud_effect_under_a_line_is_turned_down_and_the_voice_kept():
    import numpy as np
    from fma import bgm
    sr = bgm.SR
    t = np.arange(sr) / sr
    voice = np.concatenate([0.2 * np.sin(2 * np.pi * 220 * t), np.zeros(sr)])
    fx = np.zeros(2 * sr); fx[sr // 2: sr // 2 + 2400] = 0.25; fx[int(1.5 * sr): int(1.5 * sr) + 2400] = 0.25
    out = bgm.fit_fx(fx, voice, [("spark", 0, 1)])
    q = bgm.per_line(voice, np.full(2 * sr, 0.001), out, [("spark", 0, 1)])
    assert q["worst_fx"] >= bgm.LINE_FX and out[int(1.5 * sr) + 10] == fx[int(1.5 * sr) + 10]   # between lines: untouched
