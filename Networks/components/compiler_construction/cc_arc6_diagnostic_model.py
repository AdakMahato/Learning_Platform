"""Compiler Construction Arc 6's diagnostic layer: turning a real Arc 5
ERROR/BLOCKED parser state into structured, evidence-backed diagnostics.

Consumes Arc 5's real `ParserTrace`/`ParserStep` and Arc 4's real
`PredictiveTable` unchanged - this module never re-implements parsing and
never redefines the grammar or table (Arc 6 Part 6/111's explicit
prohibition on a second parser/grammar/table).

Core principle (Part 2/17): FACT, HYPOTHESIS, and RECOVERY ACTION are
represented as separate fields. A hypothesis never silently becomes a
fact. "The programmer forgot ')'" is never stated as observed truth -
only "the parser encountered X where Y was expected" is a fact.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.compiler_construction.cc_arc3_grammar_model import Grammar
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable, CELL_UNIQUE
from components.compiler_construction.cc_arc5_parser_model import ParserTrace, ParserStep, ACTION_ERROR

FAILURE_TERMINAL_MISMATCH = "TERMINAL_MISMATCH"
FAILURE_MISSING_TABLE_ACTION = "MISSING_TABLE_ACTION"
FAILURE_EARLY_EOF = "EARLY_EOF"

FAILURE_KINDS = frozenset({FAILURE_TERMINAL_MISMATCH, FAILURE_MISSING_TABLE_ACTION, FAILURE_EARLY_EOF})


@dataclass(frozen=True)
class ParserFailure:
    """A real captured failure state - every field is read from the
    actual ERROR step Arc 5's engine produced, never invented."""
    failure_kind: str
    step_index: int
    stack_before: tuple[str, ...]
    top_symbol: str
    input_index: int
    lookahead: str
    table_row: str | None
    table_column: str | None
    consumed_token: Any | None       # the real Arc 2 token at the lookahead position, if any
    last_successful_step: ParserStep | None


def capture_failure(trace: ParserTrace) -> ParserFailure | None:
    """Extract a structured `ParserFailure` from a real trace's own ERROR
    step - returns None if the trace never failed (Part 10's real-state
    requirement: nothing here is fabricated for a successful trace)."""
    error_step = next((s for s in trace.steps if s.action == ACTION_ERROR), None)
    if error_step is None:
        return None
    idx = trace.steps.index(error_step)
    last_ok = trace.steps[idx - 1] if idx > 0 else None

    if error_step.lookahead_before == EOF and error_step.top_symbol != EOF:
        kind = FAILURE_EARLY_EOF
    elif error_step.table_row is not None:
        kind = FAILURE_MISSING_TABLE_ACTION
    else:
        kind = FAILURE_TERMINAL_MISMATCH

    consumed_token = None
    if trace.tokens is not None and error_step.input_index_before < len(trace.tokens):
        consumed_token = trace.tokens[error_step.input_index_before]

    return ParserFailure(
        failure_kind=kind, step_index=error_step.step_index,
        stack_before=error_step.stack_before, top_symbol=error_step.top_symbol,
        input_index=error_step.input_index_before, lookahead=error_step.lookahead_before,
        table_row=error_step.table_row, table_column=error_step.table_column,
        consumed_token=consumed_token, last_successful_step=last_ok,
    )


# ---------------------------------------------------------------------------
# Expected-token extraction (Part 12) - ALWAYS derived from the real table,
# never hard-coded per mission/visualization.
# ---------------------------------------------------------------------------


def expected_terminals(grammar: Grammar, table: PredictiveTable, failure: ParserFailure) -> frozenset[str]:
    """Expected(A) = {a | M[A,a] is a valid normal action}, read directly
    off the real table row for the failing nonterminal (Part 12's exact
    formula). For a terminal-mismatch failure, the immediate expectation
    is simply that one terminal (Part 13)."""
    if failure.failure_kind == FAILURE_TERMINAL_MISMATCH:
        return frozenset({failure.top_symbol})
    # MISSING_TABLE_ACTION or EARLY_EOF: top is a nonterminal - read the
    # real table row.
    return frozenset(
        col for col in table.columns
        if table.cell(failure.top_symbol, col).status == CELL_UNIQUE
    )


