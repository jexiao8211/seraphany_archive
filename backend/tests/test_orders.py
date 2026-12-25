"""Placing, paying for, sending and cancelling orders, as the website does it."""

import uuid
from datetime import timedelta

import pytest

from app import maintenance
from app.models import Order, OrderItem, Refund, ShippingRate, TaxRate, User, utcnow

from .conftest import ADDRESS

# ---- Prices ----


def test_quote_adds_shipping_and_tax(client, db, make_product):
    db.query(ShippingRate).delete()
    db.add(ShippingRate(name="Post", countries=["US"], price=8, free_over=150))
    db.add(ShippingRate(name="Courier", countries=["US"], price=20))
    db.add(ShippingRate(name="World", countries=[], price=35))
    db.add(TaxRate(country="US", state="", percent=5))
    db.add(TaxRate(country="US", state="NY", percent="8.875", applies_to_shipping=True))
    db.commit()
    dress = make_product(price=100, stock=5)

    def quote(quantity=1, **place):
        items = [{"product_id": dress, "quantity": quantity}]
        return client.post("/orders/quote", json={"items": items, **place}).json()

    def amounts(quote):
        return quote["subtotal"], quote["shipping_amount"], quote["tax_amount"], quote["total"]

    assert amounts(quote()) == (100, None, None, 100)
    ny = quote(country="US", state="ny")
    assert amounts(ny) == (100, 8, 9.59, 117.59)  # tax on shipping too, rounded half up
    assert [option["name"] for option in ny["shipping_options"]] == ["Post", "Courier"]
    courier = ny["shipping_options"][1]["id"]
    assert amounts(quote(country="US", state="NY", shipping_rate_id=courier))[1] == 20
    assert amounts(quote(country="US", state="CA")) == (100, 8, 5, 113)
    assert amounts(quote(quantity=2, country="US", state="CA")) == (200, 0, 10, 210)
    assert amounts(quote(country="FR")) == (100, 35, 0, 135)


def test_the_cheapest_shipping_is_suggested(client, db, make_product):
    db.query(ShippingRate).delete()
    db.add(ShippingRate(name="Post", countries=[], price=8))
    db.add(ShippingRate(name="Courier", countries=[], price=20, free_over=150))
    db.commit()
    dress = make_product(price=100, stock=2)
    for quantity, names in [(1, ["Post", "Courier"]), (2, ["Courier", "Post"])]:
        body = {"items": [{"product_id": dress, "quantity": quantity}], "country": "FR"}
        quote = client.post("/orders/quote", json=body).json()
        assert [option["name"] for option in quote["shipping_options"]] == names
        assert quote["shipping_rate_id"] == quote["shipping_options"][0]["id"]


def test_quote_reports_what_is_left(client, make_product):
    one, gone = make_product(stock=1), make_product(is_available=False)
    items = [{"product_id": i, "quantity": 2} for i in (one, gone, 999)]
    lines = client.post("/orders/quote", json={"items": items}).json()["lines"]
    assert [(line["available"], line["name"]) for line in lines] == [
        (1, "Vintage Dress"),
        (0, "Vintage Dress"),
        (0, None),
    ]


def test_quote_where_the_shop_does_not_deliver(client, db, checkout, customer, make_product):
    db.query(ShippingRate).update({"countries": ["FR"]})
    db.commit()
    dress = make_product()
    body = {"items": [{"product_id": dress, "quantity": 1}], "country": "US", "state": "NY"}
    quote = client.post("/orders/quote", json=body).json()
    assert quote["shipping_options"] == [] and quote["shipping_rate_id"] is None
    response = checkout(customer, (dress, 1), shipping_rate_id=1, expected_total=100)
    assert response.status_code == 409


# ---- Placing ----


