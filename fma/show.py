"""The studio picture check on our Reels (29 Dec 2026, Pavan: "the picture shows what the voice says, checked twice";
channel-lead/CHANNEL-MANDATE.md). fma/showcheck.py is a byte-for-byte copy of channel-library/showcheck.py, because
the daily run happens on GitHub where that folder doesn't exist (tests/test_show.py keeps the two the same).

What our Reels point at: the story's key object (duo_reel.key_object) and each number Spark says (the number panel).
Word times come from the plan the finished sound was made from; picture times from the same timeline Remotion draws,
written here by code, never typed. The hook card counts as showing the words printed on it while it is up."""
from __future__ import annotations

from . import showcheck

HOOK_FADE = 0.4          # DuoReel.tsx: the hook card goes 0.4 s after the hook line ends


def build(tl: dict) -> dict:
    lines = [ln for ln in tl.get("lines", []) if not ln.get("card")]
    card_from = next((ln["start"] for ln in tl.get("lines", []) if ln.get("card")), tl.get("seconds", 0))
    words, script = [], []
    for ln in lines:
        ws = [w for g in ln["groups"] for w in g]
        script.append(" ".join(w["w"] for w in ws))
        for i, w in enumerate(ws):
            a = ln["start"] + w["t"]
            b = ln["start"] + ws[i + 1]["t"] if i + 1 < len(ws) else max(a + 0.35, ln["end"] - 0.3)
            words.append([w["w"], round(a, 3), round(b, 3)])
    things, pairs, shown = {}, [], []
    hook_off = (tl.get("hookUntil") or 3.2) + HOOK_FADE if tl.get("hookCard") else -1.0
    th = tl.get("thing")
    if th:
        at = th["at"]
        word = next((w for w, a, b in words if abs(a - at) < 1e-3), None)
        if word and showcheck.toks(word):
            things[th["kind"]] = [word]
            pairs.append({"say": word, "show": th["kind"]})
        else:                                 # not named in so many words: listed so the plan sees it
            things[th["kind"]] = [th["kind"]]
        shown.append({"what": th["kind"], "from": 0.0, "to": card_from})      # planted from the first frame
    # the number panel, as DuoReel.tsx draws it: up from the word (or when the hook card goes), off when Spark moves on
    panel = None
    for k, ln in enumerate(lines):
        if ln.get("fig"):
            at = ln["start"] + (ln.get("figAt") or 0) - 0.25
            if panel and panel["what"] != f"number {ln['fig']}":
                panel["to"] = at
            if not panel or panel["what"] != f"number {ln['fig']}":
                panel = {"what": f"number {ln['fig']}", "from": max(at, hook_off), "to": card_from}
                shown.append(panel)
                from .duo_reel import number_in
                if hook_off > at and (number_in(ln["fig"], tl.get("hookCard") or "") or tl.get("badge") == ln["fig"]):
                    shown.append({"what": panel["what"], "from": 0.0, "to": hook_off})  # on the hook card or its badge
            name = next((w for w, a, b in words if ln["start"] <= a < ln["end"]
                         and showcheck.toks(ln["fig"]) and showcheck.toks(w)[:1] == showcheck.toks(ln["fig"])[:1]), None)
            if name:
                things[panel["what"]] = [name]
                pairs.append({"say": name, "show": panel["what"]})
        elif ln["who"] == "spark" and k and panel and panel["to"] == card_from:
            panel["to"], panel = ln["start"], None
    return {"things": things, "script": script, "pairs": pairs, "words": words, "shown": shown}


def check(tl: dict) -> dict:
    d = build(tl)
    if not d["things"]:
        return {"things": 0, "faults": [], "ok": True}
    faults = showcheck.final(d)
    return {"things": len(d["things"]), "faults": faults[:5], "ok": not faults}
