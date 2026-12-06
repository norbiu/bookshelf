from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import LoginAttempt, UserSession
from app.auth.service import resolve_client_ip, username_delay
from app.core.config import Settings
from tests.conftest import PASSWORD, USERNAME, FakeClock

COOKIE = "bookshelf_session"


def login(client: TestClient, username: str = USERNAME, password: str = PASSWORD, **kw):
    return client.post("/api/auth/login", json={"username": username, "password": password}, **kw)


def fail(client: TestClient, username: str = USERNAME):
    response = login(client, username, "parola-gresita")
    assert response.status_code == 401
    return response


# --- Login, sessions, logout -----------------------------------------------------------------


def test_login_sets_secure_session_cookie_and_returns_csrf(
    client: TestClient, user: str, settings: Settings
) -> None:
    settings.session_cookie_secure = True
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"] == {"username": USERNAME}
    assert len(body["csrf_token"]) >= 32
    cookie = response.headers["set-cookie"]
    assert f"{COOKIE}=" in cookie
    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "samesite=lax" in cookie.lower()
    assert "Path=/" in cookie
    assert f"Max-Age={30 * 24 * 3600}" in cookie


def test_only_token_hashes_are_stored(client: TestClient, user: str, db: Session) -> None:
    response = login(client)
    token = response.cookies[COOKIE]
    session = db.scalars(select(UserSession)).one()
    assert len(token) >= 43  # 256 bits, URL-safe base64
    assert token not in session.token_hash
    assert response.json()["csrf_token"] != session.csrf_token_hash


@pytest.mark.parametrize("username", [USERNAME, "nu-exista"])
def test_wrong_credentials_give_the_same_generic_error(
    client: TestClient, user: str, username: str
) -> None:
    response = login(client, username, "gresit")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert response.json()["error"]["message"] == "Numele de utilizator sau parola sunt greșite."


def test_me_requires_session_and_returns_same_csrf(client: TestClient, user: str) -> None:
    assert client.get("/api/auth/me").status_code == 401
    csrf = login(client).json()["csrf_token"]
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json() == {"user": {"username": USERNAME}, "csrf_token": csrf}


def test_login_rotates_session_and_revokes_previous(client: TestClient, user: str) -> None:
    first = login(client).cookies[COOKIE]
    second = login(client).cookies[COOKIE]  # the client sends the first cookie along
    assert first != second
    client.cookies.clear()
    client.cookies.set(COOKIE, first)
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set(COOKIE, second)
    assert client.get("/api/auth/me").status_code == 200


def test_session_expires_after_fixed_30_days_despite_activity(
    client: TestClient, user: str, clock: FakeClock
) -> None:
    login(client)
    for _ in range(29):
        clock.advance(days=1)
        assert client.get("/api/auth/me").status_code == 200
    clock.advance(days=1)
    assert client.get("/api/auth/me").status_code == 401


