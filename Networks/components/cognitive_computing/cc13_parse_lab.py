"""Arc 13 lab component `cc13_parse_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc13_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc13_panels as P
from components.cognitive_computing.cc13_arc import ARC

VIEWS = {
    "derive_s1": P.v_derive_s1,
    "leftmost_s2": P.v_leftmost,
    "rightmost_s2": P.v_rightmost,
    "tree_stats": P.v_tree_stats,
    "derivable": P.v_derivable,
    "two_sequences": P.v_two_sequences,
    "step_formula": P.v_formula,
    "build_derivation": P.v_build_derivation,
    "contract": P.v_contract,
    "trace_s1": P.v_trace1,
    "trace_s2": P.v_trace2,
    "failure_location": P.v_failure,
    "diagnostics": P.v_diag,
    "first_parse_cost": P.v_first_parse_cost,
    "left_recursion": P.v_left_recursion,
    "parser_report": P.v_parser_report,
    "parse_counts": P.v_parse_counts,
    "two_trees": P.v_two_trees,
    "growth": P.v_growth,
    "classify_counts": P.v_classify_counts,
    "policy_la": P.v_policy,
    "slot_diff": P.v_slots,
    "policy_accuracy": P.v_accuracy,
    "ambiguity_report": P.v_ambiguity_report,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
