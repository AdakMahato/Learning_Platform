"""Arc 16 lab component `cc16_hypothesis_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc16_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc16_panels as P
from components.cognitive_computing.cc16_arc import ARC

VIEWS = {
    "topk": P.v_topk,
    "spans": P.v_spans,
    "candidate_table": P.v_candidate_table,
    "dedupe": P.v_dedupe,
    "no_answer": P.v_no_answer,
    "recall": P.v_recall,
    "type_filter": P.v_type_filter,
    "policy_card": P.v_policy_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
