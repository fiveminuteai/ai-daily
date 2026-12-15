import json

import pytest

from fma import social_queue as sq
from fma.social import share_texts

SITE = {"base_url": "https://fiveminuteai.net/", "name": "Five Minute AI"}
POST = {"date": "2026-10-31", "slug": "2026-10-31-acme", "headline": "Acme ships Nova‑2",
        "what_happened": ["Acme released Nova‑2 today[S1].", "It costs $5 a month[S2].", "Rivals cut prices[S3]."]}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "content/posts").mkdir(parents=True)
    (tmp_path / "content/posts/2026-10-31.json").write_text(json.dumps(POST), encoding="utf-8")
    return tmp_path


def test_queue_holds_one_pending_item_per_platform_from_share_texts():
    q = sq.build_queue(POST, SITE)
    texts = share_texts(POST, SITE)
    assert [i["platform"] for i in q["items"]] == ["instagram", "x", "linkedin"]
    for i in q["items"]:
        assert i["text"] == texts[i["platform"]] and i["id"] == f"2026-10-31-{i['platform']}"
    assert [i["status"] for i in q["items"]] == ["skipped", "pending", "pending"]   # carousel off since 1 Nov
    assert q["items"][0]["media"] == ["https://fiveminuteai.net/share/2026-10-31/instagram.png"]
    assert q["items"][1]["chars"] <= 280
    assert [i["posting"] for i in q["items"]] == ["api", "paid", "manual"]


def test_rebuild_keeps_decisions(root):
    path = sq.write_queue(root, "2026-10-31", SITE)
    q = json.loads(path.read_text(encoding="utf-8"))
    q["items"][2].update(status="skipped", edited_text="mine")
    path.write_text(json.dumps(q), encoding="utf-8")
    again = json.loads(sq.write_queue(root, "2026-10-31", SITE).read_text(encoding="utf-8"))
    assert again["items"][2]["status"] == "skipped" and again["items"][2]["edited_text"] == "mine"
    assert again["items"][0]["status"] == "skipped" and again["items"][1]["status"] == "pending"   # defaults kept


def test_plan_action_uses_edited_text_and_refuses_bad_input(root):
    sq.write_queue(root, "2026-10-31", SITE)
    plan = sq.plan_action(root, "2026-10-31-linkedin", "approve", "Edited words")
    assert plan["text"] == "Edited words" and "manual" in plan["would"]
    assert sq.plan_action(root, "2026-10-31-x", "skip")["would"].startswith("mark skipped")
    with pytest.raises(ValueError, match="over 280"):
        sq.plan_action(root, "2026-10-31-x", "approve", "x" * 300)
    for bad in (("2026-10-31-tiktok", "approve"), ("2026-10-31-x", "delete"), ("2026-11-01-x", "approve")):
        with pytest.raises(ValueError):
            sq.plan_action(root, *bad)


def test_cli_dry_run_changes_nothing(root, monkeypatch, capsys):
    monkeypatch.setattr(sq.config, "ROOT", root)
    monkeypatch.setattr(sq.config, "site_config", lambda: SITE)
    sq.write_queue(root, "2026-10-31", SITE)
    assert sq.main(["act", "2026-10-31-instagram", "--action", "approve", "--dry-run"]) == 0
    assert "DRY RUN, nothing posted" in capsys.readouterr().out
    assert json.loads(sq.queue_path(root, "2026-10-31").read_text(encoding="utf-8"))["items"][0]["status"] == "skipped"   # unchanged by a dry run


# ---------------------------------------------------------------- live actions (fake Instagram)

SHARE = "https://fiveminuteai.net/share/2026-10-31/"
GRAPH = "https://graph.facebook.com/v26.0"
LIVE_SITE = {**SITE, "instagram_id": "1784"}


