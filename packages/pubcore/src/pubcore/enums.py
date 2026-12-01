"""Shared enumerations for the publishing contract.

Providers are added only when a project needs them (YouTube, TikTok, ...).
Adding one means: a Provider value, a connections/<provider>.py, a
platforms/<provider>.py and capability entries. Nothing else changes.
"""
from enum import StrEnum


class Platform(StrEnum):
    """A surface a post appears on."""
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    LINKEDIN = "linkedin"


class Provider(StrEnum):
    """Who we talk to. One connection, one client and one lane per provider."""
    META = "meta"            # Instagram + Facebook via the Page-linked Graph API
    LINKEDIN = "linkedin"
    TELEGRAM = "telegram"    # notifications only, never a publishing target


PROVIDER_OF: dict[Platform, Provider] = {
    Platform.INSTAGRAM: Provider.META,
    Platform.FACEBOOK: Provider.META,
    Platform.LINKEDIN: Provider.LINKEDIN,
}


class Format(StrEnum):
    FEED_IMAGE = "feed_image"
    CAROUSEL = "carousel"
    STORY_IMAGE = "story_image"
    STORY_VIDEO = "story_video"
    REEL = "reel"
    VIDEO = "video"            # LinkedIn / FB feed video
    DOCUMENT = "document"      # LinkedIn PDF carousel
    TEXT = "text"


class MediaKind(StrEnum):
    IMAGE = "image"
    VIDEO = "video"
    PDF = "pdf"
    AUDIO = "audio"


class AssetRole(StrEnum):
    PRIMARY = "primary"
    SLIDE = "slide"
    COVER = "cover"


class Delivery(StrEnum):
    TIMED = "timed"            # pubd publishes at publish_at
    NATIVE = "native"          # handed to the platform scheduler ahead of time


class ReviewStatus(StrEnum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
