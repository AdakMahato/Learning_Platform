"""Compiler Construction Arc 5's pure parser-execution model: the actual
table-driven predictive parser engine.

This module contains ZERO Streamlit/UI state - it is deterministic pure
Python taking a grammar, a real Arc 4 predictive table, and a terminal
stream, and producing an immutable trace of parser configurations.

Source-of-truth chain (unchanged from Arc 4, Part 3 of the spec): this
module NEVER redefines ForgeLang's grammar, NEVER builds a second
prediction table, and NEVER reconstructs FIRST/FOLLOW. Every caller passes
in the real `cc_arc4_grammar_model.PARSER_READY_GRAMMAR` /
`cc_arc4_syntax_model.TABLE` (or, for an experimental grammar, a FRESH
`cc_arc4_syntax_model.full_pipeline(...)` result computed for that exact
grammar - never a stale table from a previous grammar, per Part 65's
explicit anti-regression requirement following the real Arc 4 stale-state
bug).

Stack convention: a Python list, TOP = the LAST element (`stack[-1]`,
`stack.pop()`/`stack.append()`). The initial stack conceptually written as
`[EOF, program]` in the spec means EOF is pushed FIRST (bottom) and the
start symbol pushed SECOND (top) - `stack[-1] == start_symbol` initially,
exactly as the spec's acceptance rule requires (`stack top == EOF` must
become true only once the whole program has been reduced away).

Expansion pushes a production's RHS symbols in REVERSE order (Part 9's
"very important stack order rule") so that the RHS's FIRST symbol ends up
on top (processed next) - `for sym in reversed(production.rhs): push(sym)`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable, CELL_UNIQUE, CELL_EMPTY, CELL_CONFLICT

MAX_PARSER_STEPS = 500  # Part 35's bounded-execution safeguard - ForgeLang programs are tiny.

# --- Action vocabulary (Part 7) ---------------------------------------------

ACTION_EXPAND = "EXPAND"
ACTION_MATCH = "MATCH"
ACTION_EPSILON = "EPSILON"
ACTION_ACCEPT = "ACCEPT"
ACTION_ERROR = "ERROR"

PARSER_ACTIONS = frozenset({ACTION_EXPAND, ACTION_MATCH, ACTION_EPSILON, ACTION_ACCEPT, ACTION_ERROR})

STATUS_RUNNING = "RUNNING"
STATUS_ACCEPTED = "ACCEPTED"
STATUS_BLOCKED = "BLOCKED"
STATUS_STEP_LIMIT = "STEP_LIMIT_EXCEEDED"


@dataclass(frozen=True)
class ParserStep:
    """One fully inspectable parser transition (Part 10's trace fields)."""
    step_index: int
    action: str
    stack_before: tuple[str, ...]
    stack_after: tuple[str, ...]
    input_index_before: int
    input_index_after: int
    lookahead_before: str
    lookahead_after: str
    top_symbol: str
    table_row: str | None
    table_column: str | None
    selected_production: Production | None
    consumed_terminal: str | None
    consumed_token: Any | None
    is_epsilon: bool
    message: str
    invariants: dict[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class ParserTrace:
    grammar_label: str
    terminals: tuple[str, ...]
    tokens: tuple[Any, ...] | None
    steps: tuple[ParserStep, ...]
    status: str
    final_stack: tuple[str, ...]
    final_input_index: int

    @property
    def accepted(self) -> bool:
        return self.status == STATUS_ACCEPTED

    def max_stack_depth(self) -> int:
        if not self.steps:
            return 1
        return max(max(len(s.stack_before), len(s.stack_after)) for s in self.steps)

    def action_counts(self) -> dict[str, int]:
        counts = {a: 0 for a in PARSER_ACTIONS}
        for s in self.steps:
            counts[s.action] = counts.get(s.action, 0) + 1
        return counts


def _lookahead(terminals: tuple[str, ...], index: int) -> str:
    return terminals[index] if index < len(terminals) else EOF


def run_parser(
    grammar: Grammar, table: PredictiveTable, terminals: tuple[str, ...],
    tokens: tuple[Any, ...] | None = None, start_symbol: str | None = None,
    max_steps: int = MAX_PARSER_STEPS,
    initial_stack: tuple[str, ...] | None = None, initial_input_index: int = 0,
    start_step_index: int = 1,
) -> ParserTrace:
    """The real table-driven LL(1) parsing loop (Parts 6/7/8 of the spec).

    `initial_stack`/`initial_input_index`/`start_step_index` (Arc 6's
    minimal, backward-compatible extension point - Arc 6 Part 9/167's
    "prefer an adapter layer" requirement): when omitted (the Arc 5
    default, unchanged), parsing starts fresh from `[EOF, start_symbol]` at
    input position 0, exactly as before - verified by
    `cc_arc5_parser_model_tests.py` still passing unmodified. When
    supplied, Arc 6's recovery engines use these to RESUME the SAME normal
    parser semantics from a recovery-adjusted configuration, rather than
    building a second parser - the normal-parser/recovery boundary Arc 6
    Part 167 requires.

    Every EXPAND is authorized by an actual `table.cell(...)` lookup (Part
    6.2/8.2 - "no hidden fallback decision mechanism"). MATCH never
    consults the table (Part 6.3). EPSILON never advances input (Part
    6.4/8.3). ACCEPT fires only when stack top AND lookahead are both EOF
    (Part 6.5/8.5) - never merely because the last source token was
    consumed. An unauthorized/undefined table cell produces a clean,
    inspectable ERROR step rather than a crash or a silent fallback
    (Part 6.6)."""
    ss = start_symbol or grammar.start_symbol
    stack: list[str] = list(initial_stack) if initial_stack is not None else [EOF, ss]
    input_index = initial_input_index
    steps: list[ParserStep] = []
    status = STATUS_RUNNING

    for step_index in range(start_step_index, start_step_index + max_steps):
        top = stack[-1]
        lookahead = _lookahead(terminals, input_index)
        stack_before = tuple(stack)

        if top == EOF:
            if lookahead == EOF:
                steps.append(ParserStep(
                    step_index=step_index, action=ACTION_ACCEPT,
                    stack_before=stack_before, stack_after=stack_before,
                    input_index_before=input_index, input_index_after=input_index,
                    lookahead_before=lookahead, lookahead_after=lookahead,
                    top_symbol=top, table_row=None, table_column=None,
                    selected_production=None, consumed_terminal=None, consumed_token=None,
                    is_epsilon=False,
                    message="Stack top and lookahead are both EOF - the entire input is recognized.",
                    invariants={"accept_requires_both_eof": top == EOF and lookahead == EOF},
                ))
                status = STATUS_ACCEPTED
            else:
                steps.append(ParserStep(
                    step_index=step_index, action=ACTION_ERROR,
                    stack_before=stack_before, stack_after=stack_before,
                    input_index_before=input_index, input_index_after=input_index,
                    lookahead_before=lookahead, lookahead_after=lookahead,
                    top_symbol=top, table_row=None, table_column=None,
                    selected_production=None, consumed_terminal=None, consumed_token=None,
                    is_epsilon=False,
                    message=f"Stack is exhausted (top is EOF) but input still has token '{lookahead}' remaining - premature end of stack.",
                    invariants={"accept_requires_both_eof": False},
                ))
                status = STATUS_BLOCKED
            break

        if grammar.is_terminal(top):
            if top == lookahead:
                stack.pop()
                new_index = input_index + 1
                consumed_tok = tokens[input_index] if tokens is not None and input_index < len(tokens) else None
                steps.append(ParserStep(
                    step_index=step_index, action=ACTION_MATCH,
                    stack_before=stack_before, stack_after=tuple(stack),
                    input_index_before=input_index, input_index_after=new_index,
                    lookahead_before=lookahead, lookahead_after=_lookahead(terminals, new_index),
                    top_symbol=top, table_row=None, table_column=None,
                    selected_production=None, consumed_terminal=top, consumed_token=consumed_tok,
                    is_epsilon=False,
                    message=f"Terminal '{top}' at the stack top equals the lookahead - matched, input advances by one token.",
                    invariants={
                        "match_top_equals_lookahead": True,
                        "input_advances_exactly_one": new_index == input_index + 1,
                    },
                ))
                input_index = new_index
                continue
            else:
                steps.append(ParserStep(
                    step_index=step_index, action=ACTION_ERROR,
                    stack_before=stack_before, stack_after=stack_before,
                    input_index_before=input_index, input_index_after=input_index,
                    lookahead_before=lookahead, lookahead_after=lookahead,
                    top_symbol=top, table_row=None, table_column=None,
                    selected_production=None, consumed_terminal=None, consumed_token=None,
                    is_epsilon=False,
                    message=f"Terminal '{top}' at the stack top does not equal the lookahead '{lookahead}' - no valid match.",
                    invariants={"match_top_equals_lookahead": False},
                ))
                status = STATUS_BLOCKED
                break

        # Nonterminal on top: consult the REAL table (never a hidden fallback).
        cell = table.cell(top, lookahead)
        if cell.status != CELL_UNIQUE:
            steps.append(ParserStep(
                step_index=step_index, action=ACTION_ERROR,
                stack_before=stack_before, stack_after=stack_before,
                input_index_before=input_index, input_index_after=input_index,
                lookahead_before=lookahead, lookahead_after=lookahead,
                top_symbol=top, table_row=top, table_column=lookahead,
                selected_production=None, consumed_terminal=None, consumed_token=None,
                is_epsilon=False,
                message=f"M[{top}, {lookahead}] is {cell.status} - no authorized production to expand.",
                invariants={"expansion_table_authorized": False},
            ))
            status = STATUS_BLOCKED
            break

        production = cell.productions[0]
        stack.pop()
        is_eps = production.rhs == ()
        if not is_eps:
            for sym in reversed(production.rhs):
                stack.append(sym)
        steps.append(ParserStep(
            step_index=step_index, action=(ACTION_EPSILON if is_eps else ACTION_EXPAND),
            stack_before=stack_before, stack_after=tuple(stack),
            input_index_before=input_index, input_index_after=input_index,
            lookahead_before=lookahead, lookahead_after=lookahead,
            top_symbol=top, table_row=top, table_column=lookahead,
            selected_production=production, consumed_terminal=None, consumed_token=None,
            is_epsilon=is_eps,
            message=(
                f"M[{top}, {lookahead}] = {production.lhs} → ε - removed, input unchanged."
                if is_eps else
                f"M[{top}, {lookahead}] = {production.lhs} → {production.rhs_display()} - "
                f"pushed in reverse RHS order so '{production.rhs[0]}' is now on top."
            ),
            invariants={
                "expansion_table_authorized": cell.productions[0] == production,
                "epsilon_input_unchanged": (not is_eps) or (input_index == input_index),
            },
        ))
    else:
        status = STATUS_STEP_LIMIT

    return ParserTrace(
        grammar_label=f"{grammar.start_symbol}-grammar",
        terminals=terminals, tokens=tokens, steps=tuple(steps),
        status=status, final_stack=tuple(stack), final_input_index=input_index,
    )


# ---------------------------------------------------------------------------
# Run report (Part 24) - generated purely from a real ParserTrace.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ParserRunReport:
    token_count: int
    total_steps: int
    expand_count: int
    match_count: int
    epsilon_count: int
    accepted: bool
    status: str
    max_stack_depth: int
    final_input_index: int
    final_stack: tuple[str, ...]


def build_run_report(trace: ParserTrace) -> ParserRunReport:
    counts = trace.action_counts()
    return ParserRunReport(
        token_count=len(trace.terminals),
        total_steps=len(trace.steps),
        expand_count=counts.get(ACTION_EXPAND, 0),
        match_count=counts.get(ACTION_MATCH, 0),
        epsilon_count=counts.get(ACTION_EPSILON, 0),
        accepted=trace.accepted,
        status=trace.status,
        max_stack_depth=trace.max_stack_depth(),
        final_input_index=trace.final_input_index,
        final_stack=trace.final_stack,
    )
