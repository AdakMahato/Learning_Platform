"""Arc 9 lab component `cc9_inference_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc9_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc9_panels as P
from components.cognitive_computing.cc9_arc import ARC

VIEWS = {
    "joint_table_16": P.v_joint_16,
    "marginalise": P.v_marginalise,
    "consistent_rows": P.v_consistent_rows,
    "contributions": P.v_contributions,
    "normalise": P.v_normalise,
    "more_evidence": P.v_more_evidence,
    "order_invariance": P.v_order,
    "cost": P.v_cost,
    "evidence_sets": P.v_evidence_sets,
    "independence_numbers": P.v_independence,
    "missing_vs_negative": P.v_missing_vs_negative,
    "double_count": P.v_double_count,
    "dependent_sensors": P.v_dependent,
    "next_observation": P.v_next_obs,
    "checklist": P.v_checklist,
    "zeros": P.v_zeros,
    "interpret_audit": P.v_interpret,
    "sensitivity": P.v_sensitivity,
    "case_file": P.v_case_file,
    "report_posteriors": P.v_report_posteriors,
    "ledger": P.v_ledger,
    "threshold": P.v_threshold,
    "station9": P.v_station9_report,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
