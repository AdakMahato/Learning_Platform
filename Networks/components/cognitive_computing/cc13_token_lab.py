"""Arc 13 lab component `cc13_token_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc13_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc13_panels as P
from components.cognitive_computing.cc13_arc import ARC

VIEWS = {
    "bracket_sketch": P.v_bracket_sketch,
    "tokenize": P.v_tokenize,
    "categories": P.v_categories,
    "constituents": P.v_constituents,
    "three_properties": P.v_classes,
    "node_count": P.v_nodes,
    "unknown_words": P.v_unknown,
    "parse_goal": P.v_goal,
    "predict_grammatical": P.v_predict_grammatical,
    "grammar_symbols": P.v_symbols,
    "rewrite": P.v_rewrite,
    "generate": P.v_generate,
    "language_size": P.v_language,
    "membership": P.v_membership,
    "missing_rule": P.v_missing_rule,
    "commit_grammar": P.v_commit_grammar,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
