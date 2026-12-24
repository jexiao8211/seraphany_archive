"""The contact form, the newsletter list, and the admin's view of both."""

import csv
import io
import secrets
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from .. import emails
from ..config import settings
from ..dependencies import DbSession, Limit, Page, RecordId, get_admin_user, get_or_404
from ..models import ContactMessage, NewsletterSubscriber
from ..ratelimit import client_ip
from ..ratelimit import limit as rate_limit
from ..schemas import (
    ContactCreate,
    ContactListResponse,
    ContactResponse,
    ContactUpdate,
    MessageResponse,
    NewsletterSignup,
    Unsubscribe,
)

router = APIRouter(tags=["Messages"])
admin_only = [Depends(get_admin_user)]


@router.post("/contact", status_code=status.HTTP_201_CREATED)
def send_message(body: ContactCreate, request: Request, db: DbSession) -> MessageResponse:
    rate_limit(db, "contact", client_ip(request), tries=10, minutes=60)
    message = ContactMessage(**body.model_dump())
    db.add(message)
    emails.queue_contact_message(db, message)
    db.commit()
    return MessageResponse(message="Thank you. We'll get back to you by email.")


@router.get("/admin/messages", response_model=ContactListResponse, dependencies=admin_only)
def list_messages(
    db: DbSession, page: Page = 1, limit: Limit = 24, done: bool = False
) -> dict[str, Any]:
    query = select(ContactMessage).where(ContactMessage.is_done == done)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    newest_first = query.order_by(ContactMessage.id.desc())
    items = db.scalars(newest_first.offset((page - 1) * limit).limit(limit)).all()
    return {"items": items, "total": total, "page": page, "limit": limit}


@router.put("/admin/messages/{message_id}", response_model=ContactResponse, dependencies=admin_only)
def update_message(message_id: RecordId, body: ContactUpdate, db: DbSession) -> ContactMessage:
    message = get_or_404(db, ContactMessage, message_id)
    message.is_done = body.is_done
    db.commit()
    return message


@router.post("/newsletter", status_code=status.HTTP_201_CREATED)
def subscribe(body: NewsletterSignup, request: Request, db: DbSession) -> MessageResponse:
    """The answer doesn't reveal whether the address was already on the list."""
    rate_limit(db, "newsletter", client_ip(request), tries=10, minutes=60)
    db.add(
        NewsletterSubscriber(email=body.email.lower(), unsubscribe_token=secrets.token_urlsafe(24))
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return MessageResponse(message="You're on the list. Thank you!")


@router.post("/newsletter/unsubscribe")
def unsubscribe(body: Unsubscribe, db: DbSession) -> MessageResponse:
    db.execute(
        delete(NewsletterSubscriber).where(NewsletterSubscriber.unsubscribe_token == body.token)
    )
    db.commit()
    return MessageResponse(message="You won't get any more newsletters.")


@router.get("/admin/newsletter.csv", dependencies=admin_only)
def export_subscribers(db: DbSession) -> Response:
    """Everyone on the list, with the link each mail must carry, ready for a mailing service."""
    out = io.StringIO()
    rows = csv.writer(out)
    rows.writerow(["email", "subscribed", "unsubscribe_link"])
    for person in db.scalars(select(NewsletterSubscriber).order_by(NewsletterSubscriber.id)):
        # A spreadsheet would run an address that starts like a formula.
        email = f"'{person.email}" if person.email[0] in "=+-@" else person.email
        link = f"{settings.site_url}/unsubscribe#{person.unsubscribe_token}"
        rows.writerow([email, f"{person.created_at:%Y-%m-%d}", link])
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="newsletter.csv"'},
    )
