"""tgcheck: one file that says whether a Telegram message follows Pavan's house style, before it is sent.

Copy this file into a project (or import it from here) and call it in a test on every message the project builds:

    from tgcheck import assert_clean
    def test_brief_is_readable():
        assert_clean(build_brief(sample_state))          # fails with the list of what is wrong

The rules (27 Oct 2026, the standard for every bot message in every app):
  1. The verdict comes first: one of the four status dots in the first two lines
     (🟢 good · 🟡 watch / one step away · 🔴 failing or losing · ⚪ nothing yet; ⚠️ also counts).
  2. Anything that compares is a monospace <pre> table no wider than 32 cells (a status dot draws 2 cells wide).
  3. Telegram HTML limited to b / i / pre / code, tags balanced, every value escaped (& < >).
  4. The message fits one Telegram message (4096 characters).
  5. No raw program values leak into the words (None, nan, Python lists/dicts, tracebacks).

problems(text) -> list of rule breaks ([] = clean).  warnings(text) -> softer advice that never fails a test.
mode="html" (default) for parse_mode=HTML; mode="plain" for messages sent with no parse mode (workflow curl
alerts): rules 1, 4, 5 apply and any HTML tag in the text is a problem because the phone would show it literally.
verdict=False skips rule 1 for the rare message that teaches rather than reports (say why where you call it).

Stdlib only, Python 3.8+. JavaScript twin: tgcheck.mjs (same rules, same names). Command line:
    python tgcheck.py message.html        python tgcheck.py --mode plain -   (reads stdin)   exit code 1 = problems
"""
from __future__ import annotations

import html
import json
import re
import sys

__version__ = "1.0.0"
WIDTH = 32
LIMIT = 4096
GOOD, WARN, BAD, NONE = "🟢", "🟡", "🔴", "⚪"
DOTS = (GOOD, WARN, BAD, NONE)
VERDICT_MARKS = DOTS + ("⚠️", "⚠")
ALLOWED_TAGS = ("b", "i", "pre", "code")
TAG = re.compile(r"<(/?)([a-zA-Z][\w-]*)([^<>]*)>")
ENTITY_OK = re.compile(r"&(?!(amp|lt|gt|quot|#\d+|#x[0-9a-fA-F]+);)")
LEAKS = [(re.compile(r"\bnan\b|\bNaN\b"), "nan"), (re.compile(r"\[['\"]|\{['\"]"), "a Python list or dict"),
         (re.compile(r"Traceback \(most recent"), "a traceback"), (re.compile(r"\bundefined\b|\[object Object\]"), "a JavaScript value"),
         (re.compile(r"(?<=[\w:)%] )None\b(?! of| yet| so far)"), "None")]


def cells(line: str) -> int:
    """Phone cells a monospace line takes: each status dot draws two."""
    return len(line) + sum(line.count(d) for d in DOTS)


def pre_lines(text: str) -> list:
    """The lines inside every <pre> block, unescaped."""
    return [html.unescape(l) for b in re.findall(r"<pre>(.*?)</pre>", text, re.S) for l in b.split("\n")]


