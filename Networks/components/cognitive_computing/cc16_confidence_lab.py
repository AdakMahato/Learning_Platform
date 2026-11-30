"""Arc 16 lab component `cc16_confidence_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "predict_signal": P.v_predict_signal,
    "dev_outcomes": P.v_dev_outcomes,
    "margin": P.v_margin,
    "coverage": P.v_coverage,
    "rule_compare": P.v_rule_compare,
    "choose_tau": P.v_choose_tau,
    "calibration": P.v_calibration,
    "rule_card": P.v_rule_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
