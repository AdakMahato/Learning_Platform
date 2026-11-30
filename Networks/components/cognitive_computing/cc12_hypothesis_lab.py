"""Arc 12 lab component `cc12_hypothesis_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc12_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc12_panels as P
from components.cognitive_computing.cc12_arc import ARC

VIEWS = {
    "card_sort": P.v_card_sort,
    "instance_space": P.v_instance_space,
    "log_counts": P.v_log_counts,
    "label_conflict": P.v_label_conflict,
    "leakage": P.v_leakage,
    "label_meaning": P.v_label_meaning,
    "hyp_space": P.v_hyp_space,
    "concept_card": P.v_concept_card,
    "predict_attrs": P.v_predict_attrs,
    "coverage": P.v_coverage,
    "consistency": P.v_consistency,
    "generality": P.v_generality,
    "misclassified": P.v_misclassified,
    "find_s_12": P.v_find_s_12,
    "find_s_done": P.v_find_s_done,
    "commit_hyp": P.v_commit_hyp,
    "vs1": P.v_vs1,
    "vs_sizes": P.v_vs_sizes,
    "s_boundary": P.v_s_boundary,
    "g_boundary": P.v_g_boundary,
    "vs_members": P.v_vs_members,
    "vote": P.v_vote,
    "query": P.v_query,
    "converge": P.v_converge,
    "noise": P.v_noise,
    "bias_collapse": P.v_bias_collapse,
    "heldout": P.v_heldout,
    "error_list": P.v_error_list,
    "predictors": P.v_predictors,
    "validation": P.v_validation,
    "bias_statements": P.v_bias_statements,
    "counter_report": P.v_counter_report,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
