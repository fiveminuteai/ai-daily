"""24 Dec 2026: Reels may take music from a screened library of generated tracks (fma/music_library.py), only where
FMA_MUSIC_DIR points at one; anything wrong falls back to the synth."""
import json

import numpy as np

from fma import bgm, music, music_library as ml

ml.MIN_TRACKS = 1     # the size rule has its own test below


def library(tmp_path, n=4, seconds=30, over=None):
    over = over or {}
    items = []
    for k in range(n):
        f = tmp_path / f"t{k}.wav"
        music.write_wav(f, bars=int(seconds / music.BAR) + 1, seed=20 + k)
        t = {"file": f.name, "sha256": ml.sha256(f), "seconds": seconds, "music_gap": 0.0, "speech": "",
             "model": "test"}
        t.update(over.get(k, {}))
        items.append(t)
    (tmp_path / "manifest.json").write_text(json.dumps({"tracks": items}), encoding="utf-8")
    return tmp_path


def test_no_library_means_the_synth(tmp_path, monkeypatch):
    monkeypatch.delenv("FMA_MUSIC_DIR", raising=False)
    assert ml.pick("2026-12-24", 0, 20, tmp_path / "m.wav") is None
    assert not (tmp_path / "m.wav").exists()


def test_a_track_is_cut_to_length_with_a_fade(tmp_path):
    lib = library(tmp_path / "lib")
    rec = ml.pick("2026-12-24", 1, 25.5, tmp_path / "m.wav", lib)
    assert rec and rec["source"] == "library"
    x = bgm.read(tmp_path / "m.wav", mono=False)
    assert x.shape == (int(25.5 * ml.SR), 2)
    assert np.abs(x[-200:]).max() < 0.01                  # faded out, not cut off
    assert bgm.music_gap(x.mean(1)) <= ml.MAX_GAP


def test_slots_and_days_get_different_tracks_and_repeat_the_same_way(tmp_path):
    lib = library(tmp_path / "lib")
    day = [ml.pick("2026-12-24", s, 20, tmp_path / f"{s}.wav", lib)["file"] for s in range(4)]
    assert len(set(day)) == 4                              # four Reels, four tracks
    assert ml.pick("2026-12-25", 0, 20, tmp_path / "x.wav", lib)["file"] != day[0]
    assert ml.pick("2026-12-24", 2, 20, tmp_path / "y.wav", lib)["file"] == day[2]


def test_bad_tracks_are_never_used(tmp_path):
    lib = library(tmp_path / "lib", n=4, over={0: {"sha256": "0" * 64}, 1: {"speech": "hello there"},
                                             2: {"music_gap": 1.25}})
    for s in range(4):
        assert ml.pick("2026-12-24", s, 20, tmp_path / f"{s}.wav", lib)["file"] == "t3.wav"


def test_too_short_or_silent_tracks_give_the_synth(tmp_path):
    lib = library(tmp_path / "lib", n=2, seconds=12)
    assert ml.pick("2026-12-24", 0, 30, tmp_path / "m.wav", lib) is None    # too short
    f = lib / "t0.wav"
    ml.write(f, np.zeros((40 * ml.SR, 2), np.float32))                       # a track that never plays
    (lib / "manifest.json").write_text(json.dumps({"tracks": [
        {"file": "t0.wav", "sha256": ml.sha256(f), "seconds": 40, "music_gap": 0.0, "speech": ""}]}))
    assert ml.pick("2026-12-24", 0, 20, tmp_path / "m.wav", lib) is None


def test_a_broken_manifest_gives_the_synth(tmp_path, monkeypatch):
    (tmp_path / "manifest.json").write_text("{not json")
    monkeypatch.setenv("FMA_MUSIC_DIR", str(tmp_path))
    assert ml.pick("2026-12-24", 0, 20, tmp_path / "m.wav") is None


def test_a_small_library_is_not_used_yet(tmp_path, monkeypatch):
    lib = library(tmp_path / "lib", n=2)
    monkeypatch.setattr(ml, "MIN_TRACKS", 3)
    assert ml.pick("2026-12-24", 0, 20, tmp_path / "m.wav", lib) is None
