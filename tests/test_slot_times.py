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
    from fma.learn import posted_time
    on_time = {"status": "posted", "scheduled_at": "2026-12-04T03:30:00+00:00", "decided_at": "2026-12-04T03:31:34+00:00"}
    late = {"status": "posted", "scheduled_at": "2026-12-04T11:30:00+00:00", "decided_at": "2026-12-04T12:20:00+00:00"}
    assert posted_time(on_time) == "09:00"
    assert posted_time(late) is None
    assert posted_time({"scheduled_at": "2026-12-04T11:30:00+00:00"}) == "17:00"
