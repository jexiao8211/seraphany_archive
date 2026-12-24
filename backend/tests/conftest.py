"""Shared fixtures. Every test gets its own empty in-memory SQLite database."""

import os
import tempfile

# Set before importing the app, so tests never touch a real database or the uploads folder.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-only-secret-key-that-is-long-enough"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth import create_access_token, create_user
from app.database import get_db
from app.main import app
from app.models import Base, Product


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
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
    yield TestClient(app, raise_server_exceptions=False)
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
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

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
        }
        product = Product(**(fields | overrides))
        db.add(product)
        db.commit()
        return product.id

    return _make
