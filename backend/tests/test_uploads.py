"""Product photos: what is accepted, how they are saved, and which are cleaned up."""

import io
import os
import struct
import zlib
from datetime import timedelta
from pathlib import Path

import pytest
from PIL import Image, ImageCms

from app import storage
from app.config import settings

SITE = "http://testserver"  # photos are served outside /api


@pytest.fixture(autouse=True)
def folder(monkeypatch, tmp_path) -> Path:
    folder = tmp_path / "products"
    folder.mkdir()
    monkeypatch.setattr(storage, "PRODUCTS_DIR", folder)
    return folder


def encode(picture, format="PNG", **options) -> bytes:
    file = io.BytesIO()
    picture.save(file, format, **options)
    return file.getvalue()


def plain(width=60, height=40, color="red", mode="RGB") -> Image.Image:
    return Image.new(mode, (width, height), color)


def upload(client, headers, *contents, names=None):
    names = names or [f"{number}.jpg" for number in range(len(contents))]
    files = [("files", file) for file in zip(names, contents, strict=True)]
    return client.post("/upload/product-images", headers=headers, files=files)


@pytest.fixture
def saved(client, admin, folder):
    """Upload one photo and return it as saved: full size and small."""

    def _saved(content: bytes) -> list[Image.Image]:
        response = upload(client, admin, content)
        assert response.status_code == 201, response.text
        [address] = response.json()["uploaded_paths"]
        name = address.removeprefix("/uploads/products/")
        assert name.endswith("_full.webp")
        return [Image.open(folder / n) for n in (name, name.replace("_full", "_thumb"))]

    return _saved


def is_close(color, expected) -> bool:
    return all(abs(a - b) < 12 for a, b in zip(color, expected, strict=True))


# ---- What is saved ----


def test_photos_are_served_in_two_sizes(client, admin, monkeypatch):
    monkeypatch.setattr(storage, "PRODUCTS_DIR", settings.upload_dir / "products")
    [address] = upload(client, admin, encode(plain(900, 300))).json()["uploaded_paths"]
    for url, size in ((address, (900, 300)), (address.replace("_full", "_thumb"), (600, 200))):
        response = client.get(SITE + url)
        assert response.headers["content-type"] == "image/webp"
        assert Image.open(io.BytesIO(response.content)).size == size


@pytest.mark.parametrize(
    "size, full, thumb",
    [
        ((3000, 1500), (1600, 800), (600, 300)),
        ((1000, 2000), (800, 1600), (300, 600)),
        ((50, 20), (50, 20), (50, 20)),  # never made bigger
    ],
)
def test_big_photos_shrink(saved, size, full, thumb):
    assert [picture.size for picture in saved(encode(plain(*size), "JPEG"))] == [full, thumb]


@pytest.mark.parametrize(
    "content",
    [
        encode(plain(), "JPEG"),
        encode(plain(), "PNG"),
        encode(plain(), "WEBP", lossless=True),
        encode(plain().convert("CMYK"), "JPEG"),
        encode(plain().convert("P"), "PNG"),
    ],
    ids=["jpg", "png", "webp", "print-jpg", "palette-png"],
)
def test_every_kind_of_photo_keeps_its_colour(saved, content):
    for picture in saved(content):
        assert picture.format == "WEBP" and is_close(picture.getpixel((30, 20)), (254, 0, 0))


def test_finely_graded_grey_pictures_do_not_turn_white(saved):
    """16 bits per pixel, as scanners make them."""
    grey = Image.new("I;16", (60, 40), 100 * 256)
    for picture in saved(encode(grey)):
        assert all(abs(level - 100) <= 3 for level in picture.convert("RGB").getpixel((5, 5)))


def test_phone_photos_that_hold_a_second_picture(saved):
    """iPhones save these as .jpg."""
    photo = encode(plain(), "MPO", save_all=True, append_images=[plain(color="blue")])
    assert len(saved(photo)) == 2


