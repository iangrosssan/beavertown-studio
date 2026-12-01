"""Connector contract shared by every provider."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Mapping, Protocol

import httpx

from pubcore.enums import Provider
from pubcore.errors import PublishError
from pubcore.manifest import MediaAsset, VariantSpec


@dataclass(frozen=True)
class PublishContext:
    account_id: str
    credentials: Mapping[str, str]      # the account's env values
    bundle_dir: Path
    http: httpx.Client


@dataclass(frozen=True)
class Published:
    post_id: str
    url: str | None = None


@dataclass(frozen=True)
class Processing:
    handle: dict[str, str]
    poll_after_s: float = 30


@dataclass(frozen=True)
class NativeScheduled:
    post_id: str
    scheduled_for: datetime


PublishOutcome = Published | Processing | NativeScheduled
UnitResult = dict[str, PublishOutcome | PublishError]   # by variant_id


class MediaHost(Protocol):
    """Gives an asset a public HTTPS URL. Needed where a platform only accepts
    media by URL (Instagram images). Implementation is chosen per deployment."""

    def public_url(self, ctx: PublishContext, asset: MediaAsset) -> str: ...
    def release(self, ctx: PublishContext, asset: MediaAsset) -> None: ...


class StaticUrlHost:
    """Assets already hosted elsewhere: asset_id → URL. Used for smoke tests."""

    def __init__(self, urls: Mapping[str, str]):
        self.urls = dict(urls)

    def public_url(self, ctx: PublishContext, asset: MediaAsset) -> str:
        return self.urls[asset.asset_id]

    def release(self, ctx: PublishContext, asset: MediaAsset) -> None:
        pass


class ProviderClient(Protocol):
    provider: Provider

    def publish(self, ctx: PublishContext, variants: list[VariantSpec],
                assets: list[MediaAsset]) -> UnitResult:
        """Publish one unit (a variant or a Meta group). Partial success is allowed."""
        ...

    def cancel_native(self, ctx: PublishContext, post_id: str) -> None: ...
