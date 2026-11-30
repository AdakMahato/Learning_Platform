"""Arc 16 lab component `cc16_retrieval_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "qvec": P.v_qvec,
    "dvec": P.v_dvec,
    "cosine": P.v_cosine,
    "rank": P.v_rank,
    "context": P.v_context,
    "decompose": P.v_decompose,
    "entailment": P.v_entailment,
    "retrieval_card": P.v_retrieval_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
