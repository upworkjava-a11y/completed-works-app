from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from passlib.context import CryptContext
from starlette.responses import RedirectResponse

from app.db import get_db, row_to_dict

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SESSION_KEY = "admin_user_id"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def authenticate(username: str, password: str) -> Optional[dict]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    user = row_to_dict(row)
    if not user or not verify_password(password, user["password_hash"]):
        return None
    return user


def get_current_user(request: Request) -> Optional[dict]:
    user_id = request.session.get(SESSION_KEY)
    if not user_id:
        return None
    with get_db() as conn:
        row = conn.execute("SELECT id, username, name FROM users WHERE id = ?", (user_id,)).fetchone()
    return row_to_dict(row)


def require_admin(request: Request) -> dict:
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return user


def login_user(request: Request, user: dict) -> None:
    request.session[SESSION_KEY] = user["id"]


def logout_user(request: Request) -> None:
    request.session.clear()


def admin_guard(request: Request):
    """Redirect to login for HTML admin pages."""
    user = get_current_user(request)
    if not user:
        return None
    return user
