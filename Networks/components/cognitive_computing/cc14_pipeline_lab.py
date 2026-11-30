"""Arc 14 lab component `cc14_pipeline_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc14_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc14_panels as P
from components.cognitive_computing.cc14_arc import ARC

VIEWS = {
    "raw_vs_clean": P.v_raw_vs_clean,
    "counts": P.v_counts,
    "loss": P.v_loss,
    "vocab": P.v_vocab,
    "stage_order": P.v_stage_order,
    "record_s6": P.v_record,
    "repro": P.v_repro,
    "workflow_card": P.v_workflow_card,
    "predict_fields": P.v_predict_fields,
    "times": P.v_times,
    "people": P.v_people,
    "keywords": P.v_keywords,
    "spans": P.v_spans,
    "events": P.v_events,
    "extract_eval": P.v_extract_eval,
    "extract_report": P.v_extract_report,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
