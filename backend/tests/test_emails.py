"""Outgoing mail: written with the change it reports, sent once, tried again when that fails."""

import email
import email.policy
import logging
import smtplib
import ssl
from datetime import timedelta

import pytest
from pydantic import SecretStr

from app import emails
from app.config import settings
from app.models import ContactMessage, Email, User, utcnow


class FakeMailServer:
    """Stands in for smtplib. Remembers what was asked of it, and the mails as bytes."""

    def __init__(self) -> None:
        self.steps: list[str] = []
        self.sent: list[bytes] = []
        self.contexts: list[ssl.SSLContext | None] = []
        self.problems: dict[str, BaseException] = {}  # what goes wrong at which step

    def _step(self, name: str) -> None:
        self.steps.append(name)
        if name in self.problems:
            raise self.problems[name]

    def plain(self, host, port, timeout=None):
        assert (host, port) == ("mail.example.com", 587) and timeout
        self._step("connect")
        return self

    def over_ssl(self, host, port, timeout=None, context=None):
        assert timeout
        self._step("connect with ssl")
        self.contexts.append(context)
        return self

    def quit(self):
        if "goodbye" in self.problems:
            raise self.problems["goodbye"]

    def close(self):
        pass

    def starttls(self, context=None):
        self._step("starttls")
        self.contexts.append(context)

    def login(self, username, password):
        assert (username, password) == ("shop", "fake")
        self._step("login")

    def send_message(self, message):
        self._step("send")
        self.sent.append(message.as_bytes())

    @property
    def mails(self) -> list[email.message.EmailMessage]:
        """The mails as whoever receives them reads them."""
        return [email.message_from_bytes(raw, policy=email.policy.default) for raw in self.sent]


@pytest.fixture
def server(monkeypatch):
    server = FakeMailServer()
    monkeypatch.setattr(smtplib, "SMTP", server.plain)
    monkeypatch.setattr(smtplib, "SMTP_SSL", server.over_ssl)
    monkeypatch.setattr(settings, "smtp_host", "mail.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_security", "starttls")
    monkeypatch.setattr(settings, "smtp_username", "shop")
    monkeypatch.setattr(settings, "smtp_password", SecretStr("fake"))
    monkeypatch.setattr(settings, "mail_from", "Seraphany <shop@example.com>")
    monkeypatch.setattr(settings, "shop_email", "owner@example.com")
    return server


@pytest.fixture
def queue(db):
    """Write a mail and save it."""

    def _queue(subject="Hello", body="Text", to="a@example.com", **more) -> None:
        emails.queue(db, to, subject, body, **more)
        db.commit()

    return _queue


@pytest.fixture
def send(session_factory):
    def _send() -> int:
        with session_factory() as db:
            return emails.send_queued(db)

    return _send


@pytest.fixture
def saved(db):
    """The mails in the database, oldest first."""

    def _saved() -> list[Email]:
        db.expire_all()
        return db.query(Email).order_by(Email.id).all()

    return _saved


@pytest.fixture
def wait(db):
    """Every mail's next try is due."""

    def _wait() -> None:
        db.query(Email).update({"next_attempt_at": utcnow() - timedelta(seconds=1)})
        db.commit()

    return _wait


# ---- Sending ----


def test_mail_is_sent_once(server, queue, send, saved):
    queue("Grüße", "Schöne Kleider\n\n" + "long line " * 200, reply_to="b@example.com")
    assert (send(), send()) == (1, 0)
    (mail,) = server.mails
    assert mail["From"] == "Seraphany <shop@example.com>"
    assert (mail["To"], mail["Subject"], mail["Reply-To"]) == (
        "a@example.com",
        "Grüße",
        "b@example.com",
    )
    assert mail.get_content().strip() == ("Schöne Kleider\n\n" + "long line " * 200).strip()
    assert saved()[0].status == "SENT"


@pytest.mark.parametrize(
    "security, steps",
    [
        ("starttls", ["connect", "starttls", "login", "send"]),  # the password only after starttls
        ("ssl", ["connect with ssl", "login", "send"]),
        ("none", ["connect", "login", "send"]),
    ],
)
def test_ways_to_connect(monkeypatch, server, queue, send, security, steps):
    monkeypatch.setattr(settings, "smtp_security", security)
    queue()
    send()
    assert server.steps == steps


@pytest.mark.parametrize("security", ["starttls", "ssl"])
def test_mail_server_must_prove_who_it_is(monkeypatch, server, queue, send, security):
    """Without a context smtplib accepts any certificate, so anyone in between gets the password."""
    monkeypatch.setattr(settings, "smtp_security", security)
    queue()
    send()
    (context,) = server.contexts
    assert context and context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


def test_no_password_is_sent_when_encryption_fails(server, queue, send, saved):
    server.problems["starttls"] = smtplib.SMTPNotSupportedError("no STARTTLS here")
    queue()
    send()
    assert server.steps == ["connect", "starttls"]
    assert saved()[0].status == "QUEUED"


