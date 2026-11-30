"""Compiler Construction Arc 4's prediction engine: PREDICT sets, the
predictive parsing table, conflict detection, and one-token production
prediction (Parts 18/19/52/53).

This module explicitly stops at PREDICTION - it never consumes a token
stream, never maintains a stack, and never drives a loop over an entire
program (Part 2/3's non-negotiable boundary). `decision_trace_for_source`
re-explains an existing, already-computed Arc 3 derivation (built by
`cc_arc3_derivation_model.bounded_derive`, which is leftmost - Arc 3's own
oracle/fixture engine) through the lens of prediction-set evidence; it does
not implement a new parsing algorithm.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production
from components.compiler_construction.cc_arc3_derivation_model import bounded_derive
from components.compiler_construction.cc_arc4_grammar_model import EOF, table_columns
from components.compiler_construction.cc_arc4_first_nullable_model import (
    NullableResult, FirstResult, first_of_sequence,
)
from components.compiler_construction.cc_arc4_follow_model import FollowResult


# ---------------------------------------------------------------------------
# PREDICT sets (Part 18)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PredictionEvidence:
    """Full symbol-by-symbol justification for PREDICT(A -> alpha) (Part
    52's "must be computationally generated" requirement)."""
    production: Production
    first_of_rhs: frozenset[str]        # FIRST(alpha), may include EPSILON
    epsilon_in_first: bool
    follow_of_lhs: frozenset[str]       # FOLLOW(A) - only meaningfully used if epsilon_in_first
    prediction_set: frozenset[str]


def compute_prediction_sets(
    grammar: Grammar, first: FirstResult, nullable: NullableResult, follow: FollowResult,
) -> dict[Production, PredictionEvidence]:
    """PREDICT(A -> alpha):
      - if epsilon not in FIRST(alpha): PREDICT = FIRST(alpha)
      - if epsilon in FIRST(alpha):     PREDICT = (FIRST(alpha) - {epsilon}) | FOLLOW(A)
    (Part 18's exact formula, computed - never hand-typed per production.)"""
    evidence: dict[Production, PredictionEvidence] = {}
    for p in grammar.productions:
        seq = first_of_sequence(p.rhs, grammar, first.first_sets, nullable)
        eps_in = EPSILON in seq.first
        lhs_follow = follow.follow_sets.get(p.lhs, frozenset())
        if eps_in:
            pred = (seq.first - {EPSILON}) | lhs_follow
        else:
            pred = seq.first
        evidence[p] = PredictionEvidence(
            production=p, first_of_rhs=seq.first, epsilon_in_first=eps_in,
            follow_of_lhs=lhs_follow, prediction_set=frozenset(pred),
        )
    return evidence


# ---------------------------------------------------------------------------
# Predictive table (Parts 19/29/52/53)
# ---------------------------------------------------------------------------

CELL_EMPTY = "EMPTY"
CELL_UNIQUE = "UNIQUE"
CELL_CONFLICT = "CONFLICT"


@dataclass(frozen=True)
class TableCell:
    nonterminal: str
    lookahead: str
    productions: tuple[Production, ...]
    status: str  # EMPTY | UNIQUE | CONFLICT


@dataclass(frozen=True)
class PredictiveTable:
    cells: dict[tuple[str, str], TableCell]
    rows: tuple[str, ...]
    columns: tuple[str, ...]

    def cell(self, nonterminal: str, lookahead: str) -> TableCell:
        key = (nonterminal, lookahead)
        if key in self.cells:
            return self.cells[key]
        return TableCell(nonterminal=nonterminal, lookahead=lookahead, productions=(), status=CELL_EMPTY)

    def conflicts(self) -> tuple[TableCell, ...]:
        return tuple(c for c in self.cells.values() if c.status == CELL_CONFLICT)


def build_predictive_table(
    grammar: Grammar, prediction_evidence: dict[Production, PredictionEvidence],
) -> PredictiveTable:
    """Build M[nonterminal, lookahead] -> {productions} for every
    nonterminal/terminal (+EOF) pair, then classify each cell as EMPTY (no
    production predicts this pair), UNIQUE (exactly one), or CONFLICT (more
    than one) - Part 53's exact status vocabulary. Never a bare "has
    overlap" boolean."""
    columns = tuple(sorted(table_columns(grammar)))
    rows = tuple(sorted(grammar.nonterminals))
    raw: dict[tuple[str, str], list[Production]] = {}
    for p, ev in prediction_evidence.items():
        for token in ev.prediction_set:
            raw.setdefault((p.lhs, token), []).append(p)
    cells: dict[tuple[str, str], TableCell] = {}
    for nt in rows:
        for col in columns:
            entries = tuple(raw.get((nt, col), ()))
            if len(entries) == 0:
                status = CELL_EMPTY
            elif len(entries) == 1:
                status = CELL_UNIQUE
            else:
                status = CELL_CONFLICT
            cells[(nt, col)] = TableCell(nonterminal=nt, lookahead=col, productions=entries, status=status)
    return PredictiveTable(cells=cells, rows=rows, columns=columns)


@dataclass(frozen=True)
class LL1Report:
    grammar_label: str
    conflict_cells: tuple[TableCell, ...]
    is_ll1_for_this_grammar: bool


def ll1_readiness_report(grammar_label: str, table: PredictiveTable) -> LL1Report:
    """Part 54: report only what the algorithm actually established for
    THIS finite grammar/table - never a claim about "all future programs"."""
    conflicts = table.conflicts()
    return LL1Report(grammar_label=grammar_label, conflict_cells=conflicts, is_ll1_for_this_grammar=len(conflicts) == 0)


# ---------------------------------------------------------------------------
# One-token production prediction (Parts 20/30) - NOT a parser.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PredictionOutcome:
    nonterminal: str
    lookahead: str
    candidates: tuple[Production, ...]      # every production for `nonterminal`
    prediction_sets: dict[Production, frozenset[str]]
    status: str                              # EMPTY | UNIQUE | CONFLICT
    predicted: Production | None             # set iff status == UNIQUE


def predict_production(
    table: PredictiveTable, grammar: Grammar,
    prediction_evidence: dict[Production, PredictionEvidence], nonterminal: str, lookahead: str,
) -> PredictionOutcome:
    """The single local decision Arc 4 is allowed to make: given ONE
    nonterminal and ONE lookahead token, which production (if any, if
    unique) does the table predict? This performs no token consumption and
    maintains no state across calls (Part 3's explicit boundary)."""
    cell = table.cell(nonterminal, lookahead)
    candidates = grammar.productions_for(nonterminal)
    pred_sets = {p: prediction_evidence[p].prediction_set for p in candidates}
    predicted = cell.productions[0] if cell.status == CELL_UNIQUE else None
    return PredictionOutcome(
        nonterminal=nonterminal, lookahead=lookahead, candidates=candidates,
        prediction_sets=pred_sets, status=cell.status, predicted=predicted,
    )


# ---------------------------------------------------------------------------
# Prediction decision trace (Part 30/4.7.6-4.7.7) - re-explains an EXISTING
# Arc 3 leftmost derivation through prediction-set evidence. Does not
# implement a new parsing algorithm and does not manage a parser stack.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DecisionStep:
    step_number: int
    current_nonterminal: str
    lookahead: str
    candidates: tuple[Production, ...]
    prediction_sets: dict[Production, frozenset[str]]
    selected: Production


@dataclass(frozen=True)
class DecisionTrace:
    target_terminals: tuple[str, ...]
    steps: tuple[DecisionStep, ...]
    reached_target: bool


def decision_trace_for_target(
    grammar: Grammar, target_terminals: tuple[str, ...],
    prediction_evidence: dict[Production, PredictionEvidence],
    start_symbol: str | None = None, max_steps: int = 80,
) -> DecisionTrace:
    """Build a step-by-step "current nonterminal + lookahead -> selected
    production" trace for `target_terminals`, by replaying Arc 3's own
    leftmost bounded-derivation oracle and annotating each of ITS steps
    with prediction-set evidence (Part 30's exact trace format). Because
    `bounded_derive` is leftmost, every symbol to the left of the expansion
    position is already a matched terminal, so the lookahead at that step
    is exactly `target_terminals[position]` (or EOF once the whole target
    has been matched)."""
    ss = start_symbol or grammar.start_symbol
    derivation = bounded_derive(grammar, target_terminals, start_symbol=ss, max_steps=max_steps)
    if derivation is None:
        return DecisionTrace(target_terminals=target_terminals, steps=(), reached_target=False)
    steps: list[DecisionStep] = []
    for i, s in enumerate(derivation.steps):
        nonterminal = s.form_before[s.position]
        lookahead = target_terminals[s.position] if s.position < len(target_terminals) else EOF
        candidates = grammar.productions_for(nonterminal)
        pred_sets = {p: prediction_evidence[p].prediction_set for p in candidates}
        steps.append(DecisionStep(
            step_number=i + 1, current_nonterminal=nonterminal, lookahead=lookahead,
            candidates=candidates, prediction_sets=pred_sets, selected=s.production,
        ))
    return DecisionTrace(target_terminals=target_terminals, steps=tuple(steps), reached_target=True)