# ---------------------------------------------------------------------------
# Diagnostic evidence + hypothesis (Part 11/17) - kept in separate fields.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DiagnosticEvidence:
    """FACTS only - every field traceable to real parser/token state."""
    failure_kind: str
    unexpected: str                  # the real observed lookahead terminal (or EOF)
    expected: frozenset[str]         # derived from the real table
    context: str                     # the nonterminal/terminal that was active
    location: tuple[int, int] | None  # (line, column) from the real token, if available
    lexeme: str | None
    last_successful_action: str | None


@dataclass(frozen=True)
class DiagnosticHypothesis:
    """A LABELED GUESS - never presented as fact. Exactly one plausible
    interpretation, worded so it cannot be confused with observed truth."""
    text: str


@dataclass(frozen=True)
class Diagnostic:
    evidence: DiagnosticEvidence
    hypothesis: DiagnosticHypothesis


def build_evidence(grammar: Grammar, table: PredictiveTable, failure: ParserFailure) -> DiagnosticEvidence:
    expected = expected_terminals(grammar, table, failure)
    location = None
    lexeme = None
    if failure.consumed_token is not None:
        location = (failure.consumed_token.start.line, failure.consumed_token.start.column)
        lexeme = failure.consumed_token.lexeme
    last_action = failure.last_successful_step.action if failure.last_successful_step else None
    return DiagnosticEvidence(
        failure_kind=failure.failure_kind, unexpected=failure.lookahead, expected=expected,
        context=failure.top_symbol, location=location, lexeme=lexeme,
        last_successful_action=last_action,
    )


def build_hypothesis(evidence: DiagnosticEvidence) -> DiagnosticHypothesis:
    """A single, clearly-labeled plausible interpretation - never phrased
    as a claim about programmer intent (Part 2's explicit prohibition on
    "the programmer forgot ')'")."""
    expected_list = sorted(evidence.expected)
    if not expected_list:
        return DiagnosticHypothesis("No terminal is predicted here - this position may not admit any continuation of the current construct.")
    if len(expected_list) == 1:
        return DiagnosticHypothesis(f"One possible recovery is to insert a virtual {expected_list[0]}.")
    return DiagnosticHypothesis(f"One possible recovery is to insert one of: {', '.join(expected_list)}.")


def build_diagnostic(grammar: Grammar, table: PredictiveTable, failure: ParserFailure) -> Diagnostic:
    evidence = build_evidence(grammar, table, failure)
    return Diagnostic(evidence=evidence, hypothesis=build_hypothesis(evidence))


# ---------------------------------------------------------------------------
# Layered diagnostic wording (Part 18) - structured evidence backs every
# level; tests validate the EVIDENCE, never brittle prose equality.
# ---------------------------------------------------------------------------


def message_level_1(evidence: DiagnosticEvidence) -> str:
    return f"unexpected {evidence.unexpected}"


def message_level_2(evidence: DiagnosticEvidence) -> str:
    expected_str = " or ".join(sorted(evidence.expected)) if evidence.expected else "(nothing)"
    return f"unexpected {evidence.unexpected}; expected {expected_str}"


def message_level_3(evidence: DiagnosticEvidence) -> str:
    where = f" while parsing {evidence.context}" if evidence.context else ""
    expected_str = " or ".join(sorted(evidence.expected)) if evidence.expected else "(nothing)"
    return f"unexpected {evidence.unexpected}{where}; expected {expected_str}"


def message_level_4(evidence: DiagnosticEvidence, hypothesis: DiagnosticHypothesis) -> str:
    return f"{message_level_3(evidence)}. {hypothesis.text}"
