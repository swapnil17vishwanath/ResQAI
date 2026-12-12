import os
import secrets
from datetime import timedelta

import jwt
from fastapi import Cookie, Depends, HTTPException
from pwdlib import PasswordHash
from sqlalchemy import select
from starlette.requests import HTTPConnection

from .config import JWT_SECRET
from .db import SessionLocal, User, now

SESSION_COOKIE = "resqai_session"
PASSWORDS = PasswordHash.recommended()
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))


def database():
    with SessionLocal() as session:
        yield session


def issue_token(user: User):
    return jwt.encode(
        {"sub": str(user.id), "iss": "resqai", "exp": now() + timedelta(hours=4)},
        JWT_SECRET, algorithm="HS256",
    )


def verify_token(token: str | None, db):
    try:
        claims = jwt.decode(token or "", JWT_SECRET, algorithms=["HS256"], issuer="resqai",
                            options={"require": ["exp", "iss", "sub"]})
        user = db.get(User, int(claims["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        user = None
    if user is None:
        raise HTTPException(401, "Sign in to continue.")
    return user


def account(resqai_session: str | None = Cookie(default=None), db=Depends(database)):
    return verify_token(resqai_session, db)


def operator(user=Depends(account)):
    if user.role not in ("operator", "admin"):
        raise HTTPException(403, "Operator access is required.")
    return user


def admin(user=Depends(account)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator access is required.")
    return user


def same_origin(request: HTTPConnection):
    if request.scope["type"] == "websocket":
        return
    origin = request.headers.get("origin")
    expected = os.getenv("PUBLIC_ORIGIN") or f'{request.url.scheme}://{request.headers.get("host")}'
    if origin and origin != expected:
        raise HTTPException(403, "Request origin does not match the console.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site requests are disabled.")


def authenticate(db, email: str, password: str):
    user = db.scalar(select(User).where(User.email == email.casefold()))
    valid = PASSWORDS.verify(password, user.password_hash if user else DUMMY_HASH)
    if not valid or user is None:
        raise HTTPException(401, "Invalid email or password.")
    return user
