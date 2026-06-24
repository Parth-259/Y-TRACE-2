"""Shared Jinja2 templates instance + helpers for server-rendered pages."""

from __future__ import annotations

from fastapi import Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from app.config import BASE_DIR
from app.models.user import User
from app.security import decode_token

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))


def _fmt_int(value) -> str:
    try:
        return f"{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_sci(value) -> str:
    try:
        return f"{float(value):.3g}"
    except (TypeError, ValueError):
        return str(value)


templates.env.filters["intcomma"] = _fmt_int
templates.env.filters["sci"] = _fmt_sci


def optional_user(request: Request, session: Session) -> User | None:
    """Resolve the user from the cookie without raising (for page redirects)."""
    token = request.cookies.get("access_token")
    payload = decode_token(token) if token else None
    if not payload or "sub" not in payload:
        return None
    from sqlmodel import select

    return session.exec(select(User).where(User.email == payload["sub"])).first()
