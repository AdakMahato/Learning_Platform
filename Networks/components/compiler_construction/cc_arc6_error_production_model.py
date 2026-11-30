"""Compiler Construction Arc 6's grammar-assisted diagnostic layer (Parts
34-37 of the spec): DIAGNOSTIC RULES that recognize known malformed
patterns and propose a bounded, independently-tested recovery action.

CRITICAL SEPARATION (Part 34): these rules are a DIAGNOSTIC EXTENSION, not
part of the canonical grammar. `cc_arc4_syntax_model.GRAMMAR`/`TABLE` are
never modified, imported-and-changed, or bypassed - a diagnostic rule only
ever fires AFTER the real Arc 5 parser has already reached a real
ERROR/BLOCKED state, and its proposed recovery is validated through the
exact same `cc_arc6_phrase_recovery_model.test_candidate` real-parser
execution every other phrase-level candidate uses (never a second,
diagnostic-rule-only acceptance mechanism).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from components.compiler_construction.cc_arc3_grammar_model import Grammar
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable
from components.compiler_construction.cc_arc6_diagnostic_model import ParserFailure, FAILURE_TERMINAL_MISMATCH, FAILURE_EARLY_EOF
from components.compiler_construction.cc_arc6_phrase_recovery_model import (
    RepairCandidate, CandidateOutcome, insert_candidate, delete_candidate, test_candidate,
)


@dataclass(frozen=True)
class DiagnosticRule:
    rule_id: str
    priority: int                     # lower number = higher priority; explicit, never incidental ordering
    description: str
    matcher: Callable[[ParserFailure], bool]
    build_candidate: Callable[[ParserFailure, tuple, tuple], RepairCandidate]


def _matches_missing_rparen(failure: ParserFailure) -> bool:
    return failure.failure_kind == FAILURE_TERMINAL_MISMATCH and failure.top_symbol == "RPAREN"


def _build_missing_rparen(failure: ParserFailure, terminals: tuple, tokens: tuple) -> RepairCandidate:
    return insert_candidate(terminals, tokens, failure.input_index, "RPAREN",
                             reason="diagnostic rule: RPAREN was the sole expected terminal here",
                             origin_incident=f"rule:missing_rparen@{failure.step_index}")


def _matches_extra_rparen(failure: ParserFailure) -> bool:
    return failure.failure_kind == FAILURE_TERMINAL_MISMATCH and failure.lookahead == "RPAREN" and failure.top_symbol != "RPAREN"


def _build_extra_rparen(failure: ParserFailure, terminals: tuple, tokens: tuple) -> RepairCandidate:
    return delete_candidate(terminals, tokens, failure.input_index)


def _matches_missing_semicolon_eof(failure: ParserFailure) -> bool:
    return failure.failure_kind == FAILURE_EARLY_EOF


def _build_missing_semicolon_eof(failure: ParserFailure, terminals: tuple, tokens: tuple) -> RepairCandidate:
    return insert_candidate(terminals, tokens, failure.input_index, "SEMICOLON",
                             reason="diagnostic rule: statement continuation expected before end of input",
                             origin_incident=f"rule:missing_semicolon_eof@{failure.step_index}")


def _matches_overreaching_lparen(failure: ParserFailure) -> bool:
    """DELIBERATELY OVER-BROAD (Part 176's explicit "error production
    overreach" educational requirement): intended to catch a missing LPAREN
    after PRINT, but written to match ANY terminal-mismatch expecting
    LPAREN - including inside `factor -> LPAREN expression RPAREN`, where
    inserting an LPAREN is usually NOT the right diagnosis. This rule
    exists so Mission 6.6's "Don't Let Error Rules Accept Valid Syntax"
    stage can demonstrate a real overreach and require the learner to
    narrow its scope - it is not a design mistake left in by accident."""
    return failure.failure_kind == FAILURE_TERMINAL_MISMATCH and failure.top_symbol == "LPAREN"


def _build_overreaching_lparen(failure: ParserFailure, terminals: tuple, tokens: tuple) -> RepairCandidate:
    return insert_candidate(terminals, tokens, failure.input_index, "LPAREN",
                             reason="diagnostic rule (deliberately over-broad): assumes a missing LPAREN",
                             origin_incident=f"rule:overreaching_lparen@{failure.step_index}")


RULES: tuple[DiagnosticRule, ...] = (
    DiagnosticRule("missing_rparen", 10, "Insert a missing RPAREN when it was the sole expected terminal.",
                   _matches_missing_rparen, _build_missing_rparen),
    DiagnosticRule("extra_rparen", 10, "Delete an unexpected extra RPAREN.",
                   _matches_extra_rparen, _build_extra_rparen),
    DiagnosticRule("missing_semicolon_eof", 10, "Insert a missing SEMICOLON before end of input.",
                   _matches_missing_semicolon_eof, _build_missing_semicolon_eof),
    DiagnosticRule("overreaching_lparen", 90, "(Deliberately over-broad teaching fixture) insert a missing LPAREN.",
                   _matches_overreaching_lparen, _build_overreaching_lparen),
)


def matching_rules(failure: ParserFailure, rules: tuple[DiagnosticRule, ...] = RULES) -> tuple[DiagnosticRule, ...]:
    matched = [r for r in rules if r.matcher(failure)]
    # Deterministic ordering (Part 36): explicit priority, then rule_id as
    # a documented, stable tie-break - never dict/iteration-order reliant.
    return tuple(sorted(matched, key=lambda r: (r.priority, r.rule_id)))


@dataclass(frozen=True)
class ErrorProductionResult:
    matched_rules: tuple[DiagnosticRule, ...]
    selected_rule: DiagnosticRule | None
    outcome: CandidateOutcome | None


def apply_error_production(
    grammar: Grammar, table: PredictiveTable, failure: ParserFailure,
    terminals: tuple, tokens: tuple, rules: tuple[DiagnosticRule, ...] = RULES,
) -> ErrorProductionResult:
    matched = matching_rules(failure, rules)
    if not matched:
        return ErrorProductionResult(matched_rules=(), selected_rule=None, outcome=None)
    selected = matched[0]
    candidate = selected.build_candidate(failure, terminals, tokens)
    outcome = test_candidate(grammar, table, candidate)
    return ErrorProductionResult(matched_rules=matched, selected_rule=selected, outcome=outcome)
