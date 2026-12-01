import uuid
from dataclasses import dataclass
from datetime import timedelta

from app.core.auth import Principal
from app.core.clock import utcnow
from app.core.errors import AuthenticationError, NotFoundError
from app.core.events import Event
from app.core.security.tokens import (
    AccessClaims,
    AccessTokenCodec,
    generate_opaque_token,
    hash_opaque_token,
)
from app.modules.auth.repository import RefreshTokensRepository, RevokeReason
from app.modules.roles.public import RolesPort
from app.modules.users.public import NewUser, UserIdentity, UsersPort, UserStatus


@dataclass(frozen=True)
class ClientInfo:
    ip: str | None
    user_agent: str | None


@dataclass(frozen=True)
class Session:
    access_token: str
    expires_in: int
    refresh_token: str
    must_change_password: bool


INVALID_CREDENTIALS = "Invalid email or password"
INVALID_REFRESH = "Session expired, please sign in again"


class AuthService:
    def __init__(
        self,
        users: UsersPort,
        tokens: RefreshTokensRepository,
        codec: AccessTokenCodec,
        refresh_ttl_days: int,
        refresh_token_bytes: int,
        default_role_key: str,
    ) -> None:
        self._users = users
        self._tokens = tokens
        self._codec = codec
        self._refresh_ttl = timedelta(days=refresh_ttl_days)
        self._refresh_bytes = refresh_token_bytes
        self._default_role = default_role_key

    async def login(self, email: str, password: str, client: ClientInfo) -> Session:
        identity = await self._users.authenticate(email, password)
        if identity is None:
            raise AuthenticationError(INVALID_CREDENTIALS, code="invalid_credentials")
        if identity.status is not UserStatus.ACTIVE:
            raise AuthenticationError("This account is disabled", code="account_disabled")
        await self._users.record_login(identity.id)
        return await self._start_session(identity, uuid.uuid4().hex, client)

    async def register(
        self, email: str, full_name: str, password: str, client: ClientInfo
    ) -> Session:
        created = await self._users.create(
            NewUser(
                email=email,
                full_name=full_name,
                roles=[self._default_role],
                password=password,
                must_change_password=False,
            )
        )
        identity = await self._users.get_identity(created.user.id)
        return await self._start_session(identity, uuid.uuid4().hex, client)

    async def refresh(self, refresh_token: str, client: ClientInfo) -> Session:
        token_hash = hash_opaque_token(refresh_token)
        claimed = await self._tokens.claim_for_rotation(token_hash)
        if claimed is None:
            existing = await self._tokens.find_by_hash(token_hash)
            if existing is not None:
                await self._tokens.revoke_family(existing.family_id, RevokeReason.REUSE_DETECTED)
            raise AuthenticationError(INVALID_REFRESH, code="invalid_refresh_token")
        if claimed.expires_at <= utcnow():
            raise AuthenticationError(INVALID_REFRESH, code="invalid_refresh_token")
        identity = await self._users.get_identity(claimed.user_id)
        if (
            identity.status is not UserStatus.ACTIVE
            or identity.token_version != claimed.token_version
        ):
            await self._tokens.revoke_family(claimed.family_id, RevokeReason.SESSIONS_INVALIDATED)
            raise AuthenticationError(INVALID_REFRESH, code="invalid_refresh_token")
        session, new_token_id = await self._issue(identity, claimed.family_id, client)
        await self._tokens.mark_replaced(claimed.id, new_token_id)
        return session

    async def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        existing = await self._tokens.find_by_hash(hash_opaque_token(refresh_token))
        if existing is not None:
            await self._tokens.revoke_family(existing.family_id, RevokeReason.LOGOUT)

    async def change_password(
        self, user_id: str, current: str, new: str, client: ClientInfo
    ) -> Session:
        await self._users.change_password(user_id, current, new)
        identity = await self._users.get_identity(user_id)
        return await self._start_session(identity, uuid.uuid4().hex, client)

    async def on_sessions_invalidated(self, event: Event) -> None:
        await self._tokens.revoke_for_user(
            event.payload["user_id"], RevokeReason.SESSIONS_INVALIDATED
        )

    async def _start_session(
        self, identity: UserIdentity, family_id: str, client: ClientInfo
    ) -> Session:
        session, _ = await self._issue(identity, family_id, client)
        return session

    async def _issue(
        self, identity: UserIdentity, family_id: str, client: ClientInfo
    ) -> tuple[Session, str]:
        raw_refresh = generate_opaque_token(self._refresh_bytes)
        now = utcnow()
        stored = await self._tokens.insert(
            {
                "token_hash": hash_opaque_token(raw_refresh),
                "family_id": family_id,
                "user_id": identity.id,
                "token_version": identity.token_version,
                "expires_at": now + self._refresh_ttl,
                "created_at": now,
                "revoked_at": None,
                "ip": client.ip,
                "user_agent": client.user_agent,
            }
        )
        access = self._codec.issue(identity.id, identity.token_version)
        session = Session(
            access_token=access.token,
            expires_in=access.expires_in_seconds,
            refresh_token=raw_refresh,
            must_change_password=identity.must_change_password,
        )
        return session, stored.id


class UserPrincipalResolver:
    def __init__(self, users: UsersPort, roles: RolesPort) -> None:
        self._users = users
        self._roles = roles

    async def resolve(self, claims: AccessClaims) -> Principal:
        try:
            identity = await self._users.get_identity(claims.user_id)
        except NotFoundError as exc:
            raise AuthenticationError("Invalid access token", code="invalid_token") from exc
        if identity.status is not UserStatus.ACTIVE:
            raise AuthenticationError("This account is disabled", code="account_disabled")
        if identity.token_version != claims.token_version:
            raise AuthenticationError("Session is no longer valid", code="session_revoked")
        return Principal(
            user_id=identity.id,
            email=identity.email,
            roles=frozenset(identity.roles),
            permissions=await self._roles.permissions_for(identity.roles),
            must_change_password=identity.must_change_password,
            feature_flags=identity.feature_flags,
        )
