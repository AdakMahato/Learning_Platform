"""Theory of Computation - Arc 6 model layer ("Turn One Machine Into
Another": Thompson construction, regex -> ε-NFA).

Pure Python, built directly over Arc 5's real regex AST
(toc_regex_model.Literal/Epsilon/EmptyLanguage/Union/Concat/Star) - never a
second, string-hacked "construction" that only handles the lesson's own
examples. The output is a genuine toc_nfa_model.NFA (the exact same Arc 4
execution engine every NFA/epsilon-NFA in this course already uses), so
Thompson's result is never run through an incompatible second semantics
engine: `toc_nfa_model.accepts(thompson(node).nfa, w)` and
`toc_regex_model.matches(node, w)` are two INDEPENDENT ways to answer "does
w match this regex", which is exactly the oracle-testing discipline the
Arc 6 spec requires (never assert both sides with the same function).

Core invariant taught alongside this module: every Thompson fragment has
exactly ONE entry state and ONE exit state (`Fragment.start`/`.accept`) -
fragments compose only because that interface never varies, regardless of
which regex operator produced them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.theory_of_computation import toc_regex_model as r
from components.theory_of_computation.toc_nfa_model import NFA

STATE_PREFIX = "T"


@dataclass(frozen=True)
class Fragment:
    """A Thompson fragment's public interface - exactly one entry state and
    exactly one exit state, regardless of how many internal states/edges
    the fragment contains. Every construction rule below only ever touches
    a child fragment through these two names, never its internals - this
    is *why* fragments compose (spec 6.2.2)."""
    start: str
    accept: str


@dataclass(frozen=True)
class ThompsonStep:
    """One node of the AST processed into one local fragment - in genuine
    post-order construction sequence (children strictly before the parent
    that combines them), so a UI can play back "select AST node -> local
    fragment -> connecting edges -> new interface" (spec 6.2.11) exactly as
    the algorithm actually ran, not a fabricated narration."""
    path: tuple[int, ...]          # matches regex_tree_graph.ast_to_tree's own path convention
    node_kind: str                 # "literal" | "epsilon" | "empty" | "union" | "concat" | "star"
    node_text: str                 # to_text() of the subtree this step just finished building
    new_states: list[str]          # states this step introduced (children's states are NOT repeated)
    new_edges: list[tuple[str, str | None, str]]   # (from, symbol_or_None_for_epsilon, to)
    fragment_start: str
    fragment_accept: str


@dataclass(frozen=True)
class ThompsonResult:
    nfa: NFA
    fragment: Fragment
    steps: list[ThompsonStep]       # post-order: every step's children already appear earlier in this list


class _Builder:
    def __init__(self) -> None:
        self.states: list[str] = []
        self.alphabet: set[str] = set()
        self.transitions: dict[tuple[str, str], set[str]] = {}
        self.epsilon_transitions: dict[str, set[str]] = {}
        self.steps: list[ThompsonStep] = []
        self._counter = 0

    def new_state(self) -> str:
        s = f"{STATE_PREFIX}{self._counter}"
        self._counter += 1
        self.states.append(s)
        return s

    def add_symbol(self, u: str, a: str, v: str) -> None:
        self.alphabet.add(a)
        self.transitions.setdefault((u, a), set()).add(v)

    def add_epsilon(self, u: str, v: str) -> None:
        self.epsilon_transitions.setdefault(u, set()).add(v)

    def build(self, node: r.Node, path: tuple[int, ...]) -> Fragment:
        if isinstance(node, r.Literal):
            return self._build_literal(node, path)
        if isinstance(node, r.Epsilon):
            return self._build_epsilon(node, path)
        if isinstance(node, r.EmptyLanguage):
            return self._build_empty(node, path)
        if isinstance(node, r.Concat):
            return self._build_concat(node, path)
        if isinstance(node, r.Union):
            return self._build_union(node, path)
        if isinstance(node, r.Star):
            return self._build_star(node, path)
        raise TypeError(f"unknown regex AST node: {node!r}")

    def _build_literal(self, node: r.Literal, path: tuple[int, ...]) -> Fragment:
        s, f = self.new_state(), self.new_state()
        self.add_symbol(s, node.symbol, f)
        self.steps.append(ThompsonStep(path, "literal", r.to_text(node), [s, f], [(s, node.symbol, f)], s, f))
        return Fragment(s, f)

    def _build_epsilon(self, node: r.Epsilon, path: tuple[int, ...]) -> Fragment:
        s, f = self.new_state(), self.new_state()
        self.add_epsilon(s, f)
        self.steps.append(ThompsonStep(path, "epsilon", r.to_text(node), [s, f], [(s, None, f)], s, f))
        return Fragment(s, f)

    def _build_empty(self, node: r.EmptyLanguage, path: tuple[int, ...]) -> Fragment:
        # No edge at all between s and f: the accept state is genuinely
        # unreachable from the entry state, so this fragment - alone -
        # accepts NOTHING, not even the empty string. This is the concrete,
        # executable contrast with the epsilon fragment above (spec 6.2.5).
        s, f = self.new_state(), self.new_state()
        self.steps.append(ThompsonStep(path, "empty", r.to_text(node), [s, f], [], s, f))
        return Fragment(s, f)

    def _build_concat(self, node: r.Concat, path: tuple[int, ...]) -> Fragment:
        a = self.build(node.left, path + (0,))
        b = self.build(node.right, path + (1,))
        self.add_epsilon(a.accept, b.start)
        frag = Fragment(a.start, b.accept)
        self.steps.append(ThompsonStep(
            path, "concat", r.to_text(node), [], [(a.accept, None, b.start)], frag.start, frag.accept,
        ))
        return frag

    def _build_union(self, node: r.Union, path: tuple[int, ...]) -> Fragment:
        a = self.build(node.left, path + (0,))
        b = self.build(node.right, path + (1,))
        s, f = self.new_state(), self.new_state()
        self.add_epsilon(s, a.start)
        self.add_epsilon(s, b.start)
        self.add_epsilon(a.accept, f)
        self.add_epsilon(b.accept, f)
        self.steps.append(ThompsonStep(
            path, "union", r.to_text(node), [s, f],
            [(s, None, a.start), (s, None, b.start), (a.accept, None, f), (b.accept, None, f)],
            s, f,
        ))
        return Fragment(s, f)

    def _build_star(self, node: r.Star, path: tuple[int, ...]) -> Fragment:
        inner = self.build(node.inner, path + (0,))
        s, f = self.new_state(), self.new_state()
        self.add_epsilon(s, inner.start)   # enter and take at least one repetition
        self.add_epsilon(s, f)             # OR skip straight through: zero repetitions
        self.add_epsilon(inner.accept, inner.start)  # repeat
        self.add_epsilon(inner.accept, f)            # stop after this repetition
        self.steps.append(ThompsonStep(
            path, "star", r.to_text(node), [s, f],
            [(s, None, inner.start), (s, None, f), (inner.accept, None, inner.start), (inner.accept, None, f)],
            s, f,
        ))
        return Fragment(s, f)


def thompson(node: r.Node) -> ThompsonResult:
    """Recursively construct a genuine Thompson ε-NFA for `node`. Fresh
    state IDs are allocated safely (a monotonic counter, never reused
    across a single construction), and the resulting `NFA` is a real
    `toc_nfa_model.NFA` - directly executable by the exact same Arc 4
    active-set engine every other NFA in this course uses."""
    builder = _Builder()
    root_fragment = builder.build(node, ())
    meanings = {s: f"Thompson-construction state {s}." for s in builder.states}
    nfa = NFA(
        states=list(builder.states),
        alphabet=sorted(builder.alphabet),
        transitions=builder.transitions,
        epsilon_transitions=builder.epsilon_transitions,
        start=root_fragment.start,
        accept={root_fragment.accept},
        meanings=meanings,
    )
    return ThompsonResult(nfa=nfa, fragment=root_fragment, steps=builder.steps)


# --- Deliberately broken constructions, for the Thompson Debugger (6.2.12) -
#
# Each takes an already-correct ThompsonResult and returns a NEW, structurally
# broken NFA plus a short label naming the defect - used only by the UI's
# debugger stage, never by the construction engine itself.


def break_missing_epsilon(result: ThompsonResult) -> NFA:
    """Remove one epsilon edge out of the fragment's own start state (if
    any) - simulates "missing ε edge" (spec 6.2.12)."""
    from dataclasses import replace
    eps = {k: set(v) for k, v in result.nfa.epsilon_transitions.items()}
    start = result.fragment.start
    if eps.get(start):
        removed = sorted(eps[start])[0]
        eps[start] = eps[start] - {removed}
        if not eps[start]:
            del eps[start]
    return replace(result.nfa, epsilon_transitions=eps)


def break_disconnected_union_branch(result: ThompsonResult, union_start_state: str, branch_start: str) -> NFA:
    """Disconnect one union branch's epsilon entry - simulates "union branch
    disconnected" (spec 6.2.12)."""
    from dataclasses import replace
    eps = {k: set(v) for k, v in result.nfa.epsilon_transitions.items()}
    if union_start_state in eps:
        eps[union_start_state] = eps[union_start_state] - {branch_start}
    return replace(result.nfa, epsilon_transitions=eps)


def break_star_cannot_repeat(result: ThompsonResult, inner_accept_state: str, inner_start_state: str) -> NFA:
    """Remove the star's own "repeat" epsilon edge (inner.accept ->
    inner.start, NOT star.accept -> anything) - the resulting machine can
    still match zero or exactly one repetition, but never two or more
    (spec 6.2.12)."""
    from dataclasses import replace
    eps = {k: set(v) for k, v in result.nfa.epsilon_transitions.items()}
    if inner_accept_state in eps:
        eps[inner_accept_state] = eps[inner_accept_state] - {inner_start_state}
    return replace(result.nfa, epsilon_transitions=eps)


def break_star_cannot_skip(result: ThompsonResult, star_start_state: str, star_accept_state: str) -> NFA:
    """Remove the star's own "skip" epsilon edge (s -> f) - the resulting
    machine can no longer match zero repetitions (spec 6.2.12)."""
    from dataclasses import replace
    eps = {k: set(v) for k, v in result.nfa.epsilon_transitions.items()}
    if star_start_state in eps:
        eps[star_start_state] = eps[star_start_state] - {star_accept_state}
    return replace(result.nfa, epsilon_transitions=eps)