def test_order_from_checkout_to_delivery(
    client, checkout, pay, customer, admin, make_product, stock, mails
):
    dress = make_product(name="Dress", price=19.99, stock=3)
    bag = make_product(name="Bag", price=0.01, stock=5)

    order = checkout(customer, (dress, 3), (bag, 1)).json()
    assert (order["total_amount"], order["status"], order["payment_status"]) == (
        59.98,
        "PENDING",
        "UNPAID",
    )
    assert order["can_pay"] and order["shipping_address"] == ADDRESS
    assert [(i["product_name"], i["quantity"], i["price"]) for i in order["items"]] == [
        ("Dress", 3, 19.99),
        ("Bag", 1, 0.01),
    ]
    assert (stock(dress), stock(bag)) == (0, 4)

    paid = pay(customer, order["id"])
    assert (paid["status"], paid["payment_status"], paid["can_pay"]) == ("CONFIRMED", "PAID", False)

    url = f"/admin/orders/{order['id']}"
    tracking = {"carrier": "USPS", "tracking_number": "9400"}
    assert client.post(f"{url}/deliver", headers=admin).status_code == 409  # not sent yet
    shipped = client.post(f"{url}/ship", json=tracking, headers=admin).json()
    assert shipped["status"] == "SHIPPED" and shipped["tracking_url"].endswith("9400")
    assert client.post(f"/orders/{order['id']}/cancel", headers=customer).status_code == 409
    assert client.post(f"{url}/cancel", headers=admin).status_code == 409
    assert client.post(f"{url}/deliver", headers=admin).json()["status"] == "DELIVERED"
    assert (stock(dress), stock(bag)) == (0, 4)
    assert [subject for _, subject in mails()] == [
        f"Order #{order['id']} confirmed",
        f"Order #{order['id']} has shipped",
    ]


def test_tracking_can_be_corrected_without_a_second_mail(
    client, checkout, pay, customer, admin, make_product, mails
):
    order_id = checkout(customer, (make_product(), 1)).json()["id"]
    pay(customer, order_id)
    for number in ("111", "222"):
        body = {"carrier": "UPS", "tracking_number": number}
        order = client.post(f"/admin/orders/{order_id}/ship", json=body, headers=admin).json()
    assert order["tracking_number"] == "222"
    assert [s for _, s in mails() if "shipped" in s] == [f"Order #{order_id} has shipped"]


@pytest.mark.parametrize("quantity, status", [(0, 422), (-1, 422), (3, 409)])
def test_bad_quantities_are_refused(checkout, customer, make_product, stock, quantity, status):
    dress = make_product(stock=2)
    assert (
        checkout(customer, (dress, quantity), expected_total=0, shipping_rate_id=1).status_code
        == status
    )
    assert stock(dress) == 2


def test_two_lines_for_one_product_share_its_stock(checkout, customer, make_product, stock):
    dress = make_product(stock=3)
    assert checkout(customer, (dress, 2), (dress, 2)).status_code == 409
    order = checkout(customer, (dress, 1), (dress, 2)).json()
    assert [item["quantity"] for item in order["items"]] == [3]
    assert stock(dress) == 0


@pytest.mark.parametrize(
    "product, message",
    [
        ({"is_available": False}, "sold out"),
        ({"stock": 0}, "sold out"),
        ({"price": 99999999, "stock": 9}, "too large"),
        ({"price": 0.2, "stock": 9}, "smallest order"),
    ],
)
def test_orders_that_cannot_be_made(checkout, customer, make_product, product, message):
    response = checkout(customer, (make_product(**product), 2))
    assert response.status_code == 409 and message in response.json()["detail"]


def test_says_which_unpaid_order_is_holding_an_item(checkout, customer, login, make_product):
    dress = make_product()
    order_id = checkout(customer, (dress, 1)).json()["id"]
    assert f"#{order_id}" in checkout(customer, (dress, 1)).json()["detail"]
    stranger = login("stranger@example.com")
    assert "sold out" in checkout(stranger, (dress, 1)).json()["detail"]


def test_unknown_product_is_refused(checkout, customer):
    assert checkout(customer, (999, 1), shipping_rate_id=1).status_code == 409


def test_a_changed_price_is_not_charged_silently(checkout, customer, make_product, stock):
    dress = make_product(price=100)
    assert checkout(customer, (dress, 1), expected_total=90).status_code == 409
    assert stock(dress) == 1


def test_the_same_checkout_twice_is_one_order(
    client, checkout, login, customer, make_product, stock
):
    dress, key = make_product(stock=5), str(uuid.uuid4())
    first = checkout(customer, (dress, 1), checkout_key=key).json()
    again = checkout(customer, (dress, 1), checkout_key=key).json()
    assert first["id"] == again["id"] and stock(dress) == 4
    stranger = login("stranger@example.com")
    assert checkout(stranger, (dress, 1), checkout_key=key).status_code == 409


def test_one_customer_cannot_hold_everything(client, checkout, customer, make_product):
    ids = [checkout(customer, (make_product(), 1)).json()["id"] for _ in range(3)]
    assert checkout(customer, (make_product(), 1)).status_code == 409
    client.post(f"/orders/{ids[0]}/cancel", headers=customer)
    assert checkout(customer, (make_product(), 1)).status_code == 201


