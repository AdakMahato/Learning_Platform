"""Arc 11 lab component `cc11_plan_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc11_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc11_panels as P
from components.cognitive_computing.cc11_arc import ARC

VIEWS = {
    "slot_board": P.v_slot_board,
    "vars_domains": P.v_vars_domains,
    "translate": P.v_translate,
    "hard_vs_pref": P.v_hard_pref,
    "check_plan": P.v_check_plan,
    "brute_force": P.v_brute,
    "best_plan": P.v_best,
    "model_builder": P.v_model_builder,
    "sketch": P.v_sketch,
    "degrees": P.v_degrees,
    "arity": P.v_arity,
    "allowed_pairs": P.v_pairs,
    "tree_check": P.v_tree,
    "modelling_error": P.v_typo,
    "tightness": P.v_tight,
    "network_signoff": P.v_signoff,
    "unary_filter": P.v_unary,
    "domain_table": P.v_totals,
    "fc_one": P.v_fc1,
    "fc_two": P.v_fc2,
    "fc_deadend": P.v_deadend,
    "removed_count": P.v_removed,
    "fc_vs_plain": P.v_compare,
    "filter_log": P.v_filter_log,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
