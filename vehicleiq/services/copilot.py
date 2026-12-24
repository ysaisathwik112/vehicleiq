"""Vehicle AI Copilot: OBSERVED / INFERRED / UNKNOWN answers grounded in the knowledge graph and retrieved documents."""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field

from ..errors import VehicleIQError
from .graph import component_knowledge, failure_modes_for_symptom
from .llm import LLMProvider
from .rag import RagIndex

log = logging.getLogger("vehicleiq.copilot")
INSUFFICIENT = "Insufficient evidence."


@dataclass
class Context:
    component_id: str | None = None
    observations: list[dict] = field(default_factory=list)  # {component, finding, confidence, source}
    dtcs: list[str] = field(default_factory=list)
    obd: dict[str, float] = field(default_factory=dict)


@dataclass
class Answer:
    observed: list[str]
    inferred: list[str]
    unknown: list[str]
    sources: list[dict]
    confidence: float | None
    insufficient_evidence: bool
    safety_notice: str | None = None


def answer(question: str, ctx: Context, rag: RagIndex, component_ids: list[str], llm: LLMProvider | None = None) -> Answer:
    def fmt(o: dict) -> str:
        c = o.get("confidence")
        return f"{o['component']}: {o['finding']}" + (f" (confidence {c:.0%}" if c is not None else " (") + f", source: {o.get('source', 'unknown')})"
    observed = [fmt(o) for o in ctx.observations] + [f"OBD {k} = {v}" for k, v in ctx.obd.items()] + [f"Stored DTC {c}" for c in ctx.dtcs]
    q = question.lower()
    cid = ctx.component_id or next((c for c in component_ids if c.replace("_", " ") in q or c in q), None)
    inferred: list[str] = []; unknown: list[str] = []; safety = None
    k = component_knowledge(cid) if cid else None
    if k:
        inferred.append(f"Function of {cid.replace('_', ' ')}: {k['function']}")
        safety = "Professional inspection recommended." if k["safety"] == "critical" else None
    for m in failure_modes_for_symptom(q, cid if k else None):
        inferred.append(f"Possible cause for {m['component'].replace('_', ' ')} (matches {', '.join(m['matched_symptoms'])}): {m['failure_mode']}. Check: {m['diagnostic']}")
    hits = rag.retrieve(question)
    sources = [{"document": c.doc, "chunk": c.idx, "score": round(s, 3), "excerpt": c.text[:240]} for s, c in hits]
    if hits:
        inferred.append("Reference guidance: " + hits[0][1].text[:300])
    if not observed:
        unknown.append("No inspection or sensor evidence was supplied, so this vehicle's condition is unknown.")
    unknown.append("Internal wear and structural condition cannot be confirmed from camera images alone.")
    insufficient = not (observed or k or hits or inferred)
    conf = None if insufficient else round(min(0.95, 0.3 + 0.2 * bool(observed) + 0.25 * bool(k) + 0.2 * bool(hits)), 2)
    ans = Answer(observed, [INSUFFICIENT] if insufficient else inferred, unknown, sources, conf, insufficient, safety)
    if llm and not insufficient:  # optional rephrase; the model only sees the grounded structure and failures never break the answer
        try:
            ans.inferred = [llm.complete("Rephrase using ONLY the given facts. Do not add specifications, intervals or part numbers.", json.dumps(asdict(ans)))] + ans.inferred
        except VehicleIQError as exc:
            log.warning("LLM rephrase skipped: %s", exc)
    return ans
