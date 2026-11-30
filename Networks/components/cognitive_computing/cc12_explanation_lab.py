"""Arc 12 lab component `cc12_explanation_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc12_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc12_panels as P
from components.cognitive_computing.cc12_arc import ARC

VIEWS = {
    "predict_reason": P.v_predict_reason,
    "theory_stats": P.v_theory_stats,
    "prove_e1": P.v_prove,
    "prove_e2": P.v_prove,
    "prove_e5": P.v_prove,
    "prove_fail": P.v_prove_fail,
    "proof_count": P.v_proof_count,
    "explain_report": P.v_explain_report,
    "operational": P.v_operational,
    "rule_e1": P.v_rule_e1,
    "rule_coverage": P.v_rule_coverage,
    "justified": P.v_justified,
    "soundness": P.v_soundness,
    "rule_base3": P.v_rule_base3,
    "missing_rule": P.v_missing_rule,
    "ledger": P.v_ledger,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
