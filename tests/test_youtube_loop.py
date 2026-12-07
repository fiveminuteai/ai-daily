import json
from datetime import datetime, timedelta, timezone

from fma import social_queue as sq
from fma import youtube_loop as yl

NOW = datetime(2026, 12, 20, 18, 0, tzinfo=timezone.utc)
SITE = {"base_url": "https://x.test/", "growth": {"youtube_own": True}, "auto_post_reels": True}


def story(n, hook, cover="A cover line"):
    return n, {"category": "products", "card": {"hook": hook, "cover": cover}}


def test_the_useful_story_is_picked_over_company_news():
    day = [story(0, "Nvidia's CEO faces a Senate hearing."), story(3, "How to switch off Gemini in your Gmail.")]
    assert yl.pick(day) == 3 and yl.pick(day, "top") == 0 and yl.pick([]) is None
    plain = [story(2, "A lab trains a model."), story(4, "A chip is announced.")]
    assert yl.pick(plain) == 2                              # nothing useful: the strongest story


def test_each_pair_of_days_holds_one_of_each_arm():
    start = datetime(2026, 12, 7)
    arms = [yl.arm_for((start + timedelta(days=k)).strftime("%Y-%m-%d"), "topic", ("a", "b")) for k in range(60)]
    off = next(o for o in (0, 1) if all(set(arms[k:k + 2]) == {"a", "b"} for k in range(o, 58, 2)))
    assert off in (0, 1) and arms[off::2] != [arms[off]] * len(arms[off::2])     # and not simply every other day


def test_a_broken_state_means_the_formula(tmp_path):
    f = tmp_path / yl.STATE
    f.parent.mkdir(parents=True)
    for bad in ("{", "[]", '{"won": {"topic": "nonsense"}}', '{"won": null}'):
        f.write_text(bad)
        got, test = yl.settings("2026-12-08", tmp_path)
        assert test == "topic" and got["time"] == yl.FORMULA["time"] and got["title"] == "cover"


def write_days(root, views, n=11):
    """n days of each topic arm with the given views, then a snapshot of them at 80 hours and a much later one."""
    (root / "data/social").mkdir(parents=True)
    (root / "data/stats").mkdir(parents=True)
    for k in range(2 * n):
        arm = ("useful", "top")[k % 2]
        day = datetime(2026, 11, 1, tzinfo=timezone.utc) + timedelta(days=k)
        vid = f"vid{k:08d}"
        (root / f"data/social/{day:%Y-%m-%d}.json").write_text(json.dumps({"items": [
            {"id": "i", "platform": "youtube", "youtube_url": f"https://www.youtube.com/shorts/{vid}", "test": "topic",
             "choices": {"topic": arm}}]}))
        for h, v in ((80, views[arm] + k % 3), (900, 99999)):
            at = day + timedelta(hours=h)
            (root / f"data/stats/{at:%Y-%m-%d}-{k:02d}.json").write_text(json.dumps({"collected_at": at.isoformat(), "youtube": {
                "shorts": {vid: {"published": day.isoformat().replace("+00:00", "Z"), "viewCount": v}}}}))


def test_a_clear_winner_settles_the_test_and_the_next_one_starts(tmp_path):
    write_days(tmp_path, {"useful": 4, "top": 60})
    state = yl.update(tmp_path, NOW)
    assert state["won"] == {"topic": "top"} and state["running"]["test"] == "time"
    got, test = yl.settings("2026-12-21", tmp_path)
    assert got["topic"] == "top" and test == "time"
    assert max(r["views"] for r in yl.rows(tmp_path)) < 100          # the 80-hour count, not the late one


def test_no_winner_is_declared_early_or_from_noise_and_held_loops_change_nothing(tmp_path):
    write_days(tmp_path, {"useful": 5, "top": 5})
    assert yl.update(tmp_path, NOW)["won"] == {}
    few = [{"test": "topic", "choices": {"topic": a}, "views": v} for a, v in (("useful", 500), ("top", 0)) for _ in range(9)]
    assert "winner" not in yl.judge("topic", ("useful", "top"), few)
    even = [{"test": "topic", "choices": {"topic": a}, "views": k % 7} for a in ("top", "useful") for k in range(20)]
    assert yl.judge("topic", ("useful", "top"), even)["winner"] == "useful"
    import shutil
    shutil.rmtree(tmp_path / "data")
    write_days(tmp_path, {"useful": 4, "top": 60})
    assert yl.update(tmp_path, NOW, allow_changes=False)["won"] == {}


class Http:
    def __init__(self, man):
        self.man = man

    def get(self, url, **kw):
        man = self.man
        return type("R", (), {"status_code": 200, "json": lambda self: man})()