def test_mail_server_without_a_login(monkeypatch, server, queue, send):
    monkeypatch.setattr(settings, "smtp_username", None)
    queue()
    send()
    assert server.steps == ["connect", "starttls", "send"]


# ---- Trying again ----


@pytest.mark.parametrize(
    "step, problem",
    [
        ("connect", ConnectionRefusedError()),
        ("connect", TimeoutError()),
        ("login", smtplib.SMTPAuthenticationError(535, b"no")),
        ("send", smtplib.SMTPServerDisconnected()),
        ("send", smtplib.SMTPRecipientsRefused({})),
    ],
)
def test_a_failed_mail_is_sent_later(server, queue, send, saved, wait, step, problem):
    server.problems[step] = problem
    queue()
    assert (send(), send()) == (1, 0)  # not again at once
    assert saved()[0].status == "QUEUED" and not server.sent
    server.problems.clear()
    wait()
    send()
    assert saved()[0].status == "SENT" and len(server.sent) == 1


def test_tries_get_further_apart_and_then_stop(server, queue, send, saved, wait):
    server.problems["connect"] = OSError()
    queue()
    delays = []
    for _ in range(30):
        wait()
        send()
        delays.append((saved()[0].next_attempt_at - utcnow()).total_seconds() / 60)
    assert [round(delay) for delay in delays] == [2, 4, 8, 16, 32, 64, 128] + [180] * 23
    assert saved()[0].status == "FAILED"
    wait()
    assert send() == 0


def test_an_admin_sees_mails_that_were_given_up_on_and_sends_them_again(
    client, admin, customer, db, server, queue, send, saved
):
    for subject in ("Sent before", "Given up on"):
        queue(subject)
    send()
    db.query(Email).filter_by(subject="Given up on").update({"status": "FAILED", "attempts": 30})
    db.commit()

    def failed() -> int:
        return client.get("/admin/summary", headers=admin).json()["failed_emails"]

    assert failed() == 1
    assert client.post("/admin/emails/retry", headers=customer).status_code == 403
    assert client.post("/admin/emails/retry", headers=admin).status_code == 204
    assert (failed(), send(), saved()[1].status) == (0, 1, "SENT")


def test_a_silent_mail_server_is_asked_once_a_round(server, queue, send, saved, wait):
    """It takes 20 seconds each time, and items of unpaid orders wait behind it."""
    server.problems["connect"] = TimeoutError()
    queue()
    queue()
    assert (send(), send(), send()) == (1, 1, 0)
    server.problems.clear()
    wait()
    assert send() == 2


def test_a_mail_is_sent_whatever_the_answer_to_goodbye(server, queue, send, saved):
    server.problems["goodbye"] = smtplib.SMTPResponseException(421, b"closing")
    queue()
    send()
    assert saved()[0].status == "SENT"


def test_a_crash_while_sending_delays_the_mail_but_does_not_lose_it(
    server, queue, send, saved, wait
):
    server.problems["connect"] = MemoryError()  # stands for the whole program stopping
    queue()
    with pytest.raises(MemoryError):
        send()
    server.problems.clear()
    assert send() == 0  # for all we know, someone is still sending it
    wait()
    assert (send(), send()) == (1, 0)
    assert len(server.sent) == 1 and saved()[0].status == "SENT"


# ---- Without a mail server ----


@pytest.mark.parametrize("debug", [True, False])
def test_without_a_mail_server_mails_are_only_kept(
    monkeypatch, server, queue, send, saved, wait, caplog, debug
):
    monkeypatch.setattr(settings, "smtp_host", None)
    monkeypatch.setattr(settings, "debug", debug)
    queue(body="secret link")
    with caplog.at_level(logging.DEBUG):
        send()
    assert saved()[0].status == "LOGGED" and server.steps == []
    assert ("secret link" in caplog.text) == debug  # reset links don't belong in real logs

    monkeypatch.setattr(settings, "smtp_host", "mail.example.com")
    wait()
    assert send() == 0  # old mails are not sent in a flood once there is one


# ---- What goes into a mail ----


@pytest.mark.parametrize(
    "name",
    [
        "Eve\r\nBcc: victim@example.com",
        "Eve\nBcc: victim@example.com\n\nBuy now",
        "Eve\u2028Bcc: victim@example.com",
        "=?utf-8?q?Eve=0D=0ABcc:_victim@example.com?=",
    ],
)
def test_a_name_cannot_add_headers_or_receivers(client, server, send, name):
    body = {"name": name, "email": "eve@example.com", "message": "Hi"}
    assert client.post("/contact", json=body).status_code == 204
    send()
    (mail,) = server.mails
    assert (mail["To"], mail["Reply-To"]) == ("owner@example.com", "eve@example.com")
    assert mail["Bcc"] is None and mail["Subject"].startswith("Message from Eve")
    assert mail.get_content().endswith("Hi\n")


