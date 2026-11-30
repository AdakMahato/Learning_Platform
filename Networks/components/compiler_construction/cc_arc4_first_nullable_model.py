"""Compiler Construction Arc 4's nullable + FIRST engine.

Both are computed by REAL fixed-point iteration (Part 63: "do not fake
fixed-point computation") over the actual `Grammar` object (Part 64: model
independent of Streamlit - nothing here touches st.session_state), and both
expose a deterministic, learner-inspectable trace of every iteration/step
rather than only a final answer (Part 11: "do not show only the final set").
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production


# ---------------------------------------------------------------------------
# Nullable
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NullableIteration:
    """One full pass over every production during nullable fixed-point
    iteration (Part 8/63/24)."""
    iteration: int
    newly_added: tuple[str, ...]      # nonterminals that became nullable THIS pass
    reasons: tuple[tuple[str, str], ...]  # (nonterminal, "A -> ..." production that justified it)
    nullable_so_far: tuple[str, ...]


@dataclass(frozen=True)
class NullableResult:
    nullable: frozenset[str]
    iterations: tuple[NullableIteration, ...]

    def is_nullable(self, symbol: str) -> bool:
        return symbol in self.nullable


def compute_nullable(grammar: Grammar) -> NullableResult:
    """Real least-fixed-point computation: a nonterminal A is nullable iff
    some production A -> ε exists, or some production A -> X1...Xn exists
    where every Xi is itself nullable (Part 8's dependency chain - A is
    nullable only THROUGH a chain, never by convention)."""
    nullable: set[str] = set()
    iterations: list[NullableIteration] = []
    iteration_num = 0
    changed = True
    while changed:
        changed = False
        iteration_num += 1
        newly_added: list[str] = []
        reasons: list[tuple[str, str]] = []
        for p in grammar.productions:
            if p.lhs in nullable:
                continue
            if all(sym in nullable for sym in p.rhs):
                nullable.add(p.lhs)
                newly_added.append(p.lhs)
                reasons.append((p.lhs, f"{p.lhs} -> {p.rhs_display()}"))
                changed = True
        iterations.append(NullableIteration(
            iteration=iteration_num,
            newly_added=tuple(newly_added),
            reasons=tuple(reasons),
            nullable_so_far=tuple(sorted(nullable)),
        ))
        if iteration_num > len(grammar.nonterminals) + 2:
            # Safety bound (Part 62): a correct fixed point over a finite
            # grammar converges in at most |nonterminals| passes. Exceeding
            # that means something is structurally wrong (should be
            # unreachable for any grammar accepted by validate_grammar).
            break
    return NullableResult(nullable=frozenset(nullable), iterations=tuple(iterations))


# ---------------------------------------------------------------------------
# FIRST
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SequenceStep:
    """One symbol examined while computing FIRST of a sequence (Part 11's
    worked-example format: "add FIRST(B)-{ε}", "B is nullable, therefore
    inspect C", ...)."""
    symbol: str
    is_terminal: bool
    first_of_symbol: frozenset[str]   # FIRST(symbol) as already known (terminal: {symbol})
    contributed: frozenset[str]       # FIRST(symbol) - {ε}, what this step adds
    symbol_nullable: bool
    stopped_here: bool                # True if the scan stops at this symbol (non-nullable)


@dataclass(frozen=True)
class SequenceFirstResult:
    first: frozenset[str]             # includes EPSILON iff the whole sequence is nullable
    steps: tuple[SequenceStep, ...]


def first_of_sequence(
    seq: tuple[str, ...],
    grammar: Grammar,
    first_sets: dict[str, frozenset[str]],
    nullable: NullableResult,
) -> SequenceFirstResult:
    """FIRST of a symbol sequence (Part 11's algorithm, made fully
    inspectable): walk left to right, add each symbol's non-ε FIRST
    contribution, and only continue past a symbol if it is nullable."""
    if not seq:
        return SequenceFirstResult(first=frozenset({EPSILON}), steps=())
    steps: list[SequenceStep] = []
    result: set[str] = set()
    for sym in seq:
        is_term = grammar.is_terminal(sym)
        sym_first = frozenset({sym}) if is_term else first_sets.get(sym, frozenset())
        contributed = sym_first - {EPSILON}
        sym_nullable = (EPSILON in sym_first) if not is_term else False
        stop_here = not sym_nullable
        steps.append(SequenceStep(
            symbol=sym, is_terminal=is_term, first_of_symbol=sym_first,
            contributed=contributed, symbol_nullable=sym_nullable, stopped_here=stop_here,
        ))
        result |= contributed
        if stop_here:
            break
    else:
        # Every symbol in the sequence was nullable - the whole sequence
        # can disappear.
        result.add(EPSILON)
    return SequenceFirstResult(first=frozenset(result), steps=tuple(steps))


@dataclass(frozen=True)
class FirstIteration:
    iteration: int
    changed_nonterminals: tuple[str, ...]
    first_sets_so_far: dict[str, frozenset[str]]


@dataclass(frozen=True)
class FirstResult:
    first_sets: dict[str, frozenset[str]]           # nonterminals only
    contributions: dict[Production, SequenceFirstResult]  # per-production FIRST(rhs) trace
    iterations: tuple[FirstIteration, ...]

    def first_of(self, symbol: str, grammar: Grammar) -> frozenset[str]:
        if grammar.is_terminal(symbol):
            return frozenset({symbol})
        return self.first_sets.get(symbol, frozenset())


def compute_first_sets(grammar: Grammar, nullable: NullableResult) -> FirstResult:
    """Real fixed-point computation of FIRST for every nonterminal (Part
    63). Terminals are handled directly by `first_of_sequence`/`first_of`
    (FIRST(t) = {t}, Part 4.2.1) and are never stored in this dict."""
    first_sets: dict[str, set[str]] = {nt: set() for nt in grammar.nonterminals}
    iterations: list[FirstIteration] = []
    iteration_num = 0
    changed = True
    while changed:
        changed = False
        iteration_num += 1
        changed_this_pass: list[str] = []
        frozen_view = {nt: frozenset(s) for nt, s in first_sets.items()}
        for p in grammar.productions:
            seq_result = first_of_sequence(p.rhs, grammar, frozen_view, nullable)
            before = first_sets[p.lhs]
            after = before | seq_result.first
            if after != before:
                first_sets[p.lhs] = after
                changed_this_pass.append(p.lhs)
                changed = True
        iterations.append(FirstIteration(
            iteration=iteration_num,
            changed_nonterminals=tuple(sorted(set(changed_this_pass))),
            first_sets_so_far={nt: frozenset(s) for nt, s in first_sets.items()},
        ))
        if iteration_num > len(grammar.nonterminals) + len(grammar.productions) + 2:
            break
    final_first = {nt: frozenset(s) for nt, s in first_sets.items()}
    contributions: dict[Production, SequenceFirstResult] = {}
    for p in grammar.productions:
        contributions[p] = first_of_sequence(p.rhs, grammar, final_first, nullable)
    return FirstResult(first_sets=final_first, contributions=contributions, iterations=tuple(iterations))
