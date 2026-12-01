"""Step 5: publish an exported session to Facebook and Instagram through pubcore.

Reads the files the Ensemble step wrote to output/<slug>/<platform>/<lang>/ and
hands them to pubcore's MetaClient. Instagram gets its public image URLs from
FacebookPageHost (unpublished photos on the Page), so no hosting is needed.
Every attempt is appended to output/<slug>/publish_log.json.
"""
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from pubcore.connections import meta as meta_connection
from pubcore.connections.base import ConnectionReport
from pubcore.connections.envfile import load_env
from pubcore.enums import Delivery, Format, MediaKind, Platform
from pubcore.errors import PublishError
from pubcore.manifest import MediaAsset, VariantSpec
from pubcore.platforms.base import NativeScheduled, PublishContext, Published
from pubcore.platforms.meta.client import MetaClient
from pubcore.platforms.meta.page_host import FacebookPageHost

PROJECT_ROOT = Path(__file__).parent.parent
ACCOUNTS_DIR = PROJECT_ROOT / "accounts"

# Facebook native scheduling window (Meta rejects anything outside it).
FB_SCHEDULE_MIN = timedelta(minutes=10)
FB_SCHEDULE_MAX = timedelta(days=29)
IG_CAROUSEL_MAX = 10

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def account_env_path(account: str) -> Path:
    return ACCOUNTS_DIR / account / ".env"


def check_meta(account: str) -> ConnectionReport:
    """Read-only check of the stored Meta credentials (no post is made)."""
    with httpx.Client() as http:
        return meta_connection.check(account_env_path(account), http)


@dataclass
class SessionMedia:
    """Images the Ensemble step exported for one language."""
    facebook_post: Path | None = None
    instagram_post: Path | None = None
    instagram_slides: list[Path] = field(default_factory=list)

    @property
    def instagram_carousel(self) -> list[Path]:
        """Cover (post.png) followed by the slides, capped at Instagram's limit."""
        cover = [self.instagram_post] if self.instagram_post else []
        return (cover + self.instagram_slides)[:IG_CAROUSEL_MAX]


def find_media(session_dir: Path, lang: str) -> SessionMedia:
    def first(*candidates: Path) -> Path | None:
        return next((p for p in candidates if p.exists()), None)

    fb_dir, ig_dir = session_dir / "facebook" / lang, session_dir / "instagram" / lang
    return SessionMedia(
        facebook_post=first(fb_dir / "post.png", fb_dir / "post.jpg"),
        instagram_post=first(ig_dir / "post.png", ig_dir / "post.jpg"),
        instagram_slides=sorted((ig_dir / "carousel").glob("slide_*.png")),
    )


def available_languages(session_dir: Path) -> list[str]:
    """Languages with at least one exported Facebook or Instagram image."""
    langs = {p.name for plat in ("facebook", "instagram")
             for p in (session_dir / plat).glob("*") if p.is_dir()}
    return sorted(l for l in langs
                  if (m := find_media(session_dir, l)).facebook_post or m.instagram_post)


def default_caption(session_dir: Path, lang: str, max_hashtags: int | None = None) -> str:
    """Approved caption for the language plus its approved hashtags (all, unless capped)."""
    caption = ""
    content = session_dir / "content.json"
    if content.exists():
        caption = json.loads(content.read_text(encoding="utf-8")).get(f"caption_{lang}", "")
    tags: list[str] = []
    hashtags = session_dir / "hashtags.json"
    if hashtags.exists():
        tags = json.loads(hashtags.read_text(encoding="utf-8")).get(f"hashtags_{lang}", [])[:max_hashtags]  # None keeps all
    return caption.strip() + ("\n\n" + " ".join(tags) if tags else "")


def validate_schedule(when: datetime, now: datetime | None = None) -> str | None:
    """Returns an error message if Facebook would reject this scheduled time."""
    now = now or datetime.now(timezone.utc)
    if when - now < FB_SCHEDULE_MIN:
        return "Facebook needs at least 10 minutes of anticipation."
    if when - now > FB_SCHEDULE_MAX:
        return "Facebook allows scheduling up to 29 days ahead."
    return None


