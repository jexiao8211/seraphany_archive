import pytest

ADDRESS = {
    "street": "123 Main St",
    "city": "New York",
    "state": "NY",
    "zip_code": "10001",
    "country": "USA",
}


@pytest.fixture
def place_order(client, make_product):
    def _place(headers, *lines):
        lines = lines or ((make_product(), 1),)
        items = [{"product_id": product_id, "quantity": quantity} for product_id, quantity in lines]
        body = {"items": items, "shipping_address": ADDRESS}
        return client.post("/orders", json=body, headers=headers)

    return _place


def test_create_order(place_order, client, customer, make_product):
    dress, bag = make_product(name="Dress", price=19.99), make_product(name="Bag", price=0.01)

    response = place_order(customer, (dress, 3), (bag, 1))

    assert response.status_code == 201
    order = response.json()
    assert order["total_amount"] == 59.98
    assert order["status"] == "PENDING"
    assert order["shipping_address"] == ADDRESS
    assert [(i["product_name"], i["quantity"], i["price"]) for i in order["items"]] == [
        ("Dress", 3, 19.99),
        ("Bag", 1, 0.01),
    ]
    assert client.get(f"/orders/{order['id']}", headers=customer).json() == order


@pytest.mark.parametrize(
    "product_id, quantity, status", [(99999, 1, 400), (1, 0, 422), (1, -1, 422)]
)
def test_invalid_lines_are_rejected(
    place_order, customer, make_product, product_id, quantity, status
):
    make_product()
    assert place_order(customer, (product_id, quantity)).status_code == status


def test_unavailable_product_cannot_be_ordered(place_order, customer, make_product):
    response = place_order(customer, (make_product(is_available=False), 1))
    assert response.status_code == 400
    assert "not available" in response.json()["detail"]


def test_total_too_large_for_the_database_is_rejected(place_order, customer, make_product):
    assert place_order(customer, (make_product(price=99999999), 2)).status_code == 400


def test_list_shows_only_own_orders_newest_first(place_order, client, login):
    alice, bob = login("alice@example.com"), login("bob@example.com")
    first, second = place_order(alice).json()["id"], place_order(alice).json()["id"]
    place_order(bob)
    assert [o["id"] for o in client.get("/orders", headers=alice).json()] == [second, first]


def test_other_customers_orders_are_forbidden(place_order, client, login):
    alice, bob = login("alice@example.com"), login("bob@example.com")
    url = f"/orders/{place_order(alice).json()['id']}"
    assert client.get(url, headers=bob).status_code == 403
    assert client.post(f"{url}/cancel", headers=bob).status_code == 403


def test_only_admins_can_set_status(place_order, client, customer, admin):
    order_id = place_order(customer).json()["id"]
    url, body = f"/orders/{order_id}/status", {"status": "DELIVERED"}

    assert client.put(url, json=body, headers=customer).status_code == 403
    assert client.get(f"/orders/{order_id}", headers=customer).json()["status"] == "PENDING"

    assert client.put(url, json=body, headers=admin).json()["new_status"] == "DELIVERED"
    assert client.get(f"/orders/{order_id}", headers=customer).json()["status"] == "DELIVERED"
    assert client.put(url, json={"status": "LOST"}, headers=admin).status_code == 422
    assert client.put("/orders/999/status", json=body, headers=admin).status_code == 404


@pytest.mark.parametrize(
    "status, expected",
    [
        ("PENDING", 200),
        ("CONFIRMED", 200),
        ("SHIPPED", 400),
        ("DELIVERED", 400),
        ("CANCELLED", 400),
    ],
)
def test_orders_can_be_cancelled_until_they_ship(
    place_order, client, customer, admin, status, expected
):
    order_id = place_order(customer).json()["id"]
    client.put(f"/orders/{order_id}/status", json={"status": status}, headers=admin)
    response = client.post(f"/orders/{order_id}/cancel", headers=customer)
    assert response.status_code == expected


@pytest.mark.parametrize(
    "method, url",
    [
        ("POST", "/orders"),
        ("GET", "/orders"),
        ("GET", "/orders/1"),
        ("PUT", "/orders/1/status"),
        ("POST", "/orders/1/cancel"),
    ],
)
def test_authentication_is_required(client, method, url):
    assert client.request(method, url, json={}).status_code == 401


def test_missing_order_is_404(client, customer):
    assert client.get("/orders/1", headers=customer).status_code == 404
