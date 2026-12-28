"""The Reel's cover (8 Nov 2026, Pavan: "an attractive thumbnail with a catchy heading pulls more people").

Instagram shows a Reel on the profile grid and in feeds by its cover; YouTube shows a Short by its thumbnail. 27 Dec 2026
the studio thumbnail mandate (channel-lead/CHANNEL-MANDATE.md, "Custom thumbnails on everything") replaced the old
design (a long headline, the cast and the guest's punchline in a bubble: one template with the words swapped, seven
words or more, and the ending given away). Now reels/src/Cover.tsx draws one clear idea: Spark, big, wide-eyed just
before the answer, looking at one large object the story itself names; words are none or the Reel desk's 1 to 3 punch
words (cover_hi, fact-checked with the cover line). The colour wash and Spark's side change from cover to cover, so
nine in a row never look the same. Saved next to the video as reels/NN.jpg (Instagram's cover_url) and youtube.jpg
(the Short's thumbnail, which a person adds in YouTube Studio)."""
import json
import logging
import shutil
import subprocess
import uuid
from pathlib import Path

from .social import plain

log = logging.getLogger(__name__)



COVER_WORDS = 9         # 11 Dec 2026, Pavan: covers "out of boundaries or too long" on the grid (a 26-word hook ran
                        # over the brand line and under the bubble). The Reel desk asks for 3 to 6 words.


def headline(card: dict, title: str = "") -> tuple[str, str]:
    """The cover headline and the words to light up: the card's cover line, else the story's title, else its hook,
    whichever is first short enough (all three are fact-checked); when none is, the shortest."""
    hi = (card.get("cover_hi") or "").strip()
    cands = [(plain(t or "").strip().rstrip("."), lit) for t, lit in
             ((card.get("cover"), hi), (title, ""), (card.get("hook"), ""))]
    cands = [(t, lit) for t, lit in cands if t]
    if not cands:
        return "", ""
    head, lit = next(((t, lit) for t, lit in cands if len(t.split()) <= COVER_WORDS), min(cands, key=lambda c: len(c[0])))
    return head, lit if lit and lit.lower() in head.lower() else ""


# The object on the cover, by the story's own words (first match wins). Point 6 of the mandate: the picture shows
# only what the Reel says, so a story that names none of these gets the robot only if it is about AI at all.
THINGS = [
    ("lock", r"\b(hack\w*|breach\w*|stole|steal\w*|theft|scam\w*|exploit\w*|zero.day|vulnerab\w*|flaws?|malware|cyber\w*|security)\b"),
    ("gavel", r"\b(sues?|sued|suing|lawsuit\w*|court|judge|ruling|bans?|banned|banning|law|laws|regulat\w*|antitrust|fine[sd]?|police)\b"),
    ("coins", r"(\$|\b(billion|million|revenue|funding|raises?|raised|valuation|price\w*|pay\w*|sales|profit\w*|invest\w*|crypto\w*|money|deal)\b)"),
    ("chip", r"\b(chips?|gpus?|nvidia|compute|data.?cent(er|re)s?|semiconductor\w*|servers?|tpus?|watt\w*|power|energy)\b"),
    ("briefcase", r"\b(jobs?|hire[sd]?|hiring|quits?|layoffs?|laid off|resign\w*|workers?|employees?|staff|ceo|careers?)\b"),
    ("eye", r"\b(leak\w*|privacy|private|spy\w*|track\w*|surveil\w*|watch\w*|personal data)\b"),
    ("camera", r"\b(video\w*|camera\w*|film\w*|live|movie\w*)\b"),
    ("book", r"\b(books?|news|articles?|copyright\w*|authors?|publishers?|paper|papers)\b"),
    ("glass", r"\b(search\w*|finds?|found|spots?|discover\w*|detect\w*|research\w*)\b"),
    ("warning", r"\b(risks?|danger\w*|warn\w*|cheat\w*|threat\w*|harm\w*|unsafe|safety)\b"),
    ("robot", r"\b(ai|agents?|robots?|models?|chatbots?|chatgpt|gpt\S*|gemini|claude|llms?|bots?)\b"),
]
MAX_WORDS = 3            # the mandate allows 2-4 heavy words; the Reel desk's cover_hi is 1 to 3


