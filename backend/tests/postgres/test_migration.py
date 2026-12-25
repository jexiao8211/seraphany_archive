"""The full-shop migration on a database with old rows in it, and the check that protects real ones."""

import pytest
from sqlalchemy import create_engine, make_url, text

from .conftest import alembic, refuse_real_databases

BEFORE, AFTER = "10bc8a133989", "a1f0c5d7e201"


@pytest.fixture
def old_shop(postgres_url):
    """An empty schema next to the normal one, so the other tests keep their tables."""
    url = make_url(postgres_url).update_query_dict({"options": "-csearch_path=old_shop"})
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("DROP SCHEMA IF EXISTS old_shop CASCADE"))
        db.execute(text("CREATE SCHEMA old_shop"))
    engine.url_text = url.render_as_string(hide_password=False)
    yield engine
    with engine.begin() as db:
        db.execute(text("DROP SCHEMA old_shop CASCADE"))
    engine.dispose()


def rows(engine, query: str) -> list[tuple]:
    with engine.connect() as db:
        return [tuple(row) for row in db.execute(text(query))]


def test_old_rows_survive_going_up_and_down(old_shop):
    alembic(old_shop.url_text, "upgrade", BEFORE)
    indexes = "SELECT indexdef FROM pg_indexes WHERE schemaname = 'old_shop' ORDER BY indexname"
    old_indexes = rows(old_shop, indexes)
    with old_shop.begin() as db:
        db.execute(
            text(
                """
                INSERT INTO users (id, email, first_name, last_name, password, is_admin) VALUES
                    (1, 'Alice@example.com', 'A', 'A', 'x', true),
                    (2, 'alice@example.com', 'A', 'A', 'x', false),
                    (3, 'ALICE@EXAMPLE.COM', 'A', 'A', 'x', false),
                    (4, 'Bob@example.com', 'B', 'B', 'x', false);
                INSERT INTO products (id, name, description, price, category, is_available) VALUES
                    (1, 'Dress', 'Red', 60, 'dresses', true), (2, 'Bag', 'Blue', 5, 'bags', false);
                INSERT INTO orders (id, user_id, total_amount, status, shipping_address) VALUES
                    (1, 2, 120, 'PENDING', '{"street": "1 Old Rd", "country": "USA"}'),
                    (2, 4, 5, 'CANCELLED', NULL);
                INSERT INTO order_items (order_id, product_id, quantity, price, product_name) VALUES
                    (1, 1, 2, 60, 'Dress'), (2, 2, 1, 5, 'Bag');
                """
            )
        )

    alembic(old_shop.url_text, "upgrade", AFTER)
    # The oldest account keeps the address. Nobody loses their orders.
    emails = [
        (1, "Alice@example.com"),
        (2, "duplicate-2-alice@example.com"),
        (3, "duplicate-3-ALICE@EXAMPLE.COM"),
        (4, "Bob@example.com"),
    ]
    assert rows(old_shop, "SELECT id, email FROM users ORDER BY id") == emails
    assert rows(old_shop, "SELECT id, stock, is_available FROM products ORDER BY id") == [
        (1, 1, True),
        (2, 1, False),
    ]
    # Old orders took nothing out of stock, were not paid here and never run out.
    new_columns = (
        "SELECT user_id, status, subtotal, shipping_amount, tax_amount, total_amount,"
        " payment_status, holds_stock, expires_at FROM orders ORDER BY id"
    )
    assert rows(old_shop, new_columns) == [
        (2, "PENDING", 120, 0, 0, 120, "UNPAID", False, None),
        (4, "CANCELLED", 5, 0, 0, 5, "UNPAID", False, None),
    ]
    assert rows(old_shop, "SELECT name, countries, price, is_active FROM shipping_rates") == [
        ("Standard shipping", "[]", 0, True)
    ]

    alembic(old_shop.url_text, "downgrade", BEFORE)
    assert rows(old_shop, "SELECT id, email FROM users ORDER BY id") == emails
    old_columns = (
        "SELECT id, user_id, total_amount, status, shipping_address FROM orders ORDER BY id"
    )
    assert rows(old_shop, old_columns) == [
        (1, 2, 120, "PENDING", '{"street": "1 Old Rd", "country": "USA"}'),
        (2, 4, 5, "CANCELLED", None),
    ]
    assert rows(old_shop, "SELECT count(*) FROM order_items") == [(2,)]
    tables = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'old_shop'"
    assert {name for (name,) in rows(old_shop, tables)} == {
        "alembic_version",
        "users",
        "products",
        "orders",
        "order_items",
    }
    assert rows(old_shop, indexes) == old_indexes

    alembic(old_shop.url_text, "upgrade", AFTER)
    assert rows(old_shop, new_columns)[0][:6] == (2, "PENDING", 120, 0, 0, 120)
    assert rows(old_shop, "SELECT id, email FROM users ORDER BY id") == emails


@pytest.mark.parametrize("name", ["shop", "postgres", "latest", "my_test"])
def test_real_databases_are_refused(name):
    with pytest.raises(pytest.fail.Exception, match="must start with"):
        refuse_real_databases(f"postgresql://localhost/{name}")


def test_test_databases_are_accepted():
    for name in ("test", "test_shop", "race"):
        refuse_real_databases(f"postgresql://localhost/{name}")


def test_two_copies_that_start_at_once_take_turns(old_shop, together):
    alembic(old_shop.url_text, "upgrade", BEFORE)
    together(*[lambda: alembic(old_shop.url_text, "upgrade", "head")] * 3)
    assert rows(old_shop, "SELECT count(*) FROM shipping_rates") == [(1,)]
