"""Does the picture show what the voice is saying? (Pavan, 29 Dec 2026)

    python showcheck.py plan  show.json     before recording: every named thing has a picture planned
    python showcheck.py final show.json     before posting: that picture is up while its words are spoken

show.json:
  "things": {"coalesce": ["into 0", "coalesce"], "left join": ["left join", "calendar table"]}   thing -> words that name it
  "script": ["Join from a calendar table, and turn missing days into 0."]
  "pairs":  [{"say": "turn missing days into 0", "show": "coalesce"}]
  "words":  [["turn", 51.0, 51.2], ...]                       final only: from the finished sound
  "shown":  [{"what": "coalesce", "from": 50.9, "to": 54.0}]  final only: from the drawing code
  "exact":  ["FROM", "ON"]            optional: names that count only in these capitals, so the ordinary word "from" is not a query line
  "all":    ["three shops"]           optional: names that need EVERY thing they are listed under shown, not just one (one sentence, several rows)
A name listed under two things (ORDER BY on two lines) needs one planned; the pair says which one, and WARN reminds you to look.
WARN lines never stop a job: a sentence that names nothing you listed, or a name with two meanings. Read them.
Exit code 1 = stop the job. Works on any alphabet. It trusts "shown": a person or a frame check still looks at the picture.
"""
import os, json, re, sys, unicodedata
COVER, LATE = 0.8, 0.3   # share of the phrase that must be covered; seconds the picture may come late

def toks(s, exact=False):
    keep = lambda c: unicodedata.category(c)[0] in "LMN" or c == "_"
    s = unicodedata.normalize("NFC", s)
    return "".join(c if keep(c) else " " for c in (s if exact else s.casefold())).split()

def find(hay, needle):
    n = len(needle)
    return [i for i in range(len(hay) - n + 1) if n and hay[i:i + n] == needle]

def named(d):
    """(line number, name, the things it can mean) for every listed name the script says."""
    owners, exact = {}, set(d.get("exact", []))
    for thing, names in d.get("things", {}).items():
        for n in names: owners.setdefault(n, []).append(thing)
    return [(k, n, o) for n, o in owners.items() for k, x in enumerate(d["script"], 1) if find(toks(x, n in exact), toks(n, n in exact))]

def warn(d):
    """For a person to read; never a stop."""
    hit = named(d); said = {k for k, _, _ in hit} | {k for p in d.get("pairs", []) for k, x in enumerate(d["script"], 1) if find(toks(x), toks(p["say"]))}
    return [f'line {k} names nothing you listed: "{x[:70]}"' for k, x in enumerate(d["script"], 1) if k not in said] + \
           [f'line {k}: "{n}" can mean {" or ".join(o)}; is the planned one right?' for k, n, o in hit if len(o) > 1]

def plan(d):
    bad, pairs = [], [(toks(p["say"]), p) for p in d.get("pairs", [])]
    lines = [toks(x) for x in d["script"]]
    if not d.get("things"): bad.append("no things listed: name what this video points at")
    for say, p in pairs:
        if p["show"] not in d.get("things", {}): bad.append(f'"{p["show"]}" is not in things')
        if not any(find(l, say) for l in lines): bad.append(f'"{p["say"]}" is not in the script')
    for k, name, owners in named(d):
        t, l = toks(name), lines[k - 1]
        shown = {p["show"] for say, p in pairs if find(say, t) and find(l, say)}
        gone = [o for o in owners if o not in shown]
        if name in d.get("all", []) and gone: bad.append(f'line {k} says "{name}" but nothing is planned to show {" and ".join(gone)}')
        elif len(gone) == len(owners): bad.append(f'line {k} says "{name}" but nothing is planned to show {" or ".join(owners)}')
    return bad

def final(d):
    bad, w = plan(d), []
    for word, a, b in d.get("words", []): w += [(t, a, b) for t in toks(word)]
    said = [x[0] for x in w]
    for p in d.get("pairs", []):
        say = toks(p["say"]); hits = find(said, say)
        if not hits: bad.append(f'"{p["say"]}" was not heard in the finished sound'); continue
        for i in hits:
            a, b = w[i][1], w[i + len(say) - 1][2]
            spans = sorted((s["from"], s["to"]) for s in d.get("shown", []) if s["what"] == p["show"])
            got, end = 0.0, a
            for x, y in spans:
                x, y = max(x, end), min(y, b)
                if y > x: got += y - x; end = y
            first = min((x for x, y in spans if y > a), default=1e9)
            if got < COVER * (b - a) - 1e-6 or first > a + LATE:
                other = sorted({s["what"] for s in d.get("shown", []) if s["what"] != p["show"] and s["from"] < b and s["to"] > a})
                bad.append(f'{a:.1f} s: voice says "{p["say"]}", {p["show"]} is up for {100*got/max(b-a,1e-6):.0f}% of it' + (f'; on screen: {", ".join(other)}' if other else ""))
    return bad

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[1] not in ("plan", "final"): sys.exit(__doc__)
    d = json.load(open(sys.argv[2], encoding="utf-8")); bad = {"plan": plan, "final": final}[sys.argv[1]](d)
    for w in warn(d): print("WARN: " + w)
    tmp = sys.argv[2] + ".tmp"                                    # the Studio reads the result from the same file
    json.dump({**d, "checked": sys.argv[1], "faults": bad}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, sys.argv[2])
    print("\n".join("STOP: " + b for b in bad) or "OK"); sys.exit(bool(bad))
