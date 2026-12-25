"""Shared FastAPI dependencies."""

from typing import Annotated, Any, TypeVar

from fastapi import Depends, HTTPException, Path, Query, Request, Response, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from .auth import SESSION_LIFETIME, find_session, renew_session
from .config import settings
from .database import REQUESTS_AT_ONCE, get_db
from .models import Base, User
from .schemas import MAX_INT, text

SESSION_COOKIE = "session"

# Checking the login takes a connection, and the rest of the request then needs a thread. Without a
# limit, a burst of requests can hold every connection while waiting for a thread, and every thread
# while waiting for a connection. Then nothing moves. The scope lets go of both before the answer is
# sent, so that a visitor with a slow connection doesn't keep them.
DbSession = Annotated[Session, Depends(get_db, scope="function", max_concurrency=REQUESTS_AT_ONCE)]
Page = Annotated[int, Query(ge=1, le=1_000_000)]
Limit = Annotated[int, Query(ge=1, le=100)]
SearchText = Annotated[str, text(200, min_length=0)]
RecordId = Annotated[int, Path(ge=1, le=MAX_INT)]
Record = TypeVar("Record", bound=Base)


def get_or_404(db: Session, model: type[Record], record_id: int) -> Record:
    record = db.get(model, record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{model.__name__} not found")
    return record


def fetch_page(db: Session, query: Select[Any], page: int, limit: int) -> dict[str, Any]:
    """One page of an ordered query, in the shape of ListPage."""
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = db.scalars(query.offset((page - 1) * limit).limit(limit)).all()
    return {"items": items, "total": total, "page": page, "limit": limit}


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,  # scripts can't read it
        samesite="lax",  # other sites can't use it
        secure=settings.secure_cookies,
    )


def get_current_user(request: Request, response: Response, db: DbSession) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    login = find_session(db, token) if token else None
    if token is None or login is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in")
    if renew_session(db, login):
        set_session_cookie(response, token)
    return login.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


AdminUser = Annotated[User, Depends(get_admin_user)]
