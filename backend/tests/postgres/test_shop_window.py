"""Browsing: many visitors at once, and what SQLite sorts and compares differently."""

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database
from app.main import app


def test_a_burst_of_visitors_does_not_freeze_the_shop(client, customer, postgres_url, monkeypatch):
    """With real connections and threads, and far more requests than either."""
    engine = create_engine(
        postgres_url, max_overflow=database.REQUESTS_AT_ONCE, pool_timeout=3, pool_size=5
    )
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(engine, autoflush=False))
    app.dependency_overrides.clear()

    async def burst() -> list[int]:
        transport = ASGITransport(app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://shop/api") as browser:
            visits = [browser.get("/orders", headers=customer, timeout=60) for _ in range(300)]
            return [response.status_code for response in await asyncio.gather(*visits)]

    try:
        assert set(asyncio.run(burst())) == {200}
    finally:
        engine.dispose()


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
