"""Arc 14 lab component `cc14_summary_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc14_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc14_panels as P
from components.cognitive_computing.cc14_arc import ARC

VIEWS = {
    "hand_tfidf": P.v_hand_tfidf,
    "cosine": P.v_cosine,
    "centroid_mc3": P.v_centroid,
    "rank_r14": P.v_rank,
    "mmr_trace": P.v_mmr_trace,
    "budget": P.v_budget,
    "textrank": P.v_textrank,
    "summary_config": P.v_summary_config,
    "predict_drop": P.v_predict_drop,
    "overlap": P.v_overlap,
    "sentence_prf": P.v_sentence_prf,
    "sweep_k": P.v_sweep_k,
    "sweep_lambda": P.v_sweep_lambda,
    "audit": P.v_audit,
    "coverage": P.v_coverage,
    "summary_card": P.v_summary_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
