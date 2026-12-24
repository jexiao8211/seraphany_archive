"""The catalogue: listing, searching, and the admin's changes."""

from datetime import timedelta

import pytest

from app.models import Product, utcnow

NEW_PRODUCT = {
    "name": "Chanel Dress",
    "description": "Beautiful",
    "price": 1500.5,
    "category": "dresses",
    "images": ["/uploads/products/a.webp", "https://example.com/b.jpg"],
    "stock": 3,
}


def names(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


# ---- Listing ----


def test_list_is_newest_first_and_paged(client, db, make_product):
    for days, name in ((1, "middle"), (0, "newest"), (2, "oldest")):
        make_product(name=name, created_at=utcnow() - timedelta(days=days))

    assert names(client.get("/products")) == ["newest", "middle", "oldest"]
    second = client.get("/products?page=2&limit=2")
    assert names(second) == ["oldest"]
    assert (second.json()["total"], second.json()["page"], second.json()["limit"]) == (3, 2, 2)
    assert names(client.get("/products?page=9")) == []


@pytest.mark.parametrize("sort", ["newest", "price_asc", "price_desc"])
def test_equal_products_are_on_exactly_one_page(client, make_product, sort):
    now = utcnow()
    ids = [make_product(price=5, created_at=now) for _ in range(7)]
    seen = []
    for page in range(1, 5):
        items = client.get(f"/products?sort={sort}&limit=2&page={page}").json()["items"]
        seen += [item["id"] for item in items]
    assert seen == (ids if sort == "price_asc" else ids[::-1])


def test_sorting_by_price(client, make_product):
    for price in (20, 100, 3):  # as text, 100 would come before 20
        make_product(name=str(price), price=price)
    assert names(client.get("/products?sort=price_asc")) == ["3", "20", "100"]
    assert names(client.get("/products?sort=price_desc")) == ["100", "20", "3"]


def test_filters_work_together(client, make_product):
    make_product(name="Vintage Dress", category="dresses", price=100)
    make_product(name="Vintage Bag", category="bags", price=50)
    make_product(name="Sold Bag", category="bags", price=200, stock=0)

    def found(**filters):
        return names(client.get("/products", params=filters))

    assert found(category="bags") == ["Sold Bag", "Vintage Bag"]
    assert found(category="BAGS") == []
    assert found(search=" DRESS ") == ["Vintage Dress"]
    assert found(category="", search="vintage") == ["Vintage Bag", "Vintage Dress"]
    assert found(min_price=50, max_price=100) == ["Vintage Bag", "Vintage Dress"]  # both ends count
    assert found(min_price="50.01", max_price="199.99") == ["Vintage Dress"]
    assert found(min_price=100, max_price=50) == []
    assert found(in_stock=True, category="bags", max_price=300) == ["Vintage Bag"]
    assert client.get("/products?in_stock=true").json()["total"] == 2


@pytest.mark.parametrize("wildcard", ["%", "_", "\\", "/"])
def test_search_treats_wildcards_as_text(client, make_product, wildcard):
    make_product(name="Plain")
    make_product(name=f"Silk {wildcard} wool")
    assert names(client.get("/products", params={"search": wildcard})) == [f"Silk {wildcard} wool"]


@pytest.mark.parametrize(
    "query",
    [
        "page=0",
        "page=99999999999999999999",
        "limit=0",
        "limit=101",
        "sort=random",
        "min_price=-1",
        "max_price=NaN",
        "search=%00",
        "category=%00",
    ],
)
def test_bad_queries_are_refused(client, query):
    assert client.get(f"/products?{query}").status_code == 422


def test_categories_that_have_something_in_them(client, make_product):
    for category in ("shoes", "bags", "bags"):
        make_product(category=category, stock=0)
    make_product(category="hats", is_available=False)
    assert client.get("/products/categories").json() == ["bags", "shoes"]


# ---- One product ----


def test_get_product(client, make_product):
    body = client.get(f"/products/{make_product(price=19.99)}").json()
    assert (body["price"], body["stock"]) == (19.99, 1)
    assert body["images"] == ["/uploads/products/a.jpg"]


def test_old_products_without_pictures_have_an_empty_list(client, make_product):
    product_id = make_product(images=None)
    assert client.get(f"/products/{product_id}").json()["images"] == []
    assert client.get("/products").json()["items"][0]["images"] == []


@pytest.mark.parametrize("product_id, status", [("99999", 404), ("abc", 422), ("9" * 30, 422)])
def test_get_missing_product(client, product_id, status):
    assert client.get(f"/products/{product_id}").status_code == status


# ---- Changes by an admin ----


def test_create_change_remove_and_restore(client, admin):
    created = client.post("/products", json=NEW_PRODUCT, headers=admin)
    assert created.status_code == 201
    assert created.json().items() >= (NEW_PRODUCT | {"is_available": True}).items()
    url = f"/products/{created.json()['id']}"

    changes = NEW_PRODUCT | {"name": "Renamed", "price": 9.99, "images": [], "stock": 0}
    assert client.put(url, json=changes, headers=admin).status_code == 200
    assert client.get(url).json().items() >= changes.items()

    assert client.delete(url, headers=admin).json()["is_available"] is False
    assert names(client.get("/products")) == []
    assert names(client.get("/admin/products", headers=admin)) == []
    assert names(client.get("/admin/products?removed=true", headers=admin)) == ["Renamed"]
    # Old links still work and show the item as sold out.
    assert client.get(url).json()["is_available"] is False

    restored = client.put(url, json={"is_available": True}, headers=admin).json()
    assert restored.items() >= (changes | {"is_available": True}).items()
    assert names(client.get("/products")) == ["Renamed"]
    assert names(client.get("/admin/products?removed=true", headers=admin)) == []


def test_a_new_product_is_one_of_a_kind_unless_told_otherwise(client, admin):
    body = {key: NEW_PRODUCT[key] for key in ("name", "description", "price", "category")}
    created = client.post("/products", json=body, headers=admin).json()
    assert (created["stock"], created["images"]) == (1, [])


@pytest.mark.parametrize("change", [{}, {"price": 50}, {"stock": 7}, {"images": []}])
def test_update_changes_only_the_fields_sent(client, admin, make_product, change):
    url = f"/products/{make_product(stock=4)}"
    before = client.get(url).json()
    after = client.put(url, json=change, headers=admin).json()
    before.pop("updated_at"), after.pop("updated_at")
    assert after == before | change


@pytest.mark.parametrize("field", [*NEW_PRODUCT, "is_available"])
def test_a_field_cannot_be_emptied_with_null(client, admin, make_product, field):
    url = f"/products/{make_product()}"
    before = client.get(url).json()
    assert client.put(url, json={field: None}, headers=admin).status_code == 422
    assert client.get(url).json() == before


@pytest.mark.parametrize(
    "bad",
    [
        {"price": 0},
        {"price": -5},
        {"price": 1.999},
        {"price": 1e12},
        {"stock": -1},
        {"stock": 1.5},
        {"stock": 10_001},
        {"name": "  "},
        {"name": "a\x00b"},
        {"description": "a\x00b"},
        {"category": ""},
        {"images": ["javascript:alert(1)"]},
        {"images": ["/uploads/a.jpg"] * 11},
    ],
)
def test_bad_values_are_refused(client, db, admin, make_product, bad):
    assert client.post("/products", json=NEW_PRODUCT | bad, headers=admin).status_code == 422
    assert db.query(Product).count() == 0
    url = f"/products/{make_product()}"
    assert client.put(url, json=bad, headers=admin).status_code == 422


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_changing_a_missing_product_is_404(client, admin, method):
    response = client.request(method, "/products/9", json=NEW_PRODUCT, headers=admin)
    assert response.status_code == 404


@pytest.mark.parametrize(
    "method, url",
    [
        ("POST", "/products"),
        ("PUT", "/products/1"),
        ("DELETE", "/products/1"),
        ("GET", "/admin/products"),
    ],
)
def test_only_admins_can_change_products(client, customer, make_product, method, url):
    make_product()
    before = client.get("/products").json()
    assert client.request(method, url, json=NEW_PRODUCT).status_code == 401
    assert client.request(method, url, json=NEW_PRODUCT, headers=customer).status_code == 403
    assert client.get("/products").json() == before
