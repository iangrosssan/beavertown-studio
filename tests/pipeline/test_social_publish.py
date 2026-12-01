import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx
from PIL import Image

from pipeline import social_publish as sp
from pubcore.platforms.meta.graph import DEFAULT_VERSION, GRAPH_URL

G = f"{GRAPH_URL}/{DEFAULT_VERSION}"


@pytest.fixture
def session(tmp_path, monkeypatch):
    """A session folder as the Ensemble step exports it, plus an account env file."""
    s = tmp_path / "output" / "2026-12-01_beavers"
    for rel in ("facebook/es/post.png", "instagram/es/post.png",
                "instagram/es/carousel/slide_02.png", "instagram/es/carousel/slide_03.png"):
        (s / rel).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (64, 64), "brown").save(s / rel)
    (s / "content.json").write_text(json.dumps({"caption_es": "Dato curioso."}), encoding="utf-8")
    (s / "hashtags.json").write_text(json.dumps({"hashtags_es": [f"#t{i}" for i in range(8)]}),
                                     encoding="utf-8")
    acc = tmp_path / "accounts"
    (acc / "demo").mkdir(parents=True)
    (acc / "demo" / ".env").write_text(
        "META_PAGE_ID=111\nMETA_PAGE_TOKEN=pt\nMETA_IG_USER_ID=17841\n", encoding="utf-8")
    monkeypatch.setattr(sp, "ACCOUNTS_DIR", acc)
    return s


def test_find_media_and_carousel_order(session):
    m = sp.find_media(session, "es")
    assert m.facebook_post.name == "post.png"
    assert [p.name for p in m.instagram_carousel] == ["post.png", "slide_02.png", "slide_03.png"]
    assert sp.available_languages(session) == ["es"]


def test_default_caption_takes_first_hashtags(session):
    assert sp.default_caption(session, "es", max_hashtags=3) == "Dato curioso.\n\n#t0 #t1 #t2"


def test_default_caption_keeps_all_approved_hashtags(session):
    tags = sp.default_caption(session, "es").split("\n\n")[1].split()
    assert tags[:3] == ["#t0", "#t1", "#t2"] and len(tags) > 5


def test_validate_schedule_window():
    now = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    assert sp.validate_schedule(now + timedelta(minutes=5), now)
    assert sp.validate_schedule(now + timedelta(days=30), now)
    assert sp.validate_schedule(now + timedelta(hours=1), now) is None


@respx.mock
def test_publish_session_fb_scheduled_and_ig_carousel(session):
    photos = respx.post(f"{G}/111/photos").mock(side_effect=[
        httpx.Response(200, json={"id": f"ph{i}"}) for i in range(4)])
    for i in range(4):
        respx.get(f"{G}/ph{i}").respond(json={"images": [{"width": 1080, "source": f"https://cdn/{i}.jpg"}]})
    feed = respx.post(f"{G}/111/feed").respond(json={"id": "111_9"})
    respx.post(f"{G}/17841/media").mock(side_effect=[
        httpx.Response(200, json={"id": c}) for c in ("k1", "k2", "k3", "parent")])
    for c in ("k1", "k2", "k3", "parent"):
        respx.get(f"{G}/{c}").respond(json={"status_code": "FINISHED"})
    respx.post(f"{G}/17841/media_publish").respond(json={"id": "m1"})
    respx.get(f"{G}/m1").respond(json={"permalink": "https://instagram.com/p/x"})

    when = datetime.now(timezone.utc) + timedelta(hours=2)
    results = sp.publish_session(session, "demo", "es", "hola", facebook=True, instagram=True,
                                 instagram_carousel=True, fb_schedule_at=when)

    by = {r.surface: r for r in results}
    assert by["facebook"].ok and by["facebook"].scheduled_for and by["facebook"].detail == "111_9"
    assert by["instagram"].ok and by["instagram"].detail == "https://instagram.com/p/x"
    assert photos.call_count == 4                        # 1 for the FB post + 3 hosted for IG
    form = dict(httpx.QueryParams(feed.calls.last.request.content.decode()))
    assert form["published"] == "false" and form["scheduled_publish_time"] == str(int(when.timestamp()))
    log = json.loads((session / "publish_log.json").read_text(encoding="utf-8"))
    assert log[-1]["files"]["instagram"] == ["instagram/es/post.png", "instagram/es/carousel/slide_02.png",
                                            "instagram/es/carousel/slide_03.png"]


def test_publish_session_requires_a_surface(session):
    with pytest.raises(ValueError, match="at least one"):
        sp.publish_session(session, "demo", "es", "x", facebook=False, instagram=False,
                           instagram_carousel=False)


def test_empty_platform_folders_do_not_count(session):
    (session / "facebook" / "en").mkdir(parents=True)
    assert sp.available_languages(session) == ["es"]
