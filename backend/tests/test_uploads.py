import pytest

from app.config import settings

IMAGES = {
    ".png": b"\x89PNG\r\n\x1a\n data",
    ".jpg": b"\xff\xd8\xff data",
    ".webp": b"RIFF\x00\x00\x00\x00WEBP data",
}


def upload(client, headers, *files):
    return client.post(
        "/upload/product-images", headers=headers, files=[("files", file) for file in files]
    )


@pytest.mark.parametrize("extension, content", IMAGES.items(), ids=IMAGES)
def test_images_are_saved_and_served(client, admin, extension, content):
    # The name claims .gif: the real type decides the extension.
    response = upload(client, admin, ("photo.gif", content))
    assert response.status_code == 201
    [path] = response.json()["uploaded_paths"]
    assert path.endswith(extension)
    assert client.get(path).content == content


def test_files_that_are_not_images_are_rejected(client, admin):
    response = upload(client, admin, ("photo.jpg", b"<script>alert(1)</script>"))
    assert response.status_code == 400


def test_oversized_images_are_rejected(client, admin):
    content = IMAGES[".png"] + b"0" * settings.max_file_size
    response = upload(client, admin, ("big.png", content))
    assert response.status_code == 400
    assert "too large" in response.json()["detail"]


def test_good_files_are_kept_when_others_fail(client, admin):
    response = upload(client, admin, ("a.png", IMAGES[".png"]), ("b.png", b"nope"))
    assert response.status_code == 201
    assert len(response.json()["uploaded_paths"]) == 1
    assert "b.png" in response.json()["errors"][0]


def test_only_admins_can_upload(client, customer):
    assert upload(client, customer, ("a.png", IMAGES[".png"])).status_code == 403