def thing(card: dict, title: str = "") -> str:
    import re
    text = plain(" ".join(str(x or "") for x in (card.get("cover"), card.get("hook"), title))).lower()
    return next((kind for kind, pat in THINGS if re.search(pat, text)), "")


NOT_NAMES = {"the", "a", "an", "new", "how", "why", "what", "who", "when", "this", "these", "ai", "its", "it", "our",
             "your", "big", "top", "after", "before", "now", "more", "less", "one", "two", "three", "researchers",
             "scientists", "startups", "users", "report", "study", "studies", "companies", "firms", "tech", "experts"}


def name(text: str) -> str:
    """The story's main name: the first run of capitalised words in its checked headline ("North Korean",
    "OpenAI", "Gemini 4"), at most 3 words. Not a sentence's first common word, and never "AI" alone."""
    import re
    toks = plain(text or "").replace("\u2011", "-").split()
    run: list[str] = []
    for t in toks:
        w = t.strip(".,:;!?\"'()[]")
        cap = bool(w) and (w[0].isupper() or (run and w.isdigit()))
        common_start = not run and (w.lower() in NOT_NAMES or re.fullmatch(r"[A-Z][a-z]+-[a-z][\w-]*", w))
        if cap and not common_start:            # "Open-weight models ..." starts with an adjective, not a name
            poss = re.search(r"[’']s$", w)
            run.append(w[:-2] if poss else w)
            if poss or len(run) == MAX_WORDS:      # "Anthropic's AI agents" is about Anthropic
                break
        elif run:
            break
    out = " ".join(run)
    return out if out and out.lower() != "ai" and len(out) <= 22 else ""


def words(card: dict, title: str = "", shown_title: str = "") -> str:
    """The cover's words: the Reel desk's punch words when they belong to the checked cover line and are short, else
    the story's main name; none when the video's own title (YouTube shows it under the thumbnail) already says them."""
    head, hi = headline(card, title)
    hi = hi.strip()
    if not hi or len(hi.split()) > MAX_WORDS or len(hi) > 22:
        hi = name(head)
    if not hi:
        return ""
    if shown_title and hi.lower() in plain(shown_title).lower():
        return ""
    return hi


