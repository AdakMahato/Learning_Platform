"""Arc 14 lab component `cc14_story_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc14_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc14_panels as P
from components.cognitive_computing.cc14_arc import ARC

VIEWS = {
    "slots": P.v_slots,
    "fill": P.v_fill,
    "evidence_links": P.v_evidence_links,
    "missing_slot": P.v_missing_slot,
    "claim_audit": P.v_claim_audit,
    "status_rule": P.v_status_rule,
    "styles": P.v_styles,
    "message_card": P.v_message_card,
    "variables": P.v_story_vars,
    "table": P.v_story_table,
    "play_r14": P.v_play,
    "threshold": P.v_threshold,
    "checks": P.v_checks,
    "broken": P.v_broken,
    "replay_r15": P.v_play,
    "story_card": P.v_story_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
