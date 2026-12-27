"""Hand the day's YouTube Short thumbnail to the channel lead (27 Dec 2026, studio thumbnail mandate).

YouTube takes a Short's own thumbnail only in YouTube Studio, so the lead adds it by hand. The daily run draws it
(fma/site.py youtube_cut -> share/<date>/youtube.jpg, design in reels/src/Cover.tsx). This script, run on Pavan's
laptop after the 20:30 Short, copies it to ~/Videos/UPLOAD-TODAY/Five Minute AI/ and rewrites THUMBNAILS-to-add.txt
(video id, date, file), nearest date first, in the format the other channels use. It reads only public pages (the
site and the public repo), posts nothing and changes nothing on YouTube.

    python scripts/thumbs_handoff.py                     today's Short (and any earlier day still missing its id)
    python scripts/thumbs_handoff.py --date 2026-12-27
    python scripts/thumbs_handoff.py --public 3          also draw covers for the 3 best-watched public Shorts
                                                         (mandate point 15; needs this repo's content/ and Remotion)
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path.home() / "Videos" / "UPLOAD-TODAY" / "Five Minute AI"
SITE = "https://fiveminuteai.net"
RAW = "https://raw.githubusercontent.com/fiveminuteai/ai-daily/main"
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "fma-thumbs-handoff"}


def get(url: str) -> bytes | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.read() if r.status == 200 else None
    except Exception:  # noqa: BLE001
        return None


def video_id(url: str | None) -> str:
    return (url or "").rstrip("/").rsplit("/", 1)[-1] if url else ""


def load_state() -> dict:
    p = OUT / "thumbs.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"items": {}}


def save(state: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "thumbs.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    items = sorted(state["items"].values(), key=lambda i: i["date"])
    ready = [i for i in items if i.get("id") and i.get("kind") == "new"]
    waiting = [i for i in items if not i.get("id")]
    public = sorted((i for i in items if i.get("kind") == "public"), key=lambda i: -i.get("views", 0))
    line = lambda i: (f"{i['date']} {i.get('time', '20:30')}  {i['file']}  "
                      f"{'https://studio.youtube.com/video/' + i['id'] + '/edit' if i.get('id') else 'not uploaded yet'}  "
                      f"{i.get('title', '')}")
    text = ["FIVE MINUTE AI: Shorts covers to add in YouTube Studio (times are India time). Nothing to move or re-book.",
            "Our uploader posts each Short at about 20:30; its cover is drawn the same morning. Done ones: move the "
            "picture into a 'done' folder or tell the Five Minute AI session.", ""]
    text += ["READY TO ADD, nearest date first", *([*map(line, ready)] or ["(none)"]), ""]
    text += ["COVER MADE, VIDEO NOT UPLOADED YET (the id appears here by itself after the upload)",
             *([*map(line, waiting)] or ["(none)"]), ""]
    if public:
        text += ["ALREADY PUBLIC, best-watched first (mandate point 15: a few a day)", *map(line, public), ""]
    (OUT / "THUMBNAILS-to-add.txt").write_text("\n".join(text), encoding="utf-8")


def youtube_entry(date: str) -> dict | None:
    raw = get(f"{RAW}/data/social/{date}.json")
    if not raw:
        return None
    return next((i for i in json.loads(raw)["items"] if i.get("platform") == "youtube"), None)


def day(state: dict, date: str, picture: Path | None = None) -> str:
    entry = youtube_entry(date)
    if not entry:
        return f"{date}: no Short in the queue"
    name = f"{date}-short-thumbnail.jpg"
    dest = OUT / name
    if not dest.exists():
        data = picture.read_bytes() if picture else get(f"{SITE}/share/{date}/youtube.jpg")
        if not data:
            return f"{date}: no thumbnail on the site yet"
        OUT.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    title = entry.get("cover") or entry.get("hook") or ""
    state["items"][name] = {"date": date, "time": entry.get("time") or "20:30", "file": name, "kind": "new",
                            "id": video_id(entry.get("youtube_url")), "title": strip(title)}
    return f"{date}: {name} {'id ' + state['items'][name]['id'] if state['items'][name]['id'] else '(not uploaded yet)'}"


def strip(t: str) -> str:
    import re
    return re.sub(r"\[S\d+\]", "", t).strip()[:90]


def public(state: dict, n: int) -> list[str]:
    """Covers for the n best-watched public Shorts that have none yet, drawn here from this repo's content."""
    sys.path.insert(0, str(ROOT))
    from fma.cover import render_cover
    stats = json.loads(get(f"{RAW}/data/stats/{datetime.now(IST).date().isoformat()}.json") or
                       (ROOT / "data" / "stats" / sorted(p.name for p in (ROOT / "data" / "stats").glob("*.json"))[-1]).read_bytes())
    shorts = stats["youtube"]["shorts"]
    have = {i.get("id") for i in state["items"].values()}
    done = []
    for vid, s in sorted(shorts.items(), key=lambda kv: -kv[1].get("viewCount", 0)):
        if len(done) >= n:
            break
        if vid in have:
            continue
        date = s["published"][:10]
        # the queue item whose upload is this video (published in UTC: the IST day may be the next one)
        found = None
        for d in (date, (datetime.fromisoformat(date) + timedelta(days=1)).date().isoformat()):
            q = ROOT / "data" / "social" / f"{d}.json"
            post = ROOT / "content" / "posts" / f"{d}.json"
            if not (q.exists() and post.exists()):
                continue
            for it in json.loads(q.read_text(encoding="utf-8"))["items"]:
                if video_id(it.get("youtube_url")) == vid:
                    found = (d, it, json.loads(post.read_text(encoding="utf-8")))
        if not found:
            continue
        d, it, post = found
        sec = post["sections"][it.get("story") or 0]
        name = f"{d}-short-thumbnail.jpg"
        render_cover(post, sec, OUT / "_tmp" / "youtube.jpg", shown_title=s.get("title", ""))
        (OUT / "_tmp" / "youtube.jpg").replace(OUT / name)
        state["items"][name] = {"date": d, "time": "", "file": name, "kind": "public", "id": vid,
                                "title": s.get("title", "")[:90], "views": s.get("viewCount", 0)}
        done.append(f"{d}: {name} id {vid} ({s.get('viewCount', 0)} views)")
    (OUT / "_tmp").exists() and (OUT / "_tmp").rmdir()
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--picture", help="use this file instead of the site's youtube.jpg")
    ap.add_argument("--public", type=int, default=0)
    a = ap.parse_args(argv)
    state = load_state()
    today = a.date or datetime.now(IST).date().isoformat()
    notes = [day(state, today, Path(a.picture) if a.picture else None)]
    for name, it in list(state["items"].items()):        # earlier days still waiting for their id
        if it.get("kind") == "new" and not it.get("id") and it["date"] != today:
            notes.append(day(state, it["date"]))
    if a.public:
        notes += public(state, a.public)
    save(state)
    print("\n".join(notes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
