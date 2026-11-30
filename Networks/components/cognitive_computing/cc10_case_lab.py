"""Arc 10 lab component `cc10_case_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc10_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc10_panels as P
from components.cognitive_computing.cc10_arc import ARC

VIEWS = {
    "narrative_marking": P.v_narrative,
    "anatomy": P.v_anatomy,
    "extract_features": P.v_extract,
    "feature_types": P.v_types,
    "leakage": P.v_leakage,
    "archive_counts": P.v_counts,
    "quality": P.v_quality,
    "query_card": P.v_query_card,
    "predict_nearest": P.v_predict_nearest,
    "numeric_sim": P.v_numeric_sim,
    "cat_ord_sim": P.v_cat_ord,
    "weights": P.v_weights,
    "combine": P.v_combine,
    "missing": P.v_missing,
    "range_check": P.v_range_check,
    "spec": P.v_spec,
    "contrib_c1": P.v_contrib,
    "one_weight": P.v_one_weight,
    "distance": P.v_distance,
    "c5": P.v_c5,
    "c7": P.v_c7,
    "difference": P.v_difference,
    "tie": P.v_tie,
    "full_check": P.v_full_check,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