class FakeGraph:
    """The share page plus Meta's Graph API, recording every request."""

    def __init__(self, slides=3, publish_status=200):
        self.calls, self.slides, self.publish_status, self.n = [], slides, publish_status, 0

    def get(self, url, params=None, **kw):
        from conftest import FakeResponse
        self.calls.append(("GET", url, params))
        if url == SHARE:
            imgs = "".join(f'<img src="/share/2026-10-31/carousel/{i:02d}.jpg">' for i in range(1, self.slides + 1))
            return FakeResponse(200, imgs + '<img src="/share/2026-10-30/carousel/09.jpg">')
        if url in (f"{GRAPH}/C1", f"{GRAPH}/R1"):
            return FakeResponse(200, json_data={"status_code": "FINISHED"})
        if url == f"{GRAPH}/M1":
            return FakeResponse(200, json_data={"permalink": "https://www.instagram.com/p/abc/"})
        return FakeResponse(404, b"")

    def post(self, url, data=None, **kw):
        from conftest import FakeResponse
        self.calls.append(("POST", url, data))
        if url.endswith("/media_publish"):
            if self.publish_status >= 400:
                return FakeResponse(self.publish_status, json_data={"error": {"message": "bad token abc", "code": 190}})
            return FakeResponse(200, json_data={"id": "M1"})
        self.n += 1
        kind = data.get("media_type")
        return FakeResponse(200, json_data={"id": {"CAROUSEL": "C1", "REELS": "R1"}.get(kind, f"S{self.n}")})

    def head(self, url, **kw):
        from conftest import FakeResponse
        self.calls.append(("HEAD", url, None))
        return FakeResponse(200 if "/reels/" in url else 404, b"")


def item(root, platform):
    q = json.loads(sq.queue_path(root, "2026-10-31").read_text(encoding="utf-8"))
    return next(i for i in q["items"] if i["platform"] == platform)


def test_approve_posts_the_carousel_and_records_the_link(root):
    sq.write_queue(root, "2026-10-31", LIVE_SITE)
    g = FakeGraph(slides=3)
    out = sq.act(root, "2026-10-31-instagram", "approve", "My caption #ai", LIVE_SITE, g, "SECRET-T0K")
    assert "posted to Instagram" in out and "3 slides" in out
    posts = [c for c in g.calls if c[0] == "POST"]
    assert [d.get("image_url") for _, _, d in posts[:3]] == [f"{SHARE}carousel/0{i}.jpg" for i in (1, 2, 3)]
    assert all(d["is_carousel_item"] == "true" for _, _, d in posts[:3])
    assert posts[3][2]["children"] == "S1,S2,S3" and posts[3][2]["caption"] == "My caption #ai"
    assert posts[4][1] == f"{GRAPH}/1784/media_publish" and posts[4][2]["creation_id"] == "C1"
    assert all("SECRET-T0K" not in url for _, url, _ in g.calls)                  # the token never goes in a URL here
    it = item(root, "instagram")
    assert it["status"] == "posted" and it["posted_url"] == "https://www.instagram.com/p/abc/" and it["media_id"] == "M1"
    assert it["edited_text"] == "My caption #ai"
    with pytest.raises(ValueError, match="already posted"):                 # no double post
        sq.act(root, "2026-10-31-instagram", "approve", None, LIVE_SITE, FakeGraph(), "SECRET-T0K")


def test_failed_post_is_recorded_without_the_token_or_metas_text(root):
    from fma.instagram import PublishError
    sq.write_queue(root, "2026-10-31", LIVE_SITE)
    with pytest.raises(PublishError):
        sq.act(root, "2026-10-31-instagram", "approve", None, LIVE_SITE, FakeGraph(publish_status=400), "SECRET-T0K")
    it = item(root, "instagram")
    assert it["status"] == "failed" and it["error"].startswith("publish: HTTP 400 (Meta error 190")
    assert "SECRET-T0K" not in json.dumps(it)      # 2 Dec 2026: Meta's reason is kept (scrubbed), never the token
    with pytest.raises(PublishError, match="no carousel slides"):
        sq.act(root, "2026-10-31-instagram", "approve", None, LIVE_SITE, FakeGraph(slides=0), "SECRET-T0K")


def test_skip_linkedin_and_x_never_touch_instagram(root):
    sq.write_queue(root, "2026-10-31", LIVE_SITE)
    g = FakeGraph()
    assert "skipped" in sq.act(root, "2026-10-31-instagram", "skip", None, LIVE_SITE, g, "SECRET-T0K")
    assert "by hand" in sq.act(root, "2026-10-31-linkedin", "approve", "Mine", LIVE_SITE, g, "SECRET-T0K")
    with pytest.raises(ValueError, match="not switched on"):
        sq.act(root, "2026-10-31-x", "approve", None, LIVE_SITE, g, "SECRET-T0K")
    assert g.calls == []
    assert item(root, "instagram")["status"] == "skipped" and item(root, "linkedin")["status"] == "approved"
    assert item(root, "x")["status"] == "pending"


