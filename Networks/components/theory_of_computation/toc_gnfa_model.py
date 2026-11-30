"""Theory of Computation - Arc 6 model layer ("Turn One Machine Into
Another": GNFA construction and state elimination, DFA -> regex).

Edge labels are genuine toc_regex_model AST nodes (Literal/Epsilon/
EmptyLanguage/Union/Concat/Star) - never raw string concatenation and
never Python's `re` or `eval()`. Reusing Arc 5's own AST means the
generated regex can be rendered with `toc_regex_model.to_text()` (already
precedence-aware and already minimal-parens) and tested with
`toc_regex_model.matches()` (the same Brzozowski-derivative semantics
every other regex stage in this course already trusts) - so "the final
regex" is never a second, parallel notion of what a regex means.

State elimination formula (derived visually first in the mission, stated
here exactly): eliminating state k turns every surviving pair (i, j) into

    combined(i, j) = direct(i, j) | incoming(i, k) . loop(k)* . outgoing(k, j)

where direct(i, j) is unioned with (never overwritten by - spec 6.5.7) the
new path through k, and loop(k)* is the star of k's own self-loop label
(spec 6.5.6 - "repeated visits to K"). The i == j case is not special-cased
away: eliminating k can introduce a genuinely NEW self-loop at some other
surviving state i (a path i -> k -> ... -> i), which must be unioned into
i's own existing self-loop label exactly like any other pair.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.theory_of_computation import toc_regex_model as r

GNFA_START = "GSTART"
GNFA_FINAL = "GFINAL"


# --- Safe algebraic simplification (spec 15 - only PROVEN-valid identities) -


def _is_empty(node: r.Node) -> bool:
    return isinstance(node, r.EmptyLanguage)


def _is_epsilon(node: r.Node) -> bool:
    return isinstance(node, r.Epsilon)


def _concat(a: r.Node, b: r.Node) -> r.Node:
    """∅R = ∅, R∅ = ∅, εR = R, Rε = R - applied here, at the one place a
    new Concat is ever constructed by this module, so no simplification
    can be silently skipped for some call site and not another."""
    if _is_empty(a) or _is_empty(b):
        return r.EmptyLanguage()
    if _is_epsilon(a):
        return b
    if _is_epsilon(b):
        return a
    return r.Concat(a, b)


def simplify(node: r.Node) -> r.Node:
    """Bottom-up simplification using ONLY mathematically valid identities:
    ∅|R=R, R|∅=R, εR=R, Rε=R, ∅R=∅, R∅=∅, ∅*=ε, (R*)*=R*. Never reorders or
    deduplicates union branches (spec 15's explicit warning against
    untested reordering transformations) - the only thing this function
    ever changes is removing genuinely provable no-ops."""
    if isinstance(node, r.Union):
        left = simplify(node.left)
        right = simplify(node.right)
        if _is_empty(left):
            return right
        if _is_empty(right):
            return left
        return r.Union(left, right)
    if isinstance(node, r.Concat):
        return _concat(simplify(node.left), simplify(node.right))
    if isinstance(node, r.Star):
        inner = simplify(node.inner)
        if _is_empty(inner):
            return r.Epsilon()
        if isinstance(inner, r.Star):
            return inner
        return r.Star(inner)
    return node


def _union_of_literals(symbols: list[str]) -> r.Node:
    if not symbols:
        return r.EmptyLanguage()
    node: r.Node = r.Literal(symbols[0])
    for sym in symbols[1:]:
        node = r.Union(node, r.Literal(sym))
    return node


# --- GNFA representation ---------------------------------------------------


@dataclass
class GNFA:
    """`states` always lists GNFA_START first and GNFA_FINAL last; every
    other entry is an original DFA state name. `labels` maps an ordered
    pair (i, j) to its regex-AST label; a pair with NO entry means ∅ (spec
    6.5.3's "∅ for absent path labels"), never a sentinel string."""
    states: list[str]
    start: str
    final: str
    labels: dict[tuple[str, str], r.Node] = field(default_factory=dict)

    def label(self, i: str, j: str) -> r.Node:
        return self.labels.get((i, j), r.EmptyLanguage())


def dfa_to_gnfa(dfa) -> GNFA:
    """Normalize a (reachable, deterministic) DFA into GNFA form (spec
    6.5.3): one new start state with a single ε-edge into the old start,
    one new final state reached by a single ε-edge from EVERY accepting
    state, and every ordered pair of original states carries exactly one
    regex label - the union of every symbol that directly transitions
    between them, or ∅ if none does."""
    states = [GNFA_START] + list(dfa.states) + [GNFA_FINAL]
    labels: dict[tuple[str, str], r.Node] = {}
    if dfa.start is not None:
        labels[(GNFA_START, dfa.start)] = r.Epsilon()
    for acc in dfa.accept:
        labels[(acc, GNFA_FINAL)] = r.Epsilon()

    pair_symbols: dict[tuple[str, str], list[str]] = {}
    for (s, a), dest in dfa.transitions.items():
        pair_symbols.setdefault((s, dest), []).append(a)
    for (s, dest), syms in pair_symbols.items():
        labels[(s, dest)] = _union_of_literals(sorted(syms))

    return GNFA(states=states, start=GNFA_START, final=GNFA_FINAL, labels=labels)


# --- Elimination -----------------------------------------------------------


@dataclass(frozen=True)
class EliminationStep:
    eliminated: str
    loop_label: r.Node                                  # R_kk, before starring
    incoming: dict[str, r.Node]                          # i -> R_ik  (i != k)
    outgoing: dict[str, r.Node]                          # j -> R_kj  (j != k)
    updated_pairs: dict[tuple[str, str], tuple[r.Node, r.Node, r.Node]]
    # (i, j) -> (direct_before_elimination, path_via_k, combined_after_simplify)


def eliminate_state(g: GNFA, k: str) -> tuple[GNFA, EliminationStep]:
    """Eliminate exactly one state `k` (never GNFA_START or GNFA_FINAL).
    Every surviving ordered pair (i, j) - including i == j, which is how a
    brand-new self-loop at i gets created - is recombined as
    direct(i,j) | incoming(i,k).loop(k)*.outgoing(k,j), with the existing
    direct path UNIONED IN, never overwritten (spec 6.5.7)."""
    remaining = [s for s in g.states if s != k]
    loop_label = g.label(k, k)
    loop_star = simplify(r.Star(loop_label))

    incoming = {i: g.label(i, k) for i in remaining if i != g.final and not _is_empty(g.label(i, k))}
    outgoing = {j: g.label(k, j) for j in remaining if j != g.start and not _is_empty(g.label(k, j))}

    new_labels = {(i, j): v for (i, j), v in g.labels.items() if i != k and j != k}
    updated_pairs: dict[tuple[str, str], tuple[r.Node, r.Node, r.Node]] = {}

    for i, r_ik in incoming.items():
        for j, r_kj in outgoing.items():
            direct = g.label(i, j)
            via = simplify(_concat(_concat(r_ik, loop_star), r_kj))
            combined = simplify(direct) if _is_empty(via) else (via if _is_empty(direct) else r.Union(direct, via))
            combined = simplify(combined)
            new_labels[(i, j)] = combined
            updated_pairs[(i, j)] = (direct, via, combined)

    g2 = GNFA(states=remaining, start=g.start, final=g.final, labels=new_labels)
    step = EliminationStep(eliminated=k, loop_label=loop_label, incoming=incoming, outgoing=outgoing,
                            updated_pairs=updated_pairs)
    return g2, step


@dataclass(frozen=True)
class EliminationResult:
    order: list[str]
    steps: list[EliminationStep]
    final_regex: r.Node
    gnfas: list[GNFA]     # gnfas[0] is the normalized GNFA before any elimination; gnfas[-1] has only start/final


def eliminate_all(g: GNFA, order: list[str]) -> EliminationResult:
    """Eliminate every state in `order` (which must be exactly `g.states`
    minus GNFA_START/GNFA_FINAL - spec 6.5.9's elimination-order concept
    only makes sense over that fixed set). Different valid orders are
    expected to produce syntactically different (but semantically
    equivalent) final expressions - this function does not attempt to
    pick a "canonical" order, because no such thing exists (spec's own
    explicit misconception target)."""
    steps: list[EliminationStep] = []
    gnfas = [g]
    current = g
    for k in order:
        current, step = eliminate_state(current, k)
        steps.append(step)
        gnfas.append(current)
    final_label = current.label(current.start, current.final)
    return EliminationResult(order=list(order), steps=steps, final_regex=simplify(final_label), gnfas=gnfas)
