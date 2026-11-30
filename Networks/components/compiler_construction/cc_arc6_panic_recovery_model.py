"""Compiler Construction Arc 6's panic-mode recovery engine (Parts 22-26 of
the spec).

Reuses Arc 4's real FOLLOW sets and Arc 5's real `run_parser` RESUME
extension unchanged - never a second parser, never a duplicated FOLLOW
computation (Part 6/111's explicit prohibition). FOLLOW is consumed only
as a source of SYNCHRONIZATION CANDIDATES; the actual recovery POLICY
(what the engine does with those candidates) is this module's own,
explicit, documented decision - never conflated with FOLLOW itself
(Part 22's critical distinction: "FOLLOW = panic-mode recovery" is a
misconception this module must not embody).

Deterministic panic policy (documented explicitly, since Part 22/49 frames
recovery as a POLICY choice, not an absolute truth):

  - While the active context is a NONTERMINAL A and the table has no valid
    action for (A, lookahead): if lookahead is in Sync(A) = FOLLOW(A) ∪
    {EOF}, POP_NONTERMINAL (abandon A - the lookahead belongs to whatever
    follows A, so continuing to look for A's own content is futile).
    Otherwise DISCARD_TOKEN (advance past a token nothing can use).
  - While the active context is a TERMINAL t that fails to match the
    lookahead: DISCARD_TOKEN until the lookahead equals t, or until EOF is
    reached (bounded) - at which point the terminal itself is abandoned
    (POP) so the resumed parser can at least reach a definite ERROR/ACCEPT
    state rather than looping.

Progress guarantee (Part 25): every iteration either discards a token
(input index strictly increases) or pops a symbol (stack strictly
shrinks) - so the loop is trivially well-founded and `max_steps` is a
pure safety bound, never a normal termination path for a real ForgeLang
program.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction.cc_arc3_grammar_model import Grammar
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable, CELL_UNIQUE
from components.compiler_construction.cc_arc4_follow_model import FollowResult
from components.compiler_construction.cc_arc5_parser_model import run_parser, ParserTrace, MAX_PARSER_STEPS
from components.compiler_construction.cc_arc6_diagnostic_model import ParserFailure, FAILURE_TERMINAL_MISMATCH

MAX_RECOVERY_STEPS = 200

EVENT_DISCARD_TOKEN = "DISCARD_TOKEN"
EVENT_POP_NONTERMINAL = "POP_NONTERMINAL"
EVENT_POP_TERMINAL = "POP_TERMINAL"
EVENT_SYNC_REACHED = "SYNC_REACHED"
EVENT_RESUME = "RESUME"

STATUS_RECOVERED = "RECOVERED"
STATUS_UNRECOVERABLE = "UNRECOVERABLE"


@dataclass(frozen=True)
class DiscardedToken:
    """Every discarded token's full provenance (Part 21/94)."""
    terminal: str
    original_index: int
    lexeme: str | None
    reason: str
    recovery_step: int


@dataclass(frozen=True)
class RecoveryEvent:
    event_index: int
    kind: str
    detail: str
    stack_after: tuple[str, ...]
    input_index_after: int


@dataclass(frozen=True)
class SynchronizationInfo:
    """The distinction Part 23 requires visible: FOLLOW is the SOURCE,
    Sync is the derived POLICY artifact."""
    nonterminal: str
    follow_set: frozenset[str]
    sync_set: frozenset[str]   # follow_set | {EOF} - the actual policy artifact


def synchronization_set(follow: FollowResult, nonterminal: str) -> SynchronizationInfo:
    fs = follow.follow_sets.get(nonterminal, frozenset())
    return SynchronizationInfo(nonterminal=nonterminal, follow_set=frozenset(fs), sync_set=frozenset(fs) | {EOF})


@dataclass(frozen=True)
class PanicRecoveryResult:
    status: str                          # RECOVERED | UNRECOVERABLE
    events: tuple[RecoveryEvent, ...]
    discarded_tokens: tuple[DiscardedToken, ...]
    resumed_stack: tuple[str, ...]
    resumed_input_index: int
    continuation: ParserTrace | None     # the REAL Arc 5 continuation trace, or None if unrecoverable


