import os
import shutil
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
import pytest
from fastapi import FastAPI

from app import bootstrap
from app.core.config import Settings
from app.core.db import MongoConnection
from app.main import create_app
from app.modules.users.public import NewUser, UsersPort

TEST_ENV_FILE = os.environ.get("TEST_ENV_FILE", ".env")
TEST_OVERRIDES = {
    "APP_ENV": "test",
    "MONGODB_DB_NAME": os.environ.get("TEST_MONGODB_DB_NAME", "nokriseeker_test"),
    "RATE_LIMIT_ENABLED": False,
    "ARGON2_TIME_COST": 1,
    "ARGON2_MEMORY_COST_KIB": 8,
    "ARGON2_PARALLELISM": 1,
    "ROLE_CACHE_TTL_SECONDS": 0,
    "LOG_LEVEL": "WARNING",
    "STORAGE_LOCAL_ROOT": "storage_test",
    "BILLING_ENABLED": False,
    "BILLING_CACHE_SECONDS": 0,
}
ADMIN_PASSWORD = "Admin-Pass-123"
USER_PASSWORD = "User-Pass-1234"


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings(_env_file=TEST_ENV_FILE, **TEST_OVERRIDES)  # type: ignore[call-arg, arg-type]


@pytest.fixture(scope="session")
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    application = create_app(settings)
    connection = application.state.container.resolve(MongoConnection)
    await connection.db.client.drop_database(settings.MONGODB_DB_NAME)
    await bootstrap.start(application.state.container, application.state.manifests)
    yield application
    await connection.db.client.drop_database(settings.MONGODB_DB_NAME)
    shutil.rmtree(settings.STORAGE_LOCAL_ROOT, ignore_errors=True)
    await bootstrap.stop(application.state.container, application.state.manifests)


SEEDED_COLLECTIONS = frozenset(
    {
        "roles",
        "document_templates",
        "ai_model_routes",
        "ai_prompt_templates",
        "model_pricing",
        "skills_taxonomy",
    }
)


@pytest.fixture(autouse=True)
async def clean_db(app: FastAPI) -> None:
    """Every test starts with user data wiped; seeded configuration is kept."""
    db = app.state.container.resolve(MongoConnection).db
    for name in await db.list_collection_names():
        if name not in SEEDED_COLLECTIONS and not name.startswith("system."):
            await db[name].delete_many({})
    await bootstrap.start(app.state.container, app.state.manifests)


@pytest.fixture
async def client(app: FastAPI, settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url=f"http://testserver{settings.API_PREFIX}"
    ) as http:
        yield http


@dataclass
class Account:
    id: str
    email: str
    password: str


async def _create(app: FastAPI, email: str, password: str, roles: list[str]) -> Account:
    users: UsersPort = app.state.container.resolve(UsersPort)
    created = await users.create(
        NewUser(
            email=email,
            full_name=email.split("@")[0],
            roles=roles,
            password=password,
            must_change_password=False,
        )
    )
    return Account(created.user.id, email, password)


@pytest.fixture
async def admin_account(app: FastAPI, settings: Settings) -> Account:
    return await _create(app, "admin@nokriseeker.app", ADMIN_PASSWORD, [settings.ADMIN_ROLE_KEY])


@pytest.fixture
async def user_account(app: FastAPI, settings: Settings) -> Account:
    return await _create(
        app, "seeker@nokriseeker.app", USER_PASSWORD, [settings.DEFAULT_USER_ROLE_KEY]
    )


async def login(client: httpx.AsyncClient, account: Account) -> str:
    response = await client.post(
        "/auth/login", json={"email": account.email, "password": account.password}
    )
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
