"""The growth plan's system (8 Nov 2026): captions, Instagram extras, YouTube Shorts copy, the scoreboard."""
import json
from datetime import date

from fma import growth, instagram, social, social_queue, youtube

SITE = {"base_url": "https://fiveminuteai.net/"}


def section(title="OpenAI raises money", hook="OpenAI raised $11 billion[S1]."):
    return {"title": title, "card": {"hook": hook, "points": ["A point[S1]."], "ask": "Worth it?"}}


# ---- captions

def test_at_most_five_hashtags_naming_the_story_players():
    tags = social.reel_hashtags(section()).split()
    assert len(tags) <= 5 and tags[:2] == ["#ai", "#ainews"] and "#openai" in tags
    tags = social.reel_hashtags(section("Microsoft and Nvidia", "Nvidia and Microsoft and Google and Anthropic[S1].")).split()
    assert len(tags) == 5


def test_a_reel_caption_is_a_told_story_with_one_question():
    """9 Dec 2026: as the top AI pages write them."""
    cap = social.reel_caption(section(), SITE)
    assert "•" not in cap and "#" not in cap and "Send this" not in cap and cap.count("?") == 1 and "Worth it?" in cap
    assert "#openai" in social.reel_caption(section(), SITE, tags=True)                # YouTube keeps them
    bare = section()
    bare["card"]["ask"] = None
    from fma import audience
    assert any(c in social.reel_caption(bare, SITE) for c in audience.CTA_SEND)         # never without an ask


# ---- Instagram extras

class Resp:
    def __init__(self, code=200, body=None):
        self.status_code, self._body, self.content = code, body or {}, b"video"

    def json(self):
        return self._body


class IG:
    def __init__(self, refuse_extras=False):
        self.sent, self.refuse = [], refuse_extras

    def head(self, url):
        return Resp(404 if url.endswith(".jpg") else 200)

    def post(self, url, data=None, **kw):
        if url.endswith("/media"):
            self.sent.append(dict(data))
            if self.refuse and ("is_ai_generated" in data or "trial_params" in data):
                return Resp(400, {"error": {"code": 100}})
        return Resp(body={"id": "1"})

    def get(self, url, params=None, **kw):
        return Resp(body={"status_code": "FINISHED", "permalink": "https://www.instagram.com/reel/x/"})


def test_reels_carry_the_ai_label_and_an_optional_trial():
    ig = IG()
    instagram.publish_reel(ig, "ig", "t", "https://x.net/r/01.mp4", "Cap #ai", sleep=lambda s: None,
                           trial="SS_PERFORMANCE")
    assert ig.sent[0]["is_ai_generated"] == "true"
    assert json.loads(ig.sent[0]["trial_params"]) == {"graduation_strategy": "SS_PERFORMANCE"}


def test_a_refused_extra_never_costs_the_reel():
    ig = IG(refuse_extras=True)
    out = instagram.publish_reel(ig, "ig", "t", "https://x.net/r/01.mp4", "Cap #ai", sleep=lambda s: None)
    assert out["id"] == "1" and len(ig.sent) == 2 and "is_ai_generated" not in ig.sent[1]


def test_trial_reels_only_where_switched_on():
    assert social_queue.trial_for("2026-11-09-reel-4", {"trial_reels": "off", "trial_slots": [4]}) is None
    assert social_queue.trial_for("2026-11-09-reel-4", {"trial_reels": "ss_performance", "trial_slots": [4]}) == "SS_PERFORMANCE"
    assert social_queue.trial_for("2026-11-09-reel-1", {"trial_reels": "MANUAL", "trial_slots": [4]}) is None


# ---- YouTube Shorts

ENV = {"YOUTUBE_CLIENT_ID": "id", "YOUTUBE_CLIENT_SECRET": "sec", "YOUTUBE_REFRESH_TOKEN": "ref"}


class YT:
    def get(self, url, **kw):
        return Resp(200)

    def post(self, url, data=None, **kw):
        assert url == youtube.TOKEN_URL and data["grant_type"] == "refresh_token"
        return Resp(200, {"access_token": "acc"})


def test_short_titles_fit_and_are_plain_search_phrases():
    assert youtube.title_for("OpenAI raised $11 billion[S1].") == "OpenAI raised $11 billion"     # 22 Nov: no #Shorts
    assert len(youtube.title_for("word " * 40)) <= youtube.TITLE_MAX


