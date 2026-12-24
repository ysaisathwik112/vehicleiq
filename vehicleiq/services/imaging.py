"""Safe image decoding and quality assessment using Pillow only (no numpy/OpenCV required)."""
from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, ImageFilter, ImageStat, UnidentifiedImageError

from ..config import Settings
from ..errors import ValidationError

BLUR_MIN, DARK_MAX, BRIGHT_MIN, CONTRAST_MIN = 60.0, 50.0, 205.0, 25.0
_FORMATS = {"JPEG", "PNG", "WEBP"}


def decode_image(data: bytes, settings: Settings) -> Image.Image:
    """Validate size/format/dimensions, decode, apply EXIF orientation is NOT trusted, downscale. Raises ValidationError."""
    if not data:
        raise ValidationError("The uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise ValidationError(f"File is larger than the {settings.max_upload_mb} MB limit.")
    Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
    try:
        probe = Image.open(io.BytesIO(data))
        if probe.format not in _FORMATS:
            raise ValidationError("Unsupported image type. Use JPEG, PNG or WebP.")
        probe.verify()                                   # structural check
        img = Image.open(io.BytesIO(data)); img.load()   # verify() invalidates the handle; reopen to decode
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValidationError("The file is not a readable image.") from exc
    img = img.convert("RGB")
    if max(img.size) > settings.max_image_side:
        img.thumbnail((settings.max_image_side, settings.max_image_side), Image.Resampling.LANCZOS)
    return img


@dataclass(frozen=True, slots=True)
class Quality:
    sharpness: float
    brightness: float
    contrast: float
    issues: tuple[str, ...]

    @property
    def usable(self) -> bool:
        return not self.issues

    @property
    def advice(self) -> str | None:
        return "Results may be unreliable: " + ", ".join(self.issues) if self.issues else None


def assess_quality(img: Image.Image) -> Quality:
    gray = img.convert("L")
    lap = gray.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128))
    sharp = float(ImageStat.Stat(lap).var[0]); st = ImageStat.Stat(gray)
    mean, std = float(st.mean[0]), float(st.stddev[0])
    issues = tuple(n for n, bad in (("blurry", sharp < BLUR_MIN), ("too_dark", mean < DARK_MAX), ("overexposed", mean > BRIGHT_MIN), ("low_contrast", std < CONTRAST_MIN)) if bad)
    return Quality(round(sharp, 1), round(mean, 1), round(std, 1), issues)
