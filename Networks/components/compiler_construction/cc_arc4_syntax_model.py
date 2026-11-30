"""Compiler Construction Arc 4's orchestration layer: the one place that
wires grammar -> nullable -> FIRST -> FOLLOW -> prediction sets -> table
together for ForgeLang's real parser-ready grammar (Part 64: model
independent of Streamlit - every mission/Sandbox component imports the
results from here rather than recomputing them inside a button callback).

Computed ONCE at import time, since ForgeLang's grammar is immutable
within a process (Part 62's performance guidance: "cache immutable
derivations where appropriate" - nullable/FIRST/FOLLOW/table never change
for the same grammar, so recomputing them on every Streamlit rerun would
be pure waste).
"""

from __future__ import annotations

from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_first_nullable_model as fn
from components.compiler_construction import cc_arc4_follow_model as fw
from components.compiler_construction import cc_arc4_prediction_model as pm

GRAMMAR = gm.PARSER_READY_GRAMMAR
NULLABLE = fn.compute_nullable(GRAMMAR)
FIRST = fn.compute_first_sets(GRAMMAR, NULLABLE)
FOLLOW = fw.compute_follow_sets(GRAMMAR, FIRST, NULLABLE)
PREDICTION = pm.compute_prediction_sets(GRAMMAR, FIRST, NULLABLE, FOLLOW)
TABLE = pm.build_predictive_table(GRAMMAR, PREDICTION)
LL1_REPORT = pm.ll1_readiness_report("ForgeLang parser-ready grammar", TABLE)


def full_pipeline(grammar):
    """Run the complete nullable -> FIRST -> FOLLOW -> prediction -> table
    pipeline for an ARBITRARY grammar (used for toy/example/experimental
    grammars built in missions and Sandbox tools - never for ForgeLang
    itself, which always uses the precomputed module constants above)."""
    nullable = fn.compute_nullable(grammar)
    first = fn.compute_first_sets(grammar, nullable)
    follow = fw.compute_follow_sets(grammar, first, nullable)
    prediction = pm.compute_prediction_sets(grammar, first, nullable, follow)
    table = pm.build_predictive_table(grammar, prediction)
    return nullable, first, follow, prediction, table
