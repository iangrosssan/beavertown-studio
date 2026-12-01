"""Manual smoke tests for the Meta connector, run step by step.

    # Facebook only (binary upload), optionally natively scheduled
    uv run python -m pubcore.platforms.meta post --env accounts/beavertown/.env IMAGE \
        --caption "..." --surfaces fb [--schedule-in 30]

    # Instagram needs the same image at a public HTTPS JPEG URL (no MediaHost yet)
    uv run python -m pubcore.platforms.meta post --env accounts/beavertown/.env IMAGE \
        --caption "..." --surfaces ig --image-url https://.../image.jpg

    # Remove a Facebook post or a natively scheduled one
    uv run python -m pubcore.platforms.meta delete --env accounts/beavertown/.env POST_ID
"""
import argparse
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from pubcore.connections.envfile import load_env
from pubcore.enums import Delivery, Format, MediaKind, Platform
from pubcore.errors import MissingPermissionError, PublishError
from pubcore.manifest import MediaAsset, VariantSpec
from pubcore.platforms.base import PublishContext, StaticUrlHost
from pubcore.platforms.meta import facebook as fb
from pubcore.platforms.meta.client import MetaClient
from pubcore.platforms.meta.graph import DEFAULT_VERSION, Graph

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def _explain(e: PublishError) -> str:
    if isinstance(e, MissingPermissionError) and e.permission:
        return (f"{e}\n  → Meta refused this write until '{e.permission}' is granted. If you decide to "
                f"grant it, add it to SURFACE_SCOPES in pubcore/connections/meta.py.")
    return str(e)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pubcore.platforms.meta")
    ap.add_argument("command", choices=["post", "delete"])
    ap.add_argument("target", help="image path, or post id for delete")
    ap.add_argument("--env", type=Path, required=True)
    ap.add_argument("--caption", default="")
    ap.add_argument("--surfaces", default="fb,ig")
    ap.add_argument("--schedule-in", type=int, default=None,
                    help="minutes: Facebook part is natively scheduled (Instagram still posts now)")
    ap.add_argument("--image-url", default=None, help="public JPEG URL of IMAGE, for Instagram")
    args = ap.parse_args(argv)
    env = load_env(args.env)

    with httpx.Client() as http:
        g = Graph(http, env.get("META_GRAPH_VERSION") or DEFAULT_VERSION)
        try:
            if args.command == "delete":
                fb.delete_object(g, args.target, env["META_PAGE_TOKEN"])
                print(f"deleted {args.target}")
                return 0

            image = Path(args.target).resolve()
            mime = MIME.get(image.suffix.lower())
            if not mime:
                print("image must be .png or .jpg", file=sys.stderr)
                return 2

            # post
            with tempfile.TemporaryDirectory() as tmp:
                bundle = Path(tmp)
                shutil.copy(image, bundle / f"a1{image.suffix}")
                asset = MediaAsset.from_file("a1", bundle, f"a1{image.suffix}", MediaKind.IMAGE, mime)
                now = datetime.now(timezone.utc)
                publish_at = now + timedelta(minutes=args.schedule_in) if args.schedule_in else now
                variants = []
                for s in args.surfaces.split(","):
                    platform = {"fb": Platform.FACEBOOK, "ig": Platform.INSTAGRAM}[s.strip()]
                    native = platform is Platform.FACEBOOK and args.schedule_in is not None
                    variants.append(VariantSpec(
                        variant_id=f"smoke_{s.strip()}", platform=platform, format=Format.FEED_IMAGE,
                        lang="en", asset_ids=["a1"], caption=args.caption, publish_at=publish_at,
                        delivery=Delivery.NATIVE if native else Delivery.TIMED, group="smoke"))
                ctx = PublishContext("smoke", env, bundle, http)
                host = StaticUrlHost({"a1": args.image_url}) if args.image_url else None
                results = MetaClient(media_host=host).publish(ctx, variants, [asset])
            code = 0
            for vid, outcome in results.items():
                if isinstance(outcome, PublishError):
                    code = 1
                    print(f"✘ {vid}: {_explain(outcome)}")
                else:
                    print(f"✔ {vid}: {outcome}")
            return code
        except PublishError as e:
            print(f"✘ {_explain(e)}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    sys.exit(main())
