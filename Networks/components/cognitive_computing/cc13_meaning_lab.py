"""Arc 13 lab component `cc13_meaning_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc13_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc13_panels as P
from components.cognitive_computing.cc13_arc import ARC

VIEWS = {
    "predict_slots": P.v_predict_slots,
    "schema": P.v_schema,
    "frame_s2": P.v_frame_s2,
    "provenance_s2": P.v_prov_s2,
    "pp_mapping": P.v_pp,
    "required_slots": P.v_required,
    "types": P.v_types,
    "frame_card": P.v_card,
    "typecheck": P.v_typecheck,
    "locate": P.v_locate,
    "repairs": P.v_repairs,
    "relations": P.v_relations,
    "trace_chain": P.v_chain,
    "input_rules": P.v_input_rules,
    "filter_readings": P.v_filter,
    "interp_report": P.v_interp_report,
    "x_open": P.v_x_open,
    "x_parse": P.v_x_parse,
    "x_trace": P.v_x_trace,
    "x_frames": P.v_x_frames,
    "x_filter": P.v_x_filter,
    "x_choose": P.v_x_choose,
    "y_z": P.v_y_z,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
