from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from typing import Annotated, Any, Protocol

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.container import Container
from app.core.errors import AuthenticationError, PasswordChangeRequiredError, PermissionDeniedError
from app.core.security.tokens import AccessClaims, AccessTokenCodec

WILDCARD_PERMISSION = "*"
ADMIN_AREA_PERMISSION = "admin:access"


@dataclass(frozen=True)
class Principal:
    user_id: str
    email: str
    roles: frozenset[str]
    permissions: frozenset[str]
    must_change_password: bool
    feature_flags: dict[str, bool] = field(default_factory=dict)

    def has_permission(self, permission: str) -> bool:
        return WILDCARD_PERMISSION in self.permissions or permission in self.permissions


class PrincipalResolver(Protocol):
    async def resolve(self, claims: AccessClaims) -> Principal: ...


_bearer = HTTPBearer(auto_error=False)


async def _principal_from_request(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication required")
    container: Container = request.app.state.container
    claims = container.resolve(AccessTokenCodec).decode(credentials.credentials)
    principal = await container.resolve(PrincipalResolver).resolve(claims)  # type: ignore[type-abstract]
    request.state.principal = principal
    return principal


async def _active_principal(
    principal: Annotated[Principal, Depends(_principal_from_request)],
) -> Principal:
    if principal.must_change_password:
        raise PasswordChangeRequiredError("You must change your password before continuing")
    return principal


CurrentPrincipal = Annotated[Principal, Depends(_active_principal)]
"""Authenticated user who has no pending forced password change."""

PrincipalPendingPasswordChange = Annotated[Principal, Depends(_principal_from_request)]
"""Authenticated user; allowed even while a password change is pending."""


def require_permissions(
    *permissions: str,
) -> Callable[[Principal], Coroutine[Any, Any, Principal]]:
    async def checker(principal: CurrentPrincipal) -> Principal:
        missing = [p for p in permissions if not principal.has_permission(p)]
        if missing:
            raise PermissionDeniedError("Missing permission", details={"missing": missing})
        return principal

    return checker


__all__ = [
    "CurrentPrincipal",
    "Principal",
    "PrincipalPendingPasswordChange",
    "PrincipalResolver",
    "require_permissions",
]
