from __future__ import annotations

from dataclasses import asdict

from ..domain.models import Vehicle


def _flat(v: Vehicle) -> dict:
    d = asdict(v); d.pop("capabilities"); dims = d.pop("dimensions")
    d["category"] = v.category.value
    return {**d, **{f"dim_{k}": x for k, x in dims.items()}}


def compare(a: Vehicle, b: Vehicle) -> dict:
    """Only fields present on BOTH vehicles are compared; everything else is listed as not comparable."""
    fa, fb = _flat(a), _flat(b)
    common = [k for k in fa if fa[k] is not None and fb.get(k) is not None]
    both = sorted(set(a.capabilities) & set(b.capabilities))
    return {"fields": [{"field": k, "a": fa[k], "b": fb[k], "equal": fa[k] == fb[k]} for k in common],
            "capabilities": [{"capability": k, "a": a.capabilities[k], "b": b.capabilities[k]} for k in both],
            "not_comparable": sorted(k for k in fa if k not in common)}
