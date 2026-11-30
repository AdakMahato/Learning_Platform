"""Arc 11 lab component `cc11_conflict_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc11_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc11_panels as P
from components.cognitive_computing.cc11_arc import ARC

VIEWS = {
    "wipeout": P.v_wipeout,
    "refute": P.v_refute,
    "mus": P.v_mus,
    "explain_chain": P.v_chain,
    "repairs": P.v_repairs,
    "authority": P.v_authority,
    "typo_conflict": P.v_typo_conflict,
    "failure_report": P.v_failure_report,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
