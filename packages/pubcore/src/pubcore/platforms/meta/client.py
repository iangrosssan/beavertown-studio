"""MetaClient: bundled Facebook + Instagram posts from one creative.

Write-only. Nothing here reads the Page, the Instagram profile or published
media. Each surface gets the media the way its API accepts it:
  - Facebook: binary upload of unpublished photos, attached to a feed post
    (natively scheduled when delivery=NATIVE).
  - Instagram: image containers need a public image_url (the Instagram API has
    no binary upload for images), supplied by a MediaHost.
Surfaces are independent: a Facebook rejection never blocks Instagram.
"""
import time
from typing import Callable

from pubcore.enums import Delivery, Format, MediaKind, Platform, Provider
from pubcore.errors import FatalError, PublishError
from pubcore.manifest import MediaAsset, VariantSpec
from pubcore.platforms.base import (MediaHost, NativeScheduled, PublishContext, Published,
                                    UnitResult)
from pubcore.platforms.meta import facebook as fb
from pubcore.platforms.meta import instagram as ig
from pubcore.platforms.meta.graph import DEFAULT_VERSION, Graph

SUPPORTED = {
    Platform.FACEBOOK: {Format.FEED_IMAGE, Format.CAROUSEL},
    Platform.INSTAGRAM: {Format.FEED_IMAGE, Format.CAROUSEL, Format.STORY_IMAGE},
}


class MetaClient:
    provider = Provider.META

    def __init__(self, media_host: MediaHost | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.media_host = media_host
        self.sleep = sleep

    def _graph(self, ctx: PublishContext) -> Graph:
        return Graph(ctx.http, ctx.credentials.get("META_GRAPH_VERSION") or DEFAULT_VERSION)

    def publish(self, ctx: PublishContext, variants: list[VariantSpec],
                assets: list[MediaAsset]) -> UnitResult:
        g = self._graph(ctx)
        by_id = {a.asset_id: a for a in assets}
        results: UnitResult = {}
        for v in variants:
            if v.format not in SUPPORTED.get(v.platform, set()):
                results[v.variant_id] = FatalError(f"{v.platform}/{v.format} not supported by MetaClient yet")
            elif any(by_id[a].kind is not MediaKind.IMAGE for a in v.asset_ids):
                results[v.variant_id] = FatalError(f"{v.variant_id}: only image assets are supported yet")
            elif v.platform is Platform.FACEBOOK:
                results[v.variant_id] = self._facebook(g, ctx, v, by_id)
            else:
                results[v.variant_id] = self._instagram(g, ctx, v, by_id)
        return results

    def _facebook(self, g: Graph, ctx: PublishContext, v: VariantSpec, by_id: dict[str, MediaAsset]):
        env = ctx.credentials
        page_id, token = env["META_PAGE_ID"], env["META_PAGE_TOKEN"]
        try:
            photo_ids = [fb.upload_unpublished_photo(g, page_id, token, ctx.bundle_dir / by_id[a].path,
                                                     by_id[a].mime) for a in v.asset_ids]
            native = v.delivery is Delivery.NATIVE
            post_id = fb.create_feed_post(g, page_id, token, v.caption, photo_ids,
                                          v.publish_at if native else None)
            return NativeScheduled(post_id, v.publish_at) if native else Published(post_id, fb.post_url(post_id))
        except PublishError as e:
            return e

    def _instagram(self, g: Graph, ctx: PublishContext, v: VariantSpec, by_id: dict[str, MediaAsset]):
        if self.media_host is None:
            return FatalError("Instagram images need a public URL: no MediaHost configured")
        env = ctx.credentials
        ig_id, token = env["META_IG_USER_ID"], env["META_PAGE_TOKEN"]
        try:
            urls = [self.media_host.public_url(ctx, by_id[a]) for a in v.asset_ids]
            if v.format is Format.CAROUSEL:
                children = []
                for url in urls:
                    child = ig.create_image_container(g, ig_id, token, url, carousel_item=True)
                    ig.wait_until_ready(g, child, token, sleep=self.sleep)
                    children.append(child)
                container = ig.create_carousel_container(g, ig_id, token, children, v.caption)
            else:
                story = v.format is Format.STORY_IMAGE
                container = ig.create_image_container(g, ig_id, token, urls[0],
                                                      caption=None if story else v.caption, story=story)
            ig.wait_until_ready(g, container, token, sleep=self.sleep)
            return Published(ig.publish_container(g, ig_id, token, container))
        except PublishError as e:
            return e
        finally:
            for a in v.asset_ids:
                self.media_host.release(ctx, by_id[a])

    def cancel_native(self, ctx: PublishContext, post_id: str) -> None:
        fb.delete_object(self._graph(ctx), post_id, ctx.credentials["META_PAGE_TOKEN"])
