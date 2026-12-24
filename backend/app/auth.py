"""Password hashing, login tokens and account lookup."""

from datetime import UTC, datetime, timedelta

import jwt
from passlib.context import CryptContext
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import User

ALGORITHM = "HS256"
_passwords = CryptContext(schemes=["pbkdf2_sha256"])


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def create_access_token(user_id: int) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": str(user_id), "exp": expires}, settings.secret_key, ALGORITHM)


def read_access_token(token: str) -> int | None:
    """Return the user id in a token, or None if it is expired, forged or malformed."""
    try:
        payload = jwt.decode(token, settings.secret_key, [ALGORITHM], options={"require": ["exp"]})
        return int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None


def find_user_by_email(db: Session, email: str) -> User | None:
    """Case-insensitive lookup.

    Accounts created before emails were lower-cased may differ only by case, so an exact match wins.
    """
    return db.scalars(
        select(User)
        .where(func.lower(User.email) == email.lower())
        .order_by((User.email == email).desc(), User.id)
        .limit(1)
    ).first()


def create_user(
    db: Session,
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    is_admin: bool = False,
) -> User:
    user = User(
        email=email.lower(),
        password=hash_password(password),
        first_name=first_name,
        last_name=last_name,
        is_admin=is_admin,
    )
    db.add(user)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = find_user_by_email(db, email)
    if user is None:
        _passwords.dummy_verify()  # take as long as a real check, so timing does not reveal accounts
        return None
    return user if _passwords.verify(password, user.password) else None
