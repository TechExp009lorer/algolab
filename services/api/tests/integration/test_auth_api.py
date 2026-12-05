from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from algolab.db.session import session_scope
from algolab.models import User, UserSession, VirtualAccount
from tests.integration.conftest import API, PASSWORD, register


def test_register_sets_secure_cookies_and_creates_virtual_account(client: TestClient) -> None:
    resp = client.post(
        f"{API}/auth/register", json={"email": "Alice@Example.com", "password": PASSWORD, "display_name": " Alice "}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["display_name"] == "Alice"
    assert body["settings"]["theme"] == "dark"
    cookies = resp.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith("algolab_session="))
    csrf_cookie = next(c for c in cookies if c.startswith("algolab_csrf="))
    assert "HttpOnly" in session_cookie and "SameSite=lax" in session_cookie
    assert "HttpOnly" not in csrf_cookie
    with session_scope() as db:
        user = db.scalar(select(User).where(User.email == "alice@example.com"))
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")  # never plaintext
        main = db.scalar(select(VirtualAccount).where(VirtualAccount.user_id == user.id))
        assert main is not None and main.kind == "main" and main.cash_balance == 100000
        token = client.cookies.get("algolab_session")
        stored = db.scalars(select(UserSession.token_hash).where(UserSession.user_id == user.id)).all()
        assert token not in stored and len(stored) == 1  # only the SHA-256 hash is stored


