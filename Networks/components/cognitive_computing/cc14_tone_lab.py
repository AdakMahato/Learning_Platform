"""Arc 14 lab component `cc14_tone_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc14_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc14_panels as P
from components.cognitive_computing.cc14_arc import ARC

VIEWS = {
    "lookup": P.v_lookup,
    "positive": P.v_positive,
    "negation": P.v_negation,
    "intensity": P.v_intensity,
    "thresholds": P.v_thresholds,
    "failures": P.v_failures,
    "aggregate": P.v_aggregate,
    "tone_report": P.v_tone_report,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
