"""Arc 15 lab component `cc15_stream_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc15_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc15_panels as P
from components.cognitive_computing.cc15_arc import ARC

VIEWS = {
    "snapshot_window": P.v_snapshot_window,
    "schema": P.v_schema,
    "volume": P.v_volume,
    "window_calc": P.v_window_calc,
    "order": P.v_order,
    "raw_facts": P.v_raw_facts,
    "bounds": P.v_bounds,
    "stream_card": P.v_stream_card,
    "predict_problems": P.v_predict_problems,
    "dedupe": P.v_dedupe,
    "reorder": P.v_reorder,
    "fill": P.v_fill,
    "fill_guard": P.v_fill_guard,
    "tumbling": P.v_tumbling,
    "audit": P.v_audit,
    "clean_card": P.v_clean_card,
    "hand_z": P.v_hand_z,
    "flags": P.v_flags,
    "mean_sigma": P.v_mean_sigma,
    "window_sweep": P.v_window_sweep,
    "threshold": P.v_threshold,
    "drift": P.v_drift,
    "accounting": P.v_accounting,
    "anomaly_card": P.v_anomaly_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
