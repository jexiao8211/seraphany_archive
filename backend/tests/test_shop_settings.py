"""The admin's shipping and tax rates, and what the website is told about the shop."""

import pytest
from pydantic import SecretStr

from app.config import settings

RATE = {
    "name": "Post",
    "countries": ["US", "CA"],
    "price": 8.5,
    "free_over": 150,
    "min_days": 3,
    "max_days": 7,
    "is_active": True,
}
TAX = {"country": "US", "state": "NY", "percent": 8.875, "applies_to_shipping": True}
SHIPPING, TAXES = "/admin/shipping-rates", "/admin/tax-rates"


@pytest.fixture
def quote(client, make_product):
    """What a 100 dollar dress costs to send somewhere: names of the options, shipping, tax."""
    dress = make_product(price=100)

    def _quote(country, state=""):
        body = {"items": [{"product_id": dress, "quantity": 1}], "country": country, "state": state}
        answer = client.post("/orders/quote", json=body).json()
        names = [option["name"] for option in answer["shipping_options"]]
        return names, answer["shipping_amount"], answer["tax_amount"]

    return _quote


@pytest.mark.parametrize(
    "url, body, change",
    [
        (SHIPPING, RATE, {"name": "Courier", "countries": [], "price": 0, "free_over": None}),
        (TAXES, TAX, {"country": "DE", "state": "", "percent": 19}),
    ],
    ids=["shipping", "tax"],
)
def test_adding_changing_and_deleting_a_rate(client, admin, url, body, change):
    before = client.get(url, headers=admin).json()
    created = client.post(url, json=body, headers=admin)
    assert created.status_code == 201 and created.json().items() >= body.items()
    one = f"{url}/{created.json()['id']}"

    changed = client.put(one, json=body | change, headers=admin).json()
    assert changed == created.json() | change
    assert client.get(url, headers=admin).json() == [*before, changed]

    assert client.delete(one, headers=admin).status_code == 204
    assert client.get(url, headers=admin).json() == before
    assert client.delete(one, headers=admin).status_code == 404
    assert client.put(one, json=body, headers=admin).status_code == 404


@pytest.mark.parametrize(
    "method, path", [("GET", ""), ("POST", ""), ("PUT", "/1"), ("DELETE", "/1")]
)
@pytest.mark.parametrize("url", [SHIPPING, TAXES])
def test_only_admins_can_touch_rates(client, customer, admin, url, method, path):
    before = client.get(SHIPPING, headers=admin).json()
    assert client.request(method, url + path, json=RATE | TAX).status_code == 401
    response = client.request(method, url + path, json=RATE | TAX, headers=customer)
    assert response.status_code == 403
    assert client.get(SHIPPING, headers=admin).json() == before


# ---- Shipping ----


@pytest.mark.parametrize(
    "bad",
    [
        {"name": " "},
        {"countries": ["us"]},
        {"countries": ["USA"]},
        {"countries": None},
        {"price": -1},
        {"price": 1.999},
        {"price": None},
        {"free_over": 0},
        {"min_days": 8},  # slower than the slowest
        {"min_days": -1},
        {"max_days": 366},
    ],
)
def test_bad_shipping_rates_are_refused(client, admin, bad):
    before = client.get(SHIPPING, headers=admin).json()
    assert client.post(SHIPPING, json=RATE | bad, headers=admin).status_code == 422
    assert client.put(f"{SHIPPING}/1", json=RATE | bad, headers=admin).status_code == 422
    assert client.get(SHIPPING, headers=admin).json() == before


def test_shipping_rates_decide_what_a_quote_offers(client, admin, quote):
    assert quote("US") == (["Standard shipping"], 0, 0)

    post = client.post(SHIPPING, json=RATE, headers=admin).json()
    assert quote("US") == (
        ["Post"],
        8.5,
        0,
    )  # a rate that names the country replaces the general one
    assert quote("FR") == (["Standard shipping"], 0, 0)

    url = f"{SHIPPING}/{post['id']}"
    client.put(url, json=RATE | {"free_over": 100}, headers=admin)
    assert quote("US") == (["Post"], 0, 0)
    client.put(url, json=RATE | {"is_active": False}, headers=admin)
    assert quote("US") == (["Standard shipping"], 0, 0)


def test_the_website_knows_where_the_shop_delivers(client, admin, quote):
    def countries():
        return client.get("/config").json()["countries"]

    assert {"US", "FR", "JP"} < set(countries())
    client.post(SHIPPING, json=RATE, headers=admin)
    client.post(SHIPPING, json=RATE | {"countries": ["DE", "US"]}, headers=admin)
    client.post(SHIPPING, json=RATE | {"countries": ["IT"], "is_active": False}, headers=admin)
    client.delete(f"{SHIPPING}/1", headers=admin)  # the one for everywhere
    assert countries() == ["CA", "DE", "US"]
    assert quote("FR")[0] == []


# ---- Tax ----


@pytest.mark.parametrize(
    "bad",
    [
        {"country": "us"},
        {"country": ""},
        {"percent": -1},
        {"percent": 100.001},
        {"percent": 1.0001},
        {"percent": None},
        {"state": "a\x00b"},
        {"state": "New York"},  # US addresses have "NY", so this would quietly charge nothing
    ],
)
def test_bad_tax_rates_are_refused(client, admin, bad):
    assert client.post(TAXES, json=TAX | bad, headers=admin).status_code == 422
    assert client.get(TAXES, headers=admin).json() == []


@pytest.mark.parametrize("state", ["NY", " NY ", "ny"])
def test_a_place_has_one_tax_rate(client, admin, state):
    client.post(TAXES, json=TAX, headers=admin)
    again = client.post(TAXES, json=TAX | {"state": state, "percent": 1}, headers=admin)
    assert again.status_code == 409
    assert [rate["percent"] for rate in client.get(TAXES, headers=admin).json()] == [8.875]


def test_a_tax_rate_cannot_be_moved_onto_another(client, admin):
    client.post(TAXES, json=TAX, headers=admin)
    whole_country = client.post(TAXES, json=TAX | {"state": ""}, headers=admin).json()
    url = f"{TAXES}/{whole_country['id']}"
    assert client.put(url, json=TAX, headers=admin).status_code == 409
    assert client.put(url, json=TAX | {"state": "", "percent": 5}, headers=admin).status_code == 200


def test_tax_rates_show_up_in_a_quote(client, admin, quote):
    client.put(f"{SHIPPING}/1", json=RATE | {"countries": [], "price": 10}, headers=admin)
    rate = client.post(TAXES, json=TAX | {"percent": 10}, headers=admin).json()
    client.post(TAXES, json={"country": "US", "percent": 5}, headers=admin)
    assert quote("US", "ny") == (["Post"], 10, 11)  # on the shipping too
    assert quote("US", "CA") == (["Post"], 10, 5)
    assert quote("FR") == (["Post"], 10, 0)
    client.delete(f"{TAXES}/{rate['id']}", headers=admin)
    assert quote("US", "NY") == (["Post"], 10, 5)


# ---- What the website is told ----


def test_config_says_how_to_pay(client, monkeypatch):
    def payments():
        return client.get("/config").json()["payments"]

    assert client.get("/config").json()["carriers"] == ["USPS", "UPS", "FedEx", "DHL"]
    assert payments() == "demo"
    monkeypatch.setattr(settings, "debug", False)
    assert payments() == "off"
    monkeypatch.setattr(settings, "stripe_secret_key", SecretStr("sk_fake"))
    assert payments() == "stripe"
    assert "sk_fake" not in client.get("/config").text
