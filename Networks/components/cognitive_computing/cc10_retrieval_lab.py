"""Arc 10 lab component `cc10_retrieval_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc10_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc10_panels as P
from components.cognitive_computing.cc10_arc import ARC

VIEWS = {
    "rank_all": P.v_rank_all,
    "topk": P.v_topk,
    "margin": P.v_margin,
    "weight_sensitivity": P.v_weight_sens,
    "applicability": P.v_applic,
    "contradiction": P.v_contra,
    "confidence": P.v_conf,
    "statement": P.v_statement,
    "deltas": P.v_deltas,
    "preserve_change": P.v_classify,
    "ad1": P.v_ad1,
    "two_sources": P.v_two,
    "bounds": P.v_bounds,
    "compat": P.v_compat,
    "trace": P.v_trace,
    "half_up": P.v_half_up,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
