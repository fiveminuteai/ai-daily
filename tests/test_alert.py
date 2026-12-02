"""Alerts when the day is broken (fma/alert.py, 2 Dec 2026)."""
import sys
from pathlib import Path

from fma import alert

sys.path.insert(0, str(Path(__file__).parent / "support"))
from tgcheck import problems  # noqa: E402  (tg-readability's house-style checker, copied in)

ITEMS = [{"level": "FAIL", "area": "queue", "msg": f"2026-12-01-reel-{k}: failed: recent posts: HTTP 400 "
          "(Meta error 200: subcode 5258005, API access blocked.)"} for k in (1, 2, 3)] + \
        [{"level": "WARN", "area": "media", "msg": "reels/03.mp4: Spark alone"},
         {"level": "FAIL", "area": "pages", "msg": "home page HTTP 500"}]


class R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body if body is not None else {}

    def json(self):
        return self._b


class GH:
    def __init__(self, open_issues=()):
        self.calls, self.open = [], list(open_issues)

    def get(self, url, **kw):
        self.calls.append(("GET", url, kw))
        return R(200, self.open)

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        return R(201 if "github" in url else 200, {"number": 7})

    def patch(self, url, **kw):
        self.calls.append(("PATCH", url, kw))
        return R(200)


ENV = {"GITHUB_TOKEN": "g", "GITHUB_REPOSITORY": "o/r", "TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "c"}


def test_the_same_problem_on_several_posts_is_said_once_with_what_to_do():
    lines = alert.grouped(ITEMS)
    assert lines[0].startswith("3 posts: recent posts: HTTP 400") and lines[1] == "pages: home page HTTP 500"
    assert "developers.facebook.com" in alert.advice(lines)[0]


def test_the_telegram_message_follows_the_house_style():
    text = alert.telegram_text("2026-12-01", alert.grouped(ITEMS))
    assert text.startswith("🔴") and problems(text) == []


def test_a_failing_day_opens_one_issue_and_messages_telegram_then_a_healthy_day_closes_it():
    gh = GH()
    out = alert.notify(gh, {"status": "fail", "items": ITEMS}, "2026-12-01", ENV)
    assert out[0].startswith("issue opened") and out[1] == "telegram sent"
    made = next(c for c in gh.calls if c[0] == "POST" and c[1].endswith("/issues"))
    assert made[2]["json"]["title"] == alert.TITLE and "subcode 5258005" in made[2]["json"]["body"]
    again = GH(open_issues=[{"title": alert.TITLE, "number": 7}])
    assert alert.notify(again, {"status": "fail", "items": ITEMS}, "2026-12-02", ENV)[0] == "issue #7 updated"
    healed = GH(open_issues=[{"title": alert.TITLE, "number": 7}])
    assert alert.notify(healed, {"status": "ok", "items": []}, "2026-12-03", ENV) == ["issue #7 closed"]
    assert any(c[0] == "PATCH" and c[2]["json"] == {"state": "closed"} for c in healed.calls)


def test_without_its_settings_nothing_is_sent_and_nothing_breaks():
    assert alert.notify(GH(), {"status": "fail", "items": ITEMS}, "2026-12-01", {}) == [
        "issue off (not on GitHub Actions)", "telegram off (no TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)"]

    class Down(GH):
        def get(self, url, **kw):
            raise ConnectionError(url)
        post = get
    out = alert.notify(Down(), {"status": "fail", "items": ITEMS}, "2026-12-01", ENV)
    assert out == ["issue failed (ConnectionError)", "telegram failed (ConnectionError)"]
