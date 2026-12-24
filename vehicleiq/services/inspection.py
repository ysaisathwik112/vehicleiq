"""Glue between pipeline output, user observations and history entries (framework-independent, unit-tested)."""
from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from ..errors import ValidationError
from .damage import DAMAGE_TYPES, PRO, SAFETY_TYPES, SEVERITIES
from .health import HealthReport, Signal, compute_health, exterior_score_from_findings

if TYPE_CHECKING:  # type-only: keeps this module importable without Pillow
    from .pipeline import Analysis

REQUIRED_HISTORY_KEYS = ("id", "date", "category", "findings", "domains")


def manual_finding(damage_type: str, location: str, severity: str, notes: str = "") -> dict:
    """A user-reported observation. Source is always 'user' — it is never presented as an AI result."""
    if damage_type not in DAMAGE_TYPES:
        raise ValidationError(f"Unknown finding type: {damage_type!r}")
    if severity not in SEVERITIES:
        raise ValidationError(f"Unknown severity: {severity!r}")
    if not location.strip():
        raise ValidationError("Choose the affected component.")
    rec = PRO if (damage_type in SAFETY_TYPES or severity == "severe") else "Monitor and re-inspect; consult a professional if it worsens."
    return {"damage_type": damage_type, "location": location, "severity": severity, "confidence": None, "recommendation": rec,
            "source": "user", "notes": notes.strip()[:300]}


def all_findings(a: Analysis | None, manual: list[dict]) -> list[dict]:
    det = [{**asdict(f), "source": f.model} for f in (a.findings if a else [])]
    return det + list(manual)


def health_for(a: Analysis | None, manual: list[dict], extra: list[Signal] | None = None) -> HealthReport:
    sig = list(extra or [])
    findings = all_findings(a, manual)
    detector_ran = bool(a and a.health and a.health.domains.get("exterior") is not None)
    if findings or detector_ran:
        sig.append(Signal("exterior", exterior_score_from_findings([f["severity"] for f in findings]), "findings"))
    return compute_health(sig)


def history_entry(entry_id: int, a: Analysis | None, manual: list[dict], category: str, health: HealthReport) -> dict:
    return {"id": entry_id, "date": datetime.now(UTC).isoformat(timespec="seconds"), "category": category,
            "generic_mode": True if a is None else a.identification.generic_mode, "overall_health": health.overall, "domains": health.domains,
            "findings": all_findings(a, manual), "quality_issues": list(a.quality.issues) if a else []}


def validate_history(raw: object, limit: int = 200) -> list[dict]:
    """Validate an imported history file (JSON). Raises ValidationError; never evaluates content."""
    if not isinstance(raw, list) or len(raw) > limit:
        raise ValidationError(f"History must be a list of at most {limit} entries.")
    for e in raw:
        if not isinstance(e, dict) or any(k not in e for k in REQUIRED_HISTORY_KEYS):
            raise ValidationError(f"Each entry needs: {', '.join(REQUIRED_HISTORY_KEYS)}.")
        if not isinstance(e["findings"], list) or not isinstance(e["domains"], dict):
            raise ValidationError("Malformed findings/domains in history entry.")
    return raw


def report_dict(e: dict) -> dict:
    return {"vehicle": "Unknown (Generic Vehicle Mode)" if e.get("generic_mode", True) else e.get("vehicle", "-"), "category": e["category"],
            "date": e["date"][:10], "overall_health": e.get("overall_health"), "domains": e["domains"], "findings": e["findings"]}
