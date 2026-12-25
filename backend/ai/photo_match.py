"""Is this the same picture as an older one?

Each photo gets a "print": 256 yes/no answers to "is it brighter to the right?".
The same picture keeps nearly the same print after being resized, compressed or
sent through WhatsApp. A new photo of the same place gets a different one, so a
match says "same file", never "bad repair".
"""
import logging

import numpy as np
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

SIZE = 16
SAME_PICTURE = 24  # Of 256. In tests, resent copies differed by up to 23, other scenes by 83 or more.
TOO_PLAIN = 8.0  # A dark or blank photo looks like any other one.


def photo_print(file):
    """64 hex digits, or '' when the photo cannot be read or shows too little."""
    if not file:
        return ''
    try:
        file.seek(0)
        with Image.open(file) as image:
            image.draft('L', (256, 256))
            grey = ImageOps.exif_transpose(image).convert('L').resize(
                (SIZE + 1, SIZE), Image.Resampling.LANCZOS
            )
        file.seek(0)
    except (OSError, ValueError, Image.DecompressionBombError):
        # Files on a small server's disk can be gone; the check is only a help.
        logger.info('A photo could not be read for the picture check.')
        return ''
    pixels = np.asarray(grey, dtype=np.int16)
    if pixels.std() < TOO_PLAIN:
        return ''
    return np.packbits(pixels[:, 1:] > pixels[:, :-1]).tobytes().hex()


def is_same_picture(first, second):
    if not first or not second:
        return False
    return (int(first, 16) ^ int(second, 16)).bit_count() <= SAME_PICTURE
