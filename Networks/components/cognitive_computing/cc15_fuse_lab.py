"""Arc 15 lab component `cc15_fuse_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc15_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc15_panels as P
from components.cognitive_computing.cc15_arc import ARC

VIEWS = {
    "text_records": P.v_text_records,
    "align": P.v_align,
    "provenance": P.v_provenance,
    "double_count": P.v_double_count,
    "tolerance": P.v_tolerance,
    "absence": P.v_absence,
    "conflict": P.v_conflict,
    "text_card": P.v_text_card,
    "ledger_open": P.v_ledger_open,
    "clock": P.v_clock,
    "fuse_all": P.v_fuse_all,
    "decide": P.v_decide,
    "missing_module": P.v_missing_module,
    "budget_search": P.v_budget_search,
    "pareto": P.v_pareto,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
