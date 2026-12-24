"""OBD-II Mode 01 decoding + DTC decoding. Pure functions; no hardware required."""
from __future__ import annotations

import re

PIDS = {  # SAE J1979 standard formulas
    0x04: ("engine_load", "%", lambda b: b[0] * 100 / 255),
    0x05: ("coolant_temp", "C", lambda b: b[0] - 40),
    0x0C: ("rpm", "rpm", lambda b: (b[0] * 256 + b[1]) / 4),
    0x0D: ("speed", "km/h", lambda b: b[0]),
    0x2F: ("fuel_level", "%", lambda b: b[0] * 100 / 255),
    0x42: ("control_module_voltage", "V", lambda b: (b[0] * 256 + b[1]) / 1000),
}
DTC_TABLE = {  # generic SAE codes only; anything else is reported as not interpretable
    "P0100": "Mass air flow circuit malfunction", "P0171": "System too lean (bank 1)", "P0172": "System too rich (bank 1)",
    "P0300": "Random/multiple cylinder misfire detected", "P0301": "Cylinder 1 misfire detected",
    "P0420": "Catalyst system efficiency below threshold (bank 1)", "P0500": "Vehicle speed sensor malfunction",
    "P0562": "System voltage low", "P0563": "System voltage high",
}
DTC_NOTE = "A trouble code indicates a circuit or condition to investigate, not a confirmed failed part."
_HEX = re.compile(r"\b[0-9A-Fa-f]{2}\b")


def parse_hex(resp: str) -> list[int]:
    return [int(x, 16) for x in _HEX.findall(resp.replace("SEARCHING...", ""))]


def decode_pid(resp: str) -> dict:
    b = parse_hex(resp)
    if len(b) < 3 or b[0] != 0x41:
        return {"ok": False, "error": "Not a Mode 01 response"}
    pid, data = b[1], b[2:]
    if pid not in PIDS:
        return {"ok": False, "error": f"PID {pid:02X} not supported by decoder"}
    name, unit, f = PIDS[pid]
    try:
        return {"ok": True, "pid": f"{pid:02X}", "name": name, "value": round(f(data), 2), "unit": unit}
    except IndexError:
        return {"ok": False, "error": "Insufficient data bytes"}


def decode_dtc_bytes(b1: int, b2: int) -> str:
    return f"{'PCBU'[(b1 >> 6) & 3]}{(b1 >> 4) & 3}{b1 & 15:X}{(b2 >> 4) & 15:X}{b2 & 15:X}"


def decode_mode03(resp: str) -> list[str]:
    b = parse_hex(resp)
    if not b or b[0] != 0x43:
        return []
    d = b[1:]
    return [decode_dtc_bytes(d[i], d[i + 1]) for i in range(0, len(d) - 1, 2) if not (d[i] == 0 and d[i + 1] == 0)]


def interpret_dtc(code: str) -> dict:
    code = code.upper().strip()
    if not re.fullmatch(r"[PCBU][0-3][0-9A-F]{3}", code):
        return {"code": code, "valid": False, "meaning": "Invalid code format"}
    return {"code": code, "valid": True, "system": {"P": "powertrain", "C": "chassis", "B": "body", "U": "network"}[code[0]],
            "generic": code[1] == "0", "meaning": DTC_TABLE.get(code, "Insufficient evidence: code not in local table."), "note": DTC_NOTE}