def run_panic_recovery(
    grammar: Grammar, table: PredictiveTable, follow: FollowResult,
    terminals: tuple[str, ...], tokens: tuple[Any, ...] | None,
    failure: ParserFailure, max_steps: int = MAX_RECOVERY_STEPS,
) -> PanicRecoveryResult:
    stack: list[str] = list(failure.stack_before)
    input_index = failure.input_index
    events: list[RecoveryEvent] = []
    discarded: list[DiscardedToken] = []
    event_index = 0
    status = STATUS_UNRECOVERABLE

    def _lookahead() -> str:
        return terminals[input_index] if input_index < len(terminals) else EOF

    def _discard(reason: str) -> None:
        nonlocal input_index, event_index
        term = _lookahead()
        lexeme = tokens[input_index].lexeme if tokens is not None and input_index < len(tokens) else None
        event_index += 1
        discarded.append(DiscardedToken(terminal=term, original_index=input_index, lexeme=lexeme, reason=reason, recovery_step=event_index))
        input_index += 1
        events.append(RecoveryEvent(event_index, EVENT_DISCARD_TOKEN, f"discarded {term} (index {input_index - 1}): {reason}", tuple(stack), input_index))

    def _pop(reason: str) -> None:
        nonlocal event_index
        popped = stack.pop()
        event_index += 1
        # Exact operation kind (Arc 6 Part 24): abandoning a pending
        # NONTERMINAL context is not the same operation as giving up on a
        # pending TERMINAL expectation. Neither inserts a token - the stack
        # only ever shrinks here; input is never synthesized.
        kind = EVENT_POP_NONTERMINAL if grammar.is_nonterminal(popped) else EVENT_POP_TERMINAL
        events.append(RecoveryEvent(event_index, kind, f"abandoned {popped}: {reason}", tuple(stack), input_index))

    for _ in range(max_steps):
        if not stack:
            break
        top = stack[-1]
        la = _lookahead()

        if grammar.is_nonterminal(top):
            if table.cell(top, la).status == CELL_UNIQUE:
                status = STATUS_RECOVERED
                break
            sync = synchronization_set(follow, top)
            if la in sync.sync_set:
                _pop(f"lookahead {la} is in Sync({top}) = FOLLOW({top}) ∪ {{EOF}}")
                event_index += 1
                events.append(RecoveryEvent(event_index, EVENT_SYNC_REACHED, f"{la} is a synchronization candidate for {top}", tuple(stack), input_index))
                if not stack or (grammar.is_nonterminal(stack[-1]) and table.cell(stack[-1], la).status == CELL_UNIQUE):
                    status = STATUS_RECOVERED
                    break
                continue
            if la == EOF:
                # Nothing left to discard and no synchronization found before EOF.
                break
            _discard(f"{la} is not in FIRST/Sync({top}) - no legal move exists")
            continue

        # Terminal on top (TERMINAL_MISMATCH context): discard until it matches or EOF.
        if top == la:
            status = STATUS_RECOVERED
            break
        if la == EOF:
            # Abandon the unmatchable terminal and let the loop re-inspect
            # the new top - popping down to the EOF sentinel with an EOF
            # lookahead is itself a valid resumable state (top == la ==
            # EOF triggers the branch above on the next iteration).
            _pop(f"could not find terminal {top} before EOF")
            continue
        _discard(f"expected terminal {top}, discarding non-matching {la}")

    continuation = None
    if status == STATUS_RECOVERED:
        next_step_index = (failure.last_successful_step.step_index + 1) if failure.last_successful_step else 1
        # step_index continues from the failure's own step number for a
        # coherent combined trace (recovery events use their own 1-based
        # index space, separate from parser step numbers).
        continuation = run_parser(
            grammar, table, terminals, tokens=tokens,
            initial_stack=tuple(stack), initial_input_index=input_index,
            start_step_index=failure.step_index,
        )

    return PanicRecoveryResult(
        status=status, events=tuple(events), discarded_tokens=tuple(discarded),
        resumed_stack=tuple(stack), resumed_input_index=input_index, continuation=continuation,
    )
