"""Arc 16 lab component `cc16_data_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "predict_heldout": P.v_predict_heldout,
    "schema": P.v_schema,
    "gold": P.v_gold,
    "quality": P.v_quality,
    "leakage": P.v_leakage,
    "split": P.v_split,
    "seal": P.v_seal,
    "dataset_card": P.v_dataset_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
