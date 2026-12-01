"""Meta connection: Facebook Page + linked Instagram professional account.

Step 1 of D14 (Connection → Connector → Plug). This module only obtains and
verifies credentials. Every call here is read-only; nothing is ever posted.

Token chain (either entry point):
    System User token (Business portfolio, expiry "Never")          ← preferred
    short-lived user token (Graph API Explorer, ~1-2 h)
      → long-lived user token (fb_exchange_token, ~60 days)
    → Page access token from /me/accounts (no expiry)
The Page token is the only publishing credential stored.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import httpx

from pubcore.connections.base import ConnectionReport
from pubcore.connections.envfile import load_env, save_env
from pubcore.enums import Provider
from pubcore.errors import AuthError, FatalError, RetryableError
from pubcore.platforms.meta.graph import DEFAULT_VERSION, GRAPH_URL, RATE_LIMIT_CODES, parse


# The connection itself (obtaining the Page token, publishing to Instagram).
REQUIRED_SCOPES = (
    "pages_show_list",
    "instagram_basic",
    "instagram_content_publish",
)

# What each surface needs to publish. Nothing here reads a profile.
# If Meta rejects a write for a permission not listed, the connector's
# MissingPermissionError names it and it is added here only by decision.
SURFACE_SCOPES = {
    "facebook": ("pages_manage_posts", "pages_read_engagement"),
    "instagram": ("instagram_basic", "instagram_content_publish"),
}

# Scope → which stored id it must be granted on (checked via granular_scopes).
TARGETED_SCOPES = {
    "pages_manage_posts": "META_PAGE_ID",
    "instagram_content_publish": "META_IG_USER_ID",
}



@dataclass(frozen=True)
class TokenInfo:
    valid: bool
    type: str | None
    scopes: frozenset[str]
    expires_at: datetime | None            # None → never expires
    data_access_expires_at: datetime | None
    app_id: str | None
    profile_id: str | None                 # for PAGE tokens: the page id
    targets: dict[str, frozenset[str] | None]   # scope → target ids (None = not restricted)


@dataclass(frozen=True)
class PageInfo:
    id: str
    name: str
    access_token: str
    tasks: tuple[str, ...]
    ig_user_id: str | None


def _ts(value: int | None) -> datetime | None:
    return datetime.fromtimestamp(value, tz=timezone.utc) if value else None


class MetaGraph:
    """Minimal read-only Graph API access for the connection step."""

    def __init__(self, http: httpx.Client, version: str = DEFAULT_VERSION):
        self.http = http
        self.base = f"{GRAPH_URL}/{version}"

    def get(self, path: str, **params) -> dict:
        resp = self.http.get(f"{self.base}/{path.lstrip('/')}", params=params, timeout=30)
        return _parse(resp)

    def exchange_user_token(self, app_id: str, app_secret: str, short_token: str) -> str:
        data = self.get(
            "oauth/access_token",
            grant_type="fb_exchange_token",
            client_id=app_id,
            client_secret=app_secret,
            fb_exchange_token=short_token,
        )
        return data["access_token"]

    def debug_token(self, token: str, app_id: str, app_secret: str) -> TokenInfo:
        data = self.get(
            "debug_token", input_token=token, access_token=f"{app_id}|{app_secret}"
        ).get("data", {})
        return TokenInfo(
            valid=bool(data.get("is_valid")),
            type=data.get("type"),
            scopes=frozenset(data.get("scopes", [])),
            expires_at=_ts(data.get("expires_at")),
            data_access_expires_at=_ts(data.get("data_access_expires_at")),
            app_id=data.get("app_id"),
            profile_id=data.get("profile_id"),
            targets={
                g["scope"]: frozenset(g["target_ids"]) if g.get("target_ids") else None
                for g in data.get("granular_scopes", [])
            },
        )

    def list_pages(self, user_token: str) -> list[PageInfo]:
        data = self.get(
            "me/accounts",
            access_token=user_token,
            fields="id,name,access_token,tasks,instagram_business_account{id}",
            limit=100,
        )
        pages = []
        for p in data.get("data", []):
            ig = p.get("instagram_business_account") or {}
            pages.append(PageInfo(
                id=p["id"], name=p.get("name", ""), access_token=p.get("access_token", ""),
                tasks=tuple(p.get("tasks", [])),
                ig_user_id=ig.get("id"),
            ))
        return pages


_parse = parse   # shared Graph error mapping (pubcore.platforms.meta.graph)


# ---------------------------------------------------------------------------
# Setup (interactive) and check (non-interactive)
# ---------------------------------------------------------------------------

Ask = Callable[[str], str]


def setup(env_path: Path, http: httpx.Client, ask: Ask, ask_secret: Ask,
          say: Callable[[str], None] = print) -> ConnectionReport:
    """Interactive: turn a short-lived Explorer token into stored Page credentials."""
    env = load_env(env_path)
    version = env.get("META_GRAPH_VERSION") or DEFAULT_VERSION
    graph = MetaGraph(http, version)

    app_id = ask(f"Meta App ID [{env.get('META_APP_ID', '')}]: ").strip() or env.get("META_APP_ID", "")
    app_secret = ask_secret("Meta App Secret (hidden, Enter keeps the stored one): ").strip() \
        or env.get("META_APP_SECRET", "")
    given_token = ask_secret("System User token, or a User token from Graph API Explorer (hidden): ").strip()
    if not (app_id and app_secret and given_token):
        raise FatalError("App ID, App Secret and a token are all required.")

    info = graph.debug_token(given_token, app_id, app_secret)
    if not info.valid:
        raise AuthError("The token is not valid for this app (check the App ID / token pairing).")
    if info.expires_at is None:
        user_token = given_token                     # System User token: never expires
        say(f"Token type {info.type}, no expiry: using it directly.")
    else:
        user_token = graph.exchange_user_token(app_id, app_secret, given_token)
        info = graph.debug_token(user_token, app_id, app_secret)
        say("Short-lived token exchanged for a long-lived one.")
    missing = [s for s in REQUIRED_SCOPES if s not in info.scopes]
    if missing:
        say(f"! The user token is missing scopes: {', '.join(missing)}. "
            "Regenerate it (System User → Generate token, or Graph API Explorer) with those ticked.")

    pages = graph.list_pages(user_token)
    if not pages:
        raise FatalError(
            "No Facebook Pages visible to this token. In the login dialog, make sure the "
            "your Page (and its Instagram account) are selected; if the Page belongs to "
            "a business portfolio, add the business_management permission."
        )
    for i, p in enumerate(pages, 1):
        ig = f"IG {p.ig_user_id}" if p.ig_user_id else "no linked Instagram"
        say(f"  {i}. {p.name} (page {p.id}) — {ig}")
    choice = 1
    if len(pages) > 1:
        choice = int(ask(f"Select page [1-{len(pages)}]: ").strip() or "1")
    page = pages[choice - 1]
    if not page.ig_user_id:
        raise FatalError(
            f"Page '{page.name}' has no linked Instagram professional account. Link it in "
            "Meta Business Suite → Settings → Instagram accounts (the IG account must be "
            "Business or Creator), then run setup again."
        )

    save_env(env_path, {
        "META_GRAPH_VERSION": version,
        "META_APP_ID": app_id,
        "META_APP_SECRET": app_secret,
        "META_PAGE_ID": page.id,
        "META_PAGE_NAME": page.name,
        "META_PAGE_TOKEN": page.access_token,
        "META_IG_USER_ID": page.ig_user_id,
    })
    say(f"Saved Meta credentials to {env_path} (mode 600).")
    return check(env_path, http)


def check(env_path: Path, http: httpx.Client) -> ConnectionReport:
    """Verify stored credentials against the live API. Read-only."""
    env = load_env(env_path)
    report = ConnectionReport(Provider.META)
    keys = ("META_APP_ID", "META_APP_SECRET", "META_PAGE_ID", "META_PAGE_TOKEN", "META_IG_USER_ID")
    missing_keys = [k for k in keys if not env.get(k)]
    if not report.add("credentials file", not missing_keys,
                      f"missing {', '.join(missing_keys)}" if missing_keys else str(env_path)):
        return report

    graph = MetaGraph(http, env.get("META_GRAPH_VERSION") or DEFAULT_VERSION)
    page_id, page_token, ig_id = env["META_PAGE_ID"], env["META_PAGE_TOKEN"], env["META_IG_USER_ID"]

    try:
        info = graph.debug_token(page_token, env["META_APP_ID"], env["META_APP_SECRET"])
    except AuthError as e:
        report.add("page token", False, str(e))
        return report

    # 1. Token introspection (app token only). No Page or Instagram profile is read.
    report.add("page token valid", info.valid and info.type == "PAGE",
               f"type={info.type}" if info.valid else "invalid or revoked")
    report.add("page token belongs to page", info.profile_id == page_id,
               env.get("META_PAGE_NAME", "") if info.profile_id == page_id
               else f"token is for {info.profile_id}, env has {page_id}")
    missing = [s for s in REQUIRED_SCOPES if s not in info.scopes]
    report.add("required scopes", not missing, f"missing {', '.join(missing)}" if missing else "all granted")
    for scope, key in TARGETED_SCOPES.items():
        if scope not in info.scopes:
            continue
        targets = info.targets.get(scope)
        ok = targets is None or env[key] in targets
        report.add(f"{scope} covers {key.removeprefix('META_').lower()}", ok,
                   "ok" if ok else f"granted on {sorted(targets)}, need {env[key]}")
    report.token_expires_at = info.expires_at
    report.identity = f"{env.get('META_PAGE_NAME', page_id)} (page {page_id}) + IG {ig_id}"

    # 2. Surfaces: which ones Meta will accept writes for, from the granted scopes.
    for surface, needed in SURFACE_SCOPES.items():
        lacking = [s for s in needed if s not in info.scopes]
        report.surfaces[surface] = not lacking
        report.add(f"{surface} publishing", not lacking,
                   "available" if not lacking else f"unavailable: Meta requires {', '.join(lacking)}",
                   required=False)

    # 3. Instagram publishing quota: not a profile read, confirms publish access + budget.
    try:
        limit = graph.get(f"{ig_id}/content_publishing_limit", access_token=page_token,
                          fields="config,quota_usage")
        row = (limit.get("data") or [{}])[0]
        total = (row.get("config") or {}).get("quota_total", "?")
        report.add("instagram publishing quota", True,
                   f"used {row.get('quota_usage', 0)}/{total} posts in the last 24 h")
    except (AuthError, FatalError, RetryableError) as e:
        report.add("instagram publishing quota", False, str(e)[:160])
    return report
