import os
import stat

import httpx
import pytest
import respx

from pubcore.connections import meta
from pubcore.connections.envfile import describe, load_env, save_env
from pubcore.errors import AuthError, FatalError

G = f"{meta.GRAPH_URL}/{meta.DEFAULT_VERSION}"
ALL_SCOPES = sorted({s for scopes in meta.SURFACE_SCOPES.values() for s in scopes} | set(meta.REQUIRED_SCOPES))


def test_save_env_is_private_and_merges(tmp_path):
    env = tmp_path / ".env"
    save_env(env, {"A": "1", "META_PAGE_TOKEN": "secret"})
    save_env(env, {"B": "2"})
    assert load_env(env) == {"A": "1", "B": "2", "META_PAGE_TOKEN": "secret"}
    assert stat.S_IMODE(os.stat(env).st_mode) == 0o600
    assert "secret" not in describe(load_env(env))


def _page_token_data(scopes=ALL_SCOPES, ig_target="17841", profile="111"):
    return {"data": {
        "is_valid": True, "type": "PAGE", "scopes": scopes, "expires_at": 0, "app_id": "app",
        "profile_id": profile,
        "granular_scopes": [{"scope": "pages_manage_posts", "target_ids": ["111"]},
                            {"scope": "instagram_content_publish", "target_ids": [ig_target]}]}}


def _mock_page_reads(router, *, scopes=ALL_SCOPES, ig_target="17841"):
    router.get(f"{G}/debug_token").respond(json=_page_token_data(scopes, ig_target))
    router.get(f"{G}/17841/content_publishing_limit").respond(json={
        "data": [{"quota_usage": 0, "config": {"quota_total": 100}}]})


@pytest.fixture
def env(tmp_path):
    path = tmp_path / ".env"
    save_env(path, {"META_APP_ID": "app", "META_APP_SECRET": "s", "META_PAGE_ID": "111",
                    "META_PAGE_TOKEN": "pt", "META_IG_USER_ID": "17841",
                    "META_PAGE_NAME": "Beavertown", "META_IG_USERNAME": "beavertown"})
    return path


@respx.mock
def test_check_ok(env):
    _mock_page_reads(respx)
    with httpx.Client() as http:
        report = meta.check(env, http)
    assert report.ok, report.render()
    assert report.token_expires_at is None
    assert report.surfaces == {"facebook": True, "instagram": True}


@respx.mock
def test_check_reports_missing_scope_and_wrong_target(env):
    granted = [s for s in ALL_SCOPES if s != "instagram_basic"]
    _mock_page_reads(respx, scopes=granted, ig_target="999")
    with httpx.Client() as http:
        report = meta.check(env, http)
    assert not report.ok
    failed = {i.name for i in report.items if not i.ok and i.required}
    assert failed == {"required scopes", "instagram_content_publish covers ig_user_id"}


@respx.mock
def test_check_reads_no_profile_and_reports_surfaces(env):
    """Profile reads would fail the test; Facebook unavailable without pages_manage_posts."""
    granted = [s for s in ALL_SCOPES if s != "pages_manage_posts"]
    respx.get(f"{G}/debug_token").respond(json=_page_token_data(granted))
    respx.get(f"{G}/17841/content_publishing_limit").respond(json={
        "data": [{"quota_usage": 0, "config": {"quota_total": 100}}]})
    with httpx.Client() as http:
        report = meta.check(env, http)          # respx rejects any unmocked GET (e.g. /111, /17841)
    assert report.ok, report.render()
    assert report.surfaces == {"facebook": False, "instagram": True}


def test_check_missing_file(tmp_path):
    with httpx.Client() as http:
        report = meta.check(tmp_path / "nope.env", http)
    assert not report.ok


@respx.mock
def test_graph_error_mapping():
    respx.get(f"{G}/me").respond(400, json={"error": {"message": "expired", "code": 190}})
    respx.get(f"{G}/bad").respond(400, json={"error": {"message": "nope", "code": 100}})
    with httpx.Client() as http:
        g = meta.MetaGraph(http)
        with pytest.raises(AuthError):
            g.get("me")
        with pytest.raises(FatalError):
            g.get("bad")


def _debug(expires_at):
    return httpx.Response(200, json={"data": {
        "is_valid": True, "type": "USER", "scopes": ALL_SCOPES, "expires_at": expires_at, "app_id": "app"}})


def _page_debug():
    return httpx.Response(200, json=_page_token_data())


@pytest.mark.parametrize("token_expires_at, exchanged", [(0, False), (1_900_000_000, True)])
def test_setup_stores_page_credentials(tmp_path, token_expires_at, exchanged):
    env = tmp_path / ".env"
    with respx.mock(assert_all_called=False) as router:
        _mock_page_reads(router)
        debug_calls = [_debug(token_expires_at)] + ([_debug(1_900_000_000)] if exchanged else []) + [_page_debug()]
        router.get(f"{G}/debug_token").mock(side_effect=debug_calls)
        oauth = router.get(f"{G}/oauth/access_token").respond(json={"access_token": "long"})
        router.get(f"{G}/me/accounts").respond(json={"data": [{
            "id": "111", "name": "Beavertown", "access_token": "pt", "tasks": ["CREATE_CONTENT"],
            "instagram_business_account": {"id": "17841", "username": "beavertown"}}]})
        answers = iter(["app"])
        secrets = iter(["s", "given"])
        with httpx.Client() as http:
            report = meta.setup(env, http, lambda _: next(answers), lambda _: next(secrets), say=lambda _: None)
        assert oauth.called is exchanged
    assert report.ok, report.render()
    stored = load_env(env)
    assert stored["META_PAGE_TOKEN"] == "pt" and stored["META_IG_USER_ID"] == "17841"
