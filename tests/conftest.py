import io
import random

import pytest

from vehicleiq.config import Settings


def native_ok(module: str) -> tuple[bool, str]:
    """True if `module` imports on this interpreter. Native wheels can fail with SystemError (ABI mismatch), not just ImportError."""
    try:
        __import__(module)
        return True, ""
    except Exception as exc:  # noqa: BLE001 - deliberately broad: we only classify, then skip with the reason
        return False, f"{module} unusable on this interpreter: {type(exc).__name__}: {str(exc)[:80]}"


@pytest.fixture
def settings() -> Settings:
    return Settings()


def make_noise(size=(160, 120), seed=0):
    from PIL import Image
    rnd = random.Random(seed)
    img = Image.new("RGB", size)
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    return img


@pytest.fixture
def sharp_image():
    return make_noise()


@pytest.fixture
def blurry_image(sharp_image):
    from PIL import ImageFilter
    return sharp_image.filter(ImageFilter.GaussianBlur(12))


def to_bytes(img, fmt: str = "JPEG") -> bytes:
    b = io.BytesIO(); img.save(b, fmt); return b.getvalue()


@pytest.fixture
def jpeg_bytes(sharp_image) -> bytes:
    return to_bytes(sharp_image)
