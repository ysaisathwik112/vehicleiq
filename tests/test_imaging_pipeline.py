import pytest
from conftest import native_ok, to_bytes

_ok, _why = native_ok("PIL.Image")
if not _ok:
    pytest.skip(_why, allow_module_level=True)

from PIL import Image  # noqa: E402

from vehicleiq.config import Settings  # noqa: E402
from vehicleiq.domain.models import Detection
from vehicleiq.errors import ValidationError
from vehicleiq.services.imaging import assess_quality, decode_image
from vehicleiq.services.pipeline import analyze


def test_decode_valid_and_downscale(settings):
    big = Image.new("RGB", (3000, 1000), "red")
    img = decode_image(to_bytes(big, "PNG"), settings)
    assert max(img.size) <= settings.max_image_side and img.mode == "RGB"


@pytest.mark.parametrize("data,msg", [(b"", "empty"), (b"not an image", "not a readable"), (b"\xff\xd8\xffgarbage", "not a readable")])
def test_decode_rejects_bad_input(settings, data, msg):
    with pytest.raises(ValidationError, match=msg):
        decode_image(data, settings)


def test_decode_rejects_oversize_and_wrong_format(settings):
    with pytest.raises(ValidationError, match="larger"):
        decode_image(b"x" * (settings.max_upload_bytes + 1), settings)
    with pytest.raises(ValidationError, match="Unsupported"):
        decode_image(to_bytes(Image.new("RGB", (8, 8)), "BMP"), settings)


def test_decompression_bomb_guard():
    with pytest.raises(ValidationError):
        decode_image(to_bytes(Image.new("RGB", (200, 200)), "PNG"), Settings(max_image_pixels=1000))


def test_quality_flags(sharp_image, blurry_image):
    assert assess_quality(sharp_image).usable
    assert "blurry" in assess_quality(blurry_image).issues
    assert "too_dark" in assess_quality(Image.new("RGB", (50, 50), (5, 5, 5))).issues
    assert "overexposed" in assess_quality(Image.new("RGB", (50, 50), (250, 250, 250))).issues
    assert "low_contrast" in assess_quality(Image.new("RGB", (50, 50), (128, 128, 128))).issues


class Stub:
    def __init__(self, name, dets): self.name, self._d = name, dets
    def detect(self, img): return list(self._d)


def test_no_detector_no_fake_predictions(sharp_image):
    a = analyze(sharp_image, None)
    assert not a.detector_available and a.detections == [] and a.vehicle_present is None and a.components == [] and a.health.overall is None
    assert a.identification.generic_mode and "category" in a.message


def test_manual_category_uses_generic_mode(sharp_image):
    a = analyze(sharp_image, None, manual_category="bike")
    st = {c.component_id: c.status.value for c in a.components}
    assert st["door"] == "not_applicable" and st["handlebar"] == "applicable" and a.health.overall is None


def test_car_detected_generic_mode(sharp_image):
    a = analyze(sharp_image, Stub("d", [Detection("car", .93, (1, 1, 100, 80), "d")]))
    st = {c.component_id: c.status.value for c in a.components}
    assert a.vehicle_category == "car" and a.identification.generic_mode and st["engine"] == "unknown" and st["wheel"] == "applicable"


def test_unsupported_none_and_multiple(sharp_image):
    assert "does not yet cover" in analyze(sharp_image, Stub("d", [Detection("truck", .9, (0, 0, 9, 9), "d")])).message
    a = analyze(sharp_image, Stub("d", [Detection("person", .9, (0, 0, 9, 9), "d")])); assert a.vehicle_present is False and a.message == "No vehicle detected."
    a = analyze(sharp_image, Stub("d", [Detection("car", .9, (0, 0, 20, 20), "d"), Detection("motorcycle", .9, (0, 0, 90, 90), "d")]))
    assert a.multiple_vehicles and a.vehicle_category == "motorcycle"


def test_damage_flow_updates_health(sharp_image):
    dmg = Stub("dmg", [Detection("dent", .9, (10, 10, 60, 60), "dmg"), Detection("tire_damage", .8, (0, 0, 150, 100), "dmg")])
    a = analyze(sharp_image, Stub("d", [Detection("car", .9, (0, 0, 100, 80), "d")]), dmg)
    assert len(a.findings) == 2 and a.health.domains["exterior"] < 100 and a.health.domains["ev_battery"] is None
