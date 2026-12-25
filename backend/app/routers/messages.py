"""The contact form, the newsletter list, and the admin's view of both."""

import csv
import io
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import emails
from ..config import settings
from ..dependencies import DbSession, Limit, Page, RecordId, fetch_page, get_admin_user, get_or_404
from ..models import ContactMessage, NewsletterSubscriber
from ..ratelimit import client_ip
from ..ratelimit import limit as rate_limit
from ..schemas import (
    ContactCreate,
    ContactResponse,
    ContactUpdate,
    ListPage,
    NewsletterSignup,
    Unsubscribe,
)

router = APIRouter(tags=["Messages"])
admin_only = [Depends(get_admin_user)]


@router.post("/contact", status_code=status.HTTP_204_NO_CONTENT)
def send_message(body: ContactCreate, request: Request, db: DbSession) -> None:
    rate_limit(db, "contact", client_ip(request), tries=10, minutes=60)
    message = ContactMessage(**body.model_dump())
    db.add(message)
    emails.queue_contact_message(db, message)
    db.commit()


@router.get("/admin/messages", response_model=ListPage[ContactResponse], dependencies=admin_only)
def list_messages(
    db: DbSession, page: Page = 1, limit: Limit = 24, done: bool = False
) -> dict[str, Any]:
    query = select(ContactMessage).where(ContactMessage.is_done == done)
    return fetch_page(db, query.order_by(ContactMessage.id.desc()), page, limit)


@router.put("/admin/messages/{message_id}", response_model=ContactResponse, dependencies=admin_only)
def update_message(message_id: RecordId, body: ContactUpdate, db: DbSession) -> ContactMessage:
    message = get_or_404(db, ContactMessage, message_id)
    message.is_done = body.is_done
    db.commit()
    return message


@router.post("/newsletter", status_code=status.HTTP_204_NO_CONTENT)
def subscribe(body: NewsletterSignup, request: Request, db: DbSession) -> None:
    """The answer doesn't reveal whether the address was already on the list."""
    rate_limit(db, "newsletter", client_ip(request), tries=10, minutes=60)
    email = body.email.lower()
    person = db.scalar(select(NewsletterSubscriber).where(NewsletterSubscriber.email == email))
    if person:
        person.is_subscribed = True
    else:
        db.add(NewsletterSubscriber(email=email, unsubscribe_token=secrets.token_urlsafe(24)))
    try:
        db.commit()
    except IntegrityError:  # sent twice at the same moment
        db.rollback()


@router.post("/newsletter/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(body: Unsubscribe, db: DbSession) -> None:
    person = db.scalar(
        select(NewsletterSubscriber).where(NewsletterSubscriber.unsubscribe_token == body.token)
    )
    if person is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This link is not complete or not valid")
    person.is_subscribed = False
    db.commit()


@router.get("/admin/newsletter.csv", dependencies=admin_only)
def export_subscribers(db: DbSession) -> Response:
    """Everyone on the list, with the link each mail must carry, ready for a mailing service."""
    out = io.StringIO()
    rows = csv.writer(out)
    rows.writerow(["email", "subscribed", "unsubscribe_link"])
    subscribers = select(NewsletterSubscriber).where(NewsletterSubscriber.is_subscribed)
    for person in db.scalars(subscribers.order_by(NewsletterSubscriber.id)):
        # A spreadsheet would run an address that starts like a formula.
        email = f"'{person.email}" if person.email[0] in "=+-@" else person.email
        link = f"{settings.site_url}/unsubscribe#{person.unsubscribe_token}"
        rows.writerow([email, f"{person.created_at:%Y-%m-%d}", link])
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="newsletter.csv"'},
    )