def queue(root, **kw):
    it = {"id": "2026-12-08-youtube", "platform": "youtube", "kind": "short", "status": "approved", "story": 2, "hook": "h",
          "cover": "c", "text": "t", "scheduled_at": "2026-12-08T15:00:00+00:00",
          "media": ["https://x.test/share/2026-12-08/youtube.mp4", "https://x.test/share/2026-12-08/reels/02.mp4"], **kw}
    p = sq.queue_path(root, "2026-12-08")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"items": [it]}))
    return it


def run(root, monkeypatch, man, at, **kw):
    import fma.youtube as yt
    sent = []
    monkeypatch.setattr(yt, "configured", lambda *a: True)
    monkeypatch.setattr(yt, "upload_short", lambda http, url, *a, **k: sent.append(url) or "https://www.youtube.com/shorts/abcdefghijk")
    monkeypatch.setattr(yt, "extras", lambda *a, **k: "; in playlist X")
    queue(root, **kw)
    notes = sq.due(root, SITE, Http(man), None, now=at)
    return sent, notes, json.loads(sq.queue_path(root, "2026-12-08").read_text(encoding="utf-8"))["items"][0]


T = datetime(2026, 12, 8, 15, 1, tzinfo=timezone.utc)


def test_the_short_goes_once_at_its_time_with_its_own_cut(tmp_path, monkeypatch):
    man = {"youtube": {"file": "youtube.mp4", "story": 2}, "reels": []}
    sent, _, it = run(tmp_path, monkeypatch, man, T - timedelta(hours=1))
    assert not sent and it["status"] == "approved"
    sent, _, it = run(tmp_path, monkeypatch, man, T)
    assert sent == ["https://x.test/share/2026-12-08/youtube.mp4"] and it["status"] == "posted" and it["own_cut"] is True
    sent.clear()
    sq.due(tmp_path, SITE, Http(man), None, now=T + timedelta(hours=1))
    assert not sent
    for st in ("skipped", "pending"):
        assert not run(tmp_path, monkeypatch, man, T, status=st)[0]


def test_without_its_cut_it_waits_then_sends_the_same_storys_reel_never_another(tmp_path, monkeypatch):
    man = {"youtube": None, "reels": [{"file": "reels/02.mp4", "story": 2}]}
    sent, _, it = run(tmp_path, monkeypatch, man, T)
    assert not sent and it["status"] == "approved"
    sent, _, it = run(tmp_path, monkeypatch, man, T + timedelta(hours=2))
    assert sent == ["https://x.test/share/2026-12-08/reels/02.mp4"] and it["own_cut"] is False
    other = {"youtube": {"file": "youtube.mp4", "story": 0}, "reels": [{"file": "reels/02.mp4", "story": 1}]}
    assert not run(tmp_path, monkeypatch, other, T + timedelta(hours=3))[0]


def test_an_unknown_outcome_is_never_retried(tmp_path, monkeypatch):
    import fma.youtube as yt
    man = {"youtube": {"file": "youtube.mp4", "story": 2}, "reels": []}
    queue(tmp_path)
    calls = []

    def boom(*a, **k):
        calls.append(1)
        raise yt.YouTubeError("upload outcome unknown (Timeout)")
    monkeypatch.setattr(yt, "configured", lambda *a: True)
    monkeypatch.setattr(yt, "upload_short", boom)
    for _ in range(3):
        sq.due(tmp_path, SITE, Http(man), None, now=T)
    assert len(calls) == 1


def test_every_reel_opens_with_a_headline_even_when_the_cover_was_dropped():
    import numpy as np
    from fma.duo_reel import timeline
    pl = {"lines": [{"who": "spark", "text": "Hello there.", "start": 0, "said": 1, "end": 1.3, "card": False, "tags": set()}],
          "lead": 0.1, "seconds": 3, "guest": "doubt", "mouth": {"spark": np.zeros(3)}}
    sec = {"category": "products", "paragraphs": [], "card": {"hook": "Trump says Nvidia hearing shows nothing criminal[S5]."}}
    post = {"sources": [], "sections": [sec]}
    got = timeline(post, sec, pl)
    assert got["hookCard"] == "Trump says Nvidia hearing shows nothing criminal" and "platform" not in got
    yt = timeline(post, {**sec, "card": {**sec["card"], "platform": "youtube"}}, pl)
    assert yt["platform"] == "youtube" and yt["headline"] == got["hookCard"]


def test_a_hook_too_long_for_the_card_gives_way_to_the_story_title():
    from fma import duo_reel
    pl = {"lines": [{"who": "spark", "text": "A team set a trap.", "said": 2.0, "start": 0.0, "end": 2.0, "card": False, "tags": set()}],
          "lead": 0.12, "guest": "doubt", "seconds": 2.0, "mouth": {}}
    sec = {"title": "LLM honeypot reveals abuse patterns", "paragraphs": [], "card": {"hook": "word " * 23, "cover": None}}
    assert duo_reel.timeline({"sources": []}, sec, pl)["hookCard"] == sec["title"]
    sec["card"]["platform"] = "youtube"
    assert duo_reel.timeline({"sources": []}, sec, pl)["headline"] == sec["title"]