def test_closed_shop_takes_no_orders(monkeypatch, client, checkout, customer, make_product, stock):
    monkeypatch.setattr("app.payments.settings.debug", False)
    dress = make_product()
    assert client.get("/config").json()["payments"] == "off"
    assert checkout(customer, (dress, 1)).status_code == 503
    assert stock(dress) == 1


@pytest.mark.parametrize(
    "change",
    [{"state": "Narnia"}, {"zip_code": ""}, {"country": "USA"}, {"street": " "}, {"city": "\0"}],
)
def test_incomplete_addresses_are_refused(checkout, customer, make_product, change):
    response = checkout(customer, (make_product(), 1), shipping_address=ADDRESS | change)
    assert response.status_code == 422


# ---- Paying ----


def test_paying_twice_returns_the_same_page(client, checkout, customer, make_product):
    order_id = checkout(customer, (make_product(), 1)).json()["id"]
    urls = {client.post(f"/orders/{order_id}/pay", headers=customer).json()["url"] for _ in "ab"}
    assert len(urls) == 1


def test_declined_payment_can_be_tried_again(client, checkout, pay, customer, make_product):
    order_id = checkout(customer, (make_product(), 1)).json()["id"]
    url = client.post(f"/orders/{order_id}/pay", headers=customer).json()["url"]
    demo = f"/payments/demo/{url.rsplit('/', 1)[1]}"
    assert client.post(demo, json={"outcome": "decline"}, headers=customer).status_code == 402
    assert pay(customer, order_id)["status"] == "CONFIRMED"


def test_paid_and_cancelled_orders_cannot_be_paid(client, checkout, pay, customer, make_product):
    paid, cancelled = (checkout(customer, (make_product(), 1)).json()["id"] for _ in "ab")
    pay(customer, paid)
    client.post(f"/orders/{cancelled}/cancel", headers=customer)
    for order_id in (paid, cancelled):
        assert client.post(f"/orders/{order_id}/pay", headers=customer).status_code == 409


# ---- Cancelling ----


def test_cancelling_gives_items_and_money_back_once(
    client, checkout, pay, customer, make_product, stock, mails
):
    dress = make_product(stock=2)
    order_id = checkout(customer, (dress, 2)).json()["id"]
    pay(customer, order_id)
    assert stock(dress) == 0
    for _ in "ab":
        order = client.post(f"/orders/{order_id}/cancel", headers=customer).json()
        assert (order["status"], order["payment_status"]) == ("CANCELLED", "REFUNDED")
    assert stock(dress) == 2
    assert [subject for _, subject in mails()] == [
        f"Order #{order_id} confirmed",
        f"Order #{order_id} cancelled",
    ]


def expire(db, order_id: int) -> None:
    db.get(Order, order_id).expires_at = utcnow() - timedelta(seconds=1)
    db.commit()


def test_unpaid_orders_run_out(
    client, db, session_factory, checkout, pay, customer, make_product, stock
):
    dress, bag, hat = make_product(), make_product(), make_product()
    late = checkout(customer, (dress, 1)).json()["id"]
    paid = checkout(customer, (bag, 1)).json()["id"]
    waiting = checkout(customer, (hat, 1)).json()["id"]
    pay(customer, paid)
    for order_id in (late, paid):
        expire(db, order_id)
    assert client.post(f"/orders/{late}/pay", headers=customer).status_code == 409

    maintenance.run_once(session_factory)

    statuses = {
        order["id"]: order["status"]
        for order in client.get("/orders", headers=customer).json()["items"]
    }
    assert statuses == {late: "CANCELLED", paid: "CONFIRMED", waiting: "PENDING"}
    assert (stock(dress), stock(bag), stock(hat)) == (1, 0, 0)


def test_orders_from_before_stock_existed(
    client, db, session_factory, customer, admin, make_product, stock
):
    """They took nothing out of stock, can't be paid here, and must not disappear."""
    dress = make_product(stock=1)
    old = Order(
        user=db.query(User).filter_by(email="customer@example.com").one(),
        subtotal=100,
        total_amount=100,
        shipping_address={"street": "1 Old Rd", "country": "USA"},
        holds_stock=False,
        items=[OrderItem(product_id=dress, product_name="Dress", price=100, quantity=1)],
    )
    db.add(old)
    db.commit()
    maintenance.run_once(session_factory)

    order = client.get(f"/orders/{old.id}", headers=customer).json()
    assert (order["status"], order["can_pay"], order["can_cancel"]) == ("PENDING", False, True)
    assert order["pay_until"] is None
    assert client.post(f"/orders/{old.id}/pay", headers=customer).status_code == 409
    paid = client.post(f"/admin/orders/{old.id}/mark-paid", headers=admin).json()
    assert (paid["status"], paid["payment_status"]) == ("CONFIRMED", "PAID")
    cancelled = client.post(f"/orders/{old.id}/cancel", headers=customer).json()
    assert (cancelled["status"], cancelled["payment_status"]) == ("CANCELLED", "REFUND_PENDING")
    assert stock(dress) == 1
    done = client.post(f"/admin/orders/{old.id}/mark-refunded", headers=admin).json()
    assert done["payment_status"] == "REFUNDED"