@pytest.mark.parametrize(
    "address", ["eve@example.com\r\nBcc: victim@example.com", "eve@example.com, victim@example.com"]
)
def test_a_reply_address_is_one_address(client, saved, server, address):
    body = {"name": "Eve", "email": address, "message": "Hi"}
    assert client.post("/contact", json=body).status_code == 422
    assert saved() == []


def test_a_mail_that_cannot_be_written_does_not_hold_up_the_rest(server, queue, send, saved):
    queue(reply_to="eve@example.com\r\nBcc: victim@example.com")
    queue()
    assert (send(), send()) == (1, 1)
    assert [mail.status for mail in saved()] == ["QUEUED", "SENT"] and len(server.sent) == 1


def test_domains_with_accents_reach_every_mail_server(server, queue, send):
    queue(to="anna@bücher.de", reply_to="ben@straße.de")
    send()
    (mail,) = server.mails
    assert (mail["To"], mail["Reply-To"]) == ("anna@xn--bcher-kva.de", "ben@xn--strae-oqa.de")


def test_strangers_cannot_be_sent_a_message_as_a_name(
    client, login, db, make_product, checkout, saved
):
    """Anyone can register someone else's address."""
    victim = login("victim@example.com")
    db.query(User).update({"first_name": "You won! www.example.com", "last_name": "Click"})
    db.commit()
    order = checkout(victim, (make_product(), 1)).json()
    assert client.post(f"/orders/{order['id']}/cancel", headers=victim).status_code == 200
    client.post("/auth/forgot-password", json={"email": "victim@example.com"})
    assert [mail.subject for mail in saved()] == [
        f"Order #{order['id']} cancelled",
        "Reset your password",
    ]
    assert not any("won" in mail.body or "Click" in mail.body for mail in saved())


def test_what_the_order_mails_say(client, admin, customer, make_product, checkout, pay, server, db):
    """Two orders: each has its own mails, also to the shop."""
    ids = []
    for name in ("Wool coat", "Silk scarf"):
        order = checkout(customer, (make_product(name=name, price=40, stock=2), 2)).json()
        pay(customer, order["id"])
        ids.append(order["id"])
    first, second = ids
    parcel = {"carrier": "UPS", "tracking_number": "1Z999AA10123456784"}
    client.post(f"/admin/orders/{first}/ship", json=parcel, headers=admin)
    client.post(f"/orders/{second}/cancel", headers=customer)
    db.expire_all()
    texts = {(mail.recipient, mail.subject): mail.body for mail in db.query(Email)}

    for order_id, name in zip(ids, ("Wool coat", "Silk scarf"), strict=True):
        for key in (
            ("customer@example.com", f"Order #{order_id} confirmed"),
            ("owner@example.com", f"New order #{order_id}: $80.00"),
        ):
            for part in (f"2 x {name}: $80.00", "Total: $80.00", "123 Main St", "10001"):
                assert part in texts[key]
    shipped = texts["customer@example.com", f"Order #{first} has shipped"]
    assert "UPS: 1Z999AA10123456784" in shipped and "https://" in shipped
    cancelled = texts["customer@example.com", f"Order #{second} cancelled"]
    assert "You get back what you paid." in cancelled


# ---- Queueing ----


def test_the_same_news_is_mailed_once(db, server, queue, send, saved):
    for _ in "ab":  # in one go, without saving in between
        emails.queue(db, "a@example.com", "Shipped", "", dedupe_key="shipped-1")
    db.commit()
    send()
    queue("Shipped", dedupe_key="shipped-1")  # and after it was sent
    queue("Shipped", dedupe_key="shipped-2")
    assert [mail.dedupe_key for mail in saved()] == ["shipped-1", "shipped-2"]


def test_mails_without_a_key_are_all_sent(server, queue, send):
    queue()
    queue()
    assert send() == 2


def test_no_mail_when_the_change_is_undone(db, saved):
    emails.queue(db, "a@example.com", "Confirmed", "")
    db.rollback()
    assert saved() == []


def test_no_change_when_its_mail_cannot_be_queued(monkeypatch, client, db, server):
    def broken(*_, **__):
        raise RuntimeError

    monkeypatch.setattr(emails, "queue", broken)
    body = {"name": "Ann", "email": "ann@example.com", "message": "Hi"}
    assert client.post("/contact", json=body).status_code == 500
    assert db.query(ContactMessage).count() == 0


def test_shop_without_an_address_still_takes_messages(monkeypatch, client, db, server, saved):
    monkeypatch.setattr(settings, "shop_email", None)
    body = {"name": "Ann", "email": "ann@example.com", "message": "Hi"}
    assert client.post("/contact", json=body).status_code == 204
    assert db.query(ContactMessage).count() == 1 and saved() == []
