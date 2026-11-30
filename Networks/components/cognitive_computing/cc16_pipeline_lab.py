"""Arc 16 lab component `cc16_pipeline_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "tour": P.v_tour,
    "public_private": P.v_public_private,
    "order": P.v_order,
    "artifact_map": P.v_artifact_map,
    "claims": P.v_claims,
    "dataset_numbers": P.v_dataset_numbers,
    "step_costs": P.v_step_costs,
    "pipeline_card": P.v_pipeline_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