# ---- Who may see what ----


def test_list_shows_only_own_orders_newest_first(client, checkout, login, make_product):
    alice, bob = login("alice@example.com"), login("bob@example.com")
    first, second = (checkout(alice, (make_product(), 1)).json()["id"] for _ in "ab")
    checkout(bob, (make_product(), 1))
    page = client.get("/orders", headers=alice).json()
    assert ([order["id"] for order in page["items"]], page["total"]) == ([second, first], 2)


@pytest.mark.parametrize("action", ["", "/pay", "/cancel", "/check-payment"])
def test_other_customers_orders_look_missing(client, checkout, login, make_product, action):
    alice, bob = login("alice@example.com"), login("bob@example.com")
    url = f"/orders/{checkout(alice, (make_product(), 1)).json()['id']}{action}"
    method = "POST" if action else "GET"
    assert client.request(method, url, headers=bob).status_code == 404
    assert client.request(method, url).status_code == 401


@pytest.mark.parametrize(
    "action", ["mark-paid", "ship", "deliver", "cancel", "retry-refund", "mark-refunded"]
)
def test_only_admins_manage_orders(client, checkout, customer, admin, make_product, action):
    order_id = checkout(customer, (make_product(), 1)).json()["id"]
    url = f"/admin/orders/{order_id}/{action}"
    assert client.post(url, json={}, headers=customer).status_code == 403
    assert client.post(url, json={}).status_code == 401
    missing = f"/admin/orders/999/{action}"
    assert client.post(missing, json={}, headers=admin).status_code == 404


def test_admin_finds_orders(client, checkout, pay, login, admin, make_product):
    alice, bob = login("alice@example.com"), login("bob_1@example.com")
    first = checkout(alice, (make_product(), 1)).json()["id"]
    second = checkout(bob, (make_product(), 1)).json()["id"]
    pay(bob, second)

    def find(**params):
        orders = client.get("/admin/orders", params=params, headers=admin).json()["items"]
        return [order["id"] for order in orders]

    assert find() == [second, first]
    assert find(status="CONFIRMED") == [second]
    assert find(search="ALICE") == find(search=f"#{first}") == [first]
    assert find(search="b%1") == []  # % is not a wildcard
    assert find(search="test user") == [second, first]
    assert client.get("/admin/summary", headers=admin).json()["orders_to_ship"] == 1


def test_admin_sees_money_that_is_owed_by_hand(
    client, checkout, pay, customer, admin, make_product
):
    by_hand, by_card = (checkout(customer, (make_product(), 1)).json()["id"] for _ in "ab")
    client.post(f"/admin/orders/{by_hand}/mark-paid", headers=admin)
    pay(customer, by_card)
    for order_id in (by_hand, by_card):
        client.post(f"/orders/{order_id}/cancel", headers=customer)

    def owed():
        found = client.get("/admin/orders", params={"refund_problems": True}, headers=admin).json()
        count = client.get("/admin/summary", headers=admin).json()["refunds_to_fix"]
        return [order["id"] for order in found["items"]], count

    assert owed() == ([by_hand], 1)
    client.post(f"/admin/orders/{by_hand}/mark-refunded", headers=admin)
    assert owed() == ([], 0)


def test_retrying_a_refund_never_counts_as_paying_back_by_hand(
    client, checkout, customer, admin, make_product, db
):
    """Paid by hand, and also by a card payment whose refund then failed."""
    order_id = checkout(customer, (make_product(), 1)).json()["id"]
    client.post(f"/admin/orders/{order_id}/mark-paid", headers=admin)
    client.post(f"/admin/orders/{order_id}/cancel", headers=admin)
    db.add(Refund(order_id=order_id, provider="demo", payment_ref="x", amount=10, status="FAILED"))
    db.commit()
    order = client.post(f"/admin/orders/{order_id}/retry-refund", headers=admin).json()
    assert [refund["status"] for refund in order["refunds"]] == ["SUCCEEDED"]
    assert order["needs_manual_refund"] and order["payment_status"] == "REFUND_PENDING"
