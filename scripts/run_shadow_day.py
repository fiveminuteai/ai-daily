"""Five Minute AI laptop shadow day launcher (23 Dec 2026, FMA-MOVE-OFF-GITHUB.md step 3). Posts nothing.
Copy of D:\fma-shadow-media\run_shadow_day.py (the task runs that copy). Started by the Windows task "FMA-Shadow-Day" (08:15 and 11:15 IST) with pythonw.exe: a PowerShell launcher hung
before its first line when the laptop was short of memory, and Python starts far lighter.
Brings the shadow checkout to origin/main, then runs scripts/shadow_day.py (build, deploy to fma-shadow, compare)."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RUN = Path(r"D:\fma-shadow-run")
MEDIA = Path(r"D:\fma-shadow-media")
LOG = MEDIA / "logs" / "launcher.log"
MUSIC = Path(r"D:\studio-music")     # 24 Dec 2026: the screened ACE-Step library (fma/music_library.py), laptop only


def note(text: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')} {text}\n")


def main() -> int:
    today = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date().isoformat()
    done = MEDIA / f"report-{today}.json"
    try:
        if done.exists() and json.loads(done.read_text(encoding="utf-8")).get("result") == "deployed":
            note(f"{today} already deployed")
            return 0
    except ValueError:
        pass
    quiet = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    for cmd in (["git", "fetch", "-q", "origin"], ["git", "checkout", "-q", "--detach", "origin/main"]):
        r = subprocess.run(cmd, cwd=RUN, capture_output=True, text=True, timeout=600, **quiet)
        if r.returncode:
            note(f"{' '.join(cmd)} failed: {r.stderr.strip()[:200]}")
            return 1
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RUN, capture_output=True, text=True, **quiet).stdout.strip()
    note(f"start at {head}")
    python = Path(sys.executable).with_name("python.exe")              # the job's own logs need a console-less child
    with open(MEDIA / "logs" / f"{today}.out", "a", encoding="utf-8") as out:
        env = {**os.environ, "FMA_MUSIC_DIR": str(MUSIC)} if (MUSIC / "manifest.json").is_file() else None
        code = subprocess.run([str(python), "scripts/shadow_day.py"], cwd=RUN, stdout=out, stderr=subprocess.STDOUT,
                              timeout=2 * 3600, env=env, **quiet).returncode
    note(f"exit {code}")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - always leave a line in the log
        note(f"launcher error: {type(e).__name__}: {e}")
        sys.exit(1)
