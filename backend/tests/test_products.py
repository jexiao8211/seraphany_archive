import pytest

NEW_PRODUCT = {
    "name": "Chanel Dress",
    "description": "Beautiful",
    "price": 1500.5,
    "category": "dresses",
    "images": ["/a.jpg", "/b.jpg"],
}


def names(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


def test_list_is_newest_first_and_paginated(client, make_product):
    for name in ("one", "two", "three"):
        make_product(name=name)

    assert names(client.get("/products")) == ["three", "two", "one"]
    assert names(client.get("/products?page=2&limit=2")) == ["one"]
    body = client.get("/products?page=2&limit=2").json()
    assert (body["total"], body["page"], body["limit"]) == (3, 2, 2)


def test_filter_by_category_and_search(client, make_product):
    make_product(name="Vintage Dress", category="dresses")
    make_product(name="Vintage Bag", category="bags")

    assert names(client.get("/products?category=bags")) == ["Vintage Bag"]
    assert names(client.get("/products?search=DRESS")) == ["Vintage Dress"]
    assert names(client.get("/products?category=&search=vintage")) == [
        "Vintage Bag",
        "Vintage Dress",
    ]


def test_search_treats_wildcards_as_text(client, make_product):
    make_product(name="Plain")
    make_product(name="100% silk")
    assert names(client.get("/products?search=%25")) == ["100% silk"]


@pytest.mark.parametrize("query", ["page=0", "limit=0", "limit=-1", "limit=1000000"])
def test_bad_paging_is_rejected(client, query):
    assert client.get(f"/products?{query}").status_code == 422


def test_get_product(client, make_product):
    body = client.get(f"/products/{make_product(price=19.99)}").json()
    assert body["price"] == 19.99
    assert body["images"] == ["/uploads/products/a.jpg"]


def test_product_without_images_returns_empty_list(client, make_product):
    assert client.get(f"/products/{make_product(images=None)}").json()["images"] == []


@pytest.mark.parametrize("product_id, status", [("99999", 404), ("abc", 422), ("9" * 30, 422)])
def test_get_missing_product(client, product_id, status):
    assert client.get(f"/products/{product_id}").status_code == status


def test_admin_can_create_update_and_delete(client, admin):
    created = client.post("/products", json=NEW_PRODUCT, headers=admin)
    assert created.status_code == 201
    assert created.json().items() >= (NEW_PRODUCT | {"is_available": True}).items()
    url = f"/products/{created.json()['id']}"

    changes = NEW_PRODUCT | {"name": "Renamed", "price": 9.99, "images": []}
    updated = client.put(url, json=changes, headers=admin)
    assert updated.status_code == 200
    assert client.get(url).json().items() >= changes.items()

    assert client.delete(url, headers=admin).json()["is_available"] is False
    assert names(client.get("/products")) == []
    # Old links still work and show the item as sold out.
    assert client.get(url).json()["is_available"] is False


def test_update_changes_only_the_fields_sent(client, admin, make_product):
    url = f"/products/{make_product()}"
    before = client.get(url).json()
    after = client.put(url, json={"price": 50}, headers=admin)
    assert after.status_code == 200
    unchanged = ("name", "description", "category", "images")
    assert after.json()["price"] == 50
    assert [after.json()[key] for key in unchanged] == [before[key] for key in unchanged]


@pytest.mark.parametrize("method, url", [("PUT", "/products/9"), ("DELETE", "/products/9")])
def test_changing_a_missing_product_is_404(client, admin, method, url):
    assert client.request(method, url, json=NEW_PRODUCT, headers=admin).status_code == 404


@pytest.mark.parametrize("price", [0, -5, 1.999, 1e12])
def test_bad_price_is_rejected(client, admin, price):
    response = client.post("/products", json=NEW_PRODUCT | {"price": price}, headers=admin)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "method, url", [("POST", "/products"), ("PUT", "/products/1"), ("DELETE", "/products/1")]
)
def test_only_admins_can_change_products(client, customer, method, url):
    assert client.request(method, url, json=NEW_PRODUCT).status_code == 401
    assert client.request(method, url, json=NEW_PRODUCT, headers=customer).status_code == 403
