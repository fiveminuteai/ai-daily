"""Music from a screened library of generated tracks (24 Dec 2026), used only where FMA_MUSIC_DIR points at one.

The library is made on the laptop by scripts/music_library.py with ACE-Step 1.5 (MIT code and weights; its model card
allows commercial use) and kept on D:, never in git (CHANNEL-SAFETY-RULES.md section 6: GitHub is for code). GitHub's
render has no FMA_MUSIC_DIR, so live Reels keep the synth from fma/music.py; the laptop's shadow run sets it.

manifest.json lists each track: file, sha256, seconds, music_gap, speech (words Whisper heard), lufs, prompt, seed,
model. A track is used only if its bytes match, it is long enough, it never stops (the same rule as the health check,
with room to spare) and no words were heard in it. Anything wrong gives None, and the caller uses the synth."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import wave
from pathlib import Path

import numpy as np

SR = 48000
MAX_GAP = 0.5          # seconds; health.MUSIC_GAP fails a Reel at 1.0
MIN_TRACKS = 8         # fewer good tracks would repeat music within a day or two: use the synth until then
FADE_IN, FADE_OUT = 0.05, 1.5


def folder() -> Path | None:
    d = os.environ.get("FMA_MUSIC_DIR")
    return Path(d) if d and (Path(d) / "manifest.json").is_file() else None


def tracks(lib: Path) -> list[dict]:
    try:
        items = json.loads((lib / "manifest.json").read_text(encoding="utf-8")).get("tracks") or []
    except (OSError, ValueError):
        return []
    return [t for t in items if usable(t)]


def usable(t: dict) -> bool:
    return (bool(t.get("file")) and bool(t.get("sha256")) and not t.get("speech")
            and float(t.get("music_gap", 99)) <= MAX_GAP and float(t.get("seconds") or 0) > 0)


def order(day: str, slot: int, n: int) -> list[int]:
    """Where to start in the list for this day and slot: four Reels a day walk through the library together, so a
    track comes back only after about n/4 days, and the same day and slot always get the same track. Each full walk
    shifts by one, so a slot is not tied to a quarter of the library."""
    try:
        d = dt.date.fromisoformat(day).toordinal()
    except ValueError:
        d = 0
    base = d * 4 + slot + d // max(1, -(-n // 4))
    return [(base + k) % n for k in range(n)]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2 or w.getframerate() != SR or w.getnchannels() != 2:
            raise ValueError(f"{path.name}: need 16-bit 48 kHz stereo")
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2)
    return a.astype(np.float32) / 32768


def fit(audio: np.ndarray, seconds: float) -> np.ndarray:
    n = int(round(seconds * SR))
    x = audio[:n].copy()
    fi, fo = int(FADE_IN * SR), min(int(FADE_OUT * SR), len(x))
    x[:fi] *= np.linspace(0, 1, fi)[:, None]
    x[len(x) - fo:] *= np.linspace(1, 0, fo)[:, None]
    return x


def write(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def pick(day: str, slot: int, seconds: float, out: Path, lib: Path | None = None) -> dict | None:
    """Write `seconds` of a library track to `out` and return its record, or None (no library, or no track passes)."""
    from .bgm import music_gap
    lib = lib or folder()
    if lib is None:
        return None
    items = tracks(lib)
    if len(items) < MIN_TRACKS:
        return None
    for i in order(day, slot, len(items)) if items else []:
        t = items[i]
        f = lib / t["file"]
        if float(t["seconds"]) < seconds or not f.is_file() or sha256(f) != t["sha256"]:
            continue
        try:
            clip = fit(read_stereo(f), seconds)
        except (OSError, ValueError, wave.Error):
            continue
        if np.sqrt(np.mean(clip ** 2)) < 0.005 or music_gap(clip.mean(1)) > MAX_GAP:   # silent, or stops
            continue
        write(out, clip)
        return {"source": "library", "file": t["file"], "sha256": t["sha256"][:12], "model": t.get("model", "")}
    return None