@dataclass(frozen=True)
class PublishResult:
    surface: str
    ok: bool
    detail: str              # url / post id / error message
    scheduled_for: str | None = None


def publish_session(session_dir: Path, account: str, lang: str, caption: str, *,
                    facebook: bool, instagram: bool, instagram_carousel: bool,
                    fb_schedule_at: datetime | None = None) -> list[PublishResult]:
    """Publish the session's exported images. Instagram always goes out now
    (its API has no scheduling); Facebook is natively scheduled when fb_schedule_at is set."""
    media = find_media(session_dir, lang)
    env = load_env(account_env_path(account))
    now = datetime.now(timezone.utc)

    files: dict[str, Path] = {}
    variants: list[VariantSpec] = []

    if facebook:
        if not media.facebook_post:
            raise ValueError(f"No Facebook image for '{lang}' in {session_dir}")
        files["fb_post"] = media.facebook_post
        native = fb_schedule_at is not None
        variants.append(VariantSpec(
            variant_id="facebook", platform=Platform.FACEBOOK, format=Format.FEED_IMAGE, lang=lang,
            asset_ids=["fb_post"], caption=caption, publish_at=fb_schedule_at or now,
            delivery=Delivery.NATIVE if native else Delivery.TIMED))

    if instagram:
        images = media.instagram_carousel if instagram_carousel else (
            [media.instagram_post] if media.instagram_post else [])
        if not images:
            raise ValueError(f"No Instagram image for '{lang}' in {session_dir}")
        ids = []
        for i, path in enumerate(images):
            ids.append(f"ig_{i:02d}")
            files[ids[-1]] = path
        variants.append(VariantSpec(
            variant_id="instagram", platform=Platform.INSTAGRAM,
            format=Format.CAROUSEL if len(ids) > 1 else Format.FEED_IMAGE,
            lang=lang, asset_ids=ids, caption=caption, publish_at=now))

    if not variants:
        raise ValueError("Select at least one surface.")

    # Asset paths are relative to the session dir (the "bundle").
    assets = [MediaAsset.from_file(aid, session_dir, str(p.relative_to(session_dir)), MediaKind.IMAGE,
                                   MIME[p.suffix.lower()], order=i)
              for i, (aid, p) in enumerate(files.items())]

    with httpx.Client() as http:
        outcomes = MetaClient(media_host=FacebookPageHost()).publish(
            PublishContext(account, env, session_dir, http), variants, assets)

    results = []
    for vid, out in outcomes.items():
        if isinstance(out, PublishError):
            results.append(PublishResult(vid, False, str(out)))
        elif isinstance(out, NativeScheduled):
            results.append(PublishResult(vid, True, out.post_id, out.scheduled_for.isoformat()))
        elif isinstance(out, Published):
            results.append(PublishResult(vid, True, out.url or _instagram_url(env, out.post_id)))
    used = {v.variant_id: [str(files[a].relative_to(session_dir)) for a in v.asset_ids] for v in variants}
    _log(session_dir, lang, caption, used, results)
    return results


def _instagram_url(env: dict, media_id: str) -> str:
    """Permalink of a published Instagram post (falls back to the media id)."""
    from pubcore.platforms.meta.graph import DEFAULT_VERSION, Graph
    try:
        with httpx.Client() as http:
            g = Graph(http, env.get("META_GRAPH_VERSION") or DEFAULT_VERSION)
            return g.get(media_id, access_token=env["META_PAGE_TOKEN"], fields="permalink").get(
                "permalink", media_id)
    except PublishError:
        return media_id


def _log(session_dir: Path, lang: str, caption: str, used: dict[str, list[str]],
         results: list[PublishResult]) -> None:
    path = session_dir / "publish_log.json"
    log = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    log.append({
        "at": datetime.now(timezone.utc).isoformat(),
        "lang": lang,
        "caption": caption,
        "files": used,
        "results": [r.__dict__ for r in results],
    })
    path.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
