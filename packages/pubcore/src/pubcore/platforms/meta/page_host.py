"""MediaHost backed by the Facebook Page itself.

Instagram only accepts images by public URL. Uploading the image to the Page
as an unpublished, temporary photo gives it a public Facebook CDN URL without
creating any visible post, so no tunnel or external hosting is needed.
Needs the same Page token used for publishing (pages_manage_posts +
pages_read_engagement).
"""
from pubcore.manifest import MediaAsset
from pubcore.platforms.base import PublishContext
from pubcore.platforms.meta import facebook as fb
from pubcore.platforms.meta.graph import DEFAULT_VERSION, Graph


class FacebookPageHost:
    def __init__(self) -> None:
        self._urls: dict[str, str] = {}

    def public_url(self, ctx: PublishContext, asset: MediaAsset) -> str:
        if asset.asset_id in self._urls:
            return self._urls[asset.asset_id]
        env = ctx.credentials
        g = Graph(ctx.http, env.get("META_GRAPH_VERSION") or DEFAULT_VERSION)
        token = env["META_PAGE_TOKEN"]
        photo_id = fb.upload_unpublished_photo(g, env["META_PAGE_ID"], token,
                                               ctx.bundle_dir / asset.path, asset.mime)
        images = g.get(photo_id, access_token=token, fields="images")["images"]
        url = max(images, key=lambda i: i.get("width", 0))["source"]
        self._urls[asset.asset_id] = url
        return url

    def release(self, ctx: PublishContext, asset: MediaAsset) -> None:
        # Temporary unpublished photos are discarded by Meta on their own.
        self._urls.pop(asset.asset_id, None)
