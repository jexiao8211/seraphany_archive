"""The contact form and the newsletter."""

import csv
from datetime import date, timedelta

import pytest

from app.config import settings
from app.models import ContactMessage, Email, NewsletterSubscriber, utcnow

MESSAGE = {
    "topic": "rental",
    "name": "Eve Smith",
    "email": "eve@example.com",
    "message": "Is the red dress free?",
    "preferred_date": "2030-05-06",
}


# ---- Contact form ----


def test_a_message_reaches_the_shop(client, db, admin, monkeypatch):
    monkeypatch.setattr(settings, "shop_email", "shop@example.com")
    assert client.post("/contact", json=MESSAGE).status_code == 204

    [message] = client.get("/admin/messages", headers=admin).json()["items"]
    assert message.items() >= (MESSAGE | {"is_done": False}).items()
    mail = db.query(Email).one()
    assert (mail.recipient, mail.reply_to) == ("shop@example.com", "eve@example.com")
    for part in ("Eve Smith", "rental", "2030-05-06", "Is the red dress free?"):
        assert part in mail.body


def test_a_message_is_kept_when_the_shop_has_no_email(client, db):
    body = {key: MESSAGE[key] for key in ("name", "email", "message")}
    assert client.post("/contact", json=body).status_code == 204
    message = db.query(ContactMessage).one()
    assert (message.topic, message.preferred_date) == ("general", None)
    assert db.query(Email).count() == 0


def test_a_name_cannot_add_mail_headers(client, db, monkeypatch):
    monkeypatch.setattr(settings, "shop_email", "shop@example.com")
    client.post("/contact", json=MESSAGE | {"name": "Eve\r\nBcc: all@example.com"})
    assert db.query(Email).one().subject == "Message from Eve Bcc: all@example.com"


@pytest.mark.parametrize("topic", ["general", "rental", "appointment"])
def test_topics(client, db, topic):
    assert client.post("/contact", json=MESSAGE | {"topic": topic}).status_code == 204
    message = db.query(ContactMessage).one()
    assert (message.topic, message.preferred_date) == (topic, date(2030, 5, 6))


@pytest.mark.parametrize(
    "bad",
    [
        {"topic": "other"},
        {"preferred_date": "2030-02-30"},
        {"preferred_date": "soon"},
        {"email": "nope"},
        {"name": " "},
        {"message": ""},
        {"message": "a\x00b"},
        {"message": "x" * 5001},
    ],
)
def test_incomplete_messages_are_refused(client, db, bad):
    assert client.post("/contact", json=MESSAGE | bad).status_code == 422
    assert db.query(ContactMessage).count() == 0


def test_a_preferred_date_is_not_in_the_past(client):
    def send(days: int) -> int:
        day = (utcnow() + timedelta(days=days)).date().isoformat()
        return client.post("/contact", json=MESSAGE | {"preferred_date": day}).status_code

    # Yesterday can still be today where the customer is.
    assert [send(days) for days in (-7, -2, -1, 0, 30)] == [422, 422, 204, 204, 204]


@pytest.mark.parametrize(
    "path, table", [("/contact", ContactMessage), ("/newsletter", NewsletterSubscriber)]
)
def test_the_public_forms_are_limited(client, db, path, table):
    def send(number: int) -> int:
        return client.post(path, json=MESSAGE | {"email": f"eve{number}@example.com"}).status_code

    assert [send(number) for number in range(11)] == [204] * 10 + [429]
    assert db.query(table).count() == 10


# ---- The admin's inbox ----


def test_working_through_the_inbox(client, admin):
    for name in ("first", "second", "third"):
        client.post("/contact", json=MESSAGE | {"name": name})

    def inbox(query=""):
        body = client.get(f"/admin/messages?{query}", headers=admin).json()
        return body["total"], [message["name"] for message in body["items"]]

    def to_do():
        return client.get("/admin/summary", headers=admin).json()["new_messages"]

    assert inbox() == (3, ["third", "second", "first"]) and to_do() == 3
    assert inbox("page=2&limit=2") == (3, ["first"])

    done = client.put("/admin/messages/2", json={"is_done": True}, headers=admin)
    assert (done.json()["name"], done.json()["is_done"]) == ("second", True)
    assert inbox() == (2, ["third", "first"]) and to_do() == 2
    assert inbox("done=true") == (1, ["second"])

    client.put("/admin/messages/2", json={"is_done": False}, headers=admin)
    assert to_do() == 3
    assert client.put("/admin/messages/9", json={"is_done": True}, headers=admin).status_code == 404


@pytest.mark.parametrize(
    "method, url",
    [("GET", "/admin/messages"), ("PUT", "/admin/messages/1"), ("GET", "/admin/newsletter.csv")],
)
def test_only_admins_can_read_messages(client, customer, method, url):
    client.post("/contact", json=MESSAGE)
    assert client.request(method, url, json={"is_done": True}).status_code == 401
    assert client.request(method, url, json={"is_done": True}, headers=customer).status_code == 403


# ---- Newsletter ----


@pytest.fixture
def subscribers(client, admin):
    """The rows of the exported list."""

    def _subscribers() -> list[dict[str, str]]:
        response = client.get("/admin/newsletter.csv", headers=admin)
        assert response.headers["content-type"].startswith("text/csv")
        assert 'filename="newsletter.csv"' in response.headers["content-disposition"]
        return list(csv.DictReader(response.text.splitlines()))

    return _subscribers


def test_subscribing_twice_and_leaving(client, subscribers):
    first, again = (
        client.post("/newsletter", json={"email": email})
        for email in ("Eve@example.com", "eve@Example.com")
    )
    assert first.status_code == again.status_code == 204 and first.content == again.content
    client.post("/newsletter", json={"email": "bob@example.com"})
    rows = subscribers()
    assert [row["email"] for row in rows] == ["eve@example.com", "bob@example.com"]
    assert date.fromisoformat(rows[0]["subscribed"])

    page, token = rows[0]["unsubscribe_link"].split("#")
    assert page == f"{settings.site_url}/unsubscribe"
    for _ in range(2):  # a second click does no harm
        assert client.post("/newsletter/unsubscribe", json={"token": token}).status_code == 204
    assert [row["email"] for row in subscribers()] == ["bob@example.com"]

    client.post("/newsletter", json={"email": "eve@example.com"})
    assert len(subscribers()) == 2
    # The link in an older newsletter still works.
    assert client.post("/newsletter/unsubscribe", json={"token": token}).status_code == 204
    assert [row["email"] for row in subscribers()] == ["bob@example.com"]


def test_a_made_up_unsubscribe_link_removes_nobody(client, subscribers):
    client.post("/newsletter", json={"email": "eve@example.com"})
    for token in ("", "made-up", "%"):
        answer = client.post("/newsletter/unsubscribe", json={"token": token})
        assert answer.status_code == 404
    assert len(subscribers()) == 1


def test_null_characters_never_reach_the_database(client):
    """PostgreSQL can't store or compare them, so there this would be a crash."""
    assert client.post("/newsletter/unsubscribe", json={"token": "\x00"}).status_code == 422


@pytest.mark.parametrize("sign", ["=", "+", "-"])
def test_a_spreadsheet_does_not_run_an_address_as_a_formula(client, subscribers, sign):
    assert client.post("/newsletter", json={"email": f"{sign}1+1@example.com"}).status_code == 204
    assert subscribers()[0]["email"] == f"'{sign}1+1@example.com"
