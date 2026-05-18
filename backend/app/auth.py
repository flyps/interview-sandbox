from __future__ import annotations

from fastapi import Cookie, Depends, HTTPException, Response
from itsdangerous import BadSignature, URLSafeSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import User, get_db

COOKIE_NAME = "hivemind_sandbox_session"
serializer = URLSafeSerializer("local-hivemind-sandbox-secret", salt="session")


def display_name_from_email(email: str) -> str:
    name = email.split("@", 1)[0].replace(".", " ").replace("_", " ").strip()
    return name.title() or email


def get_or_create_user(session: Session, email: str) -> User:
    normalized = email.lower().strip()
    user = session.scalar(select(User).where(User.email == normalized))
    if user:
        return user
    user = User(email=normalized, display_name=display_name_from_email(normalized))
    session.add(user)
    session.flush()
    return user


def set_session_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        COOKIE_NAME,
        serializer.dumps({"user_id": user.id}),
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=60 * 60 * 24 * 30,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME)


def current_user(
    session_cookie: str | None = Cookie(default=None, alias=COOKIE_NAME),
    session: Session = Depends(get_db),
) -> User:
    if not session_cookie:
        raise HTTPException(status_code=401, detail="Not logged in")
    try:
        payload = serializer.loads(session_cookie)
    except BadSignature as exc:
        raise HTTPException(status_code=401, detail="Invalid session") from exc
    user_id = payload.get("user_id")
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Unknown session user")
    return user
