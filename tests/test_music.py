

def test_each_reel_from_23_dec_gets_its_own_music_and_older_reels_keep_theirs():
    """22 Dec 2026: Reel 1 had the same tune every day (seed 7 + slot). YouTube refuses pay for the same music across videos."""
    import numpy as np
    from fma.music import compose, palette_for
    old, _ = compose(6, seed=8, varied=True)
    again, _ = compose(6, seed=8, varied=True, palette=None)
    assert np.array_equal(old, again)                                   # a posted Reel re-rendered sounds the same
    a, _ = compose(6, seed=8, varied=True, palette=palette_for("2026-12-23", 1))
    b, _ = compose(6, seed=8, varied=True, palette=palette_for("2026-12-24", 1))
    a2, _ = compose(6, seed=8, varied=True, palette=palette_for("2026-12-23", 1))
    assert np.array_equal(a, a2) and not np.array_equal(a, b)           # stable for one Reel, new for the next day
    from fma.music import PALETTE_KEYS
    key = lambda d, s: (palette_for(d, s) // 10 + s) % len(PALETTE_KEYS)  # noqa: E731
    assert len({key("2026-12-23", s) for s in range(4)}) == 4             # a day's Reels: four keys
    assert all(key(f"2026-12-{d}", s) != key(f"2026-12-{d + 1}", s) for d in range(23, 30) for s in range(4))
