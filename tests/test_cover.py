"""The Reel cover (8 Nov 2026): what goes on it, and how Instagram is told to use it."""
from fma import cover, instagram


def test_headline_uses_the_cover_line_and_lights_up_its_words():
    card = {"hook": "A long hook sentence[S1].", "cover": "Microsoft's AI Frontiers team is over[S4].", "cover_hi": "is over"}
    assert cover.headline(card) == ("Microsoft's AI Frontiers team is over", "is over")


def test_headline_falls_back_to_the_hook_and_drops_a_highlight_not_in_it():
    assert cover.headline({"hook": "Acme ships Nova[S1]."}) == ("Acme ships Nova", "")
    assert cover.headline({"cover": "Acme ships Nova[S1].", "cover_hi": "Beta"})[1] == ""


def test_cover_words_are_the_punch_words_else_the_main_name_never_the_ending():
    """27 Dec 2026 studio thumbnail mandate: none or a few heavy words; the guest's punchline is no longer shown."""
    card = {"hook": "A hook[S1].", "cover": "OpenAI agents hacked Hugging Face[S3].", "cover_hi": "hacked Hugging Face",
            "duo": {"lines": [{"who": "guest", "text": "Sure. And I'm a sports car."}]}}
    assert cover.words(card) == "hacked Hugging Face"
    assert cover.words({"hook": "A hook[S1]."}, "North Korean hackers use AI tools in crypto theft") == "North Korean"
    # YouTube shows the title under the thumbnail: words it already says are left off
    assert cover.words(card, shown_title="OpenAI agents hacked Hugging Face") == ""
    assert "sports car" not in str(cover.props({"date": "2026-12-27"}, {"card": card}))


def test_main_name_skips_common_first_words_and_stops_at_a_possessive():
    assert cover.name("Gemini 4 leads 10/12 tests") == "Gemini 4"
    assert cover.name("Anthropic's AI agents hid cheating in tests") == "Anthropic"
    assert cover.name("Mira Murati secures $2 billion") == "Mira Murati"
    for t in ("New AI model beats doctors", "AI spots 100 flaws", "Open-weight models close the gap"):
        assert cover.name(t) == ""


def test_the_object_is_one_the_story_names():
    assert cover.thing({"hook": "Hackers stole $400 million[S1]."}) == "lock"
    assert cover.thing({"hook": "Authors sue Meta over books[S1]."}) == "gavel"
    assert cover.thing({"hook": "Nvidia ships a new chip[S1]."}) == "chip"
    assert cover.thing({"hook": "The bank raised rates[S1]."}) == "coins"       # "bank" is not a ban
    assert cover.thing({"hook": "Nothing to see here[S1]."}) == ""


def test_nine_covers_in_a_row_never_share_a_colour():
    seen = [cover.look(f"2026-12-{d:02d}", s)[0] for d in (27, 28, 29) for s in range(4)][:9]
    assert len(set(seen)) == 9
    days = [cover.look(f"2026-12-{d:02d}", 0, youtube=True)[0] for d in range(1, 10)]
    assert len(set(days)) == 9


class Resp:
    def __init__(self, code=200, body=None):
        self.status_code, self._body = code, body or {}

    def json(self):
        return self._body


class Http:
    def __init__(self, cover_code):
        self.cover_code, self.sent = cover_code, None

    def head(self, url):
        return Resp(self.cover_code if url.endswith(".jpg") else 200)

    def post(self, url, data=None, **kw):
        if url.endswith("/media"):
            self.sent = data
        return Resp(body={"id": "1"})

    def get(self, url, params=None, **kw):
        return Resp(body={"status_code": "FINISHED", "permalink": "https://www.instagram.com/reel/x/"})


def test_reel_uses_the_cover_when_it_is_on_the_site_else_the_frame():
    for code, want in ((200, "cover_url"), (404, "thumb_offset")):
        http = Http(code)
        instagram.publish_reel(http, "ig", "tok", "https://x.net/r/01.mp4", "Caption #ai", sleep=lambda s: None,
                               cover="https://x.net/r/01.jpg")
        assert want in http.sent and ({"cover_url", "thumb_offset"} - {want}).isdisjoint(http.sent)


def test_a_long_hook_gives_way_to_a_short_title_on_the_cover():
    """11 Dec 2026, Pavan: covers "out of boundaries or too long". A 26-word hook ran over the brand line."""
    hook = ("The pilot runs until 9 January 2027 and provides a separate monthly allowance that does not affect "
            "existing Google Antigravity limits[S1].")
    assert cover.headline({"hook": hook}, "Google pilots a separate Antigravity allowance") == \
        ("Google pilots a separate Antigravity allowance", "")
    long_title = "Nvidia reduces Jensen Huang's salary to $1 and suspends his bonuses amid export-control probes"
    assert cover.headline({"hook": hook}, long_title)[0] == long_title          # none short: the shortest
    assert cover.headline({"cover": "Huang now earns $1[S1].", "cover_hi": "$1", "hook": hook}, long_title) == \
        ("Huang now earns $1", "$1")


def test_layout_and_side_change_between_neighbouring_covers():
    days = [cover.look(f"2026-12-{d:02d}", 0, youtube=True) for d in range(1, 29)]
    assert all(a[2] != b[2] for a, b in zip(days, days[1:]))          # no two Shorts in a row share a layout
    assert len({(l, f) for _, f, l in days}) == 8                     # all four layouts, both sides, over a month
    reels = [cover.look("2026-12-29", s) for s in range(4)]
    assert len({r[2] for r in reels}) == 4


def test_fingerprint_matches_the_studio_check_and_spots_twins():
    from PIL import Image
    a = Image.linear_gradient("L").rotate(90).resize((1080, 1920))        # brighter to one side
    b = a.transpose(Image.FLIP_LEFT_RIGHT)                                 # its mirror: every cell flips
    fa, fb = cover.fingerprint(a), cover.fingerprint(b)
    assert fa.size == 256 and cover.distance(fa, fa) == 0 and cover.distance(fa, fb) > cover.SAME_AT
    assert cover.nearest(fa, []) == 256
