"""Does the music play all the way through a rendered Reel? (9 Dec 2026: Pavan heard it "suddenly go silent" midway.)
Measured from the finished file: the deep bass holds the music and almost none of the voices.

    python -m fma.sound file.mp4 [...]"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

SR, STEP = 8000, 0.25
QUIET = -45.0          # dB in the bass: the music plays at about -10 to -30, a cut reads -50 or lower
ENDS = 3.0             # seconds left out at each end, where the music eases in and out
MOST = 1.0             # seconds of no music that count as a fault


def gap(path: Path) -> float | None:
    """The longest stretch without music, in seconds; None when it can't be measured."""
    if not shutil.which("ffmpeg"):
        return None
    from scipy.signal import butter, sosfilt
    try:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR),
                              "-f", "f32le", "-"], capture_output=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    x = np.frombuffer(raw[: len(raw) // 4 * 4], "<f4")
    if len(x) < SR * (2 * ENDS + 1):
        return None
    bass = sosfilt(butter(4, [35, 75], "band", fs=SR, output="sos"), x)[int(ENDS * SR):-int(ENDS * SR)]
    n = int(STEP * SR)
    longest = run = 0
    for i in range(0, len(bass) - n + 1, n):
        run = run + 1 if 20 * np.log10(np.sqrt(np.mean(bass[i:i + n] ** 2)) + 1e-9) < QUIET else 0
        longest = max(longest, run)
    return longest * STEP


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(name, gap(Path(name)))