def problems(text, mode: str = "html", verdict: bool = True) -> list:
    """Everything in `text` that breaks the house style; [] when it is clean."""
    if not isinstance(text, str) or not text.strip():
        return ["empty message"]
    if mode not in ("html", "plain"):
        return [f"unknown mode {mode!r}: send with parse_mode=HTML (mode 'html') or no parse mode (mode 'plain')"]
    out = []
    top = [l for l in text.split("\n") if l.strip()][:2]
    if top[0].lstrip().startswith("<pre>"):
        out.append("starts with a table: the first line must be the verdict or a header in plain words")
    elif verdict and not any(m in l for l in top for m in VERDICT_MARKS):
        out.append("no verdict: put one status dot (🟢 🟡 🔴 ⚪) in the first two lines")
    if len(text) > LIMIT:
        out.append(f"{len(text)} characters: over Telegram's {LIMIT} limit for one message")
    if mode == "plain":
        if TAG.search(text):
            out.append(f"HTML tag in a plain-text message (the phone shows it literally): {TAG.search(text).group(0)}")
        bare = text
    else:
        stack = []
        for m in TAG.finditer(text):
            name = m.group(2).lower()
            if name not in ALLOWED_TAGS or m.group(3).strip():
                if not m.group(1):                               # once per tag, at its opening
                    out.append(f"tag not allowed (only b, i, pre, code, no attributes): {m.group(0)}")
                continue
            if m.group(1):
                if not stack or stack[-1] != name:
                    out.append(f"unbalanced </{name}>")
                else:
                    stack.pop()
            else:
                stack.append(name)
        if stack:
            out.append(f"unclosed <{stack[-1]}>")
        bare = TAG.sub("", text)
        if ENTITY_OK.search(bare) or "<" in bare or ">" in bare:
            out.append("unescaped & < or > in the text (escape every value)")
        for line in pre_lines(text):
            if cells(line) > WIDTH:
                out.append(f"table line {cells(line)} cells wide (max {WIDTH}): {json.dumps(line, ensure_ascii=False)}")
    shown = html.unescape(bare) if mode == "html" else bare
    for rx, what in LEAKS:
        m = rx.search(shown)
        if m:
            out.append(f"raw program value in the words ({what}): …{shown[max(0, m.start() - 20): m.end() + 10].strip()}…")
    return out


def warnings(text, mode: str = "html") -> list:
    """Softer advice: worth a look, never a test failure."""
    out = []
    if not isinstance(text, str) or not text.strip():
        return out
    lines = text.split("\n")
    if mode == "html":
        outside = re.sub(r"<pre>.*?</pre>", "", text, flags=re.S)
        last = next((l for l in reversed(lines) if l.strip()), "")
        if "<i>" not in last:
            out.append("no italic hint on the last line (one short <i>…</i> line closes a message)")
        chop = next((l for l in pre_lines(text) if cells(l) == WIDTH and not any(c.isdigit() for c in l) and l.split()[-1].isalpha() and len(l.split()[-1]) <= 2), None)
        if chop:
            out.append(f"a table line is exactly {WIDTH} wide and ends on a letter; was a name chopped without an ellipsis? {chop!r}")
        if re.search(r"[┌┐└┘│├┤]", text):
            out.append("framed box characters (┌ │ └): house tables have no frames")
        for l in outside.split("\n"):
            if l.count(" · ") >= 5 or l.count(" | ") >= 3:
                out.append(f"a run-on line with many separators; a table or separate lines read faster: {TAG.sub('', l)[:50]}…")
                break
    if re.search(r"\s\w{1,2}…", TAG.sub("", text)):
        out.append("a word is cut after one or two letters before '…'; cut at a word boundary")
    if len([l for l in lines if l.strip()]) > 45:
        out.append(f"{len([l for l in lines if l.strip()])} lines: long for one glance; can part of it move behind a command?")
    if re.search(r"\b20\d\d-\d\d-\d\d\b", TAG.sub("", text)):
        out.append("an ISO date (2026-11-12) in the words; '12 Nov' reads faster")
    if re.search(r"https?://\S{60,}", text):
        out.append("a long raw URL; keep links short or put them last")
    return out


def assert_clean(text, mode: str = "html", verdict: bool = True) -> None:
    """For tests: raises AssertionError listing every problem, with the message underneath."""
    p = problems(text, mode=mode, verdict=verdict)
    if p:
        raise AssertionError("Telegram house style:\n  - " + "\n  - ".join(p) + "\n--- message ---\n" + str(text))


def _main(argv) -> int:
    mode, verdict, paths = "html", True, []
    it = iter(argv)
    for a in it:
        if a == "--mode":
            mode = next(it, "html")
        elif a == "--no-verdict":
            verdict = False
        else:
            paths.append(a)
    text = sys.stdin.read() if (not paths or paths[0] == "-") else open(paths[0], encoding="utf-8").read()
    p, w = problems(text, mode=mode, verdict=verdict), warnings(text, mode=mode)
    out = [f"PROBLEM: {x}" for x in p] + [f"advice:  {x}" for x in w] or ["clean"]
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 1 if p else 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
