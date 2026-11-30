"""Arc 11 lab component `cc11_budget_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc11_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc11_panels as P
from components.cognitive_computing.cc11_arc import ARC

VIEWS = {
    "net_value": P.v_net_value,
    "measured_estimated": P.v_measured_estimated,
    "cap_exhausted": P.v_cap,
    "strategy_table": P.v_strategy_table,
    "propagate_first": P.v_propagate,
    "not_worth_it": P.v_worth,
    "cap_sweep": P.v_sweep,
    "strategy_note": P.v_note,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
