"""Arc 15 lab component `cc15_vision_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc15_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc15_panels as P
from components.cognitive_computing.cc15_arc import ARC

VIEWS = {
    "predict_regions": P.v_predict_regions,
    "pixels": P.v_pixels,
    "threshold_img": P.v_threshold_img,
    "components_img": P.v_components_img,
    "region_features": P.v_region_features,
    "artifacts": P.v_artifacts,
    "eval_img": P.v_eval_img,
    "image_card": P.v_image_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