def test_sideways_photos_are_turned_upright(saved):
    photo = plain(60, 40, "blue")
    photo.paste("red", (0, 0, 30, 40))  # the left half
    exif = Image.Exif()
    exif[0x0112] = 6  # the camera was held on its side
    for picture in saved(encode(photo, "JPEG", exif=exif, quality=95)):
        assert picture.size == (40, 60)
        assert is_close(picture.getpixel((20, 5)), (254, 0, 0))  # left is now on top
        assert is_close(picture.getpixel((20, 55)), (0, 0, 254))


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
def test_hidden_details_are_removed(saved, format):
    exif = Image.Exif()
    exif[0x010F] = "OWNER-NAME"
    exif.get_ifd(0x8825).update({1: "N", 2: (40.0, 41.0, 21.0), 29: "2026:01:02"})  # GPS
    content = encode(plain(), format, exif=exif)
    assert b"OWNER-NAME" in content and b"2026:01:02" in content
    for picture in saved(content):
        data = Path(picture.filename).read_bytes()
        assert not picture.getexif() and b"EXIF" not in data
        assert b"OWNER-NAME" not in data and b"2026:01:02" not in data


def test_see_through_pictures_stay_see_through(saved):
    glass = encode(plain(color=(255, 0, 0, 0), mode="RGBA"))
    palette = encode(plain().convert("P"), transparency=plain().convert("P").getpixel((0, 0)))
    for content in (glass, palette):
        assert [picture.getpixel((5, 5))[3] for picture in saved(content)] == [0, 0]


def test_the_colour_profile_is_respected(saved):
    """Phone photos come with one. Dropped without converting, their colours look dull."""
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
    # A profile that has red and green the other way round, so that this red really is green.
    swapped = srgb.tobytes().replace(b"rXYZ", b"????").replace(b"gXYZ", b"rXYZ")
    swapped = swapped.replace(b"????", b"gXYZ")
    for picture in saved(encode(plain(), "PNG", icc_profile=swapped)):
        if profile := picture.info.get("icc_profile"):
            source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            picture = ImageCms.profileToProfile(picture, source, srgb)
        red, green, _ = picture.getpixel((30, 20))
        assert green > red


# ---- What is refused ----


