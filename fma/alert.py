"""Tell Pavan when the day is broken (2 Dec 2026).

From 24 Nov to 1 Dec Meta blocked our Instagram API access and nothing posted. The health check failed 24 times in
a row, but a red workflow only sends GitHub's email, and nobody saw it ("I don't want my system to fail me in my
absence"). Now a failing health check reaches him two ways, both from GitHub's servers, so a laptop that is off
doesn't matter:
- a GitHub issue "Five Minute AI needs you" (opened once, commented on while the problem lasts, closed when the day is
  healthy again): the GitHub app and email notify on it; no setup;
- a Telegram message in the bots' house style, once TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are repository secrets.
Known Meta errors are explained in plain words with the one thing to do. Nothing here ever fails the health run."""
from __future__ import annotations

import html
import json
import logging
import os
import re

log = logging.getLogger(__name__)
TITLE = "Five Minute AI needs you"
# Meta's error subcodes we have met, in plain words, with the one thing to do
KNOWN = {
    "5258005": "Meta has blocked our app's access to the Instagram API, so nothing can post. Open "
               "developers.facebook.com → My Apps → the Five Minute AI app, and clear the alert on its dashboard "
               "(usually a Data Use Checkup, a verification or a policy notice).",
    "Meta error 190": "The Instagram sign-in has expired. Make a new long-lived token and update the INSTAGRAM_TOKEN "
                      "repository secret.",
}


def grouped(items: list[dict]) -> list[str]:
    """The failing findings, the same problem on several posts said once: "5 posts: <problem>"."""
    seen: dict[str, list[str]] = {}
    for i in items:
        if i.get("level") != "FAIL":
            continue
        m = re.match(r"(\S+): failed: (.+)", i["msg"])
        key, who = (m.group(2), m.group(1)) if m else (f"{i['area']}: {i['msg']}", "")
        seen.setdefault(key, []).append(who)
    return [f"{len(w)} posts: {k}" if len(w) > 1 and all(w) else k for k, w in seen.items()]


def advice(lines: list[str]) -> list[str]:
    return list(dict.fromkeys(why for key, why in KNOWN.items() for ln in lines if key in ln))


def telegram_text(date: str, lines: list[str]) -> str:
    """House style: verdict first with one dot, the problems, then what to do, one short hint last."""
    out = [f"🔴 <b>Five Minute AI is failing ({html.escape(date)})</b>", "",
           "⚠️ <b>WHAT IS BROKEN</b>"] + [f"• {html.escape(x[:180])}" for x in lines[:6]]
    todo = advice(lines)
    if todo:
        out += ["", "🛠 <b>WHAT TO DO</b>"] + [f"• {html.escape(x)}" for x in todo]
    out += ["", "<i>Fix it and the next health check (3 a day) turns green on its own.</i>"]
    return "\n".join(out)


def send_telegram(http, text: str, env: dict | None = None) -> str:
    env = os.environ if env is None else env
    token, chat = env.get("TELEGRAM_BOT_TOKEN"), env.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return "telegram off (no TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)"
    try:
        r = http.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30,
                      data={"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "true"})
        return "telegram sent" if r.status_code == 200 else f"telegram refused (HTTP {r.status_code})"
    except Exception as exc:  # noqa: BLE001 - the message would carry the token in its URL
        return f"telegram failed ({type(exc).__name__})"


def issue_body(date: str, lines: list[str]) -> str:
    todo = advice(lines)
    return (f"**Health check {date}: failing.**\n\n" + "\n".join(f"- {x}" for x in lines)
            + ("\n\n**What to do**\n\n" + "\n".join(f"- {x}" for x in todo) if todo else "")
            + "\n\nThis issue closes itself when a health check passes.")


def github_issue(http, failed: bool, date: str, lines: list[str], env: dict | None = None) -> str:
    """Open (or comment on) the "needs you" issue while failing; close it when healthy."""
    env = os.environ if env is None else env
    token, repo = env.get("GITHUB_TOKEN"), env.get("GITHUB_REPOSITORY")
    if not token or not repo:
        return "issue off (not on GitHub Actions)"
    api, h = f"https://api.github.com/repos/{repo}", {"Authorization": f"Bearer {token}",
                                                         "Accept": "application/vnd.github+json"}
    try:
        r = http.get(f"{api}/issues", headers=h, params={"state": "open", "labels": "health", "per_page": 20}, timeout=30)
        mine = next((i for i in (r.json() if r.status_code == 200 else []) if i.get("title") == TITLE), None)
        if failed and mine:
            http.post(f"{api}/issues/{mine['number']}/comments", headers=h, json={"body": issue_body(date, lines)}, timeout=30)
            return f"issue #{mine['number']} updated"
        if failed:
            r = http.post(f"{api}/issues", headers=h, timeout=30,
                          json={"title": TITLE, "body": issue_body(date, lines), "labels": ["health"]})
            return f"issue opened (HTTP {r.status_code})"
        if mine:
            http.post(f"{api}/issues/{mine['number']}/comments", headers=h, timeout=30,
                      json={"body": f"Health check {date} passed: closing."})
            http.patch(f"{api}/issues/{mine['number']}", headers=h, json={"state": "closed"}, timeout=30)
            return f"issue #{mine['number']} closed"
        return "no issue needed"
    except Exception as exc:  # noqa: BLE001
        return f"issue failed ({type(exc).__name__})"


def notify(http, report: dict, date: str, env: dict | None = None) -> list[str]:
    """Called by the health check after every run. Returns what it did, for the log."""
    failed = report.get("status") == "fail"
    lines = grouped(report.get("items", [])) if failed else []
    out = [github_issue(http, failed, date, lines, env)]
    if failed:
        out.append(send_telegram(http, telegram_text(date, lines), env))
    log.info("alerts: %s", json.dumps(out))
    return out
