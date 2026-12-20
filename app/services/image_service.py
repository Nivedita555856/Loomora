import io
import uuid

from PIL import Image, UnidentifiedImageError

from app.config import settings

MAX_BYTES = 8 * 1024 * 1024


class ImageError(Exception):
    pass


def save_upload(data: bytes) -> str:
    if not data:
        raise ImageError("Choose an image to upload.")
    if len(data) > MAX_BYTES:
        raise ImageError("Image is larger than 8 MB.")
    try:
        image = Image.open(io.BytesIO(data))
        image.verify()
        image = Image.open(io.BytesIO(data))
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageError("That file is not a valid image.") from exc
    image = image.convert("RGB")
    image.thumbnail((1200, 1500))
    name = f"{uuid.uuid4().hex}.jpg"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    image.save(settings.upload_dir / name, "JPEG", quality=86, optimize=True)
    return f"/static/uploads/{name}"
