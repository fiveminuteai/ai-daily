"""SWITCHED OFF on 9 Dec 2026 (ON = False): Pavan heard it as a fault, "it suddenly went silent in the background". It
stays off unless Pavan asks for it back. The varied music that came with it stays.

The hush (7 Dec 2026, from a Reel Pavan shared): on a Reel's one key line the music rises, stops, and the voice is
alone; the picture dims round the caption. Then the music comes back.

Why one, and short: in radio-ad experiments, silence under the key message made it better remembered, up to about 3
seconds; longer let attention wander, and music that kept changing hurt recall (Olsen 1995; Olsen and others 2002).
That is recall of ads, not Reels: a good bet, not
proof. The `old-sound` arm (fma/experiment.py) is the control, off unless Pavan agrees to run it."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

ON = False
PAUSE = 0.3            # a breath before the key line, with nothing playing
LONGEST = 2.5          # seconds of no music, the breath included
RISE = 1.2             # seconds the riser climbs, ending as the music stops
CONTROL = "old-sound"  # the test arm without any of this


def key_line(script: list[tuple]) -> int | None:
    """The line that gets it: Spark's last fact, the payoff (8 Dec 2026, fma/hook_loop.py; it was the first line with
    a number). Never the opening, the closing question or the logo card."""
    story = [k for k, ln in enumerate(script) if "card" not in ln[2:]]
    facts = [k for k in story[1:-1] if script[k][0] == "spark"]
    if not facts:
        return None
    return facts[-1]


def window(line: dict) -> tuple[float, float]:
    """(from, to) in seconds when no music plays."""
    start = max(0.0, line["start"] - PAUSE)
    return start, min(line["end"], start + LONGEST)


def quiet(path: Path, at: float, until: float) -> None:
    """Take the music out of a 16-bit wav between two times, with short fades so it doesn't click."""
    with wave.open(str(path), "rb") as w:
        p, data = w.getparams(), np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels())
    t = np.arange(len(data)) / p.framerate
    gain = np.maximum(np.clip((at - t) / 0.05 + 1, 0, 1), np.clip((t - until) / 0.12, 0, 1))
    gain[(t >= at) & (t <= until)] = 0
    with wave.open(str(path), "wb") as w:
        w.setparams(p)
        w.writeframes((data * gain[:, None]).astype(np.int16).tobytes())


def riser(track: np.ndarray, sr: int, end: float, level: float = 0.16) -> np.ndarray:
    """A soft tone (a note and its fifth) sliding up an octave and swelling, cut dead at `end`."""
    n = int(min(RISE, end) * sr)
    if n < sr // 4:
        return track
    k = np.linspace(0, 1, n)
    f = 220 * 2 ** k
    phase = 2 * np.pi * np.cumsum(f) / sr
    tone = (np.sin(phase) + 0.5 * np.sin(1.5 * phase) + 0.2 * np.sin(2 * phase)) / 1.7 * k ** 2
    tone[-int(0.01 * sr):] *= np.linspace(1, 0, int(0.01 * sr))
    out = track.copy()
    i = int(end * sr) - n
    j = min(len(out), i + n)
    out[i:j] += (tone * level).astype(out.dtype)[: j - i]
    return out
