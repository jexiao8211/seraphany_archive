"""Admin user management."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select

from ..dependencies import AdminUser, DbSession, Limit, Page, RecordId, get_admin_user, get_or_404
from ..models import User
from ..schemas import AdminStatusUpdate, UserListResponse, UserResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=UserListResponse, dependencies=[Depends(get_admin_user)])
def list_users(db: DbSession, page: Page = 1, limit: Limit = 100) -> dict[str, Any]:
    total = db.scalar(select(func.count(User.id)))
    newest_first = select(User).order_by(User.created_at.desc(), User.id.desc())
    items = db.scalars(newest_first.offset((page - 1) * limit).limit(limit)).all()
    return {"items": items, "total": total, "page": page, "limit": limit}


@router.put("/users/{user_id}/admin-status", response_model=UserResponse)
def update_admin_status(
    user_id: RecordId, body: AdminStatusUpdate, admin: AdminUser, db: DbSession
) -> User:
    if user_id == admin.id and not body.is_admin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot remove your own admin status")
    user = get_or_404(db, User, user_id)
    user.is_admin = body.is_admin
    db.commit()
    return user
