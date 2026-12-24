"""Maintenance status from owner/manual-provided intervals. No interval -> 'unknown' (never invented)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class MaintRecord:
    component_id: str
    last_service_date: date | None = None
    last_service_km: float | None = None
    interval_days: int | None = None
    interval_km: float | None = None


def maintenance_status(r: MaintRecord, today: date, odometer_km: float | None = None) -> dict:
    if r.interval_days is None and r.interval_km is None:
        return {"component_id": r.component_id, "status": "unknown", "reason": "No service interval provided. Insufficient evidence."}
    due, reasons = False, []
    if r.interval_days and r.last_service_date:
        left = r.interval_days - (today - r.last_service_date).days
        reasons.append(f"{left} days remaining" if left >= 0 else f"{-left} days overdue"); due |= left < 0
    if r.interval_km and r.last_service_km is not None and odometer_km is not None:
        left_km = r.interval_km - (odometer_km - r.last_service_km)
        reasons.append(f"{left_km:.0f} km remaining" if left_km >= 0 else f"{-left_km:.0f} km overdue"); due |= left_km < 0
    if not reasons:
        return {"component_id": r.component_id, "status": "unknown", "reason": "Missing last-service data. Insufficient evidence."}
    return {"component_id": r.component_id, "status": "overdue" if due else "ok", "reason": "; ".join(reasons)}
