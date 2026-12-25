"""Several people, or one impatient person, ordering at the same moment."""

import uuid

import pytest
from sqlalchemy import text

from app.models import Order

from .conftest import order_body


def codes(responses) -> list[int]:
    return sorted(response.status_code for response in responses)


def test_the_last_item_is_sold_once(send, together, login, make_product, stock, db):
    dress = make_product(stock=1)
    buyers = [login(f"buyer{n}@example.com") for n in range(10)]
    answers = together(
        *(lambda b=b: send("/orders", b, json=order_body((dress, 1), total=100)) for b in buyers)
    )
    assert codes(answers) == [201] + [409] * 9
    assert stock(dress) == 0 and db.query(Order).count() == 1


def test_a_buyer_waits_while_another_takes_the_last_one(
    send, meanwhile, login, make_product, stock
):
    dress = make_product(stock=3)
    alice, bob = login("alice@example.com"), login("bob@example.com")
    race = meanwhile(
        lambda: send("/orders", alice, json=order_body((dress, 2), total=200)),
        lambda: send("/orders", bob, json=order_body((dress, 2), total=200)),
        before="UPDATE products",
    )
    assert (race.first.status_code, race.second.status_code) == (201, 409)
    assert race.second.json()["detail"] == "Only 1 of Vintage Dress left"
    assert stock(dress) == 1


def test_the_same_products_in_another_order_do_not_deadlock(
    send, together, login, make_product, stock
):
    one, two = make_product(stock=50), make_product(stock=50)
    buyers = [login(f"buyer{n}@example.com") for n in range(10)]
    carts = [((one, 1), (two, 1)), ((two, 1), (one, 1))] * 5
    for _ in range(3):
        answers = together(
            *(
                lambda b=buyer, c=cart: send("/orders", b, json=order_body(*c, total=200))
                for buyer, cart in zip(buyers, carts, strict=True)
            )
        )
        assert codes(answers) == [201] * 10
    assert (stock(one), stock(two)) == (20, 20)


def test_buying_and_cancelling_the_same_products_do_not_deadlock(
    send, buy, meanwhile, login, make_product, stock, db
):
    one, two = make_product(stock=5), make_product(stock=5)
    alice, bob = login("alice@example.com"), login("bob@example.com")
    order_id = buy(alice, one, two)
    # Now the second product comes first in the table, so only ORDER BY makes that query lock the
    # first one first. ANALYZE lets PostgreSQL see that the table is small enough to just read it.
    db.execute(text("UPDATE products SET description = 'edited' WHERE id = :id"), {"id": one})
    db.execute(text("ANALYZE products"))
    db.commit()
    race = meanwhile(
        lambda: send(f"/orders/{order_id}/cancel", alice),
        lambda: send("/orders", bob, json=order_body((one, 1), (two, 1), total=200)),
        after="UPDATE products",  # the first is given back, the second not yet
    )
    assert (race.first.status_code, race.second.status_code) == (200, 201)
    assert (stock(one), stock(two)) == (4, 4)


def test_one_checkout_sent_many_times_is_one_order(send, together, customer, make_product, stock):
    dress = make_product(stock=20)
    body = order_body((dress, 1), total=100)
    answers = together(*[lambda: send("/orders", customer, json=body)] * 8)
    assert codes(answers) == [201] * 8
    assert len({answer.json()["id"] for answer in answers}) == 1
    assert stock(dress) == 19


def test_two_customers_with_the_same_checkout_key(send, meanwhile, login, make_product, stock):
    """Only happens on purpose. One after the other, the second gets a 409."""
    dress, key = make_product(stock=5), str(uuid.uuid4())
    alice, bob = login("alice@example.com"), login("bob@example.com")
    race = meanwhile(
        lambda: send("/orders", alice, json=order_body((dress, 1), total=100, key=key)),
        lambda: send("/orders", bob, json=order_body((dress, 1), total=100, key=key)),
        before="UPDATE products",
    )
    assert (race.first.status_code, race.second.status_code) == (201, 409)
    assert stock(dress) == 4


def test_unpaid_orders_are_limited_even_all_at_once(send, together, customer, make_product, db):
    products = [make_product() for _ in range(8)]
    answers = together(
        *(
            lambda p=p: send("/orders", customer, json=order_body((p, 1), total=100))
            for p in products
        )
    )
    assert codes(answers) == [201] * 3 + [409] * 5
    assert db.query(Order).count() == 3


@pytest.mark.parametrize("change, left", [({"name": "Silk dress"}, 0), ({"stock": 5}, 5)])
def test_an_admin_edits_a_product_while_it_is_sold(
    send, meanwhile, customer, admin, make_product, stock, change, left
):
    dress = make_product(stock=1)
    race = meanwhile(
        lambda: send("/orders", customer, json=order_body((dress, 1), total=100)),
        lambda: send(f"/products/{dress}", admin, method="PUT", json=change),
        before="UPDATE products",
    )
    assert (race.first.status_code, race.second.status_code) == (201, 200)
    assert stock(dress) == left


@pytest.mark.parametrize(
    "change, answer",
    [
        ({"stock": 0}, "Vintage Dress is sold out"),
        ({"is_available": False}, "Vintage Dress is sold out"),
        ({"price": 120}, "Prices or delivery have changed. Please check the new total."),
    ],
)
def test_a_sale_sees_what_an_admin_just_changed(
    send, meanwhile, customer, admin, make_product, change, answer
):
    dress = make_product(stock=1)
    race = meanwhile(
        lambda: send(f"/products/{dress}", admin, method="PUT", json=change),
        lambda: send("/orders", customer, json=order_body((dress, 1), total=100)),
        after="UPDATE products",
    )
    assert race.first.status_code == 200
    assert (race.second.status_code, race.second.json()["detail"]) == (409, answer)
