"""Product image storage on local disk, served from /uploads."""

import uuid
from datetime import datetime

from .config import settings

PRODUCTS_DIR = settings.upload_dir / "products"


class InvalidImage(ValueError):
    pass


def _image_extension(content: bytes) -> str | None:
    """Identify an image by its leading bytes. The file name proves nothing."""
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return None


def save_product_image(content: bytes) -> str:
    """Save an image and return the URL path it is served from."""
    if len(content) > settings.max_file_size:
        raise InvalidImage(
            f"File too large. Maximum size: {settings.max_file_size // (1024 * 1024)}MB"
        )
    extension = _image_extension(content)
    if extension is None:
        raise InvalidImage("Not a JPG, PNG or WebP image")

    name = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}{extension}"
    (PRODUCTS_DIR / name).write_bytes(content)
    return f"/uploads/products/{name}"
