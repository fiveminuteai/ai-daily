"""Posting-time learning (fma/slot_times.py, 3 Dec 2026)."""
import json
from datetime import datetime, timezone

from fma import slot_times as st

SITE = {"schedule": {"daily": "05:45", "reels": ["09:00", "18:00"]}, "growth": {"time_trials": True}}


def test_trials_move_about_one_slot_day_in_three_by_an_hour_and_stay_valid():
    days = [f"2026-12-{d:02d}" for d in range(1, 31)]
    moved = 0
    for d in days:
        t = st.times_for(d, SITE, {})
        assert st.valid(t, SITE) and t == st.times_for(d, SITE, {})                # valid and the same every time
        for got, base in zip(t, ["09:00", "18:00"]):
            assert got in st.candidates(base)
            moved += got != base
    assert 10 <= moved <= 30                                                        # about 20 of 60 slot-days
    assert st.times_for("2026-12-07", {**SITE, "growth": {}}, {}) == ["09:00", "18:00"]   # trials off


def test_a_learned_time_is_used_only_when_valid():
    assert st.base_times(SITE, {"reel_times": ["10:00", "19:00"]}) == ["10:00", "19:00"]
    assert st.base_times(SITE, {"reel_times": ["06:00", "19:00"]}) == ["09:00", "18:00"]     # too soon after the post
    assert st.base_times(SITE, {"reel_times": ["10:00"]}) == ["09:00", "18:00"]              # wrong count


def test_a_slot_moves_only_to_a_nearby_time_that_confidently_did_better():
    rows = []
    for k in range(30):
        rows.append({"id": f"a{k}", "date": f"2026-11-{k % 28 + 1:02d}", "slot": 2, "time": "19:00",
                     "outcome": 1.0 + (k % 3) * 0.1})
        rows.append({"id": f"b{k}", "date": f"2026-11-{k % 28 + 1:02d}", "slot": 2, "time": "18:00",
                     "outcome": -1.0 + (k % 3) * 0.1})
    assert st.learn_times(rows, ["09:00", "18:00"]) == ["09:00", "19:00"]
    few = rows[:6]
    assert st.learn_times(few, ["09:00", "18:00"]) == ["09:00", "18:00"]                     # too few: no move
    flat = [{**r, "outcome": 0.0} for r in rows]
    assert st.learn_times(flat, ["09:00", "18:00"]) == ["09:00", "18:00"]                    # no difference: no move


def test_the_clock_fires_at_every_queued_time(tmp_path):
    from fma.clock import queue_events
    (tmp_path / "data/social").mkdir(parents=True)
    (tmp_path / "data/social/2026-12-04.json").write_text(json.dumps({"items": [
        {"id": "x-reel-1", "status": "approved", "scheduled_at": "2026-12-04T11:30:00+00:00"},
        {"id": "x-reel-2", "status": "posted", "scheduled_at": "2026-12-04T13:30:00+00:00"}]}))
    ev = queue_events(tmp_path, datetime(2026, 12, 4, 2, 0, tzinfo=timezone.utc))
    assert ev == (("11:30", "post-scheduled.yml"),)


def test_clock_checkout_includes_the_queue():
    """4 Dec 2026: the clock's sparse checkout had only clock.py and site.yaml, so queue_events never saw
    data/social and the first time trial (17:00) was not fired. Every path the clock reads must be checked out."""
    import yaml
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    wf = yaml.safe_load((root / ".github" / "workflows" / "clock.yml").read_text(encoding="utf-8"))
    steps = wf["jobs"]["tick"]["steps"]
    sparse = next(s["with"]["sparse-checkout"] for s in steps if "actions/checkout" in s.get("uses", ""))
    paths = sparse.split()
    for needed in ("fma/clock.py", "config/site.yaml", "data/social/2026-12-04.json"):
        assert any(needed == p or (p.endswith("/") and needed.startswith(p)) for p in paths), needed


def test_late_post_does_not_count_as_its_slot_time():
    """The platform's publish time decides, not decided_at: on 5 Dec a playlist retry rewrote decided_at two hours
    after an on-time post. Both formats are real: Instagram's +0000 and YouTube's Z."""
    from fma.learn import posted_time
    retried = {"status": "posted", "scheduled_at": "2026-12-05T03:30:00+00:00", "decided_at": "2026-12-05T05:31:23+00:00"}
    assert posted_time(retried, "2026-12-05T03:31:30+0000") == "09:00"
    assert posted_time(retried, "2026-12-05T03:31:40Z") == "09:00"
    late = {"status": "posted", "scheduled_at": "2026-12-04T11:30:00+00:00"}
    assert posted_time(late, "2026-12-04T12:19:00+0000") is None
    assert posted_time(late) == "17:00"


def test_a_note_after_posting_keeps_the_posting_time(tmp_path):
    from fma import social_queue as sq
    path = sq.queue_path(tmp_path, "2026-12-05")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"items": [{"id": "2026-12-05-reel-1", "status": "approved", "decided_at": None}]}))
    item = lambda: json.loads(path.read_text(encoding="utf-8"))["items"][0]  # noqa: E731
    sq._save_item(tmp_path, "2026-12-05-reel-1", status="posted")
    assert item()["decided_at"]
    q = json.loads(path.read_text(encoding="utf-8"))
    q["items"][0]["decided_at"] = "2026-12-05T03:31:45+00:00"
    path.write_text(json.dumps(q))
    sq._save_item(tmp_path, "2026-12-05-reel-1", youtube_playlist=True)
    assert item()["decided_at"] == "2026-12-05T03:31:45+00:00" and item()["youtube_playlist"] is True


def test_an_early_trial_fires_though_its_queue_is_made_after_the_clock_planned(tmp_path):
    """8 Dec 2026: Reel 1 tries 08:00 (02:30 UTC). Walk the chain of clock runs from the daily post."""
    from datetime import timedelta
    from fma.clock import MAX_SLEEP, QUEUE_HOP, awaiting_queue, events, plan, queue_events, schedule
    sched = schedule({"daily": "05:45", "reels": ["09:00", "18:00"], "carousel": "11:00", "stats": "23:30"})
    now, fired = datetime(2026, 12, 8, 0, 15, 20, tzinfo=timezone.utc), []
    made = now.replace(minute=43)
    for _ in range(10):
        path = tmp_path / "data/social/2026-12-08.json"
        if now >= made and not path.exists():
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"items": [{"status": "approved", "scheduled_at": "2026-12-08T02:30:00+00:00"}]}))
        ev = tuple(sorted(set(events(sched)) | set(queue_events(tmp_path, now))))
        secs, wf = plan(now, QUEUE_HOP if awaiting_queue(tmp_path, now, sched) else MAX_SLEEP, ev)
        now += timedelta(seconds=secs + 5)
        if wf:
            fired.append((now.strftime("%H:%M"), wf))
            break
    assert fired == [("02:30", "post-scheduled.yml")]
    assert not awaiting_queue(tmp_path, now, sched)                        # queue is there: no more short hops
    assert not awaiting_queue(tmp_path / "none", now.replace(hour=4), sched)   # past the first slot: never hops all day
