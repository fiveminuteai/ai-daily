import json

from conftest import FakeHttp, FakeResponse

from fma import stats

SITE = {"goatcounter": "fiveminuteai"}
GC = "https://fiveminuteai.goatcounter.com/api/v0/stats"
IG = "https://graph.instagram.com/v26.0"
ENV = {"GOATCOUNTER_TOKEN": "gc-secret", "INSTAGRAM_TOKEN": "ig-secret"}


def routes():
    return {
        f"{GC}/total?": FakeResponse(200, json_data={"total": 310, "stats": [
            {"day": "2026-10-30", "daily": 120}, {"day": "2026-10-31", "daily": 190}]}),
        f"{GC}/hits?": FakeResponse(200, json_data={"hits": [
            {"path": "/posts/a/", "title": "A", "count": 150, "event": False},
            {"path": "share-click", "title": "", "count": 9, "event": True}], "more": False}),
        f"{GC}/toprefs?": FakeResponse(200, json_data={"stats": [{"name": "instagram.com", "count": 40}, {"name": "", "count": 5}]}),
        f"{IG}/me?": FakeResponse(200, json_data={"user_id": "1", "username": "fiveminute_ai", "followers_count": 87, "media_count": 4}),
        f"{IG}/me/insights?": FakeResponse(200, json_data={"data": [
            {"name": "reach", "total_value": {"value": 640}}, {"name": "views", "total_value": {"value": 1200}}]}),
        f"{IG}/me/media?": FakeResponse(200, json_data={"data": [
            {"id": "m1", "caption": "Mistral opens weights\n#ai", "timestamp": "2026-10-31T03:00:00+0000",
             "permalink": "https://www.instagram.com/p/x/", "like_count": 21, "comments_count": 3, "media_type": "CAROUSEL_ALBUM"},
            {"id": "m2", "timestamp": "2026-10-30T03:00:00+0000", "media_type": "IMAGE"}]}),
        f"{IG}/m1/insights?": FakeResponse(200, json_data={"data": [
            {"name": "reach", "values": [{"value": 410}]}, {"name": "saved", "values": [{"value": 12}]}]}),
        # m2 insights: 404 -> the post is still listed, without insight numbers
    }


def test_collects_website_and_instagram():
    snap = stats.collect(FakeHttp(routes()), "2026-10-31", SITE, ENV)
    w, ig = snap["website"], snap["instagram"]
    assert w["status"] == "ok" and w["visitors_28d"] == 310 and w["visitors_day"] == 190
    assert w["daily"] == [{"day": "2026-10-30", "visitors": 120}, {"day": "2026-10-31", "visitors": 190}]
    assert w["top_paths"] == [{"path": "/posts/a/", "title": "A", "visitors": 150}]        # events left out
    assert w["top_refs"][1]["name"] == "(direct)"
    assert ig["status"] == "ok" and ig["followers"] == 87 and ig["username"] == "fiveminute_ai"
    assert ig["day"]["reach"] == 640 and ig["day"]["accounts_engaged"] is None
    p1, p2 = ig["posts"]
    assert p1["caption"] == "Mistral opens weights" and p1["reach"] == 410 and p1["saved"] == 12 and p1["views"] is None
    assert p2["reach"] is None and p2["likes"] is None


def test_missing_tokens_mean_off_not_error():
    snap = stats.collect(FakeHttp({}), "2026-10-31", SITE, {})
    assert snap["website"] == {"status": "off", "note": "set GOATCOUNTER_TOKEN"}
    assert snap["instagram"]["status"] == "off"
    assert stats.collect(FakeHttp({}), "2026-10-31", {}, ENV)["website"]["status"] == "off"


def test_errors_never_carry_urls_or_tokens():
    class Boom(FakeHttp):
        def get(self, url, **kw):
            raise ConnectionError(f"failed to reach {url}")          # what requests' messages look like

    r = routes()
    r[f"{IG}/me?"] = FakeResponse(400, json_data={"error": {"message": "token expired"}})
    snap = stats.collect(FakeHttp(r), "2026-10-31", SITE, ENV)
    assert snap["instagram"] == {"status": "error", "error": "HTTP 400"}
    snap = stats.collect(Boom({}), "2026-10-31", SITE, ENV)
    assert snap["website"] == {"status": "error", "error": "ConnectionError"}
    text = json.dumps(snap)
    assert "secret" not in text and "http" not in text


def test_account_insights_failure_keeps_profile_numbers():
    r = routes()
    r[f"{IG}/me/insights?"] = FakeResponse(403, json_data={})
    ig = stats.collect(FakeHttp(r), "2026-10-31", SITE, ENV)["instagram"]
    assert ig["status"] == "ok" and ig["followers"] == 87 and ig["day_error"] == "HTTP 403"


