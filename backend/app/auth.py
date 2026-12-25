"""Password hashing, login sessions, password resets and account lookup."""

import hashlib
import secrets
from datetime import timedelta

from passlib.context import CryptContext
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import LoginSession, PasswordReset, User, utcnow

RESET_LIFETIME = timedelta(hours=1)
SESSION_LIFETIME = timedelta(days=settings.session_days)
_passwords = CryptContext(schemes=["pbkdf2_sha256"])


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(user: User, password: str) -> bool:
    return bool(_passwords.verify(password, user.password))


def _hash_token(token: str) -> str:
    """Tokens are long and random, so a plain hash is enough to make a stolen table useless."""
    return hashlib.sha256(token.encode()).hexdigest()


# ---- Sessions ----


def create_session(db: Session, user: User) -> str:
    """Log a browser in and return the token for its cookie."""
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            token_hash=_hash_token(token),
            user_id=user.id,
            expires_at=utcnow() + SESSION_LIFETIME,
        )
    )
    db.commit()
    return token


def find_session(db: Session, token: str) -> LoginSession | None:
    login = db.get(LoginSession, _hash_token(token))
    return login if login and login.expires_at > utcnow() else None


def renew_session(db: Session, login: LoginSession) -> bool:
    """Keep someone who visits regularly logged in. Writes at most once a day."""
    if login.expires_at > utcnow() + SESSION_LIFETIME - timedelta(days=1):
        return False
    login.expires_at = utcnow() + SESSION_LIFETIME
    db.commit()
    return True


def end_session(db: Session, token: str) -> None:
    db.execute(delete(LoginSession).where(LoginSession.token_hash == _hash_token(token)))
    db.commit()


# ---- Accounts ----


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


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
    # Held until the session is saved, so that a password change waits and then ends it.
    user = db.scalar(
        select(User).where(func.lower(User.email) == email.lower()).with_for_update(read=True)
    )
    if user is None:
        _passwords.dummy_verify()  # take as long as a real check, so timing does not reveal accounts
        return None
    return user if verify_password(user, password) else None


def set_password(db: Session, user: User, password: str) -> None:
    """Change a password and log out every browser, in case someone else was in one of them."""
    user.password = hash_password(password)
    db.flush()  # waits for logins under way, so that their sessions are deleted too
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.commit()


# ---- Password resets ----


def create_password_reset(db: Session, user: User) -> str:
    """Return the token for the emailed link. The caller commits, together with the email."""
    token = secrets.token_urlsafe(32)
    db.add(
        PasswordReset(
            token_hash=_hash_token(token), user_id=user.id, expires_at=utcnow() + RESET_LIFETIME
        )
    )
    return token


def use_password_reset(db: Session, token: str) -> User | None:
    """The account a reset link belongs to. The link works once: this removes it."""
    reset = db.scalar(
        delete(PasswordReset)
        .where(PasswordReset.token_hash == _hash_token(token))
        .returning(PasswordReset)
    )
    if reset is None or reset.expires_at <= utcnow():
        return None
    return db.get(User, reset.user_id)
