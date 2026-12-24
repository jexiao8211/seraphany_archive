"""Product photos on local disk, served from /uploads."""

import io
import uuid
from datetime import datetime, timedelta

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import Product

PRODUCTS_DIR = settings.upload_dir / "products"
PRODUCTS_URL = "/uploads/products/"

FORMATS = ("JPEG", "PNG", "WEBP")
MAX_PIXELS = 50_000_000  # a small file can unpack into an enormous picture
TOO_BIG = "The picture has too many pixels"
FULL_SIZE = 1600
THUMBNAIL_SIZE = 600
UNUSED_AFTER = timedelta(days=1)  # time to finish filling in the product form


class InvalidImage(ValueError):
    pass


def save_product_image(content: bytes) -> str:
    """Save a photo and return the address it is served from.

    It is redrawn as WebP, at most FULL_SIZE wide or tall. That drops anything hidden in the file,
    such as where the photo was taken. A small copy for lists is saved next to it, named _thumb.
    """
    if len(content) > settings.max_file_size:
        raise InvalidImage(
            f"File too large. Maximum size: {settings.max_file_size // (1024 * 1024)}MB"
        )
    try:
        with Image.open(io.BytesIO(content), formats=FORMATS) as original:
            if original.width * original.height > MAX_PIXELS:
                raise InvalidImage(TOO_BIG)
            # Cameras save some ordinary photos as MPO, which counts as several pictures.
            if getattr(original, "is_animated", False) and original.format != "MPO":
                raise InvalidImage("Moving pictures are not supported")
            # Without its colour profile a phone photo looks dull. Only fits if the mode stays RGB.
            is_rgb = original.mode in ("RGB", "RGBA")
            profile = original.info.get("icc_profile") if is_rgb else None
            upright = ImageOps.exif_transpose(original)
            picture = upright.convert("RGBA" if upright.has_transparency_data else "RGB")
    except InvalidImage:
        raise
    except UnidentifiedImageError:
        raise InvalidImage("Not a JPG, PNG or WebP image") from None
    except Image.DecompressionBombError:
        raise InvalidImage(TOO_BIG) from None
    except Exception:  # Pillow raises almost anything for a broken file
        raise InvalidImage("The picture is damaged") from None

    name = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}"
    for size, suffix in ((FULL_SIZE, "full"), (THUMBNAIL_SIZE, "thumb")):
        picture.thumbnail((size, size))  # only ever shrinks
        picture.save(
            PRODUCTS_DIR / f"{name}_{suffix}.webp", "WEBP", quality=85, icc_profile=profile
        )
    return f"{PRODUCTS_URL}{name}_full.webp"


def delete_unused_images(db: Session) -> int:
    """Remove photos that no product uses, once they are a day old. Returns how many files."""
    used = set()
    for images in db.scalars(select(Product.images)):
        for address in images or []:
            name = address.rsplit("/", 1)[-1]  # also when it was given as a full web address
            used |= {name, name.replace("_full.webp", "_thumb.webp")}
    db.commit()

    oldest_kept = (datetime.now() - UNUSED_AFTER).timestamp()
    removed = 0
    for file in PRODUCTS_DIR.iterdir():
        if file.is_file() and file.name not in used and file.stat().st_mtime < oldest_kept:
            file.unlink(missing_ok=True)
            removed += 1
    return removed
