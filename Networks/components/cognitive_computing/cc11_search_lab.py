"""Arc 11 lab component `cc11_search_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc11_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc11_panels as P
from components.cognitive_computing.cc11_arc import ARC

VIEWS = {
    "predict_strategy": P.v_predict_strategy,
    "plain_trace": P.v_plain_trace,
    "mrv": P.v_mrv,
    "degree": P.v_degree,
    "lcv": P.v_lcv,
    "refutation_tree": P.v_tree_view,
    "compare": P.v_compare_all,
    "determinism": P.v_determinism,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
