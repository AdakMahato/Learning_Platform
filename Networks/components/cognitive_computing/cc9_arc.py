"""Arc 9 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc9_model as M
from components.cognitive_computing import cc9_scenarios as S
from components.cognitive_computing.cc9_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc
from components.cognitive_computing.cclab_journal import rounded as _r

FINAL_STAGE = "arc9_belief_baseline"
DERIVED = ("scenario", "contribution")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "networks": sorted(S.NETS), "evidence_sets": {k: dict(v) for k, v in S.EVIDENCE.items()},
                               "note": "synthetic teaching networks; toy CPTs; binary variables only"}, "contribution": None}
    if P("m8_posteriors") and P("m8_threshold"):
        post = {k: _r(M.posterior(S.NET1, "F", e), 6) for k, e in S.EVIDENCE.items()}
        out["contribution"] = {"record": "belief_report", "model": S.NET1.name, "posteriors": post, "threshold": _r(M.decision_threshold(S.C_INSPECT, S.C_MISS), 6),
                               "decisions": {k: M.decide(p, S.C_INSPECT, S.C_MISS) for k, p in post.items()}, "assumptions": sorted(A("m8_assume").get("assumptions", [])) if P("m8_assume") else [],
                               "limitations": sorted(A("m8_assume").get("limitations", [])) if P("m8_assume") else []}
    return out


ARC = make_arc(9, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=S.UNIVERSAL_NOTE)
