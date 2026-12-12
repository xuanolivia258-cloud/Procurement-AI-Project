from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

import httpx
import pytest

from app.config import settings
from app.idaas import ORIGIN, SESSION_URL


SITE = ORIGIN + "/ai_procurement"
AUTH = SITE + "/api/auth"


@pytest.fixture
def idaas(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "idaas")
    monkeypatch.setattr(settings, "site_url", SITE)
    monkeypatch.setattr(settings, "initial_admin_ids", "l00123456")
    monkeypatch.setattr(settings, "session_cookie_secure", True)
    monkeypatch.setattr(settings, "session_secret", type(settings.session_secret)("test-only-signing-value"))
    monkeypatch.setattr(settings, "w3_client_id", "")
    client.headers["Host"] = "cari.rnd.huawei.com"
    with patch("app.idaas.httpx.get") as verify:
        yield verify


def identity(uid=" L00123456 "):
    return httpx.Response(200, json={"status": "success", "result": {
        "uid": uid, "displayName": ["cn=王小明"], "givenName": "Alex Wang",
        "sn": "other", "role": "admin",
    }})


def test_login_return_profile_and_local_logout(client, idaas):
    state = client.get(AUTH + "/status").json()
    assert state["mode"] == "idaas" and not state["authenticated"] and state["login_ready"]
    assert state["login_url"] == AUTH + "/login"
    next_path = "/projects?lifecycle=active#budget"
    login = client.get(state["login_url"], params={"next": next_path}, follow_redirects=False)
    location = urlparse(login.headers["location"])
    assert (location.scheme, location.netloc, location.path) == ("https", "login.huawei.com", "/login1/")
    assert parse_qs(location.query) == {"redirect": [AUTH + "/idaas/return"]}
    idaas.assert_not_called()
    client.cookies.set("test_sso", "test-session", domain="cari.rnd.huawei.com", path="/")
    idaas.return_value = identity()
    back = client.get(AUTH + "/idaas/return", follow_redirects=False)
    assert back.headers["location"] == SITE + next_path
    actor = client.get(AUTH + "/status").json()["actor"]
    assert actor == {"id": "l00123456", "name": "王小明", "name_en": "Alex Wang", "role": "admin"}
    assert client.get(AUTH + "/profile").json()["directory_lookup"]["account"] == actor["id"]
    assert client.get(ORIGIN + "/api/access-grants").status_code == 200
    for call in idaas.call_args_list:
        assert call.args == (SESSION_URL,)
        assert call.kwargs["headers"]["Cookie"] == "test_sso=test-session"
        assert call.kwargs["verify"].check_hostname
        assert not call.kwargs["trust_env"] and not call.kwargs["follow_redirects"]
    logout = client.get(AUTH + "/logout", follow_redirects=False)
    assert logout.headers["location"] == SITE + "/?signed_out=1"
    idaas.reset_mock()
    after = client.get(AUTH + "/status").json()
    assert after["signed_out"] and not after["authenticated"]
    assert client.get(AUTH + "/profile").status_code == 401
    idaas.assert_not_called()
    client.get(AUTH + "/login", follow_redirects=False)
    assert client.get(AUTH + "/status").json()["authenticated"]


def test_session_expiry_denial_and_role_recheck(client, idaas):
    client.headers.update({"Cookie": "test_sso=example", "X-User-Name": "l00123456", "Authorization": "unused"})
    idaas.return_value = identity()
    assert client.post(ORIGIN + "/api/projects", json={}).status_code == 409
    client.headers["X-Procurement-Account"] = "l00123456"
    assert client.put(ORIGIN + "/api/access-grants/l00999999", json={
        "employee_id": "l00999999", "role": "member",
    }).status_code == 200
    assert "X-User-Name" not in idaas.call_args.kwargs["headers"]
    assert "Authorization" not in idaas.call_args.kwargs["headers"]
    idaas.return_value = identity("l00999999")
    switched = client.post(ORIGIN + "/api/projects", json={"ceg": "Stale account"})
    assert switched.status_code == 409 and switched.json()["error"]["code"] == "ACCOUNT_CHANGED"
    del client.headers["X-Procurement-Account"]
    assert client.get(ORIGIN + "/api/projects").json()["total"] == 0
    assert client.get(AUTH + "/status").json()["actor"]["role"] == "member"
    assert client.get(ORIGIN + "/api/access-grants").status_code == 403
    idaas.return_value = identity("l00888888")
    assert client.get(AUTH + "/status").json()["error"]["code"] == "ACCESS_DENIED"
    assert client.get(ORIGIN + "/api/projects").status_code == 403
    for expired in (httpx.Response(401, json={"status": "failed", "msg": "Need a valid login!"}),
                    httpx.Response(200, json={"status": "success", "result": None})):
        idaas.return_value = expired
        assert client.get(ORIGIN + "/api/projects").status_code == 401
        assert not client.get(AUTH + "/status").json()["authenticated"]
        back = client.get(AUTH + "/idaas/return", follow_redirects=False)
        assert back.headers["location"] == SITE + "/?auth_error=idaas_session_missing"


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="<html>Sign in</html>"),
    httpx.Response(200, json={"status": "success", "result": {"sn": "l00123456"}}),
    httpx.Response(200, json={"status": "failed", "result": {"uid": "l00123456"}}),
    httpx.Response(302, headers={"Location": "https://example.com/"}),
    httpx.Response(500, json={"status": "success", "result": {"uid": "l00123456"}}),
    httpx.ReadTimeout("unavailable"),
])
def test_verifier_failure_never_grants_access(client, idaas, response):
    idaas.side_effect = [response]
    failure = client.get(AUTH + "/status", headers={"Cookie": "test_sso=private"})
    assert failure.status_code == 503
    assert failure.json()["error"]["code"] == "IDAAS_UNAVAILABLE"
    assert "private" not in failure.text


def test_no_identity_from_headers_and_no_cross_site_writes(client, idaas):
    assert client.get(ORIGIN + "/api/projects", headers={"X-User-Name": "l00123456"}).status_code == 401
    assert client.post(ORIGIN + "/api/projects", headers={
        "Origin": "https://other.example", "Cookie": "test_sso=example",
    }, json={}).status_code == 403
    idaas.assert_not_called()
    client.get(AUTH + "/login", params={"next": "/../another-app"}, follow_redirects=False)
    client.cookies.set("test_sso", "test-session", domain="cari.rnd.huawei.com", path="/")
    idaas.return_value = identity()
    assert client.get(AUTH + "/idaas/return", follow_redirects=False).headers["location"] == SITE + "/"
