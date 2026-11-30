"""Compiler Construction Arc 6's phrase-level recovery engine (Parts
27-32 of the spec): bounded local INSERT/DELETE/REPLACE candidates,
each independently tested through the REAL Arc 5 parser (never assumed
correct merely because it "looks right").

ABSOLUTE REQUIREMENT (Part 19): the original terminal/token stream is
NEVER mutated. Every candidate builds a brand-new terminal/token tuple;
the original `terminals`/`tokens` the caller passed in are read-only
inputs, confirmed by `cc_arc6_phrase_recovery_tests.py`'s explicit
source-immutability test.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.compiler_construction.cc_arc3_grammar_model import Grammar
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable
from components.compiler_construction.cc_arc5_parser_model import run_parser, ParserTrace

OP_INSERT = "INSERT"
OP_DELETE = "DELETE"
OP_REPLACE = "REPLACE"

RESULT_VALID_CONTINUATION = "VALID_CONTINUATION"
RESULT_PARTIAL_CONTINUATION = "PARTIAL_CONTINUATION"
RESULT_STILL_BLOCKED = "STILL_BLOCKED"
RESULT_CREATED_NEW_FAILURE = "CREATED_NEW_FAILURE"
RESULT_UNRECOVERABLE = "UNRECOVERABLE"


@dataclass(frozen=True)
class VirtualToken:
    """A recovery-inserted token's full provenance (Part 20/93) - never
    confused with a real source token."""
    virtual: bool
    token_type: str
    position: int
    reason: str
    origin_incident: str


@dataclass(frozen=True)
class RepairCandidate:
    """A candidate recovery view - the ORIGINAL terminals/tokens are never
    touched; this is an entirely separate, freshly-built sequence."""
    operation: str
    position: int
    original_terminals: tuple[str, ...]
    candidate_terminals: tuple[str, ...]
    candidate_tokens: tuple[Any, ...] | None
    virtual_token: VirtualToken | None       # set only for INSERT
    deleted_terminal: str | None              # set only for DELETE
    replaced_terminal: str | None             # set only for REPLACE


def insert_candidate(terminals: tuple[str, ...], tokens: tuple[Any, ...] | None,
                      position: int, token_type: str, reason: str, origin_incident: str) -> RepairCandidate:
    """Build an INSERT candidate - a NEW tuple with `token_type` spliced in
    at `position`. `terminals`/`tokens` are read, never modified."""
    candidate_terms = terminals[:position] + (token_type,) + terminals[position:]
    candidate_tokens = None
    if tokens is not None:
        candidate_tokens = tokens[:position] + (None,) + tokens[position:]
    vt = VirtualToken(virtual=True, token_type=token_type, position=position, reason=reason, origin_incident=origin_incident)
    return RepairCandidate(
        operation=OP_INSERT, position=position, original_terminals=terminals,
        candidate_terminals=candidate_terms, candidate_tokens=candidate_tokens,
        virtual_token=vt, deleted_terminal=None, replaced_terminal=None,
    )


def delete_candidate(terminals: tuple[str, ...], tokens: tuple[Any, ...] | None, position: int) -> RepairCandidate:
    """Build a DELETE candidate - a NEW tuple with the terminal at
    `position` removed."""
    deleted = terminals[position]
    candidate_terms = terminals[:position] + terminals[position + 1:]
    candidate_tokens = None
    if tokens is not None:
        candidate_tokens = tokens[:position] + tokens[position + 1:]
    return RepairCandidate(
        operation=OP_DELETE, position=position, original_terminals=terminals,
        candidate_terminals=candidate_terms, candidate_tokens=candidate_tokens,
        virtual_token=None, deleted_terminal=deleted, replaced_terminal=None,
    )


def replace_candidate(terminals: tuple[str, ...], tokens: tuple[Any, ...] | None,
                       position: int, new_type: str, reason: str, origin_incident: str) -> RepairCandidate:
    """Build a REPLACE candidate - a NEW tuple with the terminal at
    `position` substituted for `new_type`. The original token at that
    position is preserved in `original_terminals` for comparison."""
    original = terminals[position]
    candidate_terms = terminals[:position] + (new_type,) + terminals[position + 1:]
    candidate_tokens = None
    if tokens is not None:
        candidate_tokens = tokens[:position] + (None,) + tokens[position + 1:]
    vt = VirtualToken(virtual=True, token_type=new_type, position=position, reason=reason, origin_incident=origin_incident)
    return RepairCandidate(
        operation=OP_REPLACE, position=position, original_terminals=terminals,
        candidate_terminals=candidate_terms, candidate_tokens=candidate_tokens,
        virtual_token=vt, deleted_terminal=None, replaced_terminal=original,
    )


@dataclass(frozen=True)
class CandidateOutcome:
    candidate: RepairCandidate
    trace: ParserTrace
    result: str


def test_candidate(grammar: Grammar, table: PredictiveTable, candidate: RepairCandidate) -> CandidateOutcome:
    """Actually EXECUTE the candidate through real parser semantics (Part
    31's explicit requirement - never define success merely as 'candidate
    matches expected token')."""
    trace = run_parser(grammar, table, candidate.candidate_terminals, tokens=candidate.candidate_tokens)
    if trace.accepted:
        result = RESULT_VALID_CONTINUATION
    elif trace.status == "STEP_LIMIT_EXCEEDED":
        result = RESULT_UNRECOVERABLE
    else:
        # Compare how far this candidate got vs. how far the original
        # (unmodified) stream got, to distinguish "no better than before"
        # from "created an entirely new problem".
        original_trace = run_parser(grammar, table, candidate.original_terminals, tokens=None)
        if trace.final_input_index > original_trace.final_input_index:
            result = RESULT_PARTIAL_CONTINUATION
        elif trace.steps and trace.steps[-1].step_index > (original_trace.steps[-1].step_index if original_trace.steps else 0):
            result = RESULT_CREATED_NEW_FAILURE
        else:
            result = RESULT_STILL_BLOCKED
    return CandidateOutcome(candidate=candidate, trace=trace, result=result)
