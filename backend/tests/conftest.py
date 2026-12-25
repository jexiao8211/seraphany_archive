"""Shared fixtures. Every test gets its own empty in-memory SQLite database."""

import os
import tempfile
import uuid

# Set before importing the app, so tests never touch a real database or the uploads folder.
os.environ["DATABASE_URL"] = "postgresql://nowhere.invalid/none"  # never connected to
os.environ["DEBUG"] = "true"  # pretend payments
os.environ["SITE_URL"] = "http://localhost:5173"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

# A developer's own .env is read too, and a test must never take real money or send real mail.
settings.stripe_secret_key = settings.stripe_webhook_secret = None
settings.smtp_host = settings.shop_email = settings.frontend_dir = None

from app.auth import create_session, create_user
from app.database import get_db
from app.main import app
from app.models import Base, Email, Product, ShippingRate


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:  # the same free shipping that the migration adds
        session.add(ShippingRate(name="Standard shipping", countries=[], price=0))
        session.commit()
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def db(session_factory) -> Session:
    with session_factory() as session:
        yield session


@pytest.fixture
def client(session_factory):
    def override():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    yield TestClient(app, base_url="http://testserver/api", raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def login(db):
    """login("a@example.com") creates that user and returns their auth headers."""

    def _login(email: str = "customer@example.com", *, is_admin: bool = False) -> dict[str, str]:
        user = create_user(
            db,
            email=email,
            password="correct-horse",
            first_name="Test",
            last_name="User",
            is_admin=is_admin,
        )
        return {"Cookie": f"session={create_session(db, user)}"}

    return _login


@pytest.fixture
def customer(login):
    return login()


@pytest.fixture
def admin(login):
    return login("admin@example.com", is_admin=True)


@pytest.fixture
def make_product(db):
    def _make(**overrides) -> int:
        fields = {
            "name": "Vintage Dress",
            "description": "A dress",
            "price": 100,
            "category": "dresses",
            "images": ["/uploads/products/a.jpg"],
            "stock": 1,
        }
        product = Product(**(fields | overrides))
        db.add(product)
        db.commit()
        return product.id

    return _make


@pytest.fixture
def stock(session_factory):
    def _stock(product_id: int) -> int:
        with session_factory() as db:
            return db.get(Product, product_id).stock

    return _stock


@pytest.fixture
def mails(session_factory):
    """The receiver and subject of every mail so far, oldest first."""

    def _mails() -> list[tuple[str, str]]:
        with session_factory() as db:
            return [(mail.recipient, mail.subject) for mail in db.query(Email).order_by(Email.id)]

    return _mails


ADDRESS = {
    "full_name": "Test User",
    "street": "123 Main St",
    "street2": "",
    "city": "New York",
    "state": "NY",
    "zip_code": "10001",
    "country": "US",
    "phone": "",
}


@pytest.fixture
def checkout(client):
    """checkout(headers, (product_id, quantity), ...) does what the checkout page does.

    It asks for the price, then places an order for it. Returns the response.
    """

    def _checkout(headers, *lines, **overrides):
        items = [{"product_id": product_id, "quantity": quantity} for product_id, quantity in lines]
        place = {key: ADDRESS[key] for key in ("country", "state")}
        quote = client.post("/orders/quote", json={"items": items, **place}).json()
        body = {
            "items": items,
            "shipping_address": ADDRESS,
            "shipping_rate_id": quote.get("shipping_rate_id"),
            "expected_total": quote.get("total"),
            "checkout_key": str(uuid.uuid4()),
        }
        return client.post("/orders", json=body | overrides, headers=headers)

    return _checkout


@pytest.fixture
def pay(client):
    """Pay for an order on the pretend payment page. Returns the order."""

    def _pay(headers, order_id: int) -> dict:
        url = client.post(f"/orders/{order_id}/pay", headers=headers).json()["url"]
        session_id = url.rsplit("/", 1)[1]
        response = client.post(
            f"/payments/demo/{session_id}", json={"outcome": "pay"}, headers=headers
        )
        assert response.status_code == 200, response.text
        return response.json()

    return _pay
