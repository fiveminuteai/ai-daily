"""29 Dec 2026: the copyright line on new posts (channel-lead/CHANNEL-MANDATE.md, "Copyright notice")."""
from fma.social import COPYRIGHT_IG, reel_caption, share_texts
from fma.youtube import DESC_MAX, description_for

SITE = {"base_url": "https://fiveminuteai.net/"}
SEC = {"card": {"hook": "Hook[S1].", "points": ["One[S1]."], "ask": "What do you think?"}}


def test_instagram_gets_the_short_line_from_30_dec_only():
    assert reel_caption(SEC, SITE, date="2026-12-30").endswith(COPYRIGHT_IG)
    assert COPYRIGHT_IG not in reel_caption(SEC, SITE, date="2026-12-29")      # already queued: keeps its text


def test_carousel_line_sits_before_the_hashtags():
    post = {"date": "2026-12-30", "slug": "s", "headline": "H", "what_happened": ["a"]}
    ig = share_texts(post, SITE)["instagram"]
    assert ig.index(COPYRIGHT_IG) < ig.index("#ai")


def test_youtube_description_ends_with_the_full_line_with_the_year_and_once():
    d = description_for(reel_caption(SEC, SITE, tags=True, date="2027-01-02"), SITE, "2027-01-02")
    assert d.endswith("\u00a9 2027 Hundred Roots Studios. All rights reserved. Please share this video by its link; don't re-upload it.")
    assert d.count("\u00a9") == 1 and len(d) <= DESC_MAX
    assert "\u00a9" not in description_for("a\n#x", SITE, "2026-12-29")