def test_duplicate_and_invalid_registration(client: TestClient) -> None:
    register(client, email="dup@example.com")
    resp = client.post(
        f"{API}/auth/register", json={"email": "dup@example.com", "password": PASSWORD, "display_name": "x"}
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"
    weak = client.post(
        f"{API}/auth/register", json={"email": "w@example.com", "password": "short", "display_name": "x"}
    )
    assert weak.status_code == 422
    letters = client.post(
        f"{API}/auth/register", json={"email": "l@example.com", "password": "onlyletterspassword", "display_name": "x"}
    )
    assert letters.status_code == 422 and "letter and one number" in letters.json()["error"]["message"]
    bad_email = client.post(f"{API}/auth/register", json={"email": "nope", "password": PASSWORD, "display_name": "x"})
    assert bad_email.status_code == 422
    extra = client.post(
        f"{API}/auth/register",
        json={"email": "e@example.com", "password": PASSWORD, "display_name": "x", "is_admin": True},
    )
    assert extra.status_code == 422


def test_login_logout_and_session_revocation(app: FastAPI) -> None:
    with TestClient(app) as a:
        register(a, email="bob@example.com")
    with TestClient(app) as c:
        assert c.get(f"{API}/auth/me").status_code == 401
        bad = c.post(f"{API}/auth/login", json={"email": "bob@example.com", "password": "WrongPassword1"})
        assert bad.status_code == 401 and bad.json()["error"]["message"] == "Invalid email or password"
        unknown = c.post(f"{API}/auth/login", json={"email": "ghost@example.com", "password": PASSWORD})
        assert unknown.status_code == 401 and unknown.json()["error"]["message"] == "Invalid email or password"
        ok = c.post(f"{API}/auth/login", json={"email": "BOB@example.com", "password": PASSWORD})
        assert ok.status_code == 200
        c.headers["X-CSRF-Token"] = ok.json()["csrf_token"]
        assert c.get(f"{API}/auth/me").json()["user"]["email"] == "bob@example.com"
        old_token = c.cookies.get("algolab_session")
        assert c.post(f"{API}/auth/logout").status_code == 204
        assert c.get(f"{API}/auth/me").status_code == 401
        c.cookies.set("algolab_session", old_token)  # replaying a revoked token must fail
        replay = c.get(f"{API}/auth/me")
        assert replay.status_code == 401
        # the stale cookie is cleared by the response
        assert any(h.startswith("algolab_session=") and "Max-Age=0" in h for h in replay.headers.get_list("set-cookie"))


def test_refresh_rotates_token(user_client: TestClient) -> None:
    old = user_client.cookies.get("algolab_session")
    resp = user_client.post(f"{API}/auth/refresh")
    assert resp.status_code == 200
    new = user_client.cookies.get("algolab_session")
    assert new and new != old
    user_client.headers["X-CSRF-Token"] = resp.json()["csrf_token"]
    assert user_client.get(f"{API}/auth/me").status_code == 200
    with TestClient(user_client.app) as replay:
        replay.cookies.set("algolab_session", old)
        assert replay.get(f"{API}/auth/me").status_code == 401


def test_csrf_required_for_state_changes(user_client: TestClient) -> None:
    token = user_client.headers.pop("X-CSRF-Token")
    missing = user_client.patch(f"{API}/me/settings", json={"theme": "light"})
    assert missing.status_code == 403 and missing.json()["error"]["code"] == "forbidden"
    wrong = user_client.patch(f"{API}/me/settings", json={"theme": "light"}, headers={"X-CSRF-Token": "0" * 64})
    assert wrong.status_code == 403
    ok = user_client.patch(f"{API}/me/settings", json={"theme": "light"}, headers={"X-CSRF-Token": token})
    assert ok.status_code == 200 and ok.json()["theme"] == "light"
    # safe methods do not need the token
    assert user_client.get(f"{API}/me/settings").status_code == 200


def test_login_rate_limit(client: TestClient) -> None:
    register(client, email="rl@example.com")
    statuses = [
        client.post(f"{API}/auth/login", json={"email": "rl@example.com", "password": "WrongPassword1"}).status_code
        for _ in range(11)
    ]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
    last = client.post(f"{API}/auth/login", json={"email": "rl@example.com", "password": PASSWORD})
    assert last.status_code == 429  # even the right password is throttled during the window
    assert int(last.headers["Retry-After"]) > 0


def test_settings_validation_and_profile(user_client: TestClient) -> None:
    assert user_client.patch(f"{API}/me/settings", json={"display_timezone": "Mars/Base"}).status_code == 422
    assert user_client.patch(f"{API}/me/settings", json={"default_fee_bps": "-1"}).status_code == 422
    ok = user_client.patch(
        f"{API}/me/settings", json={"display_timezone": "Asia/Kolkata", "default_starting_capital": "25000"}
    )
    assert ok.status_code == 200
    assert ok.json()["display_timezone"] == "Asia/Kolkata" and ok.json()["default_starting_capital"] == "25000"
    prof = user_client.patch(f"{API}/me/profile", json={"display_name": "New Name"})
    assert prof.status_code == 200 and prof.json()["display_name"] == "New Name"


def test_change_password_revokes_other_sessions(app: FastAPI) -> None:
    with TestClient(app) as first, TestClient(app) as second:
        register(first, email="pw@example.com")
        login = second.post(f"{API}/auth/login", json={"email": "pw@example.com", "password": PASSWORD})
        assert login.status_code == 200
        bad = first.post(f"{API}/me/password", json={"current_password": "nope", "new_password": "NewPassword456"})
        assert bad.status_code == 422
        ok = first.post(f"{API}/me/password", json={"current_password": PASSWORD, "new_password": "NewPassword456"})
        assert ok.status_code == 204
        assert first.get(f"{API}/auth/me").status_code == 200  # current session kept
        assert second.get(f"{API}/auth/me").status_code == 401  # other sessions revoked
        relog = second.post(f"{API}/auth/login", json={"email": "pw@example.com", "password": "NewPassword456"})
        assert relog.status_code == 200


def test_health_endpoints(client: TestClient) -> None:
    assert client.get(f"{API}/health/live").json()["status"] == "ok"
    ready = client.get(f"{API}/health/ready")
    assert ready.status_code in (200, 503)
    assert ready.json()["checks"]["database"]["ok"] is True
    assert ready.headers["X-Request-ID"]
    assert ready.headers["X-Content-Type-Options"] == "nosniff"