def test_logout_revokes_session_and_replay_is_rejected(client: TestClient, user: str) -> None:
    response = login(client)
    token = response.cookies[COOKIE]
    csrf = response.json()["csrf_token"]
    assert client.post("/api/auth/logout").status_code == 403  # CSRF required
    out = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 204
    assert f'{COOKIE}=""' in out.headers["set-cookie"] or "Max-Age=0" in out.headers["set-cookie"]
    client.cookies.clear()
    client.cookies.set(COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401


# --- CSRF ------------------------------------------------------------------------------------


def test_csrf_required_for_state_changing_requests(client: TestClient, user: str) -> None:
    csrf = login(client).json()["csrf_token"]
    assert client.get("/api/books").status_code == 200
    missing = client.post("/api/books", json={"title": "X"})
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "csrf_failed"
    wrong = client.post("/api/books", json={"title": "X"}, headers={"X-CSRF-Token": "x" * 64})
    assert wrong.status_code == 403
    ok = client.post("/api/books", json={"title": "X"}, headers={"X-CSRF-Token": csrf})
    assert ok.status_code == 201


def test_csrf_token_of_another_session_rejected(client: TestClient, user: str) -> None:
    old_csrf = login(client).json()["csrf_token"]
    login(client)
    response = client.post("/api/books", json={"title": "X"}, headers={"X-CSRF-Token": old_csrf})
    assert response.status_code == 403


def test_unauthenticated_requests_rejected(client: TestClient) -> None:
    assert client.get("/api/books").status_code == 401
    response = client.post("/api/books", json={"title": "X"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


# --- Per-IP limit ----------------------------------------------------------------------------


def test_per_ip_limit_with_retry_after_until_window_ends(
    client: TestClient, user: str, clock: FakeClock, db: Session
) -> None:
    # Different usernames so no per-username delay is involved.
    for i in range(5):
        fail(client, f"u{i}")
        clock.advance(minutes=1)
    # Now 5 minutes after the first failure.
    limited = login(client)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert limited.headers["Retry-After"] == str(10 * 60)
    # Refused requests are not recorded.
    assert db.scalar(select(func.count()).select_from(LoginAttempt)) == 5

    clock.advance(seconds=10 * 60 - 1)
    assert login(client).status_code == 429
    assert login(client).headers["Retry-After"] == "1"
    clock.advance(seconds=1)
    # The oldest failure has left the window: correct password accepted.
    assert login(client).status_code == 200


def test_forwarded_header_ignored_from_untrusted_peer(client: TestClient, user: str) -> None:
    for i in range(5):
        fail(client, f"u{i}")
    assert login(client, headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 429


def test_successful_login_resets_ip_and_username_counters(
    client: TestClient, user: str, clock: FakeClock
) -> None:
    for _ in range(4):
        fail(client)
    assert clock.sleeps == [1.0]
    assert login(client).status_code == 200  # delayed 2 s, then accepted
    assert clock.sleeps == [1.0, 2.0]
    clock.sleeps.clear()
    clock.advance(seconds=1)
    for _ in range(3):
        fail(client)
    assert clock.sleeps == []  # username counter restarted
    fail(client)
    fail(client)  # 5 failures since the success: still allowed (IP counter restarted)
    assert login(client).status_code == 429


# --- Per-username progressive delay ----------------------------------------------------------


def test_progressive_delays_capped_at_maximum(
    client: TestClient, user: str, clock: FakeClock, settings: Settings
) -> None:
    settings.login_max_failures_per_ip = 1000
    for _ in range(10):
        fail(client)
    assert clock.sleeps == [1, 2, 4, 8, 16, 30, 30]


def test_delay_applies_to_correct_password_too(
    client: TestClient, user: str, clock: FakeClock, settings: Settings
) -> None:
    settings.login_max_failures_per_ip = 1000
    for _ in range(5):
        fail(client)
    clock.sleeps.clear()
    wrong = login(client, password="gresit")
    right = login(client)
    assert wrong.status_code == 401
    assert right.status_code == 200
    assert clock.sleeps == [4, 8]  # same schedule for both


def test_delay_applies_to_unknown_usernames(
    client: TestClient, clock: FakeClock, settings: Settings
) -> None:
    settings.login_max_failures_per_ip = 1000
    for _ in range(4):
        fail(client, "nimeni")
    assert clock.sleeps == [1]


def test_correct_password_accepted_despite_failures_from_other_ips(
    client: TestClient, user: str, clock: FakeClock, db: Session
) -> None:
    for i in range(50):
        db.add(
            LoginAttempt(
                client_ip=f"198.51.100.{i}",
                username=USERNAME,
                succeeded=False,
                attempted_at=clock() - timedelta(seconds=i),
            )
        )
    db.commit()
    response = login(client)
    assert response.status_code == 200
    assert clock.sleeps == [30]


def test_old_failures_outside_window_do_not_count(
    client: TestClient, user: str, clock: FakeClock
) -> None:
    for i in range(4):
        fail(client, f"x{i}")
    clock.advance(minutes=15)
    for i in range(4):
        fail(client, f"y{i}")
    assert login(client, "z", "gresit").status_code == 401  # 5th counted failure
    assert login(client).status_code == 429


@pytest.mark.parametrize(
    ("failures", "expected"),
    [(0, 0), (2, 0), (3, 1), (4, 2), (5, 4), (8, 30), (500, 30)],
)
def test_username_delay_formula(failures: int, expected: float) -> None:
    assert username_delay(failures, Settings()) == expected


# --- Client IP resolution ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("peer", "xff", "trusted", "expected"),
    [
        ("203.0.113.5", "1.2.3.4", "", "203.0.113.5"),  # no trusted proxies: header ignored
        ("172.28.0.2", "1.2.3.4", "172.28.0.0/24", "1.2.3.4"),
        ("172.28.0.2", "9.9.9.9, 1.2.3.4", "172.28.0.0/24", "1.2.3.4"),  # spoofed left hop
        ("172.28.0.2", "1.2.3.4, 10.0.0.1", "172.28.0.0/24,10.0.0.1", "1.2.3.4"),
        ("203.0.113.5", "1.2.3.4", "172.28.0.0/24", "203.0.113.5"),  # untrusted peer
        ("172.28.0.2", None, "172.28.0.0/24", "172.28.0.2"),
    ],
)
def test_resolve_client_ip(peer: str, xff: str | None, trusted: str, expected: str) -> None:
    assert resolve_client_ip(peer, xff, Settings(trusted_proxies=trusted)) == expected