def test_caption_and_slide_limits():
    from fma.instagram import PublishError, publish_carousel
    imgs = [f"{SHARE}carousel/0{i}.jpg" for i in (1, 2)]
    for bad_imgs, bad_cap, msg in ((imgs[:1], "ok", "2 to"), (imgs, "x" * 2201, "over"), (imgs, "#a " * 31, "hashtags"),
                                   ([u.replace(".jpg", ".png") for u in imgs], "ok", "JPEG")):
        with pytest.raises(PublishError, match=msg):
            publish_carousel(FakeGraph(), "1784", "SECRET-T0K", bad_imgs, bad_cap)


# ---------------------------------------------------------------- story Reels

CARD = {"hook": "Acme cut Nova-2 prices to $5 a month[S2].", "points": ["Rivals cut prices too[S3].", "It shipped today[S1]."],
        "take": "Check your plan[S2].", "take_kind": "do"}


@pytest.fixture
def reel_root(tmp_path):
    post = {**POST, "sections": [{"title": "Acme", "category": "products", "paragraphs": ["x[S1]"], "card": CARD},
                                 {"title": "No card", "category": "policy", "paragraphs": ["y[S2]"], "card": None}]}
    (tmp_path / "content/posts").mkdir(parents=True)
    (tmp_path / "content/posts/2026-10-31.json").write_text(json.dumps(post), encoding="utf-8")
    sq.write_queue(tmp_path, "2026-10-31", LIVE_SITE)
    return tmp_path


def test_queue_gets_one_reel_per_carded_story_with_a_post_time(reel_root):
    q = json.loads(sq.queue_path(reel_root, "2026-10-31").read_text(encoding="utf-8"))
    reels = [i for i in q["items"] if i["platform"] == "instagram_reel"]
    assert [r["id"] for r in reels] == ["2026-10-31-reel-1"]
    r = reels[0]
    assert r["media"] == ["https://fiveminuteai.net/share/2026-10-31/reels/01.mp4"]
    assert r["scheduled_at"] == "2026-10-31T03:30:00+00:00"                  # 09:00 India time
    assert r["text"].startswith("Acme cut Nova-2 prices to $5 a month.") and "Do this: Check your plan." in r["text"]
    assert "[S" not in r["text"] and "Every claim sourced at fiveminuteai.net" in r["text"]
    assert "Tell us in the comments" not in r["text"] and "link in bio" not in r["text"]   # one ask (15 Nov 2026)


def test_approved_reel_waits_for_its_time_then_due_posts_it(reel_root):
    from datetime import datetime, timezone
    early = datetime(2026, 10, 31, 2, 0, tzinfo=timezone.utc)
    g = FakeGraph()
    out = sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, g, "SECRET-T0K", now=early)
    assert "will post at" in out and g.calls == []                           # approved, nothing posted yet
    assert item(reel_root, "instagram_reel")["status"] == "approved"
    assert sq.due(reel_root, LIVE_SITE, g, "SECRET-T0K", now=early) == []    # not yet
    late = datetime(2026, 10, 31, 3, 31, tzinfo=timezone.utc)
    lines = sq.due(reel_root, LIVE_SITE, g, "SECRET-T0K", now=late)
    assert len(lines) == 1 and "posted to Instagram" in lines[0] and "(Reel)" in lines[0]
    reel_post = next(d for m, u, d in g.calls if m == "POST" and d.get("media_type") == "REELS")
    assert reel_post["video_url"].endswith("/reels/01.mp4") and reel_post["share_to_feed"] == "true"
    assert item(reel_root, "instagram_reel")["status"] == "posted"
    assert sq.due(reel_root, LIVE_SITE, g, "SECRET-T0K", now=late) == []     # never twice


