"""Browsing: many visitors at once, and what SQLite sorts and compares differently."""

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database
from app.main import app


@pytest.fixture
def real_engine(client, postgres_url, monkeypatch):
    """The connections and limits of the real shop, which the other tests replace."""
    engine = create_engine(
        postgres_url, max_overflow=database.REQUESTS_AT_ONCE, pool_timeout=3, pool_size=5
    )
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(engine, autoflush=False))
    app.dependency_overrides.clear()
    yield engine
    engine.dispose()


def test_a_burst_of_visitors_does_not_freeze_the_shop(customer, real_engine):
    async def burst() -> list[int]:
        transport = ASGITransport(app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://shop/api") as browser:
            visits = [browser.get("/orders", headers=customer, timeout=60) for _ in range(300)]
            return [response.status_code for response in await asyncio.gather(*visits)]

    assert set(asyncio.run(burst())) == {200}


def test_a_slow_visitor_does_not_keep_a_database_connection(real_engine):
    busy = []

    async def watched(scope, receive, send):
        async def slow_send(message):
            busy.append(real_engine.pool.checkedout())
            await send(message)

        await app(scope, receive, slow_send)

    async def visit() -> int:
        async with AsyncClient(transport=ASGITransport(watched), base_url="http://shop") as browser:
            return (await browser.get("/api/products")).status_code

    assert asyncio.run(visit()) == 200
    assert set(busy) == {0}


@pytest.mark.parametrize("sort", ["newest", "price_asc", "price_desc"])
def test_equal_products_are_on_exactly_one_page(client, make_product, sort):
    products = {make_product() for _ in range(60)}
    seen = []
    for page in range(1, 7):
        query = {"page": page, "limit": 10, "sort": sort}
        seen += [item["id"] for item in client.get("/products", params=query).json()["items"]]
    assert len(seen) == 60 and set(seen) == products


def test_search_ignores_capital_letters_and_treats_wildcards_as_text(client, make_product):
    make_product(name="Silk Dress")
    make_product(name="100% wool")

    def found(search: str) -> list[str]:
        items = client.get("/products", params={"search": search}).json()["items"]
        return [item["name"] for item in items]

    assert found("silk DRESS") == ["Silk Dress"]
    assert (found("%"), found("_")) == (["100% wool"], [])