def test_snapshot_file(tmp_path):
    snap = stats.collect(FakeHttp({}), "2026-10-31", SITE, {})
    path = stats.write_snapshot(tmp_path, snap)
    assert path == tmp_path / "data/stats/2026-10-31.json"
    assert json.loads(path.read_text(encoding="utf-8"))["date"] == "2026-10-31"


def test_system_user_token_reads_through_facebook_graph():
    fb = "https://graph.facebook.com/v26.0"
    r = {k.replace(f"{IG}/me", f"{fb}/1784").replace(IG, fb): v for k, v in routes().items()}
    r[f"{fb}/1784/insights?"] = FakeResponse(403, json_data={"error": {"message": "needs permission", "code": 10}})
    ig = stats.collect(FakeHttp(r), "2026-10-31", {**SITE, "instagram_id": "1784"}, ENV)["instagram"]
    assert ig["status"] == "ok" and ig["username"] == "fiveminute_ai" and ig["posts"][0]["reach"] == 410
    assert ig["day_error"].startswith("HTTP 403 (Meta error 10")      # 2 Dec 2026: with Meta's reason


def test_reels_get_average_watch_time():
    r = routes()
    r[f"{IG}/me/media?"] = FakeResponse(200, json_data={"data": [{"id": "v1", "media_type": "VIDEO", "timestamp": "t"}]})
    calls = []

    class Http(FakeHttp):
        def get(self, url, **kw):
            calls.append(url)
            if url.startswith(f"{IG}/v1/insights?") and "ig_reels_avg_watch_time" in url:
                return FakeResponse(200, json_data={"data": [{"name": "ig_reels_avg_watch_time", "values": [{"value": 7400}]}]})
            return super().get(url, **kw)
    ig = stats.collect(Http(r), "2026-10-31", SITE, ENV)["instagram"]
    assert ig["posts"][0]["avg_watch_s"] == 7.4


def test_reading_is_counted_from_the_post_pages_events():
    from fma.stats import reads
    hits = [{"path": "/posts/2026-11-11-x/", "count": 40}, {"path": "/", "count": 90},
            {"path": "read-30s", "count": 22, "event": True}, {"path": "read-half", "count": 15, "event": True},
            {"path": "read-end", "count": 10, "event": True}]
    assert reads(hits) == {"post_views": 40, "read_30s": 22, "read_half": 15, "read_end": 10, "read_end_rate": 0.25}
    assert reads([])["read_end_rate"] is None


def test_metas_reason_is_kept_without_tokens_or_links():
    """2 Dec 2026: a week of failed posts said only "Meta error 200"; its own words say why."""
    from fma.instagram import meta_reason
    why = meta_reason({"code": 200, "error_subcode": 2207050, "message": "Permissions error: the token "
                       "EAAGm0PX4ZCpsBAKZB3xyzxyzxyzxyzxyz12 lost access, see https://developers.facebook.com/x?y=1"})
    assert why.startswith("subcode 2207050, Permissions error") and "EAAG" not in why and "http" not in why


def test_numbers_of_a_deleted_video_are_removed_everywhere(tmp_path, monkeypatch):
    """26 Dec 2026 terms review: our own numbers stay only while the video exists; a failed check deletes nothing."""
    import json
    from fma import stats, youtube
    d = tmp_path / "data" / "stats"
    d.mkdir(parents=True)
    for day in ("2026-11-01", "2026-12-25"):
        (d / f"{day}.json").write_text(json.dumps({"date": day, "youtube": {"status": "ok",
            "shorts": {"keepAAAAAAA": {"viewCount": 3}, "goneBBBBBBB": {"viewCount": 1}},
            "analytics": {"status": "ok", "per_short": {"goneBBBBBBB": {"views": 1}}}}}), encoding="utf-8")
    (d / "2026-10-01.json").write_text(json.dumps({"date": "2026-10-01", "youtube": {"status": "off"}}), encoding="utf-8")
    monkeypatch.setattr(youtube, "still_there", lambda http, ids, env=None: None)
    assert stats.prune_gone(None, tmp_path, {}) == []
    assert "goneBBBBBBB" in (d / "2026-11-01.json").read_text(encoding="utf-8")
    monkeypatch.setattr(youtube, "still_there", lambda http, ids, env=None: {"keepAAAAAAA"})
    assert stats.prune_gone(None, tmp_path, {}) == ["goneBBBBBBB"]
    for day in ("2026-11-01", "2026-12-25"):
        y = json.loads((d / f"{day}.json").read_text(encoding="utf-8"))["youtube"]
        assert list(y["shorts"]) == ["keepAAAAAAA"] and y["analytics"]["per_short"] == {}


def test_still_there_never_guesses_gone():
    from fma import youtube
    assert youtube.still_there(None, ["x"], env={}) is None
