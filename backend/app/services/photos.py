"""Opens uploaded photos safely."""

import base64
import io

import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_PIXELS = 40_000_000
MAX_SIDE = 900
MAX_AREA_SIDE = 1600  # for pictures of a whole area


class PhotoError(Exception):
    """The file cannot be used. The message is shown to the user."""


def read_photo(data: bytes, max_side: int = MAX_SIDE) -> np.ndarray:
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > MAX_PIXELS:
                raise PhotoError("The photo has more than 40 megapixels.")
            rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
    except PhotoError:
        raise
    except Exception as error:
        raise PhotoError("Use a JPG, PNG or WebP photo.") from error
    if min(rgb.shape[:2]) < 60:
        raise PhotoError("The photo is too small. It needs at least 60 x 60 pixels.")
    scale = min(max_side / max(rgb.shape[:2]), 1)
    small = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_RGB2BGR)


def to_data_url(rgb: np.ndarray) -> str:
    """For pictures that go back to the browser and are not saved."""
    jpeg = to_jpeg(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def to_jpeg(image: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()