def test_upload_short_and_retry_without_the_disclosure_field():
    calls = []

    def uploader(url, data=None, headers=None, timeout=None):
        calls.append(data)
        if len(calls) == 1:
            return Resp(400, {"error": {"errors": [{"reason": "invalidVideoMetadata"}]}})
        return Resp(200, {"id": "abc"})
    url = youtube.upload_short(YT(), "https://x.net/r/01.mp4", "Cap. Full story, every claim sourced: link in bio "
                               "(fiveminuteai.net)", "Hook[S1].", SITE, "2026-11-09", env=ENV, uploader=uploader)
    assert url == "https://www.youtube.com/shorts/abc"
    assert b"containsSyntheticMedia" in calls[0] and b"containsSyntheticMedia" not in calls[1]
    assert b"fiveminuteai.net" in calls[1] and b"link in bio" not in calls[1]


def test_youtube_stays_off_without_its_secrets(tmp_path, monkeypatch):
    for k in youtube.SECRETS:
        monkeypatch.delenv(k, raising=False)
    assert social_queue.mirror(tmp_path, "2026-11-09-reel-1", {"growth": {"youtube": True}}, YT()) == ""


# ---- the scoreboard

def test_scoreboard_finds_the_bottleneck(tmp_path):
    stats = tmp_path / "data" / "stats"
    stats.mkdir(parents=True)
    posts = [{"id": str(i), "type": "VIDEO", "timestamp": "2026-11-0%dT03:30:00+0000" % (8 - i % 3), "reach": 100,
              "likes": 1, "shares": 0, "saved": 0, "comments": 0, "avg_watch_s": 6.0 + i, "skip_rate": 40.0,
              "caption": f"Reel {i}"} for i in range(5)]
    (stats / "2026-11-01.json").write_text(json.dumps({"date": "2026-11-01", "instagram": {"followers": 1, "posts": []}}))
    (stats / "2026-11-08.json").write_text(json.dumps({"date": "2026-11-08", "instagram": {"followers": 4, "posts": posts}}))
    s = growth.write(tmp_path, date(2026, 11, 8))
    t = s["this_week"]
    assert t["reels"] == 5 and t["avg_watch_s"] == 8.0 and t["follows_per_week"] == 3
    gates = {g["metric"]: g["met"] for g in s["gates"]}
    assert gates["skip_rate"] is True and gates["avg_watch_s"] is False
    assert "Bottleneck: s watched on average" in (tmp_path / "data" / "growth" / "scoreboard.md").read_text()


# ---- the YouTube sign-in helper (9 Nov 2026)

def test_client_file_and_secrets_never_on_a_command_line(tmp_path):
    from fma import youtube_auth
    f = tmp_path / "client.json"
    f.write_text(json.dumps({"installed": {"client_id": "abc.apps.googleusercontent.com", "client_secret": "S3"}}))
    assert youtube_auth.client_from_file(f) == ("abc.apps.googleusercontent.com", "S3")
    calls = []

    class R:
        returncode, stderr = 0, ""

    youtube_auth.save_secret("YOUTUBE_REFRESH_TOKEN", "tok-value", run=lambda cmd, **kw: calls.append((cmd, kw)) or R())
    cmd, kw = calls[0]
    assert "tok-value" not in " ".join(cmd) and kw["input"] == "tok-value"


# ---- the daily carousel (9 Nov 2026)

def test_carousel_time_joins_the_clock_only_when_valid():
    from fma import clock
    s = clock.schedule({"daily": "05:45", "reels": ["09:00", "13:00"], "carousel": "11:00"})
    assert s["carousel"] == "11:00" and ("05:30", "post-scheduled.yml") in clock.events(s)
    assert "carousel" not in clock.schedule({"carousel": "06:00"})          # too soon after the daily run
    assert "carousel" not in clock.schedule({"reels": ["09:00", "13:00"], "carousel": "13:00"})


def test_charts_compare_one_measure_and_private_stories_get_no_quote_slide():
    from fma.carousel import one_measure, plan
    mixed = {"bars": [{"label": "Propaganda Before"}, {"label": "Propaganda After"}, {"label": "Fact Score Before"},
                      {"label": "Fact Score After"}]}
    assert not one_measure(mixed)
    assert one_measure({"bars": [{"label": "OpenAI"}, {"label": "Anthropic"}]})
    post = {"chart": None, "quote": {"text": "I owe my family an apology", "speaker": "CEO", "source": "S1"},
            "sections": [{"title": "CEO admits affair", "paragraphs": ["He admitted an affair[S1]."]}]}
    assert plan(post)[0]["kind"] != "quote"


