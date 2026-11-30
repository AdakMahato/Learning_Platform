"""Arc 11 lab component `cc11_decision_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc11_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc11_panels as P
from components.cognitive_computing.cc11_arc import ARC

VIEWS = {
    "model_h": P.v_model_h,
    "h_solutions": P.v_h_solutions,
    "h_strategies": P.v_h_strategies,
    "h_ac3": P.v_h_ac3,
    "h_choice": P.v_h_choice,
    "hu_diagnosis": P.v_hu_diagnosis,
    "hu_repairs": P.v_hu_repairs,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
