"""What holds for every address: headers, refusals, size limits, and serving the website."""

import importlib.util

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import main, storage
from app.config import settings
from app.database import get_db

from .conftest import ADDRESS

MB = 1024 * 1024
SITE = "http://testserver"


@pytest.fixture
def production(client, monkeypatch, tmp_path):
    """The app as it runs for real: DEBUG off, https, and the built website in a folder.

    main.py reads those settings while it is imported, so this runs a second copy of it.
    """
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("the page")
    (dist / "favicon.png").write_text("the icon")
    (dist / "assets" / "app.js").write_text("the script")
    (tmp_path / "dist-private").mkdir()
    for place in ("secret.txt", "dist-private/secret.txt"):
        (tmp_path / place).write_text("the secret")

    monkeypatch.setattr(settings, "debug", False)
    monkeypatch.setattr(settings, "site_url", "https://shop.example")
    monkeypatch.setattr(settings, "frontend_dir", dist)
    spec = importlib.util.spec_from_file_location("app.main_in_production", main.__file__)
    copy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copy)
    copy.app.dependency_overrides = main.app.dependency_overrides
    return TestClient(copy.app, base_url=settings.site_url, raise_server_exceptions=False)


# ---- Headers ----


def test_every_answer_has_the_security_headers(client, production):
    refused = client.post("/contact", headers={"Origin": "https://evil.example"})
    assert refused.status_code == 403
    for response in (client.get("/products"), client.get("/nope"), refused, production.get("/")):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        policy = response.headers["content-security-policy"]
        assert "default-src 'self'" in policy and "frame-ancestors 'none'" in policy


def test_only_an_https_shop_asks_browsers_to_stay_on_https(client, monkeypatch):
    assert "strict-transport-security" not in client.get("/health").headers
    monkeypatch.setattr(settings, "site_url", "https://shop.example")
    assert "max-age=" in client.get("/health").headers["strict-transport-security"]


def test_answers_from_the_api_are_not_cached(client):
    assert client.get("/products").headers["cache-control"] == "no-store"


# ---- Requests from other sites ----


@pytest.mark.parametrize(
    "origin", ["https://evil.example", "null", "http://localhost:5173.evil.com"]
)
@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_other_sites_cannot_change_anything(client, admin, make_product, method, origin):
    url = f"/products/{make_product()}"
    response = client.request(method, url, json={"stock": 9}, headers=admin | {"Origin": origin})
    assert response.status_code == 403
    assert client.get(url).json().items() >= {"stock": 1, "is_available": True}.items()


def test_our_own_site_and_programs_can(client):
    for headers in ({"Origin": settings.site_url}, {}):
        response = client.post("/newsletter", json={"email": "a@example.com"}, headers=headers)
        assert response.status_code == 204


def test_other_sites_can_link_to_us_and_the_webhook_is_open(client):
    other = {"Origin": "https://evil.example"}
    assert client.get("/products", headers=other).status_code == 200
    # Closed because Stripe is not set up, not because of where the request came from.
    assert client.post("/payments/webhook", headers=other).status_code == 404
    assert client.post("/payments/webhook/x", headers=other).status_code == 403


# ---- Size and shape of requests ----


@pytest.mark.parametrize(
    "path, length, status",
    [
        ("/contact", MB, 422),  # read, and found to be empty
        ("/contact", MB + 1, 413),
        ("/upload/product-images", 50 * MB, 401),  # ten photos fit, for someone logged in
        ("/upload/product-images", 60 * MB, 413),
        ("/contact", "-1", 411),
        ("/contact", "many", 411),
    ],
)
def test_requests_have_a_largest_size(client, path, length, status):
    response = client.post(path, content=b"{}", headers={"Content-Length": str(length)})
    assert response.status_code == status


def test_a_request_must_say_how_long_it_is(client):
    assert client.post("/contact", content=iter([b"{}"])).status_code == 411


@pytest.mark.parametrize(
    "path, body",
    [
        ("/orders/quote", b'{"items": [{"product_id": NaN, "quantity": 1}]}'),
        ("/auth/login", b'{"email": "a@example.com", "password": "\\ud800"}'),
        ("/newsletter", b'{"email": "\\ud800"}'),
        ("/contact", b"[]"),
        ("/contact", b"null"),
        ("/contact", b"{"),
        ("/contact", b"\xff"),
    ],
    ids=["nan", "half-a-character", "half-a-character-in-email", "list", "null", "cut", "bytes"],
)
def test_nonsense_is_the_senders_mistake_and_not_a_crash(client, path, body):
    response = client.post(path, content=body, headers={"Content-Type": "application/json"})
    assert response.status_code in (400, 422)


