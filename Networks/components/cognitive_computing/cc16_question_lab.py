"""Arc 16 lab component `cc16_question_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "tokens": P.v_tokens,
    "weights": P.v_weights,
    "types": P.v_types,
    "entities": P.v_entities,
    "exclusion": P.v_exclusion,
    "limits": P.v_limits,
    "analyser_eval": P.v_analyser_eval,
    "frame_card": P.v_frame_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
