"""Is each number on screen while it is said, in the finished Reel? (31 Dec 2026)

Why: Pavan, 31 Dec 2026, on another studio channel: "ensure to remember these tiny details and cater to them, don't
take anything for granted". The studio lesson behind it: four faults reached him in one video because only still
pictures and the plan were looked at, never the movement (channel-library/ALL-LEARNINGS.md part 2). fma/show.py checks
the PLAN (the timeline Remotion is handed); this looks at the FILE, at 10 pictures a second, so a drawing that
does not do what the plan says is caught. Proved on the 11 Dec fault ("the money number is not coming at right
timing"): the plan check passes that render, this one does not (tests/test_onscreen.py, docs/LESSONS.md 31 Dec).

What it looks for, measured on our own renders (27 Dec, and the proof renders of 31 Dec):
- the number panel: its teal frame (#40D6C4). Up: 1,000-2,000 matching pixels in the sampled box; down: 0.
- the hook card's badge: its orange pill (#FF845F) at the top of the hook card, from the first frame.
- a number printed on the hook card itself counts while the card's yellow (#FFD65A) is up.

Warn-only until it has run clean on real days (WARN_ONLY): the health check lists a miss but does not fail, so a
new check can never stop the daily post before it is proved.

    python -m fma.onscreen reel.mp4 timeline.json
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

WARN_ONLY = True       # 31 Dec 2026: flip to False once it has run clean on a week of real Reels
RATE = 10              # pictures a second, the studio rule
W, H = 1080, 1920
SCALE = 2              # sampled at half size: plenty for a colour count, and four times less to read
HOOK_FADE = 0.4        # DuoReel.tsx: the hook card goes 0.4 s after the hook line ends
HOLD = 0.5             # the half second after the word starts: the number is up in most of those samples
NEED = 3               # of the 5 samples in HOLD. The 0.3 s impact flash alone ends as the word begins, so it
                       # never counts (27 Dec Reel 1: "$400 million" flashed, then nothing while it was said)

# (x, y, width, height) in the full 1080x1920 frame. The panel box allows for the camera's push-in and kick.
PANEL_BOX = (100, 380, 880, 440)
BADGE_BOX = (240, 395, 600, 110)
CARD_BOX = (100, 470, 880, 330)
TEAL, ORANGE, YELLOW = (64, 214, 196), (255, 132, 95), (255, 214, 90)
NEAR = 40              # colour distance per channel that still counts as the same colour
MIN_PX = 200           # matching pixels (at half size) that mean "it is there"


def frames(video: Path, box: tuple[int, int, int, int], timeout: int = 240):
    """Every sample of one box at RATE a second, as an array (n, h, w, 3); None when ffmpeg or numpy is missing."""
    try:
        import numpy as np
    except ImportError:
        return None
    if not shutil.which("ffmpeg"):
        return None
    x, y, w, h = box
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf",
                        f"fps={RATE},crop={w}:{h}:{x}:{y},scale={w // SCALE}:{h // SCALE}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=timeout)
    if r.returncode != 0 or not r.stdout:
        return None
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h // SCALE, w // SCALE, 3)


def count(fr, colour: tuple[int, int, int]) -> list[int]:
    import numpy as np
    a = fr.astype(np.int16)
    m = np.ones(a.shape[:3], bool)
    for c in range(3):
        m &= np.abs(a[..., c] - colour[c]) < NEAR
    return [int(v) for v in m.sum(axis=(1, 2))]


def numbers(tl: dict) -> list[dict]:
    """Each number Spark says, with when its word starts, and what else may show it (the hook card or its badge)."""
    from .duo_reel import number_in
    hook_off = (tl.get("hookUntil") or 3.2) + HOOK_FADE if tl.get("hookCard") else -1.0
    out = []
    for ln in tl.get("lines", []):
        if ln.get("card") or not ln.get("fig") or ln.get("figAt") is None:
            continue
        at = round(ln["start"] + ln["figAt"], 3)
        early = at < hook_off
        out.append({"number": ln["fig"], "at": at,
                    "badge": early and tl.get("badge") == ln["fig"],
                    "card": early and number_in(ln["fig"], tl.get("hookCard") or "")})
    return out


def check(video: Path, tl: dict) -> dict | None:
    """{"numbers", "missed": [{"number", "at"}], "ok", "rate"}; None when the file can't be sampled."""
    wanted = numbers(tl)
    if not wanted:
        return {"numbers": 0, "missed": [], "ok": True, "rate": RATE}
    panel = frames(Path(video), PANEL_BOX)
    if panel is None:
        return None
    teal = count(panel, TEAL)
    need_badge = any(n["badge"] for n in wanted)
    need_card = any(n["card"] for n in wanted)
    orange = count(frames(Path(video), BADGE_BOX), ORANGE) if need_badge else []
    yellow = count(frames(Path(video), CARD_BOX), YELLOW) if need_card else []
    missed = []
    for n in wanted:
        a = int(round(n["at"] * RATE))
        up = 0
        for k in range(a, a + int(HOLD * RATE)):
            on = k < len(teal) and teal[k] >= MIN_PX
            on = on or (n["badge"] and k < len(orange) and orange[k] >= MIN_PX)
            on = on or (n["card"] and k < len(yellow) and yellow[k] >= MIN_PX)
            up += on
        if up < NEED:
            missed.append({"number": n["number"], "at": n["at"], "up": up})
    return {"numbers": len(wanted), "missed": missed, "ok": not missed, "rate": RATE}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1].strip())
        return 2
    tl = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    tl = tl.get("timeline", tl)
    r = check(Path(argv[0]), tl)
    print(json.dumps(r))
    return 0 if r and r["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
