"""29 Dec 2026: the story's key object comes on screen on the word that names it (fma/duo_reel.key_object)."""
from fma.duo_reel import key_object


def lines(*texts):
    out, t = [], 0.0
    for x in texts:
        out.append({"card": False, "start": t, "groups": [[{"w": w, "t": 0.3 * k} for k, w in enumerate(x.split())]]})
        t += 3
    return out


def test_comes_in_on_the_naming_word():
    card = {"hook": "Nvidia ships a new chip"}
    got = key_object(card, "", lines("Big news today.", "Nvidia ships a new chip."))
    assert got == {"kind": "chip", "at": 3.0}


def test_not_named_comes_in_with_the_first_line_and_no_object_no_drawing():
    assert key_object({"hook": "A court ruling"}, "", lines("Big news today."))["at"] == 0.0
    assert key_object({"hook": "Hello there"}, "", lines("Big news.")) is None