DRESS = {"name": "Dress", "description": "Red", "category": "dresses"}
ORDER = {
    "items": [{"product_id": 1, "quantity": 1}],
    "shipping_rate_id": 1,
    "expected_total": 1,
    "checkout_key": "8e0f7a52-6a3b-4a57-9d2b-0f6f2f1d9c11",
}


@pytest.mark.parametrize(
    "path, body, sentence",
    [
        ("/products", DRESS | {"price": 0}, "price: Input should be greater than 0"),
        ("/auth/me", {"first_name": ""}, "first name: String should have at least 1 character"),
        ("/orders/quote", ORDER | {"country": "USA"}, "country: is not a country code"),
        (
            "/orders",
            ORDER | {"shipping_address": ADDRESS | {"city": " "}},
            "city: String should have at least 1 character",
        ),
        # Problems with a whole address, a list entry or the whole body have no field to name.
        (
            "/orders",
            ORDER | {"shipping_address": ADDRESS | {"zip_code": ""}},
            "A US address needs a ZIP code",
        ),
        (
            "/orders/quote",
            {"items": ["secret"]},
            "Input should be a valid dictionary or object to extract fields from",
        ),
        ("/contact", None, "Field required"),
    ],
)
def test_a_refusal_is_one_sentence_that_does_not_repeat_the_input(
    client, admin, path, body, sentence
):
    method = "PUT" if path == "/auth/me" else "POST"
    response = client.request(method, path, json=body, headers=admin)
    assert (response.status_code, response.json()) == (422, {"detail": sentence})


# ---- Addresses ----


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
def test_unknown_api_addresses_are_404(client, production, method):
    for path in ("/api/nope", "/api/", "/api/orders/quote/x"):
        for response in (client.request(method, SITE + path), production.request(method, path)):
            assert response.status_code == 404
            assert response.headers["content-type"] == "application/json"


def test_health_checks_the_database(client):
    assert client.get("/health").json() == {"status": "healthy"}

    def unreachable():
        with Session(create_engine("sqlite:///no/such/folder/shop.db")) as session:
            yield session

    main.app.dependency_overrides[get_db] = unreachable
    assert client.get("/health").status_code == 500


def test_the_api_docs_are_only_for_development(client, production):
    for path in ("/api/docs", "/api/openapi.json"):
        assert client.get(SITE + path).status_code == 200
        assert production.get(path).status_code == 404


# ---- The website ----


@pytest.mark.parametrize("path", ["/", "/products/3", "/reset-password", "/index.html"])
def test_pages_are_never_an_old_copy(production, path):
    response = production.get(path)
    assert (response.status_code, response.text) == (200, "the page")
    assert response.headers.get("cache-control") == "no-cache"


@pytest.mark.parametrize(
    "path, text", [("/favicon.png", "the icon"), ("/assets/app.js", "the script")]
)
def test_files_of_the_website(production, path, text):
    assert production.get(path).text == text


def test_files_that_never_change_are_kept_for_long(production):
    (storage.PRODUCTS_DIR / "photo.webp").write_text("a photo")
    for path in ("/assets/app.js", "/uploads/products/photo.webp"):
        assert "immutable" in production.get(path).headers["cache-control"]
    assert production.get("/uploads/products/photo.webp").headers["content-type"] == "image/webp"
    for path in ("/assets/nope.js", "/uploads/products/nope.webp"):  # it may be there tomorrow
        response = production.get(path)
        assert response.status_code == 404 and "cache-control" not in response.headers


@pytest.mark.parametrize("path", ["/nope.png", "/assets/nope.js", "/uploads/products/nope.webp"])
def test_a_missing_file_is_not_answered_with_the_page(production, path):
    assert production.get(path).status_code == 404


def test_monitors_that_only_ask_for_the_headers(production):
    assert production.head("/").status_code == 200


@pytest.mark.parametrize("up", ["..%2f", "%2e%2e%2f", "..%5c", "%2e%2e/", "assets%2f..%2f..%2f"])
@pytest.mark.parametrize("file", ["secret.txt", "dist-private%2fsecret.txt"])
def test_files_outside_the_website_stay_private(production, up, file):
    for start in ("/", "/assets/", "/assets/..%2f", "/uploads/products/"):
        response = production.get(start + up + file)
        assert response.status_code == 404 and "secret" not in response.text


def test_an_absolute_path_stays_private(production, tmp_path):
    secret = (tmp_path / "secret.txt").as_posix().replace("/", "%2f")
    assert production.get(f"/{secret}").status_code == 404
    # The dots do reach the app: this goes up and comes back in.
    assert production.get("/..%2fdist%2ffavicon.png").text == "the icon"


@pytest.mark.parametrize("path", ["/%00", "/a%00.png", "/" + "a" * 300, "/" + "a" * 300 + ".png"])
def test_impossible_file_names_do_not_crash(production, path):
    """On Linux the file system refuses these with an error of its own."""
    assert production.get(path).status_code in (200, 404)
