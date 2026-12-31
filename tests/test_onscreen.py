"""31 Dec 2026: is each number on screen while it is said, in the finished file (fma/onscreen.py)?

The videos here are drawn by ffmpeg: a dark frame with the panel's teal box or the badge's orange pill where the
Reel puts them, switched on at a set time. The real proof, on the published 27 Dec Reel 1, is in docs/LESSONS.md."""
import json
import shutil
import subprocess

import pytest

from fma import health, onscreen

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def video(tmp_path, panel_from=None, badge=False, seconds=3.0):
    boxes = []
    if panel_from is not None:      # the panel's teal frame, as DuoReel.tsx draws it (top 470, centred)
        boxes.append(f"drawbox=x=120:y=450:w=840:h=280:color=0x40D6C4:t=12:enable='gte(t,{panel_from})'")
    if badge:                       # the badge: an orange pill above the hook card, from the first frame
        boxes.append("drawbox=x=380:y=420:w=320:h=60:color=0xFF845F:t=fill")
    out = tmp_path / "reel.mp4"
    vf = ",".join(boxes) or "null"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x120E2A:s=1080x1920:r=30:d={seconds}",
                    "-vf", vf, "-pix_fmt", "yuv420p", str(out)], check=True)
    return out


def tl(at, hook_until=None, badge=None, card="AI scams hit crypto"):
    return {"seconds": 3.0, "hookCard": card if hook_until else "", "hookUntil": hook_until, "badge": badge,
            "lines": [{"who": "spark", "card": False, "start": 0.0, "end": 2.5, "fig": "$400M", "figAt": at,
                       "groups": [[{"w": "$400", "t": at}]]}]}


def test_a_number_up_as_it_is_said_passes(tmp_path):
    assert onscreen.check(video(tmp_path, panel_from=0.75), tl(1.0))["ok"]


def test_a_number_that_comes_late_is_caught(tmp_path):
    # the 11 Dec and 27 Dec fault: said at 1.0 s, the panel only at 2.0 s
    r = onscreen.check(video(tmp_path, panel_from=2.0), tl(1.0))
    assert not r["ok"] and r["missed"][0]["number"] == "$400M" and r["missed"][0]["up"] == 0


def test_the_badge_counts_while_the_hook_card_is_up(tmp_path):
    assert onscreen.check(video(tmp_path, badge=True), tl(1.0, hook_until=2.5, badge="$400M"))["ok"]


def test_a_badge_the_plan_promises_but_the_file_lacks_is_caught(tmp_path):
    # what the plan check (fma/show.py) cannot see: it trusts the timeline's badge
    assert not onscreen.check(video(tmp_path), tl(1.0, hook_until=2.5, badge="$400M"))["ok"]


def test_no_numbers_means_nothing_to_look_at():
    assert onscreen.check("missing.mp4", {"lines": []}) == {"numbers": 0, "missed": [], "ok": True, "rate": 10}


def test_a_miss_warns_but_never_fails_the_day_while_unproved():
    assert onscreen.WARN_ONLY
    r = health.Report("2026-12-31") if hasattr(health, "Report") else None
    if r is None:
        pytest.skip("health report class not found")
    health._bgm_check(r, "reels/01.mp4", {"bgm": {"seen": {"ok": False, "missed": [{"number": "$400M", "at": 3.75}]}}})
    assert not r.failed and any(i["level"] == "WARN" and "$400M at 3.75s" in i["msg"] for i in r.items)


def test_the_render_step_never_breaks_on_the_check(tmp_path):
    from fma.duo_reel import seen_on_file
    rec = tmp_path / "reel.bgm.json"
    rec.write_text(json.dumps({"music": "synth"}), encoding="utf-8")
    seen_on_file(tmp_path / "missing.mp4", tl(1.0), rec)          # no file: no answer, no crash, record kept
    assert json.loads(rec.read_text(encoding="utf-8")) == {"music": "synth"}
    seen_on_file(video(tmp_path, panel_from=0.75), tl(1.0), rec)
    assert json.loads(rec.read_text(encoding="utf-8"))["seen"]["ok"]
