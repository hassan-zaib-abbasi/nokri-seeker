import httpx
from fastapi import FastAPI

from app.core.config import Settings
from app.modules.users.public import UsersPort, UserStatus
from tests.conftest import Account, bearer, login


async def test_login_sets_refresh_cookie_and_returns_access_token(
    client: httpx.AsyncClient, user_account: Account, settings: Settings
) -> None:
    response = await client.post(
        "/auth/login", json={"email": user_account.email, "password": user_account.password}
    )
    assert response.status_code == 200
    assert response.json()["access_token"]
    cookie_header = response.headers["set-cookie"]
    assert settings.REFRESH_COOKIE_NAME in cookie_header
    assert "HttpOnly" in cookie_header


async def test_wrong_password_and_unknown_email_look_identical(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    wrong = await client.post(
        "/auth/login", json={"email": user_account.email, "password": "nope-nope"}
    )
    unknown = await client.post(
        "/auth/login", json={"email": "ghost@nokriseeker.app", "password": "nope-nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["code"] == unknown.json()["error"]["code"] == "invalid_credentials"


async def test_refresh_rotates_and_detects_reuse(
    client: httpx.AsyncClient, user_account: Account, settings: Settings
) -> None:
    await login(client, user_account)
    original = client.cookies.get(settings.REFRESH_COOKIE_NAME)

    rotated = await client.post("/auth/refresh")
    assert rotated.status_code == 200
    latest = client.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert latest != original

    client.cookies.set(settings.REFRESH_COOKIE_NAME, original)  # type: ignore[arg-type]
    reused = await client.post("/auth/refresh")
    assert reused.status_code == 401

    client.cookies.set(settings.REFRESH_COOKIE_NAME, latest)  # type: ignore[arg-type]
    after_reuse = await client.post("/auth/refresh")
    assert after_reuse.status_code == 401, "reuse must revoke the whole token family"


async def test_logout_revokes_refresh_token(
    client: httpx.AsyncClient, user_account: Account, settings: Settings
) -> None:
    await login(client, user_account)
    token = client.cookies.get(settings.REFRESH_COOKIE_NAME)
    assert (await client.post("/auth/logout")).status_code == 204
    client.cookies.set(settings.REFRESH_COOKIE_NAME, token)  # type: ignore[arg-type]
    assert (await client.post("/auth/refresh")).status_code == 401


async def test_forced_password_change_blocks_until_changed(
    client: httpx.AsyncClient, app: FastAPI, user_account: Account
) -> None:
    users: UsersPort = app.state.container.resolve(UsersPort)
    await users.reset_password(user_account.id, user_account.password, must_change=True)
    token = await login(client, user_account)

    blocked = await client.patch("/users/me", json={"full_name": "X"}, headers=bearer(token))
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "password_change_required"
    assert (await client.get("/users/me", headers=bearer(token))).status_code == 200

    changed = await client.post(
        "/auth/change-password",
        json={"current_password": user_account.password, "new_password": "Brand-New-Pass9"},
        headers=bearer(token),
    )
    assert changed.status_code == 200
    new_token = changed.json()["access_token"]
    assert changed.json()["must_change_password"] is False
    allowed = await client.patch("/users/me", json={"full_name": "X"}, headers=bearer(new_token))
    assert allowed.status_code == 200


async def test_change_password_enforces_policy_and_current_password(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    weak = await client.post(
        "/auth/change-password",
        json={"current_password": user_account.password, "new_password": "short"},
        headers=bearer(token),
    )
    assert weak.status_code == 422
    assert weak.json()["error"]["code"] == "weak_password"
    wrong = await client.post(
        "/auth/change-password",
        json={"current_password": "not-it", "new_password": "Brand-New-Pass9"},
        headers=bearer(token),
    )
    assert wrong.status_code == 401


async def test_disabling_user_kills_existing_sessions(
    client: httpx.AsyncClient, app: FastAPI, user_account: Account
) -> None:
    token = await login(client, user_account)
    users: UsersPort = app.state.container.resolve(UsersPort)
    await users.set_status(user_account.id, UserStatus.DISABLED)

    assert (await client.get("/users/me", headers=bearer(token))).status_code == 401
    assert (await client.post("/auth/refresh")).status_code == 401
    relogin = await client.post(
        "/auth/login", json={"email": user_account.email, "password": user_account.password}
    )
    assert relogin.json()["error"]["code"] == "account_disabled"


async def test_self_registration_disabled_by_default(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/auth/register",
        json={"email": "new@nokriseeker.app", "full_name": "New", "password": "Some-Pass-123"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "registration_disabled"
