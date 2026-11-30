"""Arc 10 lab component `cc10_cycle_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc10_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc10_panels as P
from components.cognitive_computing.cc10_arc import ARC

VIEWS = {
    "predict_retire": P.v_predict_retire,
    "stale": P.v_stale,
    "duplicates": P.v_dups,
    "conflicts": P.v_conflicts,
    "trust_update": P.v_trust_update,
    "retention_rule": P.v_retention,
    "capacity": P.v_capacity,
    "maintenance_log": P.v_log,
    "query_q2": P.v_q2_card,
    "retrieve_q2": P.v_q2_retrieve,
    "status_q2": P.v_q2_status,
    "adapt_q2": P.v_q2_adapt,
    "analogy_q2": P.v_q2_analogy,
    "confidence_q2": P.v_q2_conf,
    "decide_q2": P.v_q2_decide,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
