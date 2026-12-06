"""Posting-time learning (3 Dec 2026, Pavan: "now build the posting-time learning ... give me an autonomous system").

Each Reel slot has a usual time (config schedule.reels, or the learned one in data/learned.json "reel_times"). On
about one day in three a slot tries a time an hour earlier or later instead (chosen from the date, so it is the same
on every machine and every retry). The learning loop (fma/learn.py) then compares, for each slot, the Reels posted
at each nearby time, with the same guards as everything else it learns: shrinkage, MIN_N Reels on each side, an
effect over twice its standard error, and the newest third agreeing. Only then does the slot's usual time move, one
hour at most, once a week at most. Every list of times still passes the clock's own rules (fma/clock.schedule): the
first Reel at least 90 minutes after the post, 30 minutes apart, the last by 23:00.

Nothing here can stop a Reel: an invalid or missing learned time falls back to the configured one."""
from __future__ import annotations

import hashlib

STEP_MIN = 60          # a tried time is the usual one plus or minus this
EXPLORE_EVERY = 3      # one slot-day in this many tries a nearby time
NEAR_MIN = 90          # a posted Reel counts for a slot when its time is this close to the slot's usual time


def _mins(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def _hhmm(mins: int) -> str:
    return f"{mins // 60:02d}:{mins % 60:02d}"


def valid(times: list[str], site: dict) -> bool:
    from .clock import schedule
    sched = (site or {}).get("schedule") or {}
    got = schedule({**sched, "reels": list(times)})
    # 7 Dec 2026: never on the carousel's own time, or the two would go out together
    return list(got["reels"]) == list(times) and sched.get("carousel") not in times


def base_times(site: dict, learned: dict | None = None) -> list[str]:
    """The usual time of each slot: the learned ones when they are valid and as many as the configured slots."""
    from .clock import schedule
    configured = list(schedule((site or {}).get("schedule"))["reels"])
    got = (learned or {}).get("reel_times")
    if isinstance(got, list) and len(got) == len(configured) and valid(got, site):
        return got
    return configured


def candidates(base: str) -> list[str]:
    m = _mins(base)
    return [_hhmm(x) for x in (m - STEP_MIN, m, m + STEP_MIN) if 0 <= x < 24 * 60]


def times_for(date: str, site: dict, learned: dict | None = None) -> list[str]:
    """The Reel times for `date`: the usual ones, with about one slot-day in EXPLORE_EVERY moved an hour."""
    base = base_times(site, learned)
    out = list(base)
    if not ((site or {}).get("growth") or {}).get("time_trials"):
        return out                                   # trials off (config growth.time_trials): the usual times only
    for k, b in enumerate(base):
        h = int(hashlib.sha256(f"{date}:{k}".encode()).hexdigest(), 16)
        if h % EXPLORE_EVERY:
            continue
        others = [c for c in candidates(b) if c != b]
        trial = list(out)
        trial[k] = others[(h // EXPLORE_EVERY) % len(others)]
        if valid(trial, site):
            out = trial
    return out


def learn_times(rows: list[dict], base: list[str]) -> list[str]:
    """For each slot, the nearby time whose Reels did confidently better than the rest of that slot's Reels, if it
    is one step from the usual time; otherwise the usual time. `rows` carry "time" (HH:MM) and "outcome"."""
    from .learn import MIN_N, SHRINK, held_out_agrees
    from statistics import pstdev
    import math
    out = list(base)
    for k, b in enumerate(base):
        near = [r for r in rows if r.get("time") and abs(_mins(r["time"]) - _mins(b)) <= NEAR_MIN]
        if len(near) < 2 * MIN_N:
            continue
        spread = pstdev([r["outcome"] for r in near]) or 1.0
        best = None
        for c in candidates(b):
            if c == b:
                continue
            ys = [r["outcome"] for r in near if r["time"] == c]
            rest = [r["outcome"] for r in near if r["time"] != c]
            if len(ys) < MIN_N or len(rest) < MIN_N:
                continue
            effect = sum(ys) / (len(ys) + SHRINK) - sum(rest) / (len(rest) + SHRINK)
            se = spread * math.sqrt(1 / len(ys) + 1 / len(rest))
            if effect > 2 * se and held_out_agrees(near, lambda r: r["time"], c, effect) is not False:
                if best is None or effect > best[1]:
                    best = (c, effect)
        if best:
            out[k] = best[0]
    return out
