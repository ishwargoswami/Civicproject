"""Validation for citizen and official photo uploads."""
import os

from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from .constants import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_IMAGE_FORMATS,
    MAX_UPLOAD_SIZE_BYTES,
)


def validate_uploaded_image(uploaded_file, field_name='photo'):
    """Validate uploaded image size, extension, and actual image payload."""
    if uploaded_file is None:
        return None

    size = getattr(uploaded_file, 'size', None)
    if size is not None and size > MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            {field_name: 'Photo must be 5 MB or smaller.'}
        )

    filename = getattr(uploaded_file, 'name', '') or ''
    ext = os.path.splitext(filename)[1].lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            {field_name: 'Please upload a JPEG, PNG, or WebP image.'}
        )

    try:
        import warnings as py_warnings
        from ai.photo_quality import SAFE_MAX_IMAGE_PIXELS, strip_exif_from_image_file

        uploaded_file.seek(0)
        with py_warnings.catch_warnings():
            py_warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(uploaded_file) as img:
                img_format = (img.format or '').upper()
                raw_w, raw_h = img.size
                if raw_w <= 0 or raw_h <= 0 or (raw_w * raw_h) > SAFE_MAX_IMAGE_PIXELS:
                    raise ValidationError(
                        {field_name: 'Photo dimensions exceed the 40-megapixel safety limit.'}
                    )
                img.verify()
        uploaded_file.seek(0)
    except ValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValidationError(
            {field_name: 'Photo dimensions exceed the 40-megapixel safety limit.'}
        )
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValidationError(
            {field_name: 'The uploaded file is not a valid image.'}
        )

    if img_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError(
            {field_name: 'Please upload a JPEG, PNG, or WebP image.'}
        )

    return strip_exif_from_image_file(uploaded_file, field_name=field_name)