# ---- 9 Nov 2026: a Short uploaded twice after a lost record

def test_journal_replays_onto_a_fresh_queue(tmp_path):
    from fma.social_queue import JOURNAL, _save_item, replay
    q = tmp_path / "data" / "social"
    q.mkdir(parents=True)
    fresh = {"items": [{"id": "2026-11-09-reel-1", "status": "posted"}, {"id": "2026-11-09-reel-2", "status": "approved"}]}
    (q / "2026-11-09.json").write_text(json.dumps(fresh))
    _save_item(tmp_path, "2026-11-09-reel-1", youtube_url="https://www.youtube.com/shorts/abc")
    # someone else's push wins the merge: the queue file goes back to what main has
    (q / "2026-11-09.json").write_text(json.dumps(fresh))
    assert replay(tmp_path, tmp_path / JOURNAL) == 1
    items = json.loads((q / "2026-11-09.json").read_text())["items"]
    assert items[0]["youtube_url"] == "https://www.youtube.com/shorts/abc" and items[1]["status"] == "approved"


def test_a_reel_gone_from_the_site_is_not_retried_and_never_fails_the_run(tmp_path, monkeypatch):
    from fma import social_queue, youtube
    q = tmp_path / "data" / "social"
    q.mkdir(parents=True)
    (q / "2026-11-08.json").write_text(json.dumps({"items": [{"id": "2026-11-08-reel-1", "status": "posted",
        "media": ["https://x.net/r/01.mp4"], "text": "t", "hook": "h"}]}))
    monkeypatch.setattr(youtube, "configured", lambda env=None: True)

    def gone(*a, **k):
        raise youtube.YouTubeError("video download: HTTP 404")
    monkeypatch.setattr(youtube, "upload_short", gone)
    note = social_queue.mirror(tmp_path, "2026-11-08-reel-1", {"growth": {"youtube": True}}, None)
    assert "FAILED" not in note and "given up" in note
    item = json.loads((q / "2026-11-08.json").read_text())["items"][0]
    assert item["youtube_tries"] == social_queue.MAX_ATTEMPTS


def test_an_upload_lost_mid_send_is_never_retried_on_its_own():
    """11 Nov 2026 audit: a dropped connection after the file was sent may already have made a Short, and the
    upload-only token can't look; retrying is how 9 Nov got a duplicate."""
    import pytest as _p

    def uploader(url, data=None, headers=None, timeout=None):
        raise ConnectionResetError("reset")
    with _p.raises(youtube.YouTubeError, match="outcome unknown"):
        youtube.upload_short(YT(), "https://x.net/r/01.mp4", "Cap.", "Hook[S1].", SITE, "2026-11-09", env=ENV,
                             uploader=uploader)


def test_the_youtube_description_gets_a_clickable_link_from_the_new_caption():
    from fma import youtube
    d = youtube.description_for(social.reel_caption(section(), SITE), {"base_url": "https://fiveminuteai.net/"}, "2026-11-16")
    assert "Every claim checked against its source: fiveminuteai.net" in d


def test_youtube_gets_a_short_description_and_only_the_days_first_two_reels():
    """22 Nov 2026: most Shorts had no views; YouTube names templated, mass-produced news readings as inauthentic."""
    from fma import youtube
    cap = ("Nvidia halted H200 sales in China[S1].\n\n• Board members blamed a pattern of lying.\n\n"
           "Send this to a friend in tech.\n\nEvery claim sourced at fiveminuteai.net\n\n#ai #ainews #nvidia")
    d = youtube.description_for(cap, {"base_url": "https://fiveminuteai.net/"}, "2026-11-22")
    assert d.startswith("Nvidia halted H200 sales in China.\nBoard members blamed")
    assert "Send this" not in d and "fiveminuteai.net" in d and d.endswith("#ai #ainews #nvidia #shorts")
    assert [youtube.wanted(f"2026-11-22-reel-{k}", {}) for k in (1, 2, 3, 4)] == [True, True, False, False]
    assert youtube.wanted("2026-11-22-reel-3", {"youtube_slots": [3]})


