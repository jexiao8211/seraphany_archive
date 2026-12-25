"""Product photos on local disk, served from /uploads."""

import io
import logging
import time
import uuid
from contextlib import suppress
from datetime import datetime
from urllib.parse import urlsplit

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import Product

log = logging.getLogger(__name__)

PRODUCTS_DIR = settings.upload_dir / "products"
PRODUCTS_URL = "/uploads/products/"

FORMATS = ("JPEG", "PNG", "WEBP")
MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_PIXELS = 50_000_000  # a small file can unpack into an enormous picture
TOO_BIG = "The picture has too many pixels"
FULL_SIZE = 1600
THUMBNAIL_SIZE = 600
UNUSED_AFTER = 24 * 3600  # seconds, time to finish filling in the product form
KEEP_UNUSED = 30 * UNUSED_AFTER


class InvalidImage(ValueError):
    pass


def save_product_image(content: bytes) -> str:
    """Save a photo and return the address it is served from.

    It is redrawn as WebP, at most FULL_SIZE wide or tall. That drops anything hidden in the file,
    such as where the photo was taken. A small copy for lists is saved next to it, named _thumb.
    """
    if len(content) > MAX_FILE_SIZE:
        raise InvalidImage(f"File too large. Maximum size: {MAX_FILE_SIZE // 1024 // 1024}MB")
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
            if upright.mode.startswith("I"):  # 16 bits per pixel, which would turn out all white
                upright = upright.convert("I").point(lambda value: value / 256)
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


def _file_name(address: str) -> str:
    return urlsplit(address).path.rsplit("/", 1)[-1]  # also when it is a full web address


def is_missing(address: str) -> bool:
    """Whether this is the address of an uploaded photo that is no longer there."""
    return address.startswith("/uploads/") and not (PRODUCTS_DIR / _file_name(address)).is_file()


def clean_up_images(db: Session) -> None:
    """Put photos that no product uses aside after a day, and delete them a month later.

    Any that are used after all come back. So nothing is lost when the shop starts with an empty
    database, and the backup is only restored afterwards.
    """
    used = set()
    for images in db.scalars(select(Product.images)):
        for name in map(_file_name, images or []):
            used |= {name, name.replace("_full.webp", "_thumb.webp")}
    db.commit()

    aside = PRODUCTS_DIR.parent / "unused"
    aside.mkdir(exist_ok=True)
    now, moved = time.time(), 0
    for file in PRODUCTS_DIR.iterdir():
        with suppress(FileNotFoundError):  # another copy of the shop was faster
            if file.name not in used and file.stat().st_mtime < now - UNUSED_AFTER:
                file.touch()  # the month starts now
                file.replace(aside / file.name)
                moved += 1
    for file in aside.iterdir():
        with suppress(FileNotFoundError):
            if file.name in used:
                file.replace(PRODUCTS_DIR / file.name)
            elif file.stat().st_mtime < now - KEEP_UNUSED:
                file.unlink()
    if moved:
        log.info("Moved %s unused photo files to %s", moved, aside)
