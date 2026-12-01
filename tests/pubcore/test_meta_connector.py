from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx
from PIL import Image

from pubcore.enums import Delivery, Format, MediaKind, Platform
from pubcore.errors import FatalError, MissingPermissionError
from pubcore.manifest import Approval, BundleManifest, MediaAsset, VariantSpec
from pubcore.platforms.base import NativeScheduled, PublishContext, Published, StaticUrlHost
from pubcore.platforms.meta.client import MetaClient
from pubcore.platforms.meta.graph import DEFAULT_VERSION, GRAPH_URL

G = f"{GRAPH_URL}/{DEFAULT_VERSION}"
ENV = {"META_PAGE_ID": "111", "META_PAGE_TOKEN": "pt", "META_IG_USER_ID": "17841"}
AT = datetime(2026, 10, 20, 21, 0, tzinfo=timezone.utc)


@pytest.fixture
def bundle(tmp_path):
    for name in ("a1", "a2"):
        Image.new("RGB", (1080, 1080), "navy").save(tmp_path / f"{name}.png")
    assets = [MediaAsset.from_file(n, tmp_path, f"{n}.png", MediaKind.IMAGE, "image/png") for n in ("a1", "a2")]
    return tmp_path, assets


def variant(vid, platform, fmt=Format.FEED_IMAGE, assets=("a1",), delivery=Delivery.TIMED, group="g"):
    return VariantSpec(variant_id=vid, platform=platform, format=fmt, lang="en",
                       asset_ids=list(assets), caption="hello", publish_at=AT,
                       delivery=delivery, group=group)


# --- manifest -----------------------------------------------------------------

def test_manifest_hash_binds_approvals(bundle):
    _, assets = bundle
    m = BundleManifest(bundle_id="b", account_id="beavertown", batch_id="2026-W43", slot_id="s",
                       created_at=AT, assets=assets,
                       variants=[variant("fb", Platform.FACEBOOK), variant("ig", Platform.INSTAGRAM)])
    m.approvals.append(Approval(variant_id="fb", approved_by="ian", approved_at=AT,
                                content_hash=m.content_hash(), method="cli"))
    assert [v.variant_id for v in m.approved_variants()] == ["fb"]
    m.variants[0].caption = "edited"
    assert m.approved_variants() == []          # any edit invalidates approval


def test_manifest_rejects_inconsistent_group(bundle):
    _, assets = bundle
    with pytest.raises(ValueError, match="differ"):
        BundleManifest(bundle_id="b", account_id="c", batch_id="w", slot_id="s", created_at=AT,
                       assets=assets, variants=[variant("fb", Platform.FACEBOOK),
                                                variant("ig", Platform.INSTAGRAM, assets=("a2",))])


# --- connector ----------------------------------------------------------------

HOST = StaticUrlHost({"a1": "https://cdn.test/a1.jpg", "a2": "https://cdn.test/a2.jpg"})


def _no_reads(router):
    """Fail the test if anything reads a profile, page or published media."""
    for path in ("111", "17841", "m1", "m2", "p1", "p2"):
        router.get(f"{G}/{path}").respond(500, json={"error": {"message": f"read of {path}"}})


@respx.mock
def test_bundled_group_fb_native_and_ig_now_without_reads(bundle):
    bdir, assets = bundle
    _no_reads(respx)
    respx.post(f"{G}/111/photos").respond(json={"id": "p1"})
    feed = respx.post(f"{G}/111/feed").respond(json={"id": "111_999"})
    container = respx.post(f"{G}/17841/media").respond(json={"id": "c1"})
    respx.get(f"{G}/c1").respond(json={"status_code": "FINISHED"})   # our own container, not a profile
    respx.post(f"{G}/17841/media_publish").respond(json={"id": "m1"})

    with httpx.Client() as http:
        out = MetaClient(media_host=HOST, sleep=lambda _: None).publish(
            PublishContext("beavertown", ENV, bdir, http),
            [variant("fb", Platform.FACEBOOK, delivery=Delivery.NATIVE), variant("ig", Platform.INSTAGRAM)],
            assets)

    assert out["fb"] == NativeScheduled("111_999", AT)
    assert out["ig"] == Published("m1")
    form = dict(httpx.QueryParams(feed.calls.last.request.content.decode()))
    assert form["published"] == "false" and form["scheduled_publish_time"] == str(int(AT.timestamp()))
    assert form["attached_media[0]"] == '{"media_fbid":"p1"}'
    ig_form = dict(httpx.QueryParams(container.calls.last.request.content.decode()))
    assert ig_form["image_url"] == "https://cdn.test/a1.jpg"


