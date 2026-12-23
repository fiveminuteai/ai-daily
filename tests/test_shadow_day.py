"""The laptop's shadow day (scripts/shadow_day.py, 22 Dec 2026): it must never post, never write, never be indexed."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("shadow_day", Path(__file__).resolve().parent.parent / "scripts" / "shadow_day.py")
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)


def test_no_posting_or_writing_key_reaches_the_job():
    env = sd.job_env({"GEMINI_API_KEY": "g", "GROQ_API_KEY": "q", "INSTAGRAM_TOKEN": "i", "YOUTUBE_REFRESH_TOKEN": "y",
                      "GOATCOUNTER_TOKEN": "c", "PATH": "p", "TRADEDESK_TG_TOKEN": "t", "HF_TOKEN": "h", "SOME_API_KEY": "k",
                      "DB_PASSWORD": "x", "FMA_KOKORO_DIR": "d"})
    assert set(env) == {"PATH", "FMA_KOKORO_DIR", "PYTHONIOENCODING"}


def test_the_copy_has_no_analytics_and_is_never_indexed(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "index.html").write_text('<html><head>\n<title>x</title>\n  <script data-goatcounter="https://fiveminuteai.goatcounter.com/count" '
                                         'async src="https://gc.zgo.at/count.js"></script></head></html>', encoding="utf-8")
    (tmp_path / "a" / "index.html").write_text('<html><head><meta name="robots" content="noindex"></head></html>', encoding="utf-8")
    (tmp_path / "CNAME").write_text("fiveminuteai.net")
    assert sd.make_shadow(tmp_path) == 2
    top = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "goatcounter" not in top and '<meta name="robots" content="noindex, nofollow">' in top
    assert (tmp_path / "a" / "index.html").read_text(encoding="utf-8").count("robots") == 1
    assert "X-Robots-Tag: noindex" in (tmp_path / "_headers").read_text()
    assert not (tmp_path / "CNAME").exists()                     # the copy must never claim the real domain


def test_seven_days_of_videos_are_kept_and_older_ones_dropped(tmp_path):
    out, media = tmp_path / "public", tmp_path / "media"
    for d in ("2026-12-14", "2026-12-16", "2026-12-21"):         # earlier runs
        (media / "days" / d / "reels").mkdir(parents=True)
        (media / "days" / d / "reels" / "01.mp4").write_bytes(b"old")
    (out / "share" / "2026-12-22" / "reels").mkdir(parents=True)
    (out / "share" / "2026-12-22" / "reels" / "01.mp4").write_bytes(b"new")
    (out / "share" / "2026-12-22" / "index.html").write_text("page")
    (out / "share" / "2026-12-21").mkdir(parents=True)
    (out / "share" / "2026-12-21" / "index.html").write_text("page")
    days = sd.keep_media(out, media, "2026-12-22")
    assert days == ["2026-12-16", "2026-12-21", "2026-12-22"]
    assert not (media / "days" / "2026-12-14").exists()          # 9 days old: gone
    assert (out / "share" / "2026-12-21" / "reels" / "01.mp4").read_bytes() == b"old"
    assert (media / "days" / "2026-12-22" / "reels" / "01.mp4").read_bytes() == b"new"
    assert not (media / "days" / "2026-12-22" / "index.html").exists()   # pages are rebuilt, only media is kept


def test_a_render_rerun_never_overwrites_todays_new_video_with_an_old_copy(tmp_path):
    out, media = tmp_path / "public", tmp_path / "media"
    (media / "days" / "2026-12-22").mkdir(parents=True)
    (media / "days" / "2026-12-22" / "reel.mp4").write_bytes(b"morning")
    (out / "share" / "2026-12-22").mkdir(parents=True)
    (out / "share" / "2026-12-22" / "reel.mp4").write_bytes(b"afternoon")
    sd.keep_media(out, media, "2026-12-22")
    assert (out / "share" / "2026-12-22" / "reel.mp4").read_bytes() == b"afternoon"
    assert (media / "days" / "2026-12-22" / "reel.mp4").read_bytes() == b"afternoon"


def test_pages_limits(tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"x" * 10)
    assert sd.limits(tmp_path)["ok"]
    big = tmp_path / "b.mp4"
    with open(big, "wb") as f:
        f.seek(sd.PAGES_MAX_BYTES)
        f.write(b"x")
    got = sd.limits(tmp_path)
    assert not got["ok"] and got["too_big"] == ["b.mp4"]


def test_comparing_the_laptop_render_with_live():
    reel = {"file": "reels/01.mp4", "story": 1, "duo": "doubt", "audio": True, "headline": True, "loop": True, "seconds": 31.9,
            "bgm": {"ok": True}, "voice": {"ok": True}}
    live = {"reels": [reel]}
    assert sd.compare_media(live, {"reels": [{**reel, "seconds": 33.0}]})["ok"]
    bad = sd.compare_media(live, {"reels": [{**reel, "duo": None, "seconds": 40, "voice": {"ok": False}}]})
    assert not bad["ok"] and len(bad["why"]) == 3
    assert not sd.compare_media(live, None)["ok"]
    assert sd.compare_media(None, {"reels": [reel]})["ok"]
    assert "1 Reels on the laptop, 2 live" in sd.compare_media({"reels": [reel, reel]}, live)["why"]


def test_video_sizes_and_routes_for_the_range_function(tmp_path):
    import json
    (tmp_path / "share" / "2026-12-22" / "reels").mkdir(parents=True)
    (tmp_path / "share" / "2026-12-22" / "reels" / "01.mp4").write_bytes(b"x" * 1234)
    (tmp_path / "share" / "2026-12-22" / "reel.mp4").write_bytes(b"y" * 7)
    sizes = sd.range_ready(tmp_path)
    assert sizes == {"/share/2026-12-22/reels/01.mp4": 1234, "/share/2026-12-22/reel.mp4": 7}
    assert json.loads((tmp_path / "share" / "sizes.json").read_text()) == sizes
    assert json.loads((tmp_path / "_routes.json").read_text())["include"] == ["/share/*"]    # never the whole site


def test_a_new_deployment_is_given_time_to_appear():
    """23 Dec 2026: the media check ran the moment the deploy ended and said the day's videos were missing."""
    answers = iter([None, None, {"reels": []}])
    assert sd.appears("u", tries=4, gap=0, fetch=lambda u: next(answers))
    assert not sd.appears("u", tries=3, gap=0, fetch=lambda u: None)
