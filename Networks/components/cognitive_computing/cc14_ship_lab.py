"""Arc 14 lab component `cc14_ship_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc14_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc14_panels as P
from components.cognitive_computing.cc14_arc import ARC

VIEWS = {
    "open_r15": P.v_open_r15,
    "eval_extract": P.v_eval_extract,
    "eval_tone": P.v_eval_tone,
    "eval_summary": P.v_eval_summary,
    "message_r15": P.v_message_r15,
    "story_r15": P.v_story_r15,
    "error_analysis": P.v_error_analysis,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