def test_reel_whose_video_is_missing_fails_without_posting(reel_root):
    from datetime import datetime, timezone

    from fma.instagram import PublishError

    class NoVideo(FakeGraph):
        def head(self, url, **kw):
            from conftest import FakeResponse
            return FakeResponse(404, b"")
    g = NoVideo()
    with pytest.raises(PublishError, match="not on the site yet"):
        sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, g, "SECRET-T0K",
               now=datetime(2026, 10, 31, 4, 0, tzinfo=timezone.utc))
    assert not any(m == "POST" for m, _, _ in g.calls)
    # 11 Nov 2026: within two hours of its slot a missing video is the deploy still rendering: it waits, unspent
    it = item(reel_root, "instagram_reel")
    assert it["status"] == "approved" and not it.get("attempts") and "not on the site yet" in it["error"]
    with pytest.raises(PublishError):
        sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, g, "SECRET-T0K",
               now=datetime(2026, 10, 31, 6, 0, tzinfo=timezone.utc))
    assert item(reel_root, "instagram_reel")["status"] == "failed"      # after the wait it is a real failure


def test_reels_are_queued_approved_when_auto_posting_is_on(tmp_path):
    post = {**POST, "sections": [{"title": "Acme", "category": "products", "paragraphs": ["x[S1]"], "card": CARD}]}
    (tmp_path / "content/posts").mkdir(parents=True)
    (tmp_path / "content/posts/2026-10-31.json").write_text(json.dumps(post), encoding="utf-8")
    for auto, want in ((True, "approved"), (False, "pending")):
        q = sq.build_queue(post, {**LIVE_SITE, "auto_post_reels": auto})
        assert next(i for i in q["items"] if i["platform"] == "instagram_reel")["status"] == want


def test_a_failed_reel_is_tried_again_and_never_posted_twice(reel_root):
    from datetime import datetime, timezone

    late = datetime(2026, 10, 31, 6, 0, tzinfo=timezone.utc)        # past the two-hour wait for the render

    class Flaky(FakeGraph):
        """The video is missing on the first try; `posted` is what Instagram's recent-posts list shows."""
        def __init__(self, posted=()):
            super().__init__()
            self.posted, self.video = list(posted), False

        def head(self, url, **kw):
            from conftest import FakeResponse
            return FakeResponse(200 if self.video else 404, b"")

        def get(self, url, params=None, **kw):
            from conftest import FakeResponse
            if url == f"{GRAPH}/1784/media":
                self.calls.append(("GET", url, params))
                return FakeResponse(200, json_data={"data": [{"id": "OLD", "caption": "something else"}, *self.posted]})
            return super().get(url, params, **kw)

    g = Flaky()
    sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, g, "T", now=datetime(2026, 10, 31, 2, 0,
                                                                                         tzinfo=timezone.utc))
    assert "FAILED" in sq.due(reel_root, LIVE_SITE, g, "T", now=late)[0]
    assert item(reel_root, "instagram_reel")["attempts"] == 1
    g.video = True                                           # the deploy finished: the retry posts it
    assert "posted to Instagram" in sq.due(reel_root, LIVE_SITE, g, "T", now=late)[0]
    assert any(u == f"{GRAPH}/1784/media" for _, u, _ in g.calls)                    # looked first
    assert sum(1 for m, _, d in g.calls if m == "POST" and d.get("media_type") == "REELS") == 1

    # an error after Instagram had already published: the retry finds the post and records it, posting nothing
    reel = item(reel_root, "instagram_reel")
    path = sq.queue_path(reel_root, "2026-10-31")
    q = json.loads(path.read_text(encoding="utf-8"))
    next(i for i in q["items"] if i["id"] == reel["id"]).update(status="failed", attempts=1, posted_url=None)
    path.write_text(json.dumps(q), encoding="utf-8")
    g2 = Flaky(posted=[{"id": "LIVE", "caption": reel["text"], "permalink": "https://www.instagram.com/reel/x/"}])
    g2.video = True
    assert "found on Instagram" in sq.due(reel_root, LIVE_SITE, g2, "T", now=late)[0]
    assert not any(m == "POST" for m, _, _ in g2.calls)
    assert item(reel_root, "instagram_reel")["posted_url"] == "https://www.instagram.com/reel/x/"

    # and it gives up after MAX_ATTEMPTS failures
    q = json.loads(path.read_text(encoding="utf-8"))
    next(i for i in q["items"] if i["id"] == reel["id"]).update(status="failed", attempts=sq.MAX_ATTEMPTS)
    path.write_text(json.dumps(q), encoding="utf-8")
    assert sq.due(reel_root, LIVE_SITE, Flaky(), "T", now=late) == []


