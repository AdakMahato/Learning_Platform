"""Compiler Construction Arc 5's SECOND operational representation of
predictive parsing: genuine recursive descent (Part 23/45 of the spec).

This is NOT the table-driven engine renamed. It uses REAL Python function
recursion (`_expand` calls itself, directly or through `_match`) as its
control-flow mechanism - the `call_stack` list below is an honest
INSTRUMENTATION MIRROR of that real call/return sequence (each entry is
pushed immediately before a live recursive call and popped immediately
after it returns), not a second copy of the data-stack engine.

Branch selection at each call still consults the SAME real Arc 4
prediction table `M[nonterminal, lookahead]` a hand-written recursive-
descent parser generated FROM that same table would use - this is exactly
the point Part 23 asks the learner to discover: table-driven and
recursive-descent are two OPERATIONAL representations of the SAME
predictive decisions, not two different parsing algorithms. What differs
is the execution mechanism (explicit data stack vs. the language's own
call stack), never the decision inputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable, CELL_UNIQUE

EVENT_CALL = "CALL"
EVENT_RETURN = "RETURN"
EVENT_EXPAND = "EXPAND"
EVENT_EPSILON = "EPSILON"
EVENT_MATCH = "MATCH"
EVENT_ACCEPT = "ACCEPT"
EVENT_ERROR = "ERROR"

STATUS_ACCEPTED = "ACCEPTED"
STATUS_BLOCKED = "BLOCKED"
STATUS_STEP_LIMIT = "STEP_LIMIT_EXCEEDED"

MAX_RD_STEPS = 500


@dataclass(frozen=True)
class RDEvent:
    event_index: int
    event: str
    nonterminal: str | None
    terminal: str | None
    lookahead: str | None
    call_stack: tuple[str, ...]   # real call-stack snapshot at this instant
    production: Production | None
    message: str


@dataclass(frozen=True)
class RecursiveDescentTrace:
    terminals: tuple[str, ...]
    events: tuple[RDEvent, ...]
    status: str
    final_index: int


class _ParseBlocked(Exception):
    pass


class _StepLimit(Exception):
    pass


def run_recursive_descent(
    grammar: Grammar, table: PredictiveTable, terminals: tuple[str, ...], start_symbol: str | None = None,
    max_steps: int = MAX_RD_STEPS,
) -> RecursiveDescentTrace:
    """A genuine top-down recursive-descent parse: `_expand(nt)` for a
    nonterminal makes a REAL Python function call for every nonterminal
    symbol in its selected production's RHS (`_expand` calling `_expand`),
    and calls `_match(t)` for every terminal symbol - true call/return
    semantics, not a simulated stack."""
    ss = start_symbol or grammar.start_symbol
    events: list[RDEvent] = []
    call_stack: list[str] = []
    counters = {"index": 0, "step": 0}

    def _lookahead() -> str:
        return terminals[counters["index"]] if counters["index"] < len(terminals) else EOF

    def _record(event: str, **kw: Any) -> None:
        counters["step"] += 1
        if counters["step"] > max_steps:
            raise _StepLimit()
        events.append(RDEvent(
            event_index=counters["step"], event=event,
            nonterminal=kw.get("nonterminal"), terminal=kw.get("terminal"),
            lookahead=kw.get("lookahead"), call_stack=tuple(call_stack),
            production=kw.get("production"), message=kw.get("message", ""),
        ))

    def _match(terminal: str) -> None:
        la = _lookahead()
        if la != terminal:
            _record(EVENT_ERROR, terminal=terminal, lookahead=la,
                     message=f"Expected terminal '{terminal}' but lookahead is '{la}'.")
            raise _ParseBlocked()
        _record(EVENT_MATCH, terminal=terminal, lookahead=la, message=f"Matched '{terminal}'.")
        counters["index"] += 1

    def _expand(nonterminal: str) -> None:
        call_stack.append(nonterminal)
        la = _lookahead()
        _record(EVENT_CALL, nonterminal=nonterminal, lookahead=la, message=f"Call {nonterminal}() with lookahead '{la}'.")
        cell = table.cell(nonterminal, la)
        if cell.status != CELL_UNIQUE:
            _record(EVENT_ERROR, nonterminal=nonterminal, lookahead=la,
                     message=f"M[{nonterminal}, {la}] is {cell.status} - no branch to take.")
            raise _ParseBlocked()
        production = cell.productions[0]
        is_eps = production.rhs == ()
        _record(EVENT_EPSILON if is_eps else EVENT_EXPAND, nonterminal=nonterminal, lookahead=la,
                production=production,
                message=(f"{nonterminal}() takes the ε-branch (returns immediately)." if is_eps else
                          f"{nonterminal}() takes the branch {production.rhs_display()}."))
        for sym in production.rhs:  # REAL RHS order - a function body calls its children left to right.
            if grammar.is_terminal(sym):
                _match(sym)
            else:
                _expand(sym)
        _record(EVENT_RETURN, nonterminal=nonterminal, message=f"{nonterminal}() returns.")
        call_stack.pop()

    status = STATUS_ACCEPTED
    try:
        _expand(ss)
        la = _lookahead()
        if la == EOF:
            _record(EVENT_ACCEPT, lookahead=la, message="Top-level call returned and lookahead is EOF - accepted.")
        else:
            _record(EVENT_ERROR, lookahead=la, message=f"Top-level call returned but lookahead is '{la}', not EOF.")
            status = STATUS_BLOCKED
    except _ParseBlocked:
        status = STATUS_BLOCKED
    except _StepLimit:
        status = STATUS_STEP_LIMIT

    return RecursiveDescentTrace(terminals=terminals, events=tuple(events), status=status, final_index=counters["index"])


# ---------------------------------------------------------------------------
# Table-driven <-> recursive-descent equivalence (Part 45) - compares
# actual production-selection and terminal-consumption SEQUENCES between
# the two independently-executing engines, never one calling the other.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EquivalenceReport:
    equivalent: bool
    issues: tuple[str, ...]
    table_driven_productions: tuple[str, ...]
    recursive_descent_productions: tuple[str, ...]
    table_driven_terminals: tuple[str, ...]
    recursive_descent_terminals: tuple[str, ...]


def compare_traces(parser_trace, rd_trace: RecursiveDescentTrace) -> EquivalenceReport:
    """`parser_trace` is a `cc_arc5_parser_model.ParserTrace`. Compares the
    production-selection sequence (EXPAND/EPSILON, in order) and the
    terminal-consumption sequence (MATCH, in order) between the two
    engines - both must independently arrive at the identical predictive
    decisions, since both consult the same table over the same input."""
    from components.compiler_construction.cc_arc5_parser_model import ACTION_EXPAND, ACTION_EPSILON, ACTION_MATCH

    td_prods = tuple(s.selected_production.rhs_display() for s in parser_trace.steps if s.action in (ACTION_EXPAND, ACTION_EPSILON))
    rd_prods = tuple(e.production.rhs_display() for e in rd_trace.events if e.event in (EVENT_EXPAND, EVENT_EPSILON))
    td_terms = tuple(s.consumed_terminal for s in parser_trace.steps if s.action == ACTION_MATCH)
    rd_terms = tuple(e.terminal for e in rd_trace.events if e.event == EVENT_MATCH)

    issues: list[str] = []
    if td_prods != rd_prods:
        issues.append(f"Production-selection sequences differ: table-driven={td_prods} vs recursive-descent={rd_prods}.")
    if td_terms != rd_terms:
        issues.append(f"Terminal-consumption sequences differ: table-driven={td_terms} vs recursive-descent={rd_terms}.")
    if parser_trace.accepted != (rd_trace.status == STATUS_ACCEPTED):
        issues.append(f"Acceptance differs: table-driven accepted={parser_trace.accepted}, recursive-descent status={rd_trace.status}.")
    return EquivalenceReport(
        equivalent=not issues, issues=tuple(issues),
        table_driven_productions=td_prods, recursive_descent_productions=rd_prods,
        table_driven_terminals=td_terms, recursive_descent_terminals=rd_terms,
    )
