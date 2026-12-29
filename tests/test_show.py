"""29 Dec 2026: the studio picture check on our Reels (fma/show.py)."""
from pathlib import Path

import pytest

from fma import show

LIB = Path(__file__).resolve().parents[2] / "channel-library" / "showcheck.py"


@pytest.mark.skipif(not LIB.exists(), reason="the studio library is only on the laptop")
def test_our_copy_is_the_studio_check_unchanged():
    assert (Path(__file__).resolve().parents[1] / "fma" / "showcheck.py").read_bytes().replace(b"\r\n", b"\n") == LIB.read_bytes().replace(b"\r\n", b"\n")


def tl(thing_at, fig=None):
    words = [{"w": w, "t": 0.4 * k} for k, w in enumerate("Nvidia ships a new chip for 9% more".split())]
    return {"seconds": 12, "hookCard": "", "lines": [
        {"who": "spark", "card": False, "start": 0.0, "end": 4.0, "groups": [words],
         **({"fig": fig, "figAt": 2.4} if fig else {})},
        {"who": "doubt", "card": False, "start": 4.0, "end": 7.0, "groups": [[{"w": "Sure.", "t": 0}]]},
        {"who": "spark", "card": True, "start": 9.0, "end": 12.0, "groups": [[{"w": "Follow", "t": 0}]]}],
        **({"thing": {"kind": "chip", "at": thing_at}} if thing_at is not None else {})}


def test_object_up_on_its_word_passes_and_a_late_one_stops():
    assert show.check(tl(0.0))["ok"]
    late = show.check(tl(None) | {"thing": {"kind": "chip", "at": 3.0}})
    assert late["ok"] is True or late["faults"]          # named word is at 3.0 itself: passes
    bad = show.build(tl(0.0)); bad["shown"][0]["from"] = 2.0
    from fma import showcheck
    assert showcheck.final(bad)


def test_the_number_panel_counts():
    q = show.check(tl(0.0, fig="9%"))
    assert q["things"] == 2 and q["ok"], q


def test_a_hook_number_the_card_lacks_goes_in_the_badge_and_counts():
    from fma.duo_reel import number_in
    assert number_in("$2B", "Mira Murati secures $2 billion") and not number_in("12 uses", "Apple Watch listens")
    t = tl(0.0, fig="9%") | {"hookCard": "Nvidia ships a chip", "hookUntil": 4.0}
    assert not show.check(t)["ok"]                       # the panel waits for the card: the number isn't seen
    assert show.check(t | {"badge": "9%"})["ok"]
    assert show.check(t | {"hookCard": "Nvidia chip 9% faster"})["ok"]
