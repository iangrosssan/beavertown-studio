"""Instagram professional account publishing (Graph API, Page token)."""
import time
from pathlib import Path
from typing import Callable

from PIL import Image

from pubcore.errors import FatalError, RetryableError
from pubcore.platforms.meta.graph import Graph


def to_jpeg(src: Path, dst_dir: Path, quality: int = 92) -> Path:
    """Instagram only accepts JPEG images. Converts (and flattens alpha) when needed."""
    if src.suffix.lower() in (".jpg", ".jpeg"):
        return src
    dst = dst_dir / f"{src.stem}.jpg"
    with Image.open(src) as im:
        im.convert("RGB").save(dst, "JPEG", quality=quality, optimize=True)
    return dst


def create_image_container(g: Graph, ig_id: str, token: str, image_url: str, *,
                           caption: str | None = None, carousel_item: bool = False,
                           story: bool = False) -> str:
    data = {"access_token": token, "image_url": image_url}
    if caption is not None:
        data["caption"] = caption
    if carousel_item:
        data["is_carousel_item"] = "true"
    if story:
        data["media_type"] = "STORIES"
    return g.post(f"{ig_id}/media", **data)["id"]


def create_carousel_container(g: Graph, ig_id: str, token: str, children: list[str], caption: str) -> str:
    return g.post(f"{ig_id}/media", access_token=token, media_type="CAROUSEL",
                  children=",".join(children), caption=caption)["id"]


def wait_until_ready(g: Graph, container_id: str, token: str, *, timeout_s: float = 120,
                     interval_s: float = 3, sleep: Callable[[float], None] = time.sleep) -> None:
    waited = 0.0
    while True:
        status = g.get(container_id, access_token=token, fields="status_code").get("status_code")
        if status in ("FINISHED", "PUBLISHED"):
            return
        if status in ("ERROR", "EXPIRED"):
            raise FatalError(f"Instagram container {container_id} status {status}")
        if waited >= timeout_s:
            raise RetryableError(f"Instagram container {container_id} still {status} after {timeout_s}s")
        sleep(interval_s)
        waited += interval_s


def publish_container(g: Graph, ig_id: str, token: str, container_id: str) -> str:
    return g.post(f"{ig_id}/media_publish", access_token=token, creation_id=container_id)["id"]
