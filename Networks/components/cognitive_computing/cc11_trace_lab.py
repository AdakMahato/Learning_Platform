"""Arc 11 lab component `cc11_trace_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc11_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc11_panels as P
from components.cognitive_computing.cc11_arc import ARC

VIEWS = {
    "revise": P.v_revise,
    "queue": P.v_queue,
    "steps_1_3": P.v_s13,
    "steps_4_6": P.v_s46,
    "reenqueue": P.v_reenq,
    "termination": P.v_term,
    "ac_limits": P.v_limits,
    "ac_report": P.v_report,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
