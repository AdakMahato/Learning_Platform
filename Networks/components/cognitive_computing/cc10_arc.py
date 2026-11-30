"""Arc 10 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc10_model as M
from components.cognitive_computing import cc10_scenarios as S
from components.cognitive_computing.cc10_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc
from components.cognitive_computing.cclab_journal import rounded as _r

FINAL_STAGE = "arc10_case_baseline"
DERIVED = ("scenario", "contribution")


def _pick_rank(card) -> float:
    """The computed rank of the case the learner predicted would be nearest (their recorded Mission 2 pick) under the committed measure."""
    pick = (((card or {}).get("gate_evidence") or {}).get("m2_guess") or {}).get("answers", {}).get("pick")
    order = [c for c, _ in M.rank(S.QUERY)]
    return float(order.index(pick) + 1) if pick in order else float("nan")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "weights": dict(S.W), "stale_days": S.STALE_DAYS, "note": "synthetic archive; hand-set weights and rules"}, "contribution": None}
    if P("m8_retrieve") and P("m8_adapt") and P("m8_conf"):
        r = M.rank(S.Q2)
        c = S.CASES["C8"]
        ad = M.adapt_interval(c["interval"], c["v"], S.Q2["v"])
        rc = M.retrieval_confidence(r[0][1], M.trust(1, 0), True)
        out["contribution"] = {"record": "case_report", "query": "Q2", "retrieved": r[0][0], "similarity": _r(float(r[0][1]), 6), "interval_days": ad["interval"], "flags": ["stale_reuse"],
                               "adjusted_confidence": _r(float(rc), 6), "needs_verification": float(rc) < 0.5,
                               "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(10, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=S.UNIVERSAL_NOTE, dynamic={"m2_pick_rank": _pick_rank})
