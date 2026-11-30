"""Arc 15 lab component `cc15_predict_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc15_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc15_panels as P
from components.cognitive_computing.cc15_arc import ARC

VIEWS = {
    "split": P.v_split,
    "naive": P.v_naive,
    "trend": P.v_trend,
    "horizons": P.v_horizons,
    "adopt": P.v_adopt,
    "ma3": P.v_ma3,
    "leakage": P.v_leakage,
    "forecast_card": P.v_forecast_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
