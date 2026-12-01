"""Facebook Page operations.

Meta requires pages_manage_posts AND pages_read_engagement for every call here
(uploads included). MetaClient only uses this module when both are granted.
"""
from datetime import datetime
from pathlib import Path

from pubcore.platforms.meta.graph import Graph


def upload_unpublished_photo(g: Graph, page_id: str, token: str, file: Path, mime: str) -> str:
    """Unpublished photo on the Page, attachable to a (scheduled) feed post. Returns photo id."""
    data = g.post_file(f"{page_id}/photos", file, mime, access_token=token,
                       published="false", temporary="true")
    return data["id"]


def create_feed_post(g: Graph, page_id: str, token: str, message: str, photo_ids: list[str],
                     scheduled_for: datetime | None) -> str:
    """Feed post with 0..N attached photos. scheduled_for → native Meta scheduling."""
    data: dict[str, str] = {"access_token": token, "message": message}
    for i, pid in enumerate(photo_ids):
        data[f"attached_media[{i}]"] = f'{{"media_fbid":"{pid}"}}'
    if scheduled_for is not None:
        data["published"] = "false"
        data["scheduled_publish_time"] = str(int(scheduled_for.timestamp()))
    return g.post(f"{page_id}/feed", **data)["id"]


def delete_object(g: Graph, object_id: str, token: str) -> None:
    g.delete(object_id, access_token=token)


def post_url(post_id: str) -> str:
    """Public URL derived from the id ("<page>_<post>"), no read call needed."""
    page, _, post = post_id.partition("_")
    return f"https://www.facebook.com/{page}/posts/{post}" if post else f"https://www.facebook.com/{post_id}"
