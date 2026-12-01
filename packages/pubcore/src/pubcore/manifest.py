"""BundleManifest: the contract between any producer and pubd (schema_version 1)."""
import hashlib
from pathlib import Path
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, model_validator

from pubcore.enums import (PROVIDER_OF, AssetRole, Delivery, Format, MediaKind, Platform,
                           Provider, ReviewStatus)
from pubcore.hashing import canonical_json, file_sha256


class MediaAsset(BaseModel):
    asset_id: str
    kind: MediaKind
    role: AssetRole = AssetRole.PRIMARY
    path: str                           # relative to the bundle dir
    sha256: str
    bytes: int
    mime: str
    width: int | None = None
    height: int | None = None
    duration_s: float | None = None
    order: int = 0

    @classmethod
    def from_file(cls, asset_id: str, bundle_dir: Path, rel_path: str, kind: MediaKind,
                  mime: str, **extra: Any) -> "MediaAsset":
        full = bundle_dir / rel_path
        return cls(asset_id=asset_id, kind=kind, path=rel_path, sha256=file_sha256(full),
                   bytes=full.stat().st_size, mime=mime, **extra)


class AudioCredit(BaseModel):
    source: Literal["own", "none"] = "none"
    track_id: str | None = None


class VariantSpec(BaseModel):
    variant_id: str
    platform: Platform
    format: Format
    lang: str
    asset_ids: list[str]
    caption: str
    publish_at: AwareDatetime
    delivery: Delivery = Delivery.TIMED
    group: str | None = None            # Meta bundled-post group
    audio: AudioCredit = AudioCredit()
    first_comment: str | None = None

    @property
    def provider(self) -> Provider:
        return PROVIDER_OF[self.platform]


class ReviewCheck(BaseModel):
    check: str
    status: ReviewStatus
    reason: str = ""


class ReviewResult(BaseModel):
    status: ReviewStatus
    checks: list[ReviewCheck] = []


class Approval(BaseModel):
    variant_id: str
    approved_by: str
    approved_at: AwareDatetime
    content_hash: str
    method: Literal["quick_clean", "individual", "cli"]


class BundleManifest(BaseModel):
    schema_version: Literal[1] = 1
    bundle_id: str
    account_id: str
    batch_id: str
    slot_id: str
    created_at: AwareDatetime
    assets: list[MediaAsset]
    variants: list[VariantSpec]
    review: dict[str, ReviewResult] = {}
    approvals: list[Approval] = []
    meta: dict[str, Any] = {}

    @model_validator(mode="after")
    def _refs_valid(self) -> "BundleManifest":
        asset_ids = {a.asset_id for a in self.assets}
        if len(asset_ids) != len(self.assets):
            raise ValueError("duplicate asset_id")
        seen: set[str] = set()
        for v in self.variants:
            if v.variant_id in seen:
                raise ValueError(f"duplicate variant_id {v.variant_id}")
            seen.add(v.variant_id)
            missing = set(v.asset_ids) - asset_ids
            if missing:
                raise ValueError(f"{v.variant_id} references unknown assets {sorted(missing)}")
        for gid, members in self.groups().items():
            if any(m.provider is not Provider.META for m in members):
                raise ValueError(f"group {gid} contains non-Meta variants")
            if len({(m.lang, m.publish_at, tuple(m.asset_ids)) for m in members}) != 1:
                raise ValueError(f"group {gid} members differ in lang, publish_at or assets")
        return self

    def content_hash(self) -> str:
        payload = {"assets": [a.model_dump(mode="json") for a in self.assets],
                   "variants": [v.model_dump(mode="json") for v in self.variants]}
        return hashlib.sha256(canonical_json(payload)).hexdigest()

    def asset(self, asset_id: str) -> MediaAsset:
        return next(a for a in self.assets if a.asset_id == asset_id)

    def approved_variants(self) -> list[VariantSpec]:
        h = self.content_hash()
        ok = {a.variant_id for a in self.approvals if a.content_hash == h}
        return [v for v in self.variants if v.variant_id in ok]

    def groups(self) -> dict[str, list[VariantSpec]]:
        out: dict[str, list[VariantSpec]] = {}
        for v in self.variants:
            if v.group:
                out.setdefault(v.group, []).append(v)
        return out
