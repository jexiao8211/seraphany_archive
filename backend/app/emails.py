"""Outgoing email.

A mail is written to the database together with the change it reports, so one never happens without
the other. The maintenance loop sends it afterwards and tries again if the mail server is down.
"""

import logging
import smtplib
import ssl
from contextlib import suppress
from datetime import timedelta
from email.message import EmailMessage

from email_validator import validate_email
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import ContactMessage, Email, EmailStatus, Order, PaymentStatus, User, utcnow

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 30  # about three days
LONGEST_WAIT = 180  # minutes
CLAIM_TIME = timedelta(minutes=2)  # longer than a mail server is given to answer


def queue(
    db: Session,
    recipient: str | None,
    subject: str,
    body: str,
    *,
    dedupe_key: str | None = None,
    reply_to: str | None = None,
) -> None:
    """Add a mail to the current transaction. The same dedupe_key is only ever sent once."""
    if recipient is None:  # SHOP_EMAIL is not set
        return
    if dedupe_key and db.scalar(select(Email.id).where(Email.dedupe_key == dedupe_key)):
        return
    db.add(
        Email(
            recipient=recipient,
            subject=" ".join(subject.split()),  # a line break would start a new mail header
            body=body,
            dedupe_key=dedupe_key,
            reply_to=reply_to,
        )
    )


# ---- What the mails say ----
# None greets a customer by name: anyone can register someone else's address, with a message as name.


def _money(amount: object) -> str:
    return f"${amount:,.2f}"


def _order_text(order: Order) -> str:
    lines = [
        f"{item.quantity} x {item.product_name}: {_money(item.price * item.quantity)}"
        for item in order.items
    ]
    lines += [
        "",
        f"Subtotal: {_money(order.subtotal)}",
        f"Shipping: {_money(order.shipping_amount)}",
        f"Tax: {_money(order.tax_amount)}",
        f"Total: {_money(order.total_amount)}",
    ]
    if address := order.shipping_address:
        parts = ("full_name", "street", "street2", "city", "state", "zip_code", "country")
        lines += ["", "Going to:"] + [address[part] for part in parts if address.get(part)]
    return "\n".join(lines)


def _tell_customer(db: Session, order: Order, news: str, text: str, key: str) -> None:
    link = f"{settings.site_url}/orders/{order.id}"
    body = f"Hello,\n\n{text}\n\nSee your order: {link}"
    queue(db, order.user.email, f"Order #{order.id} {news}", body, dedupe_key=key)


def queue_order_confirmed(db: Session, order: Order) -> None:
    thanks = "Thank you. We have your payment and are getting your order ready."
    text = f"{thanks}\n\n{_order_text(order)}"
    _tell_customer(db, order, "confirmed", text, f"confirmed-{order.id}")
    queue(
        db,
        settings.shop_email,
        f"New order #{order.id}: {_money(order.total_amount)}",
        f"{_order_text(order)}\n\n{settings.site_url}/admin/orders/{order.id}",
        dedupe_key=f"new-order-{order.id}",
    )


def queue_order_shipped(db: Session, order: Order) -> None:
    tracking = ""
    if order.tracking_number:
        tracking = f"\n\n{order.carrier or 'Tracking number'}: {order.tracking_number}"
        tracking += f"\n{order.tracking_url}" if order.tracking_url else ""
    text = f"Your order is on its way.{tracking}"
    _tell_customer(db, order, "has shipped", text, f"shipped-{order.id}")


def queue_order_cancelled(db: Session, order: Order) -> None:
    refund, key = "", f"cancelled-{order.id}"
    if order.payment_status in (PaymentStatus.REFUND_PENDING, PaymentStatus.REFUNDED):
        refund = " You get back what you paid."
        key += "-refund"  # still worth saying if the payment arrived after the first mail
    _tell_customer(db, order, "cancelled", f"Order #{order.id} is cancelled.{refund}", key)


def queue_refund_failed(db: Session, order: Order, reason: str) -> None:
    body = (
        f"The refund for order #{order.id} did not go through: {reason}\n\n"
        f"Open the order to try again: {settings.site_url}/admin/orders/{order.id}"
    )
    queue(db, settings.shop_email, f"Refund for order #{order.id} failed", body)


def queue_password_reset(db: Session, user: User, token: str) -> None:
    # After "#", so the token is never sent to a server or written to its logs.
    link = f"{settings.site_url}/reset-password#{token}"
    body = (
        f"Hello,\n\nChoose a new password here: {link}\n\n"
        "The link works once, for one hour. If you didn't ask for this, ignore this email."
    )
    queue(db, user.email, "Reset your password", body)


def queue_contact_message(db: Session, message: ContactMessage) -> None:
    wanted = f"\nPreferred date: {message.preferred_date}" if message.preferred_date else ""
    body = f"From: {message.name} <{message.email}>\nAbout: {message.topic}{wanted}\n\n{message.message}"
    queue(
        db,
        settings.shop_email,
        f"Message from {message.name}",
        body,
        reply_to=message.email,
    )


# ---- Sending ----


def _in_ascii(address: str) -> str:
    """Write a domain like bücher.de the way every mail server understands."""
    if address.isascii():
        return address
    return validate_email(address, check_deliverability=False).ascii_email or address


def _send(email: Email) -> None:
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = _in_ascii(email.recipient)
    message["Subject"] = email.subject
    if email.reply_to:
        message["Reply-To"] = _in_ascii(email.reply_to)
    message.set_content(email.body)

    assert settings.smtp_host
    host, port = settings.smtp_host, settings.smtp_port
    context = ssl.create_default_context()  # checks that the server is who it says it is
    server: smtplib.SMTP
    if settings.smtp_security == "ssl":
        server = smtplib.SMTP_SSL(host, port, timeout=20, context=context)
    else:
        server = smtplib.SMTP(host, port, timeout=20)
    try:
        if settings.smtp_security == "starttls":
            server.starttls(context=context)
        if settings.smtp_username and settings.smtp_password:
            server.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        server.send_message(message)
        with suppress(OSError):  # the mail is sent, whatever the answer to goodbye
            server.quit()
    finally:
        server.close()


def _claim_next(db: Session) -> Email | None:
    """Take one mail that is due. Others skip it until the claim runs out."""
    email = db.scalar(
        select(Email)
        .where(Email.status == EmailStatus.QUEUED, Email.next_attempt_at <= utcnow())
        .order_by(Email.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if email:
        email.attempts += 1
        email.next_attempt_at = utcnow() + CLAIM_TIME
        db.commit()
    return email


def send_queued(db: Session) -> int:
    """Send every mail that is due. Returns how many were dealt with.

    One failure ends the round, because a mail server that doesn't answer would hold up the other
    background work for every mail. The rest goes out in the next round, seconds later.
    """
    handled = 0
    failed = False
    while not failed and (email := _claim_next(db)):
        handled += 1
        if settings.smtp_host is None:
            email.status = EmailStatus.LOGGED.value
            if settings.debug:
                log.info("Email to %s: %s\n%s", email.recipient, email.subject, email.body)
        else:
            try:
                _send(email)
                email.status = EmailStatus.SENT.value
            except (OSError, smtplib.SMTPException, ValueError) as error:
                log.warning("Email %s not sent: %s", email.id, type(error).__name__)
                failed = True
                wait = min(2**email.attempts, LONGEST_WAIT)
                email.next_attempt_at = utcnow() + timedelta(minutes=wait)
                if email.attempts >= MAX_ATTEMPTS:
                    email.status = EmailStatus.FAILED.value
        db.commit()
    return handled
