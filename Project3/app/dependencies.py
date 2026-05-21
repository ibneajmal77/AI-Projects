"""FastAPI dependency injection — auth, DB, tenant, rate limiting."""

import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import http_401, http_403
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User, UserRole

bearer_scheme = HTTPBearer()


class CurrentUser:
    def __init__(self, user_id: str, tenant_id: str, role: str, email: str = ""):
        self.user_id = uuid.UUID(user_id)
        self.tenant_id = uuid.UUID(tenant_id)
        self.role = role
        self.email = email


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    try:
        payload = decode_token(credentials.credentials)
    except ValueError:
        raise http_401()

    if payload.get("type") != "access":
        raise http_401()

    user_id = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    role = payload.get("role", UserRole.READONLY)

    if not user_id or not tenant_id:
        raise http_401()

    return CurrentUser(user_id=user_id, tenant_id=tenant_id, role=role)


def require_role(*allowed_roles: str):
    """Return a dependency that enforces minimum role."""
    async def _check(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if current_user.role not in allowed_roles:
            raise http_403()
        return current_user
    return _check


RequireOperator = require_role(UserRole.OPERATOR, UserRole.REVIEWER, UserRole.ADMIN)
RequireReviewer = require_role(UserRole.REVIEWER, UserRole.ADMIN)
RequireAdmin = require_role(UserRole.ADMIN)