@respx.mock
def test_ig_carousel(bundle):
    bdir, assets = bundle
    _no_reads(respx)
    respx.post(f"{G}/17841/media").mock(side_effect=[
        httpx.Response(200, json={"id": i}) for i in ("k1", "k2", "parent")])
    for c in ("k1", "k2", "parent"):
        respx.get(f"{G}/{c}").respond(json={"status_code": "FINISHED"})
    respx.post(f"{G}/17841/media_publish").respond(json={"id": "m2"})

    with httpx.Client() as http:
        out = MetaClient(media_host=HOST, sleep=lambda _: None).publish(
            PublishContext("beavertown", ENV, bdir, http),
            [variant("ig", Platform.INSTAGRAM, Format.CAROUSEL, assets=("a1", "a2"))], assets)
    assert out["ig"] == Published("m2")


@respx.mock
def test_fb_permission_refusal_does_not_block_ig(bundle):
    """An app still being configured and Meta refuses Page writes."""
    bdir, assets = bundle
    respx.post(f"{G}/111/photos").respond(403, json={"error": {
        "code": 200, "message": "(#200) The permission(s) pages_read_engagement are not available."}})
    respx.post(f"{G}/17841/media").respond(json={"id": "c1"})
    respx.get(f"{G}/c1").respond(json={"status_code": "FINISHED"})
    respx.post(f"{G}/17841/media_publish").respond(json={"id": "m1"})

    with httpx.Client() as http:
        out = MetaClient(media_host=HOST, sleep=lambda _: None).publish(
            PublishContext("beavertown", ENV, bdir, http),
            [variant("fb", Platform.FACEBOOK), variant("ig", Platform.INSTAGRAM)], assets)
    assert isinstance(out["fb"], MissingPermissionError)
    assert out["fb"].permission == "pages_read_engagement"
    assert out["ig"] == Published("m1")


def test_ig_without_media_host_is_reported(bundle):
    bdir, assets = bundle
    with httpx.Client() as http:
        out = MetaClient().publish(PublishContext("beavertown", ENV, bdir, http),
                                   [variant("ig", Platform.INSTAGRAM, group=None)], assets)
    assert isinstance(out["ig"], FatalError) and "MediaHost" in str(out["ig"])


def test_unsupported_format_is_reported_not_raised(bundle):
    bdir, assets = bundle
    with httpx.Client() as http:
        out = MetaClient().publish(PublishContext("beavertown", ENV, bdir, http),
                                   [variant("fbs", Platform.FACEBOOK, Format.STORY_IMAGE, group=None)], assets)
    assert isinstance(out["fbs"], FatalError)


@respx.mock
def test_facebook_page_host_feeds_instagram(bundle):
    """Instagram gets the CDN URL of an unpublished Page photo; nothing is posted on Facebook."""
    from pubcore.platforms.meta.page_host import FacebookPageHost

    bdir, assets = bundle
    upload = respx.post(f"{G}/111/photos").respond(json={"id": "ph1"})
    respx.get(f"{G}/ph1").respond(json={"images": [
        {"width": 320, "source": "https://fbcdn.test/small.jpg"},
        {"width": 1080, "source": "https://fbcdn.test/big.jpg"}]})
    container = respx.post(f"{G}/17841/media").respond(json={"id": "c1"})
    respx.get(f"{G}/c1").respond(json={"status_code": "FINISHED"})
    respx.post(f"{G}/17841/media_publish").respond(json={"id": "m1"})
    feed = respx.post(f"{G}/111/feed")

    with httpx.Client() as http:
        out = MetaClient(media_host=FacebookPageHost(), sleep=lambda _: None).publish(
            PublishContext("beavertown", ENV, bdir, http),
            [variant("ig", Platform.INSTAGRAM, group=None)], assets)

    assert out["ig"] == Published("m1")
    assert not feed.called
    up = upload.calls.last.request.content
    assert b'name="published"\r\n\r\nfalse' in up and b'name="temporary"\r\n\r\ntrue' in up
    ig_form = dict(httpx.QueryParams(container.calls.last.request.content.decode()))
    assert ig_form["image_url"] == "https://fbcdn.test/big.jpg"
