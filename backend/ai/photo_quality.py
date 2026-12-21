"""Pillow-based photo quality checks (advisory warnings only) and EXIF stripping."""
from __future__ import annotations

import io
import os
from typing import Dict, List

from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError

from issues.constants import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_IMAGE_FORMATS,
    MAX_UPLOAD_SIZE_BYTES,
)

LOW_RESOLUTION_MIN_SIDE = 240
BLUR_LAPLACIAN_THRESHOLD = 35.0
TOO_DARK_MEAN_BRIGHTNESS = 45.0
TOO_BRIGHT_MEAN_BRIGHTNESS = 238.0


def _compute_blur_score(gray_img: Image.Image) -> float:
    """Compute Laplacian variance on a downscaled grayscale image."""
    sample = gray_img.copy()
    sample.thumbnail((512, 512))
    try:
        import numpy as np

        arr = np.asarray(sample, dtype=np.float32)
        if arr.shape[0] < 3 or arr.shape[1] < 3:
            return 0.0
        lap = (
            arr[:-2, 1:-1]
            + arr[2:, 1:-1]
            + arr[1:-1, :-2]
            + arr[1:-1, 2:]
            - 4.0 * arr[1:-1, 1:-1]
        )
        return float(np.var(lap))
    except ImportError:
        edges = sample.filter(ImageFilter.FIND_EDGES)
        stat = ImageStat.Stat(edges)
        return float(stat.var[0])


def analyze_photo_quality(uploaded_file) -> Dict[str, object]:
    """Inspect image quality and return non-blocking advisory warnings."""
    if uploaded_file is None:
        return {
            'checked': False,
            'valid_file': True,
            'warnings': [],
            'metrics': None,
        }

    warnings: List[Dict[str, str]] = []
    size = getattr(uploaded_file, 'size', None)
    if size is not None and size > MAX_UPLOAD_SIZE_BYTES:
        return {
            'checked': True,
            'valid_file': False,
            'warnings': [
                {
                    'code': 'file_too_large',
                    'message': 'Photo exceeds 5 MB limit.',
                }
            ],
            'metrics': None,
        }

    filename = getattr(uploaded_file, 'name', '') or ''
    ext = os.path.splitext(filename)[1].lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        return {
            'checked': True,
            'valid_file': False,
            'warnings': [
                {
                    'code': 'unsupported_extension',
                    'message': 'Please upload a JPEG, PNG, or WebP photo.',
                }
            ],
            'metrics': None,
        }

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as raw_img:
            img_format = (raw_img.format or '').upper()
            if img_format not in ALLOWED_IMAGE_FORMATS:
                uploaded_file.seek(0)
                return {
                    'checked': True,
                    'valid_file': False,
                    'warnings': [
                        {
                            'code': 'unsupported_format',
                            'message': 'Please upload a JPEG, PNG, or WebP photo.',
                        }
                    ],
                    'metrics': None,
                }
            oriented = ImageOps.exif_transpose(raw_img)
            width, height = oriented.size
            gray = oriented.convert('L')
            brightness = float(ImageStat.Stat(gray).mean[0])
            blur_score = _compute_blur_score(gray)
        uploaded_file.seek(0)
    except (UnidentifiedImageError, OSError, ValueError):
        return {
            'checked': True,
            'valid_file': False,
            'warnings': [
                {
                    'code': 'invalid_image',
                    'message': 'File could not be read as a valid image.',
                }
            ],
            'metrics': None,
        }

    if min(width, height) < LOW_RESOLUTION_MIN_SIDE:
        warnings.append(
            {
                'code': 'low_resolution',
                'message': (
                    f'Photo resolution ({width}x{height}) is low; a closer or higher-resolution '
                    'shot helps reviewers confirm the issue.'
                ),
            }
        )

    if brightness < TOO_DARK_MEAN_BRIGHTNESS:
        warnings.append(
            {
                'code': 'too_dark',
                'message': (
                    'Photo looks too dark. If safe, retake with better lighting so the problem is clearly visible.'
                ),
            }
        )
    elif brightness > TOO_BRIGHT_MEAN_BRIGHTNESS:
        warnings.append(
            {
                'code': 'overexposed',
                'message': 'Photo looks washed out / overexposed; glare may hide details.',
            }
        )

    if blur_score < BLUR_LAPLACIAN_THRESHOLD:
        warnings.append(
            {
                'code': 'blurry',
                'message': 'Photo may be blurry. Holding steady or retaking can help officials inspect it.',
            }
        )

    return {
        'checked': True,
        'valid_file': True,
        'warnings': warnings,
        'metrics': {
            'width': int(width),
            'height': int(height),
            'brightness': round(brightness, 1),
            'blur_score': round(blur_score, 1),
        },
    }


def strip_exif_from_image_file(uploaded_file):
    """Strip EXIF/GPS/camera metadata from an image upload while keeping orientation."""
    if uploaded_file is None:
        return None

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            img_format = (img.format or 'JPEG').upper()
            transposed = ImageOps.exif_transpose(img)

            # Rebuild clean pixel image without EXIF or XMP info
            clean = Image.new(transposed.mode, transposed.size)
            clean.putdata(list(transposed.getdata()))

            buf = io.BytesIO()
            save_format = img_format if img_format in ALLOWED_IMAGE_FORMATS else 'JPEG'
            if save_format == 'JPEG':
                if clean.mode not in ('RGB', 'L'):
                    clean = clean.convert('RGB')
                clean.save(buf, format='JPEG', quality=88, optimize=True)
                content_type = 'image/jpeg'
            elif save_format == 'PNG':
                clean.save(buf, format='PNG', optimize=True)
                content_type = 'image/png'
            else:
                clean.save(buf, format='WEBP', quality=85)
                content_type = 'image/webp'

            buf.seek(0)
            size = buf.getbuffer().nbytes
            name = os.path.basename(getattr(uploaded_file, 'name', '') or 'upload.jpg')
            return InMemoryUploadedFile(
                file=buf,
                field_name=getattr(uploaded_file, 'field_name', 'image'),
                name=name,
                content_type=content_type,
                size=size,
                charset=None,
            )
    except Exception:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(0)
        return uploaded_file
