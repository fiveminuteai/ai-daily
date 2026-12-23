"""The laptop's shadow day (22 Dec 2026, step 3 of FMA-MOVE-OFF-GITHUB.md): build the day's site and Reels on this
laptop from main, deploy them to the test copy (https://fma-shadow.pages.dev), and compare with what GitHub put live.
It POSTS NOTHING and asks no writing model: the post is already written by the daily run on GitHub, and the model
keys are removed from this job's environment so nothing can reach Gemini or Groq by mistake.

The test copy keeps the last 7 days of videos (Pages: 25 MiB a file, 20,000 files), held between runs in the media
folder beside the checkout, because each build renders only the newest day's Reels.

    python scripts/shadow_day.py [--date YYYY-MM-DD] [--no-deploy]
Run from the shadow checkout (fma-shadow-run); the scheduled task's launcher updates it to origin/main first."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# kept between runs: videos, logs, reports. On D: (22 Dec 2026: D: is the default drive for content)
MEDIA = Path(os.environ.get("FMA_SHADOW_MEDIA") or ROOT.parent / "fma-shadow-media")
LIVE = "https://fiveminuteai.net"
SHADOW = "https://fma-shadow.pages.dev"
PROJECT = "fma-shadow"
WRANGLER = "wrangler@4.159.0"
KEEP_DAYS = 7
PAGES_MAX_FILES, PAGES_MAX_BYTES = 20_000, 25 * 1024 * 1024
MEDIA_EXT = (".mp4", ".jpg", ".png", ".zip", ".json")
# never in this job's environment: it must not write, post or count visits
DROP = ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "INSTAGRAM_TOKEN",
        "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "YOUTUBE_API_KEY", "GOATCOUNTER_TOKEN",
        "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "X_API_KEY", "X_API_SECRET")
SECRETISH = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL", re.I)
ANALYTICS = re.compile(r'\s*<script data-goatcounter="[^"]*" async src="https://gc\.zgo\.at/count\.js"></script>')
ROBOTS_META = re.compile(r'<meta name="robots" content="[^"]*">')


def ist_today() -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date().isoformat()


def job_env(base: dict | None = None) -> dict:
    env = {k: v for k, v in (os.environ if base is None else base).items()
           if k not in DROP and not SECRETISH.search(k)}             # no other project's keys either
    for kokoro in (ROOT.parent / "faceless-ig" / ".cache" / "kokoro",            # the voice model already on this laptop
                   Path.home() / "Personal" / "Projects" / "AI" / "faceless-ig" / ".cache" / "kokoro"):
        if not env.get("FMA_KOKORO_DIR") and (kokoro / "kokoro-v1.0.onnx").exists():
            env["FMA_KOKORO_DIR"] = str(kokoro)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def make_shadow(out: Path) -> int:
    """Turn a built site into the test copy: no analytics, never indexed. Returns the number of pages changed."""
    n = 0
    for f in out.rglob("*.html"):
        t = f.read_text(encoding="utf-8")
        u = ANALYTICS.sub("", t)
        if ROBOTS_META.search(u):
            u = ROBOTS_META.sub('<meta name="robots" content="noindex, nofollow">', u)
        else:
            u = u.replace("<head>", '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
        if u != t:
            f.write_text(u, encoding="utf-8")
            n += 1
    (out / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")   # crawlers may see the noindex
    (out / "CNAME").unlink(missing_ok=True)
    return n


def range_ready(out: Path) -> dict:
    """For the range Function (cloud/shadow-pages, 22 Dec 2026): Pages answers a Range request with the whole file,
    and iPhone Safari needs 206 to play video. Only /share/* runs the Function (pages elsewhere stay free static
    files); it reads each video's size from share/sizes.json because Pages gives a Function no Content-Length."""
    sizes = {"/" + f.relative_to(out).as_posix(): f.stat().st_size for f in (out / "share").rglob("*.mp4")} \
        if (out / "share").is_dir() else {}
    (out / "share").mkdir(exist_ok=True)
    (out / "share" / "sizes.json").write_text(json.dumps(sizes, indent=0), encoding="utf-8")
    (out / "_routes.json").write_text(json.dumps({"version": 1, "include": ["/share/*"], "exclude": []}), encoding="utf-8")
    return sizes


def keep_media(out: Path, media: Path, day: str, keep: int = KEEP_DAYS) -> list[str]:
    """Save today's rendered media, put back the other kept days' media, forget days older than `keep`.
    Returns the days now in the copy."""
    first = (date.fromisoformat(day) - timedelta(days=keep - 1)).isoformat()
    today = out / "share" / day
    if today.is_dir():
        dest = media / "days" / day
        for f in today.rglob("*"):
            if f.is_file() and f.suffix in MEDIA_EXT:
                (dest / f.relative_to(today)).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest / f.relative_to(today))
    days = []
    for d in sorted((media / "days").glob("*")) if (media / "days").is_dir() else []:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.name) or d.name > day:
            continue
        if d.name < first:
            shutil.rmtree(d)
            continue
        days.append(d.name)
        for f in d.rglob("*"):
            target = out / "share" / d.name / f.relative_to(d)
            if f.is_file() and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, target)
    return days


def limits(out: Path) -> dict:
    files = [f for f in out.rglob("*") if f.is_file()]
    big = [str(f.relative_to(out)) for f in files if f.stat().st_size > PAGES_MAX_BYTES]
    return {"files": len(files), "bytes": sum(f.stat().st_size for f in files), "too_big": big,
            "ok": len(files) < PAGES_MAX_FILES and not big}


REEL_KEYS = ("file", "story", "duo", "audio", "headline", "loop")


def compare_media(live: dict | None, mine: dict | None) -> dict:
    """The laptop's render against GitHub's, Reel by Reel: same stories and kinds, every check passing on both,
    length within 3 seconds. Video bytes differ by design (two encoders), so they are not compared."""
    if not mine:
        return {"ok": False, "why": ["the laptop rendered no media.json"]}
    if not live:
        return {"ok": True, "why": ["no live media.json to compare (yet)"], "reels": len(mine.get("reels", []))}
    why = []
    a, b = live.get("reels", []), mine.get("reels", [])
    if len(a) != len(b):
        why.append(f"{len(b)} Reels on the laptop, {len(a)} live")
    for x, y in zip(a, b):
        for k in REEL_KEYS:
            if x.get(k) != y.get(k):
                why.append(f"{y.get('file')}: {k} {y.get(k)!r} here, {x.get(k)!r} live")
        for k in ("bgm", "voice"):
            if (y.get(k) or {}).get("ok") is False:
                why.append(f"{y.get('file')}: {k} check failed on the laptop")
        if abs(float(x.get("seconds") or 0) - float(y.get("seconds") or 0)) > 3:
            why.append(f"{y.get('file')}: {y.get('seconds')} s here, {x.get('seconds')} s live")
    return {"ok": not why, "why": why, "reels": len(b)}


def fetch_json(url: str) -> dict | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fma-shadow"}), timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - a missing file is an answer here
        return None


def appears(url: str, tries: int = 6, gap: float = 10.0, fetch=None) -> bool:
    """Whether a just-deployed file is served yet. 23 Dec 2026: the check right after the deploy said no, yet the file was
    there minutes later: Cloudflare takes a few seconds to serve a new deployment everywhere."""
    fetch = fetch or fetch_json
    for k in range(tries):
        if fetch(url):
            return True
        if k < tries - 1:
            time.sleep(gap)
    return False


def run(cmd: list[str], env: dict, log, cwd: Path | None = None) -> int:
    log.write(f"\n$ {' '.join(cmd)}\n")
    log.flush()
    return subprocess.run(cmd, cwd=cwd or ROOT, env=env, stdout=log, stderr=subprocess.STDOUT).returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    ap.add_argument("--no-deploy", action="store_true")
    args = ap.parse_args(argv)
    day = args.date or ist_today()
    MEDIA.mkdir(exist_ok=True)
    (MEDIA / "logs").mkdir(exist_ok=True)
    report = {"date": day, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                       text=True).stdout.strip()}
    if not (ROOT / "content" / "posts" / f"{day}.json").exists():
        report["result"] = "no post for this day on main yet"
    else:
        env = job_env()
        out = ROOT / "public"
        with open(MEDIA / "logs" / f"{day}.log", "a", encoding="utf-8") as log:
            t = time.time()
            code = run([sys.executable, "-m", "fma", "build", "--media"], env, log)
            report["build_seconds"] = round(time.time() - t)
            if code:
                report["result"] = f"build failed (exit {code}); see logs/{day}.log"
            else:
                mine = fetch_json((out / "share" / day / "media.json").resolve().as_uri())
                report["days"] = keep_media(out, MEDIA, day)
                report["pages_changed"] = make_shadow(out)
                report["videos_with_ranges"] = len(range_ready(out))
                report["limits"] = limits(out)
                report["vs_live"] = compare_media(fetch_json(f"{LIVE}/share/{day}/media.json"), mine)
                if not report["limits"]["ok"]:
                    report["result"] = "over the Pages limits: not deployed"
                elif args.no_deploy:
                    report["result"] = "built, not deployed (--no-deploy)"
                else:
                    code = run(["npx.cmd" if os.name == "nt" else "npx", "--yes", WRANGLER, "pages", "deploy", str(out),
                                "--project-name", PROJECT, "--branch", "main", "--commit-dirty=true"], env, log,
                               cwd=ROOT / "cloud" / "shadow-pages")      # wrangler takes functions/ from here
                    report["result"] = "deployed" if code == 0 else f"deploy failed (exit {code})"
                    if code == 0:
                        report["shadow_media"] = appears(f"{SHADOW}/share/{day}/media.json")
    report["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (MEDIA / f"report-{day}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    vs = report.get("vs_live") or {}
    line = (f"| {day} | {report['result']} | {report.get('build_seconds', '-')} s | "
            f"{'same as live' if vs.get('ok') else '; '.join(vs.get('why', []))[:300] or '-'} |\n")
    week = MEDIA / "shadow-week.md"
    if not week.exists():
        week.write_text("# Laptop shadow week (posting off)\n\n| Day | Result | Build | Reels vs live |\n|---|---|---|---|\n",
                        encoding="utf-8")
    with open(week, "a", encoding="utf-8") as f:
        f.write(line)
    print(line.strip())
    return 0 if report["result"] in ("deployed", "built, not deployed (--no-deploy)") else 1


if __name__ == "__main__":
    sys.exit(main())
