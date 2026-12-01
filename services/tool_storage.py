from io import BytesIO
from pathlib import Path
from uuid import uuid4

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename


def upload_root():
    return Path(current_app.config["MARKETPLACE_UPLOAD_ROOT"]).resolve()


def save_tool_image(file):
    if not file or not file.filename:
        return None
    extension = Path(secure_filename(file.filename)).suffix.lower()
    contents = file.stream.read(5 * 1024 * 1024 + 1)
    if not 0 < len(contents) <= 5 * 1024 * 1024:
        raise ValueError("Choose an image no larger than 5 MB.")
    formats = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
    if extension not in formats:
        raise ValueError("Choose a valid PNG, JPEG or WebP image.")
    try:
        with Image.open(BytesIO(contents), formats=(formats[extension],)) as image:
            if image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise ValueError("Choose a still image with at most 16 megapixels.")
            clean_image = ImageOps.exif_transpose(image).convert("RGBA")
            clean_image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            clean_image.info.clear()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise ValueError("Choose a valid PNG, JPEG or WebP image.") from error
    relative_path = f"thumbnail/{uuid4().hex}.webp"
    target = resolve_upload(relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        clean_image.save(target, format="WEBP", quality=90)
    except OSError:
        target.unlink(missing_ok=True)
        raise
    return relative_path


def resolve_upload(relative_path):
    root = upload_root()
    candidate = (root / relative_path).resolve()
    if root not in candidate.parents:
        raise FileNotFoundError("Invalid Security Tools image path.")
    return candidate