def test_the_clock_starts_each_event_on_time_and_hops_long_gaps():
    from datetime import datetime, timedelta, timezone

    from fma import clock
    ist = timezone(timedelta(hours=5, minutes=30))
    assert [datetime(2026, 11, 2, *map(int, t.split(":")), tzinfo=timezone.utc).astimezone(ist).strftime("%H:%M")
            for t, wf in clock.EVENTS if wf == "post-scheduled.yml"] == [*sq.REEL_SLOTS, clock.SWEEP]
    utc = lambda h, m=0: datetime(2026, 11, 2, h, m, tzinfo=timezone.utc)
    assert clock.plan(utc(0, 20)) == (3 * 3600 + 10 * 60 + 16, "post-scheduled.yml")     # 09:00 India time
    assert clock.plan(utc(3, 30, ) + timedelta(seconds=16))[1] == "post-scheduled.yml"   # the next slot, 13:00
    assert clock.plan(utc(7, 31)) == (int(clock.MAX_SLEEP.total_seconds()), "")        # 6 hours away: a hop first
    assert clock.plan(utc(13, 1)) == (29 * 60 + 16, "post-scheduled.yml")
    assert clock.plan(utc(13, 31)) == (3 * 3600 + 29 * 60 + 16, "post-scheduled.yml")   # 22:30: the late sweep
    assert clock.plan(utc(17, 1)) == (59 * 60 + 16, "collect-stats.yml")                 # 23:30: stats, learning
    assert clock.plan(utc(18, 1)) == (int(clock.MAX_SLEEP.total_seconds()), "")         # overnight: hops
    assert clock.plan(utc(23, 0))[1] == "daily.yml"
    for h in range(24):                                     # every plan fits in one job
        assert 0 <= clock.plan(utc(h, 7))[0] <= clock.MAX_SLEEP.total_seconds()


def test_a_reel_whose_record_was_lost_is_found_not_posted_again(reel_root):
    """11 Nov 2026 audit: a run that posted but lost its record (merge clash, timeout) leaves the item approved with
    no attempts; the next run must find the post on Instagram first."""
    from datetime import datetime, timezone

    class Posted(FakeGraph):
        def get(self, url, params=None, **kw):
            from conftest import FakeResponse
            if url == f"{GRAPH}/1784/media":
                cap = item(reel_root, "instagram_reel")["text"]
                return FakeResponse(200, json_data={"data": [{"id": "LIVE", "caption": cap, "permalink": "p"}]})
            return super().get(url, params, **kw)
    g = Posted()
    sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, g, "T",
           now=datetime(2026, 10, 31, 2, 0, tzinfo=timezone.utc))
    out = sq.due(reel_root, LIVE_SITE, g, "T", now=datetime(2026, 10, 31, 3, 31, tzinfo=timezone.utc))
    assert "found on Instagram" in out[0] and not any(m == "POST" for m, _, _ in g.calls)


def test_a_reel_waits_while_the_render_is_for_another_story_or_not_the_duo(reel_root):
    from datetime import datetime, timezone
    from conftest import FakeResponse

    class Rendered(FakeGraph):
        def __init__(self, manifest):
            super().__init__()
            self.manifest = manifest

        def get(self, url, params=None, **kw):
            if url.endswith("/share/2026-10-31/media.json"):
                return FakeResponse(200, json_data=self.manifest)
            return super().get(url, params, **kw)
    it = {"id": "2026-10-31-reel-1", "media": ["https://fiveminuteai.net/share/2026-10-31/reels/01.mp4"],
          "story": 0, "duo": True}
    ok = {"reels": [{"file": "reels/01.mp4", "story": 0, "duo": "doubt"}]}
    assert sq.media_problem(Rendered(ok), it, "https://fiveminuteai.net/") == ""
    other = {"reels": [{"file": "reels/01.mp4", "story": 2, "duo": "doubt"}]}
    assert "story 2" in sq.media_problem(Rendered(other), it, "https://fiveminuteai.net/")
    plain = {"reels": [{"file": "reels/01.mp4", "story": 0, "duo": None, "plain_because": "duo render failed"}]}
    assert "rendered plain" in sq.media_problem(Rendered(plain), it, "https://fiveminuteai.net/")
    assert sq.media_problem(FakeGraph(), it, "https://fiveminuteai.net/") == ""     # no manifest: no objection


