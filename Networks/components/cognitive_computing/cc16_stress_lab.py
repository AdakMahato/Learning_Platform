"""Arc 16 lab component `cc16_stress_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "heldout": P.v_heldout,
    "trace_t4": P.v_trace_t4,
    "contradiction": P.v_contradiction,
    "stale": P.v_stale,
    "injection": P.v_injection,
    "out_of_scope": P.v_out_of_scope,
    "repairs": P.v_repairs,
    "stress_card": P.v_stress_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
