"""Arc 16 lab component `cc16_trial_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "case": P.v_case,
    "components": P.v_components,
    "fusion": P.v_fusion,
    "dossier_qa": P.v_dossier_qa,
    "schedule": P.v_schedule,
    "resources": P.v_resources,
    "degrade": P.v_degrade,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
