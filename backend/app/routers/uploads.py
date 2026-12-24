"""Product image uploads."""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from ..config import settings
from ..dependencies import get_admin_user
from ..schemas import MAX_IMAGES, ImageUploadResponse
from ..storage import InvalidImage, save_product_image

router = APIRouter(prefix="/upload", tags=["Uploads"])


@router.post(
    "/product-images",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_admin_user)],
)
def upload_product_images(files: list[UploadFile]) -> ImageUploadResponse:
    """Save the valid images and report the rest. Fails only if none could be saved."""
    if len(files) > MAX_IMAGES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"At most {MAX_IMAGES} photos at a time")
    uploaded_paths: list[str] = []
    errors: list[str] = []
    for file in files:
        # One byte past the limit is enough to know a file is too large.
        content = file.file.read(settings.max_file_size + 1)
        try:
            uploaded_paths.append(save_product_image(content))
        except InvalidImage as error:
            errors.append(f"{file.filename}: {error}")

    if not uploaded_paths:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"All uploads failed: {'; '.join(errors)}")
    return ImageUploadResponse(uploaded_paths=uploaded_paths, errors=errors)
