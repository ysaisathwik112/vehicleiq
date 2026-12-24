import pytest
from conftest import native_ok

_ok, _why = native_ok("reportlab.platypus")
if not _ok:
    pytest.skip(_why, allow_module_level=True)

from vehicleiq.services.report import build_report_pdf  # noqa: E402


def test_report_pdf_escapes_markup():
    pdf = build_report_pdf({"vehicle": "A<b>&", "domains": {"exterior": 90, "ev_battery": None},
                            "findings": [{"damage_type": "scratch", "location": "door", "severity": "minor", "confidence": .9, "recommendation": "Monitor <x>", "source": "user"}]})
    assert pdf[:4] == b"%PDF"
