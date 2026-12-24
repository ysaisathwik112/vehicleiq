"""Knowledge graph (Vehicle→System→Component→Function/FailureMode→Symptom/Diagnostic/Maintenance/SafetyRisk)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..config import DATA_DIR


@lru_cache(maxsize=2)
def load_graph(path: str | None = None) -> dict:
    return json.loads(Path(path or DATA_DIR / "graph" / "graph.json").read_text(encoding="utf-8"))


def component_knowledge(cid: str) -> dict | None:
    return load_graph().get(cid)


def triples() -> list[tuple[str, str, str]]:
    t: list[tuple[str, str, str]] = []
    for cid, k in load_graph().items():
        t += [(k["system"], "HAS_COMPONENT", cid), (cid, "HAS_FUNCTION", k["function"]), (cid, "SAFETY_RISK", k["safety"])]
        for fm in k["failure_modes"]:
            t += [(cid, "HAS_FAILURE_MODE", fm["mode"]), (fm["mode"], "DIAGNOSED_BY", fm["diagnostic"]), (fm["mode"], "MAINTAINED_BY", fm["maintenance"])]
            t += [(fm["mode"], "HAS_SYMPTOM", s) for s in fm["symptoms"]]
    return t


def failure_modes_for_symptom(text: str, component_id: str | None = None) -> list[dict]:
    text = text.lower(); out = []
    for cid, k in load_graph().items():
        if component_id and cid != component_id:
            continue
        for fm in k["failure_modes"]:
            hits = [s for s in fm["symptoms"] if any(w in text for w in s.lower().split() if len(w) > 4)]
            if hits:
                out.append({"component": cid, "failure_mode": fm["mode"], "matched_symptoms": hits, "diagnostic": fm["diagnostic"]})
    return out


def export_cypher() -> str:
    esc = lambda s: s.replace("\\", "\\\\").replace("'", "\\'")
    return "\n".join(f"MERGE (a:Node {{name:'{esc(a)}'}}) MERGE (b:Node {{name:'{esc(c)}'}}) MERGE (a)-[:{r}]->(b);" for a, r, c in triples())