def test_a_reel_whose_instagram_post_failed_still_goes_to_youtube_once(tmp_path, monkeypatch):
    """2 Dec 2026: Meta blocked our API access from 24 Nov and YouTube went quiet too: Shorts only followed a
    successful Instagram post."""
    from datetime import datetime, timezone
    from fma import social_queue, youtube
    q = tmp_path / "data" / "social"
    q.mkdir(parents=True)
    (q / "2026-12-01.json").write_text(json.dumps({"items": [{"id": "2026-12-01-reel-1", "platform": "instagram_reel",
        "status": "failed", "attempts": 99, "error": "recent posts: HTTP 400 (Meta error 200)",
        "scheduled_at": "2026-12-01T03:30:00+00:00", "media": ["https://x.net/r/01.mp4"], "text": "t", "hook": "h"}]}))
    monkeypatch.setattr(youtube, "configured", lambda env=None: True)
    ups = []
    monkeypatch.setattr(youtube, "upload_short", lambda *a, **k: ups.append(a) or "https://www.youtube.com/shorts/abcdefghijk")
    monkeypatch.setattr(youtube, "extras", lambda *a, **k: "")
    now = datetime(2026, 12, 1, 4, 0, tzinfo=timezone.utc)
    out = social_queue.due(tmp_path, {"growth": {"youtube": True}, "instagram_id": "1"}, None, "T", now=now)
    assert any("Instagram failed" in ln and "YouTube Short" in ln for ln in out)
    social_queue.due(tmp_path, {"growth": {"youtube": True}, "instagram_id": "1"}, None, "T", now=now)
    assert len(ups) == 1                                                          # once


def test_a_failed_playlist_add_is_tried_again_later_without_a_second_comment(tmp_path, monkeypatch):
    """2 Dec 2026: 23 Nov's playlist adds failed with 409 SERVICE_UNAVAILABLE while the new Shorts processed."""
    from fma import social_queue, youtube
    q = tmp_path / "data" / "social"
    q.mkdir(parents=True)
    (q / "2026-11-23.json").write_text(json.dumps({"items": [{"id": "2026-11-23-reel-1", "status": "posted",
        "media": ["https://x.net/r/01.mp4"], "text": "t", "hook": "h"}]}))
    monkeypatch.setattr(youtube, "configured", lambda env=None: True)
    monkeypatch.setattr(youtube, "upload_short", lambda *a, **k: "https://www.youtube.com/shorts/abcdefghijk")
    seen = []

    def extras(http, url, topic, question, env=None):
        seen.append(question)
        return "; playlist failed: 409" if len(seen) == 1 else "; in playlist AI news"
    monkeypatch.setattr(youtube, "extras", extras)
    site = {"growth": {"youtube": True}}
    social_queue.mirror(tmp_path, "2026-11-23-reel-1", site, None)
    assert "in playlist" in social_queue.mirror(tmp_path, "2026-11-23-reel-1", site, None)
    assert social_queue.mirror(tmp_path, "2026-11-23-reel-1", site, None) == ""          # done: left alone
    assert seen[1] == ""                                                                  # no second comment
    item = json.loads((q / "2026-11-23.json").read_text())["items"][0]
    assert item["youtube_playlist"] is True and item["playlist_tries"] == 1


def test_a_reel_failing_on_instagram_goes_to_youtube_in_the_same_run(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    from fma import instagram, social_queue, youtube
    q = tmp_path / "data" / "social"
    q.mkdir(parents=True)
    (q / "2026-12-02.json").write_text(json.dumps({"items": [{"id": "2026-12-02-reel-1", "platform": "instagram_reel",
        "status": "approved", "scheduled_at": "2026-12-02T03:30:00+00:00", "media": ["https://x.net/r/01.mp4"],
        "text": "t", "hook": "h"}]}))
    monkeypatch.setattr(youtube, "configured", lambda env=None: True)
    monkeypatch.setattr(youtube, "upload_short", lambda *a, **k: "https://www.youtube.com/shorts/abcdefghijk")
    monkeypatch.setattr(youtube, "extras", lambda *a, **k: "")

    def blocked(*a, **k):
        raise instagram.PublishError("publish: HTTP 400 (Meta error 200: subcode 5258005, API access blocked.)")
    monkeypatch.setattr(instagram, "find_posted", blocked)
    monkeypatch.setattr(instagram, "publish_reel", blocked)
    monkeypatch.setattr(social_queue, "media_problem", lambda *a, **k: "")
    out = social_queue.due(tmp_path, {"growth": {"youtube": True}, "instagram_id": "1", "base_url": "https://x.net/"},
                           None, "T", now=datetime(2026, 12, 2, 3, 35, tzinfo=timezone.utc))
    assert any("FAILED" in ln for ln in out) and any("Instagram failed" in ln and "YouTube Short" in ln for ln in out)
