"""Compiler Construction Arc 6's strategy orchestration + provenance layer
(Parts 38/43-49/54 of the spec): unifies STOP/PANIC/PHRASE/DIAGNOSTIC-
GRAMMAR into one comparable `RecoveryOutcome`, and classifies each
subsequent incident's provenance from REAL trace relationships (never a
hard-coded "secondary" label - Part 43's explicit requirement).

Each strategy run starts from an IDENTICAL fresh initial state (Part
47/91: "do not run strategy A and then feed its mutated state into
strategy B") - every `run_recovery(...)` call re-tokenizes and re-parses
`source` from scratch.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction.cc_arc5_parser_model import ParserTrace, run_parser
from components.compiler_construction.cc_arc6_diagnostic_model import (
    ParserFailure, Diagnostic, capture_failure, build_diagnostic, expected_terminals,
)
from components.compiler_construction import cc_arc6_panic_recovery_model as panic_mod
from components.compiler_construction import cc_arc6_phrase_recovery_model as phrase_mod
from components.compiler_construction import cc_arc6_error_production_model as errprod_mod

STRATEGY_STOP = "STOP"
STRATEGY_PANIC = "PANIC"
STRATEGY_PHRASE = "PHRASE"
STRATEGY_DIAGNOSTIC_GRAMMAR = "DIAGNOSTIC_GRAMMAR"
STRATEGIES = (STRATEGY_STOP, STRATEGY_PANIC, STRATEGY_PHRASE, STRATEGY_DIAGNOSTIC_GRAMMAR)

STATUS_NATIVE_ACCEPT = "NATIVE_ACCEPT"
STATUS_BLOCKED = "BLOCKED"
STATUS_RECOVERED = "RECOVERED"
STATUS_PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED"
STATUS_UNRECOVERABLE = "UNRECOVERABLE"
STATUS_ANALYSIS_COMPLETED_WITH_ERRORS = "ANALYSIS_COMPLETED_WITH_ERRORS"

PROVENANCE_PRIMARY = "PRIMARY"
PROVENANCE_RECOVERY_CONSEQUENCE = "RECOVERY_CONSEQUENCE"
PROVENANCE_INDEPENDENT_AFTER_RECOVERY = "INDEPENDENT_AFTER_RECOVERY"

MAX_INCIDENTS = 6


@dataclass(frozen=True)
class CandidateEvaluation:
    """One independently-tested phrase-level candidate (kept for EVERY
    candidate, not just the selected one, so alternatives stay inspectable)."""
    operation: str
    terminal: str | None      # inserted terminal, or deleted terminal
    result: str


@dataclass(frozen=True)
class IncidentEntry:
    index: int
    failure: ParserFailure
    diagnostic: Diagnostic
    provenance: str
    recovery_kind: str | None
    candidates: tuple[CandidateEvaluation, ...] = ()
    selected_candidate: int | None = None   # index into `candidates`; deterministic ORDER only, never a claim of uniqueness

    @property
    def viable_count(self) -> int:
        return sum(1 for c in self.candidates if c.result == phrase_mod.RESULT_VALID_CONTINUATION)


@dataclass(frozen=True)
class RecoveryOutcome:
    strategy: str
    source: str
    terminals: tuple[str, ...]
    incidents: tuple[IncidentEntry, ...]
    discarded_tokens: tuple[Any, ...]
    virtual_tokens: tuple[Any, ...]
    final_status: str
    final_trace: ParserTrace | None
    native_accepted: bool             # was the ORIGINAL input accepted with zero recovery? (Part 39's false-acceptance guard)


def phrase_mod_eval(outcome) -> CandidateEvaluation:
    c = outcome.candidate
    terminal = c.virtual_token.token_type if c.virtual_token is not None else c.deleted_terminal
    return CandidateEvaluation(operation=c.operation, terminal=terminal, result=outcome.result)


def _classify_provenance(resumed_trace: ParserTrace, next_failure: ParserFailure) -> str:
    """RECOVERY_CONSEQUENCE iff the very first step of the post-recovery
    continuation is itself the failure (zero successful steps executed
    after resuming) - INDEPENDENT_AFTER_RECOVERY otherwise (Part 43's
    "must come from actual trace relationships, never a hard-coded
    label")."""
    if not resumed_trace.steps:
        return PROVENANCE_RECOVERY_CONSEQUENCE
    return PROVENANCE_RECOVERY_CONSEQUENCE if resumed_trace.steps[0].step_index == next_failure.step_index else PROVENANCE_INDEPENDENT_AFTER_RECOVERY


def run_recovery(strategy: str, source: str) -> RecoveryOutcome:
    tokens = sm3.tokenize_syntax(source)
    terminals = sm3.terminals_of(tokens)
    grammar, table, follow = sx.GRAMMAR, sx.TABLE, sx.FOLLOW

    initial_trace = run_parser(grammar, table, terminals, tokens=tokens)
    native_accepted = initial_trace.accepted

    incidents: list[IncidentEntry] = []
    discarded: list[Any] = []
    virtual: list[Any] = []

    if initial_trace.accepted:
        return RecoveryOutcome(strategy, source, terminals, (), (), (), STATUS_NATIVE_ACCEPT, initial_trace, True)

    current_trace = initial_trace
    current_terminals = terminals
    current_tokens = tokens
    final_status = STATUS_BLOCKED

    for i in range(MAX_INCIDENTS):
        failure = capture_failure(current_trace)
        if failure is None:
            # Either ACCEPT was reached, or the loop's last action left a
            # clean state with no further failure.
            final_status = STATUS_RECOVERED if i > 0 else STATUS_NATIVE_ACCEPT
            break
        diagnostic = build_diagnostic(grammar, table, failure)
        provenance = PROVENANCE_PRIMARY if i == 0 else _classify_provenance(current_trace, failure)

        if strategy == STRATEGY_STOP:
            incidents.append(IncidentEntry(i, failure, diagnostic, provenance, None))
            final_status = STATUS_BLOCKED
            break

        if strategy == STRATEGY_PANIC:
            result = panic_mod.run_panic_recovery(grammar, table, follow, current_terminals, current_tokens, failure)
            incidents.append(IncidentEntry(i, failure, diagnostic, provenance, "PANIC"))
            discarded.extend(result.discarded_tokens)
            if result.status != panic_mod.STATUS_RECOVERED or result.continuation is None:
                final_status = STATUS_UNRECOVERABLE
                break
            current_trace = result.continuation
            final_status = STATUS_ANALYSIS_COMPLETED_WITH_ERRORS
            continue

        if strategy == STRATEGY_PHRASE:
            # Try EVERY expected terminal as an insertion candidate (bounded
            # by the real, small expected set - never just an arbitrary
            # single guess), plus one deletion candidate - and prefer
            # whichever ACTUALLY reaches VALID_CONTINUATION when tested
            # through the real parser (Part 31: never define success as
            # "looks like the right token").
            expected = sorted(expected_terminals(grammar, table, failure))
            candidates = [
                phrase_mod.insert_candidate(
                    current_terminals, current_tokens, failure.input_index, term,
                    reason=f"phrase-level: insert expected terminal {term}", origin_incident=f"phrase@{i}",
                )
                for term in expected
            ]
            candidates.append(phrase_mod.delete_candidate(current_terminals, current_tokens, min(failure.input_index, len(current_terminals) - 1)))
            # Evaluate EVERY candidate independently (no early exit), then
            # select by a documented deterministic ORDER: first VALID_CONTINUATION
            # in candidate order; failing that, the last PARTIAL_CONTINUATION
            # (else the first candidate). Ordering is a tie-break for
            # reproducibility only - when several candidates are viable, none
            # is claimed to be "the" correct repair (see IncidentEntry.viable_count).
            outcomes = [phrase_mod.test_candidate(grammar, table, cand) for cand in candidates]
            selected_idx = next((k for k, o in enumerate(outcomes) if o.result == phrase_mod.RESULT_VALID_CONTINUATION), None)
            if selected_idx is None:
                partials = [k for k, o in enumerate(outcomes) if o.result == phrase_mod.RESULT_PARTIAL_CONTINUATION]
                selected_idx = partials[-1] if partials else (0 if outcomes else None)
            best_outcome = outcomes[selected_idx] if selected_idx is not None else None
            evaluations = tuple(
                phrase_mod_eval(o) for o in outcomes
            )
            incidents.append(IncidentEntry(i, failure, diagnostic, provenance, "PHRASE", evaluations, selected_idx))
            if best_outcome is None or best_outcome.result in (phrase_mod.RESULT_STILL_BLOCKED, phrase_mod.RESULT_UNRECOVERABLE):
                final_status = STATUS_UNRECOVERABLE
                break
            if best_outcome.candidate.virtual_token is not None:
                virtual.append(best_outcome.candidate.virtual_token)
            current_trace = best_outcome.trace
            current_terminals = best_outcome.candidate.candidate_terminals
            current_tokens = best_outcome.candidate.candidate_tokens
            final_status = STATUS_RECOVERED if best_outcome.trace.accepted else STATUS_PARTIALLY_RECOVERED
            if best_outcome.trace.accepted:
                break
            continue

        if strategy == STRATEGY_DIAGNOSTIC_GRAMMAR:
            result = errprod_mod.apply_error_production(grammar, table, failure, current_terminals, current_tokens)
            incidents.append(IncidentEntry(i, failure, diagnostic, provenance, "DIAGNOSTIC_GRAMMAR"))
            if result.outcome is None or result.outcome.result not in (phrase_mod.RESULT_VALID_CONTINUATION, phrase_mod.RESULT_PARTIAL_CONTINUATION):
                final_status = STATUS_UNRECOVERABLE
                break
            if result.outcome.candidate.virtual_token is not None:
                virtual.append(result.outcome.candidate.virtual_token)
            current_trace = result.outcome.trace
            current_terminals = result.outcome.candidate.candidate_terminals
            current_tokens = result.outcome.candidate.candidate_tokens
            final_status = STATUS_RECOVERED if result.outcome.trace.accepted else STATUS_PARTIALLY_RECOVERED
            if result.outcome.trace.accepted:
                break
            continue

    else:
        final_status = STATUS_ANALYSIS_COMPLETED_WITH_ERRORS

    if current_trace.accepted and incidents:
        final_status = STATUS_ANALYSIS_COMPLETED_WITH_ERRORS

    return RecoveryOutcome(
        strategy=strategy, source=source, terminals=terminals, incidents=tuple(incidents),
        discarded_tokens=tuple(discarded), virtual_tokens=tuple(virtual),
        final_status=final_status, final_trace=current_trace, native_accepted=native_accepted,
    )


def compare_strategies(source: str) -> dict[str, RecoveryOutcome]:
    """Run all four strategies from IDENTICAL fresh state (Part 47) - never
    chaining one strategy's mutated state into another."""
    return {strategy: run_recovery(strategy, source) for strategy in STRATEGIES}
