"""Digital twin: component/sensor state that evolves as inspections arrive, with history."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Observation:
    component_id: str
    condition: str
    confidence: float | None
    source: str
    timestamp: str


@dataclass
class DigitalTwin:
    vehicle_id: str
    component_state: dict[str, Observation] = field(default_factory=dict)
    sensor_state: dict[str, float] = field(default_factory=dict)
    history: list[Observation] = field(default_factory=list)

    def apply(self, obs: list[Observation], sensors: dict[str, float] | None = None) -> DigitalTwin:
        for o in obs:
            self.component_state[o.component_id] = o; self.history.append(o)
        self.sensor_state.update(sensors or {})
        return self

    def changes_for(self, component_id: str) -> list[Observation]:
        return [h for h in self.history if h.component_id == component_id]
