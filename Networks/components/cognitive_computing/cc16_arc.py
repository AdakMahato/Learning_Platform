"""Arc 16 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc16_model as M
from components.cognitive_computing import cc16_scenarios as S
from components.cognitive_computing.cc16_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc

FINAL_STAGE = "arc16_cognitive_system_baseline"
DERIVED = ("scenario", "contribution")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "questions": {"development": len(S.DEV), "held_out": len(S.TEST)}, "note": "synthetic local corpus; lexical scoring only; not a reproduction of any proprietary system"},
                 "contribution": None}
    if P("m8_components") and P("m8_fusion") and P("m8_qa"):
        cost, comps = M.best_cover(S.DEMAND, 100)
        o, p = M.fuse(0.05, [4.0, 3.0])
        q1, q2 = M.answer(S.TRIAL_QUESTIONS["Q1"], S.DOSSIER), M.answer(S.TRIAL_QUESTIONS["Q2"], S.DOSSIER)
        out["contribution"] = {"record": "cognitive_system_trial", "component_set": list(comps), "resource_estimate_ms": cost, "fused_probability": round(p, 6), "decision": "alert" if p >= 0.6 else "monitor",
                               "qa_answers": [q1["ranked"][0][0]], "abstentions": [{"question": "Q2", "pipeline_output": q2["ranked"][0][0], "reason": "evidence_does_not_support"}],
                               "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(16, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=S.UNIVERSAL_NOTE)
