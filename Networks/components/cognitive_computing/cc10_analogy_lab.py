"""Arc 10 lab component `cc10_analogy_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc10_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc10_panels as P
from components.cognitive_computing.cc10_arc import ARC

VIEWS = {
    "count": P.v_count,
    "triples": P.v_triples,
    "score_given": P.v_score_given,
    "score_struct": P.v_score_struct,
    "search_all": P.v_search_all,
    "surface_vs_structure": P.v_surface,
    "candidate_inference": P.v_infer,
    "signoff": P.v_signoff,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
