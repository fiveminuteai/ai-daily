"""Make the studio music library through the shared GPU line, a few tracks at a time (24 Dec 2026).

Asked by the faceless pages session: no running beside the render line, short batches through Projects/AI/studio
(`python -m studio run`, project "studio", priority 30: below every channel), start only after Shivermore's
Christmas film is rendered (due 25 Dec 3 am), and check free memory before each batch (ACE-Step's 4.5 GB peak on the
4 GB card spills into system memory). Stops once TARGET tracks pass the screen, and writes D:/studio-music/STATUS.txt.

    pythonw scripts/music_batches.py          (started detached; log in D:/studio-music/batches.log)"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = Path(r"C:\Users\saipa\Personal\Projects\AI\studio")
OUT = Path("D:/studio-music")
ACE_PY = Path("D:/ace-step/.venv/Scripts/python.exe")
SYS_PY = Path(sys.executable).with_name("python.exe")
WAIT_FOR = "Christmas story"              # the Shivermore film's ticket
NOT_BEFORE = dt.datetime(2026, 12, 25, 3, 0)          # IST: its deadline; after this the film no longer blocks
BATCH, TARGET, MIN_FREE_GB = 3, 12, 8.0
GIVE_UP = dt.datetime(2026, 12, 28, 0, 0)
ENV = {"HF_HOME": "D:/caches/hf", "HF_HUB_DISABLE_TELEMETRY": "1", "GRADIO_ANALYTICS_ENABLED": "False",
       "MAX_CUDA_VRAM": "4", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1", "PYTHONIOENCODING": "utf-8"}
QUIET = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def log(text: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "batches.log", "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {text}\n")


def ist_now() -> dt.datetime:
    return dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)


def film_waiting() -> bool:
    sys.path.insert(0, str(STUDIO))
    from studio import queue
    return any(WAIT_FOR in str(t.get("job", "")) for t in queue.tickets(sweep=False))


def free_gb() -> float:
    import psutil
    return psutil.virtual_memory().available / 2 ** 30


def pending() -> list[str]:
    sys.path.insert(0, str(HERE))
    import music_library as ml
    return [ml.name(m, t) for m in ml.MOODS for t in ml.TAKES if not (OUT / "raw" / f"{ml.name(m, t)}.wav").exists()]


def usable() -> int:
    sys.path.insert(0, str(HERE.parent))
    from fma.music_library import usable as ok
    try:
        return sum(ok(t) for t in json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))["tracks"])
    except (OSError, ValueError, KeyError):
        return 0


def main() -> int:
    import os
    env = {**os.environ, **ENV}
    seen = film_waiting()
    log(f"start; film ticket {'in the line' if seen else 'not in the line'}; {usable()} usable")
    while seen and film_waiting() and ist_now() < NOT_BEFORE:      # wait for the Christmas film
        time.sleep(600)
    log("film done or past its deadline; batches may start")
    while usable() < TARGET and pending() and ist_now() < GIVE_UP:
        if free_gb() < MIN_FREE_GB:
            log(f"only {free_gb():.1f} GB free; waiting")
            time.sleep(900)
            continue
        todo = pending()[:BATCH]
        moods = ",".join(sorted({n.rsplit("-", 1)[0] for n in todo}))
        cmd = [str(SYS_PY), "-m", "studio", "run", "--project", "studio", "--job", f"studio music: {', '.join(todo)}",
               "--est", "12", "--priority", "30", "--hold", "40", "--",
               str(ACE_PY), "-I", str(HERE / "music_library.py"), "make", "--only", moods, "--limit", str(len(todo))]
        log(f"queue {todo} ({free_gb():.1f} GB free)")
        r = subprocess.run(cmd, cwd=STUDIO, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", **QUIET)
        log(f"batch exit {r.returncode}: " + " | ".join(ln for ln in r.stdout.splitlines() if " ok " in ln
                                                         or "failed" in ln or ln.startswith("init"))[-400:])
        c = subprocess.run([str(SYS_PY), str(HERE / "music_library.py"), "check"], cwd=HERE.parent, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", **QUIET)
        log(f"check: {(c.stdout.strip().splitlines() or ['no output'])[-1]}")
        if r.returncode:
            time.sleep(900)                                      # a failed batch waits before the next try
        (OUT / "STATUS.txt").write_text(f"{dt.datetime.now().isoformat(timespec='minutes')}: {usable()} tracks pass"
                                        f" the screen; {len(pending())} takes not made yet\n", encoding="utf-8")
    log(f"stop: {usable()} usable, {len(pending())} pending")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - always leave a line in the log
        log(f"runner error: {e!r}")
        sys.exit(1)