def look(date: str, slot: int, youtube: bool = False) -> tuple[int, bool, int]:
    """The colour wash (0-8), which side Spark stands on and the layout (0-3, Cover.tsx). Instagram's grid shows the
    Reels in order, up to four a day, so the wash steps by one per Reel and nine in a row never repeat; the Shorts tab
    has one a day. The layout and side step on different counts, so neighbours differ in shape, not only colour."""
    from datetime import date as _d
    day = _d.fromisoformat(str(date)[:10]).toordinal()
    seq = day if youtube else day * 4 + slot
    return seq % 9, bool((seq // 4) % 2), seq % 4


# ---- look-alike guard (29 Dec 2026, channel lead; CHANNEL-SAFETY-RULES.md section 14 rule 2) -------------------
# The studio's nightly check (channel-lead/samecheck.py) fingerprints every cover as a 16x16 grey difference map and
# warns at 38 or fewer different cells out of 256. Four of our Short covers were 8-17 apart: same layout, other colour.
# Before a Short cover is kept it is compared with the last weeks' covers by the same fingerprint; a near twin is
# drawn again in another layout. Never blocks a cover: if nothing clears the bar, the most different one is kept.
SAME_AT = 38            # the studio check's warning line
CLEAR = 60              # ours: a clear margin above it
RECENT_DAYS = 30


def fingerprint(img) -> "object":
    """samecheck.py's fingerprint: grey, 17x16, is each cell brighter than its left neighbour (256 bits)."""
    import numpy as np
    from PIL import Image
    im = img if hasattr(img, "convert") else Image.open(img)
    im.draft("L", (136, 128))
    a = np.asarray(im.convert("L").resize((17, 16)), int)
    return (a[:, 1:] > a[:, :-1]).ravel()


def distance(a, b) -> int:
    return int((a != b).sum())


def recent_fingerprints(date: str, days: int = RECENT_DAYS) -> list:
    """The Short covers of the days before `date`: the hand-over folder on this computer, then the live site."""
    import io
    import urllib.request
    from datetime import date as _d, timedelta
    out, seen = [], set()
    folder = Path.home() / "Videos" / "UPLOAD-TODAY" / "Five Minute AI"
    for f in sorted(folder.glob("*thumb*.jpg")) if folder.is_dir() else []:
        if f.name[:10] < str(date)[:10]:
            try:
                out.append(fingerprint(f)); seen.add(f.name[:10])
            except Exception:  # noqa: BLE001
                pass
    d0 = _d.fromisoformat(str(date)[:10])
    for k in range(1, days + 1):
        d = (d0 - timedelta(days=k)).isoformat()
        if d in seen:
            continue
        try:
            with urllib.request.urlopen(f"https://fiveminuteai.net/share/{d}/youtube.jpg", timeout=8) as r:
                out.append(fingerprint(io.BytesIO(r.read())))
        except Exception:  # noqa: BLE001  (an old day may have no Short; the network may be away)
            continue
    return out


def nearest(fp, others: list) -> int:
    return min((distance(fp, o) for o in others), default=256)


def props(post: dict, sec: dict, guest: str = "solo", slot: int = 0, shown_title: str = "", youtube: bool = False) -> dict:
    card = sec.get("card") or {}
    title = sec.get("title") or ""
    tint, flip, layout = look(post["date"], slot, youtube)
    return {"words": words(card, title, shown_title), "thing": thing(card, title), "tint": tint, "flip": flip,
            "layout": layout}


def render_cover(post: dict, sec: dict, out: Path, guest: str = "solo", lines: list | None = None,
                 shown_title: str = "") -> Path:
    """Draw the cover with Remotion and save it as a JPEG (what Instagram's cover_url takes). Raises on failure.
    out reels/NN.jpg is Reel NN; youtube.jpg is the day's Short (shown_title: its YouTube title)."""
    from PIL import Image
    from .duo_reel import REELS, remotion_ready
    if not remotion_ready():
        raise RuntimeError("Remotion is not installed")
    youtube = out.stem == "youtube"
    slot = int(out.stem) - 1 if out.stem.isdigit() else 0
    p = props(post, sec, guest, slot=slot, shown_title=shown_title, youtube=youtube)
    if not p["thing"] and not p["words"]:
        raise ValueError("nothing to show on the cover")
    if not youtube:
        _draw(p, out)
        return out
    others = recent_fingerprints(post["date"])
    best = None
    for k in range(4):                     # the day's layout first, then the others, each once
        q = {**p, "layout": (p["layout"] + k) % 4, "flip": p["flip"] if k < 2 else not p["flip"]}
        _draw(q, out)
        near = nearest(fingerprint(out), others)
        log.info("Short cover layout %s flip %s: nearest recent cover %s apart", q["layout"], q["flip"], near)
        if best is None or near > best[0]:
            best = (near, q, out.read_bytes())
        if near > CLEAR:
            break
    if best[0] <= SAME_AT:
        log.warning("Short cover still looks like a recent one (%s apart); kept the most different", best[0])
    out.write_bytes(best[2])
    return out


def _draw(p: dict, out: Path) -> None:
    from PIL import Image
    from .duo_reel import REELS
    job = REELS / "public" / "jobs" / uuid.uuid4().hex[:10]
    job.mkdir(parents=True)
    try:
        (job / "props.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
        png = job / "cover.png"
        r = subprocess.run([shutil.which("npx"), "remotion", "still", "src/index.ts", "Cover", str(png.resolve()),
                            f"--props={job / 'props.json'}", "--log=error"],
                           cwd=REELS, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not png.exists():
            raise RuntimeError(f"remotion still failed: {(r.stderr or r.stdout)[-500:]}")
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.open(png).convert("RGB").save(out, "JPEG", quality=88, optimize=True)   # sRGB, well under 2 MB
    finally:
        shutil.rmtree(job, ignore_errors=True)
