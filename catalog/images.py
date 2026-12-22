"""Secure image handling for product photographs: validate, strip metadata, convert to WebP, make thumbnails."""
import os
import re
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 60_000_000  # guards against decompression bombs


def _load_validated(uploaded):
    """Open an upload, checking extension, size, that it really is a JPEG/PNG/WebP, and fix its rotation."""
    name = getattr(uploaded, "name", "") or ""
    extension = os.path.splitext(name.lower())[1]
    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError(f"'{name}': only JPG, JPEG, PNG and WebP images are allowed.")
    if uploaded.size > MAX_UPLOAD_BYTES:
        raise ValidationError(f"'{name}': image is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    try:
        probe = Image.open(uploaded)
        probe.verify()
        uploaded.seek(0)
        image = Image.open(uploaded)
        image_format = image.format
        image.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError, ValueError):
        raise ValidationError(f"'{name}': this file is not a valid image.")
    if image_format not in ALLOWED_FORMATS:
        raise ValidationError(f"'{name}': unsupported image format.")
    image = ImageOps.exif_transpose(image)  # also drops EXIF (location data etc.) on re-encode
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    stem = re.sub(r"[^a-z0-9]+", "-", os.path.splitext(name.lower())[0]).strip("-")[:40] or "photo"
    return image, stem


def _render(image, size, quality):
    copy = image.copy()
    copy.thumbnail(size, Image.LANCZOS)
    buffer = BytesIO()
    copy.save(buffer, "WEBP", quality=quality, method=4)
    return ContentFile(buffer.getvalue())


def process_upload(uploaded, main_size=(1400, 1400), thumb_size=(480, 480)):
    """Return (main_webp, thumb_webp, stem) ContentFiles for an uploaded image, or raise ValidationError."""
    image, stem = _load_validated(uploaded)
    return _render(image, main_size, 82), _render(image, thumb_size, 78), stem


def process_spin_frame(uploaded, size=(1000, 1000), quality=74):
    """One frame of a 360-degree view: validated, rotated upright, shrunk and saved as a small WebP."""
    image, _ = _load_validated(uploaded)
    return _render(image, size, quality)
