import httpx

from tests.conftest import Account, bearer, login


async def test_regular_user_cannot_reach_admin_area(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    response = await client.get("/admin/users", headers=bearer(token))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


async def test_admin_creates_user_with_temporary_password_and_audit_entry(
    client: httpx.AsyncClient, admin_account: Account
) -> None:
    token = await login(client, admin_account)
    created = await client.post(
        "/admin/users",
        json={"email": "New.Person@NokriSeeker.app", "full_name": "New Person", "roles": ["user"]},
        headers=bearer(token),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["user"]["email"] == "new.person@nokriseeker.app"
    assert body["user"]["must_change_password"] is True
    assert body["temporary_password"]

    new_login = await client.post(
        "/auth/login",
        json={"email": "new.person@nokriseeker.app", "password": body["temporary_password"]},
    )
    assert new_login.json()["must_change_password"] is True

    audit = await client.get("/admin/audit-logs", headers=bearer(token))
    actions = [entry["action"] for entry in audit.json()["items"]]
    assert "user.created" in actions


async def test_duplicate_email_and_unknown_role_rejected(
    client: httpx.AsyncClient, admin_account: Account, user_account: Account
) -> None:
    token = await login(client, admin_account)
    duplicate = await client.post(
        "/admin/users",
        json={"email": user_account.email, "full_name": "Dup", "roles": ["user"]},
        headers=bearer(token),
    )
    assert duplicate.status_code == 409
    unknown_role = await client.post(
        "/admin/users",
        json={"email": "x@nokriseeker.app", "full_name": "X", "roles": ["wizard"]},
        headers=bearer(token),
    )
    assert unknown_role.json()["error"]["code"] == "unknown_roles"


async def test_admin_cannot_disable_delete_or_demote_self(
    client: httpx.AsyncClient, admin_account: Account
) -> None:
    token = await login(client, admin_account)
    base = f"/admin/users/{admin_account.id}"
    assert (await client.post(f"{base}/disable", headers=bearer(token))).status_code == 409
    assert (await client.delete(base, headers=bearer(token))).status_code == 409
    demote = await client.patch(base, json={"roles": ["user"]}, headers=bearer(token))
    assert demote.json()["error"]["code"] == "self_demotion"


async def test_reset_password_invalidates_user_sessions(
    client: httpx.AsyncClient, admin_account: Account, user_account: Account
) -> None:
    user_token = await login(client, user_account)
    admin_token = await login(client, admin_account)
    reset = await client.post(
        f"/admin/users/{user_account.id}/reset-password",
        json={"must_change_password": True},
        headers=bearer(admin_token),
    )
    assert reset.status_code == 200
    assert reset.json()["temporary_password"]
    assert (await client.get("/users/me", headers=bearer(user_token))).status_code == 401


async def test_role_change_takes_effect_immediately(
    client: httpx.AsyncClient, admin_account: Account, user_account: Account
) -> None:
    admin_token = await login(client, admin_account)
    promoted = await client.patch(
        f"/admin/users/{user_account.id}",
        json={"roles": ["user", "admin"]},
        headers=bearer(admin_token),
    )
    assert promoted.status_code == 200
    user_token = await login(client, user_account)
    assert (await client.get("/admin/users", headers=bearer(user_token))).status_code == 200


async def test_user_listing_filters_and_paginates(
    client: httpx.AsyncClient, admin_account: Account, user_account: Account
) -> None:
    token = await login(client, admin_account)
    page = await client.get(
        "/admin/users", params={"search": "seeker@", "page_size": 1}, headers=bearer(token)
    )
    body = page.json()
    assert body["total"] == 1
    assert body["items"][0]["email"] == user_account.email
    by_role = await client.get("/admin/users", params={"role": "admin"}, headers=bearer(token))
    assert [u["email"] for u in by_role.json()["items"]] == [admin_account.email]


async def test_activity_summary(
    client: httpx.AsyncClient, admin_account: Account, user_account: Account
) -> None:
    token = await login(client, admin_account)
    await client.post(f"/admin/users/{user_account.id}/disable", headers=bearer(token))
    activity = await client.get(f"/admin/users/{user_account.id}/activity", headers=bearer(token))
    assert activity.status_code == 200
    assert activity.json()["recent_admin_actions"][0]["action"] == "user.disabled"
