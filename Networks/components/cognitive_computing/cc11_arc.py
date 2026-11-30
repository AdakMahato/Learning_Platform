"""Arc 11 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc11_model as M
from components.cognitive_computing import cc11_scenarios as S
from components.cognitive_computing.cc11_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc

FINAL_STAGE = "arc11_choice_baseline"
DERIVED = ("scenario", "contribution")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "problems": sorted(S.PROBLEMS), "utility": {"value": S.VALUE, "c_node": S.C_NODE, "c_revise": S.C_REVISE},
                               "note": "tiny synthetic models; node counts are measured on these models only"}, "contribution": None}
    if P("m8_solutions") and P("m8_choice") and P("m8_conflict"):
        best = M.best_plan(M.solutions(S.H), S.H.vars)
        r = M.solve(S.H, "static", "lex", "fc", node_limit=8)
        out["contribution"] = {"record": "choice_report", "problem": "H", "best_plan": [best[v] for v in S.H.vars], "cost": M.cost(best), "strategy": "static_fc", "cap": 8,
                               "measured_nodes": r["nodes"], "net_value": M.net_value(r, r["nodes"]), "conflict_set": M.minimal_conflict_set(S.HU),
                               "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(11, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=S.UNIVERSAL_NOTE)
