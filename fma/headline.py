"""Does a rendered Reel open with its headline? (8 Dec 2026, Pavan: "add the automatic headline check".) Measured from
the finished file, not from what the code meant to draw: the headline is the yellow card under the top edge, there from
the first frame. On 7 Dec a Reel was rendered without one and only a person looking at it noticed.

    python -m fma.headline file.mp4 [...]"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

W, H, AT = 108, 192, 0.5                  # the frame half a second in, made small
BAND = (int(H * 0.19), int(H * 0.40))     # where the card sits
LEAST = 0.03                              # the share of that band that is the card's yellow


def share(path: Path) -> float | None:
    """The share of the band that is yellow; None when it can't be measured."""
    if not shutil.which("ffmpeg"):
        return None
    try:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", str(AT), "-i", str(path), "-frames:v", "1", "-vf",
                              f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    if len(raw) != W * H * 3:
        return None
    band = np.frombuffer(raw, np.uint8).reshape(H, W, 3)[BAND[0]:BAND[1]].astype(int)
    return float((np.abs(band - (255, 214, 90)).max(axis=2) < 45).mean())


def shown(path: Path) -> bool | None:
    got = share(path)
    return None if got is None else got >= LEAST


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(name, share(Path(name)), shown(Path(name)))
