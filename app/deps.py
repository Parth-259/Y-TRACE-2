"""Shared FastAPI dependencies: current-user resolution and role guards.

Tokens are accepted from either an `Authorization: Bearer <jwt>` header (API
clients) or an `access_token` cookie (the server-rendered HTMX UI).
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlmodel import Session, select

from app.database import get_session
from app.models.user import Role, User
from app.security import decode_token


def _extract_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get("access_token")


def get_current_user(
    request: Request,
    session: Session = Depends(get_session),
) -> User:
    token = _extract_token(request)
    payload = decode_token(token) if token else None
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = session.exec(select(User).where(User.email == payload["sub"])).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")
    return user


def require_role(allowed: list[Role | str]) -> Callable[[User], User]:
    """Dependency factory: 403 unless the current user holds an allowed role."""
    allowed_values = {r.value if isinstance(r, Role) else r for r in allowed}

    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role.value not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' not permitted for this action",
            )
        return user

    return _guard