def empty_png(width: int, height: int) -> bytes:
    """A tiny file that says it is a huge picture."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    parts = chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + parts


JPG, PNG = encode(plain(500, 500), "JPEG"), encode(Image.effect_noise((99, 99), 50))


@pytest.mark.parametrize(
    "content, reason",
    [
        (b"<script>alert(1)</script>", "Not a JPG, PNG or WebP"),
        (b"", "Not a JPG, PNG or WebP"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "Not a JPG, PNG or WebP"),
        (encode(plain(), "GIF"), "Not a JPG, PNG or WebP"),
        (JPG[: len(JPG) // 2], "damaged"),
        (PNG[: len(PNG) // 2], "damaged"),
        (empty_png(8000, 8000), "too many pixels"),
        (empty_png(20_000, 20_000), "too many pixels"),
    ],
    ids=["text", "empty", "svg", "gif", "half-jpg", "half-png", "huge", "enormous"],
)
def test_other_files_are_refused_with_a_reason(client, admin, folder, content, reason):
    # The name and the type claimed by the browser are not to be trusted.
    response = upload(client, admin, content, names=["photo.jpg"])
    assert response.status_code == 400
    assert "photo.jpg" in response.json()["detail"] and reason in response.json()["detail"]
    assert list(folder.iterdir()) == []


@pytest.mark.parametrize("format", ["PNG", "WEBP"])
def test_moving_pictures_are_refused(client, admin, format):
    content = encode(plain(), format, save_all=True, append_images=[plain(color="blue")])
    assert upload(client, admin, content).status_code == 400


def test_nonsense_in_the_hidden_details_does_not_break_the_upload(client, admin):
    # Says "turn me", and gives a text where the resolution should be.
    tags = struct.pack("<HHIHH", 0x0112, 3, 1, 6, 0) + struct.pack("<HHI4s", 0x011A, 2, 4, b"abc")
    exif = b"Exif\0\0II*\0" + struct.pack("<IH", 8, 2) + tags + struct.pack("<I", 0)
    response = upload(client, admin, encode(plain(), "JPEG", exif=exif), JPG)
    assert response.status_code == 201
    assert response.json()["uploaded_paths"]  # at least the good one


def test_files_that_are_too_big_are_refused(client, admin, monkeypatch):
    monkeypatch.setattr(storage, "MAX_FILE_SIZE", len(JPG))
    assert upload(client, admin, JPG).status_code == 201
    response = upload(client, admin, JPG + b"0")
    assert response.status_code == 400 and "too large" in response.json()["detail"]


def test_good_photos_are_kept_when_others_fail(client, admin, folder):
    response = upload(client, admin, JPG, b"nope", PNG, names=["a.jpg", "b.jpg", "c.png"])
    assert response.status_code == 201
    assert len(set(response.json()["uploaded_paths"])) == 2
    [error] = response.json()["errors"]
    assert error.startswith("b.jpg: ")
    assert len(list(folder.iterdir())) == 4


def test_at_most_ten_photos_at_a_time(client, admin, folder):
    small = encode(plain(2, 2))
    assert upload(client, admin, *[small] * 11).status_code == 400
    assert list(folder.iterdir()) == []
    assert len(upload(client, admin, *[small] * 10).json()["uploaded_paths"]) == 10


def test_only_admins_can_upload(client, customer, folder):
    assert upload(client, {}, JPG).status_code == 401
    assert upload(client, customer, JPG).status_code == 403
    assert list(folder.iterdir()) == []


# ---- Cleaning up ----


def make_older(folder: Path, **time_ago) -> None:
    for file in folder.iterdir():
        changed = file.stat().st_mtime - timedelta(**time_ago).total_seconds()
        os.utime(file, (changed, changed))


def names(folder: Path) -> set[str]:
    return {file.name for file in folder.iterdir()} if folder.exists() else set()


def test_unused_photos_are_put_aside_after_a_day_and_deleted_after_a_month(
    db, folder, make_product
):
    aside = folder.parent / "unused"
    make_product(images=[storage.save_product_image(JPG)])
    make_product(images=[storage.save_product_image(JPG)], is_available=False)  # can come back
    make_product(images=[settings.site_url + storage.save_product_image(JPG) + "?v=2"])
    make_product(images=None)
    used = names(folder)
    storage.save_product_image(JPG)
    unused = names(folder) - used
    assert (len(used), len(unused)) == (6, 2)  # everything is saved in two sizes

    storage.clean_up_images(db)
    assert names(folder) == used | unused  # someone may still be filling in the form
    make_older(folder, hours=25)
    storage.save_product_image(JPG)
    fresh = names(folder) - used - unused
    storage.clean_up_images(db)
    assert (names(folder), names(aside)) == (used | fresh, unused)

    make_older(aside, days=29)
    storage.clean_up_images(db)
    assert names(aside) == unused
    make_older(aside, days=2)
    storage.clean_up_images(db)
    assert (names(folder), names(aside)) == (used | fresh, set())


def test_photos_come_back_when_the_database_is_restored(db, folder, make_product):
    """The shop may start with an empty database first."""
    address = storage.save_product_image(JPG)
    photos = names(folder)
    make_older(folder, days=100)
    storage.clean_up_images(db)
    assert names(folder) == set()
    make_product(images=[address])
    storage.clean_up_images(db)
    assert names(folder) == photos


def test_a_product_is_not_saved_with_a_photo_that_is_gone(client, admin, folder, make_product):
    fields = {"name": "Coat", "description": "Wool", "price": 5, "category": "coats"}
    there, gone = storage.save_product_image(JPG), "/uploads/products/gone_full.webp"

    def save(*images, change=None) -> int:
        url, method = (f"/products/{change}", "PUT") if change else ("/products", "POST")
        body = fields | {"images": images}
        return client.request(method, url, json=body, headers=admin).status_code

    assert save(there, "https://example.com/a.jpg") == 201
    assert save(there, gone) == 409
    old = make_product(images=[gone])
    assert save(gone, change=old) == 200  # its price can still change
    assert save(gone, "/uploads/products/also-gone.webp", change=old) == 409
