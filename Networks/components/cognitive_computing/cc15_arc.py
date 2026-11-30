"""Arc 15 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc15_model as M
from components.cognitive_computing.cc15_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc

FINAL_STAGE = "arc15_sensing_baseline"
DERIVED = ("scenario", "contribution")
NOTE = "Synthetic streams, series, panel images and audio clips; likelihood ratios are declared teaching values and every cost is an estimate in milliseconds - nothing here is measured on hardware."


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": "STREAM-20 / SERIES-40 / PANEL / CLIP-1 (synthetic)", "modules": {k: {"cost_ms_estimated": c, "lr_declared": lr} for k, (c, lr) in M.MODULES.items()},
                               "note": "declared likelihood ratios; estimated costs"}, "contribution": None}
    if P("m8_fuse") and P("m8_decide") and P("m8_budget"):
        o, p = M.fuse(0.05, [4.0, 3.0, 2.0])
        best = M.best_subset(40)
        out["contribution"] = {"record": "sensing_report", "fused_probability": round(p, 6), "decision": "alert" if p >= 0.6 else "monitor", "module_set_at_40ms": list(best[1]), "estimated_cost_ms": best[2],
                               "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(15, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=NOTE)