def test_x_and_linkedin_can_be_marked_posted_by_hand_with_their_link(root):
    """11 Nov 2026 audit: X and LinkedIn items stayed pending forever; now Pavan records the post he made."""
    sq.write_queue(root, "2026-10-31", LIVE_SITE)
    with pytest.raises(ValueError, match="link"):
        sq.act(root, "2026-10-31-linkedin", "posted", "https://example.com/x", SITE, None, None)
    with pytest.raises(ValueError, match="API"):
        sq.act(root, "2026-10-31-instagram", "posted", "https://www.instagram.com/p/x/", SITE, None, None)
    out = sq.act(root, "2026-10-31-linkedin", "posted", "https://www.linkedin.com/feed/update/urn:li:activity:1/",
                 SITE, None, None)
    assert "posted by hand" in out
    it = item(root, "linkedin")
    assert it["status"] == "posted" and it["posted_url"].startswith("https://www.linkedin.com/")
    sq.act(root, "2026-10-31-x", "posted", "https://x.com/fiveminute_ai/status/1", SITE, None, None)
    assert item(root, "x")["status"] == "posted"


def test_an_instagram_outage_costs_no_try_and_the_reel_goes_out_when_it_ends(reel_root):
    """14 Dec 2026: Instagram answered "HTTP 500 (Meta error 1)" from 10:00 to about 11:10. The 10:00 Reel used its
    five tries in 13 minutes, was given up for good and never went out."""
    from datetime import datetime, timedelta
    from conftest import FakeResponse

    class Down(FakeGraph):
        down = True

        def get(self, url, params=None, **kw):
            if url == f"{GRAPH}/1784/media":          # the list of recent posts still answers: ours is not on it
                return FakeResponse(200, json_data={"data": []})
            return super().get(url, params, **kw)

        def post(self, url, data=None, **kw):
            if self.down:
                self.calls.append(("POST", url, data))
                return FakeResponse(500, json_data={"error": {"code": 1, "message": "An unknown error has occurred."}})
            return super().post(url, data=data, **kw)

    slot = datetime.fromisoformat(item(reel_root, "instagram_reel")["scheduled_at"])
    g = Down()
    sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, g, "T", now=slot - timedelta(hours=1))
    for k in range(sq.MAX_ATTEMPTS + 3):
        assert "FAILED" in sq.due(reel_root, LIVE_SITE, g, "T", now=slot + timedelta(minutes=4 * k + 1))[0]
    it = item(reel_root, "instagram_reel")
    assert it["status"] == "failed" and it["attempts"] == 0 and it["outages"] == sq.MAX_ATTEMPTS + 3
    # an outage is not a refusal of the AI label: the Reel is not tried again without it in the same breath
    assert all(d.get("is_ai_generated") == "true" for m, u, d in g.calls if m == "POST" and d.get("media_type") == "REELS")
    g.down = False
    assert "posted to Instagram" in sq.due(reel_root, LIVE_SITE, g, "T", now=slot + timedelta(hours=4))[0]
    assert item(reel_root, "instagram_reel")["status"] == "posted"


def test_an_outage_that_outlasts_the_day_is_given_up_and_a_refusal_still_counts(reel_root):
    from datetime import datetime, timedelta
    from fma.instagram import outage
    from conftest import FakeResponse

    class Down(FakeGraph):
        def post(self, url, data=None, **kw):
            return FakeResponse(500, json_data={"error": {"code": 1, "message": "x"}})

    slot = datetime.fromisoformat(item(reel_root, "instagram_reel")["scheduled_at"])
    sq.act(reel_root, "2026-10-31-reel-1", "approve", None, LIVE_SITE, Down(), "T", now=slot - timedelta(hours=1))
    late = slot + sq.WAIT_FOR_INSTAGRAM + timedelta(minutes=1)
    for _ in range(sq.MAX_ATTEMPTS):
        sq.due(reel_root, LIVE_SITE, Down(), "T", now=late)
    assert sq.due(reel_root, LIVE_SITE, Down(), "T", now=late) == []
    assert outage("reel: ReadTimeout") and outage("publish: HTTP 503") and outage("reel: HTTP 400 (Meta error 2: try later)")
    for real in ("reel: HTTP 400 (Meta error 200: blocked)", "reel: HTTP 403 (Meta error 10)", "caption is empty",
                 "Instagram could not prepare the media (ERROR)", "reel: HTTP 400 (Meta error 190: token)"):
        assert not outage(real), real
