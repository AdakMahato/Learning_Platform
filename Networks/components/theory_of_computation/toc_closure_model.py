"""Theory of Computation - Arc 8 model layer, part 2 ("Prove It Can't Be
Done": closure properties as real automaton constructions).

Every closure operation here PRODUCES a real, executable machine (a
toc_dfa_model.DFA or a toc_nfa_model.NFA) - never a symbolic claim that a
closure property "holds." Two independent construction families are used
on purpose so results can be cross-checked against each other:

    - PRODUCT construction (state pairs) for intersection/union/difference
      directly as a DFA.
    - EPSILON COMPOSITION (Thompson-style fragments, reusing the exact
      "one entry state, one exit state" interface from
      toc_thompson_model.Fragment) for union/concat/star/reversal as an
      NFA, converted back to an executable DFA via the EXISTING, already-
      tested toc_subset_construction.build_subset_construction - never a
      second subset-construction implementation.

Two languages' automata may use overlapping state names (a learner-built
A and a learner-built B can both legally have a state called "q0"), so
every construction here that combines two machines either (a) uses pair
identities (product), which cannot collide by construction, or (b)
re-allocates entirely fresh state ids for every embedded state
(_embed_dfa), a new general-purpose disjointification step - no such
utility previously existed in this codebase.

COMPLETENESS DISCIPLINE (spec: "must detect/handle DFA completeness
explicitly, never silently complement an incomplete machine"): complement
and product both REQUIRE complete input DFAs. Nothing here silently
completes a machine behind the caller's back inside complement_dfa/
product_dfa themselves - completion is always a separate, explicit,
reported step (`complete_dfa`), and the higher-level convenience
functions (`complement_with_completion`, `product_with_completion`) call
it explicitly and return a CompletionReport documenting exactly what was
added, so a learner-facing UI can show "this machine was completed before
its complement was taken."
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_nfa_model as nm
from components.theory_of_computation import toc_subset_construction as sc

ProductMode = Literal["AND", "OR", "DIFFERENCE"]

TRAP_STATE_BASE = "TRAP"


# ============================================================================
# Completion (add a dead/trap state) - genuinely new; no such utility
# previously existed anywhere in the DFA model.
# ============================================================================


@dataclass(frozen=True)
class CompletionResult:
    dfa: dm.DFA
    was_already_complete: bool
    trap_state: str | None                     # None iff was_already_complete
    added_transitions: tuple[tuple[str, str], ...]  # (state, symbol) pairs newly routed to the trap


def _fresh_state_name(base: str, taken: set[str]) -> str:
    if base not in taken:
        return base
    i = 0
    while f"{base}_{i}" in taken:
        i += 1
    return f"{base}_{i}"


def complete_dfa(dfa: dm.DFA) -> CompletionResult:
    """Adds a single non-accepting trap state and routes every previously
    undefined (state, symbol) pair to it, including the trap's own
    self-loops - the standard DFA-completion construction. Returns a
    structured report (never silently mutates `dfa`) so completion is
    always a visible, reportable step, not a hidden side effect."""
    if dm.is_complete_and_deterministic(dfa):
        return CompletionResult(dfa, True, None, ())

    trap = _fresh_state_name(TRAP_STATE_BASE, set(dfa.states))
    new_states = list(dfa.states) + [trap]
    new_transitions = dict(dfa.transitions)
    added: list[tuple[str, str]] = []
    for s in dfa.states:
        for a in dfa.alphabet:
            if (s, a) not in new_transitions:
                new_transitions[(s, a)] = trap
                added.append((s, a))
    for a in dfa.alphabet:
        new_transitions[(trap, a)] = trap
    new_meanings = dict(dfa.meanings)
    new_meanings[trap] = "Trap state: once entered, the machine can never reach acceptance again."
    completed = dm.DFA(
        states=new_states, alphabet=list(dfa.alphabet), transitions=new_transitions,
        start=dfa.start, accept=set(dfa.accept), meanings=new_meanings,
    )
    return CompletionResult(completed, False, trap, tuple(added))


# ============================================================================
# Complement
# ============================================================================


def complement_dfa(dfa: dm.DFA) -> dm.DFA:
    """Flips accepting <-> non-accepting. REQUIRES a complete DFA - raises
    ValueError rather than silently complementing an incomplete machine
    (an incomplete machine's "non-accepting" states include states that
    are actually UNDEFINED, not genuinely rejecting, so flipping them
    would silently accept strings the original machine never even
    processed)."""
    if not dm.is_complete_and_deterministic(dfa):
        raise ValueError(
            "complement_dfa requires a complete DFA (every state must have a "
            "transition on every alphabet symbol). Call complete_dfa first."
        )
    complemented_accept = set(dfa.states) - set(dfa.accept)
    return dm.DFA(
        states=list(dfa.states), alphabet=list(dfa.alphabet), transitions=dict(dfa.transitions),
        start=dfa.start, accept=complemented_accept, meanings=dict(dfa.meanings),
    )


@dataclass(frozen=True)
class ComplementWithCompletionResult:
    completion: CompletionResult
    complement: dm.DFA


def complement_with_completion(dfa: dm.DFA) -> ComplementWithCompletionResult:
    """The explicit, reportable pipeline: complete (if needed), THEN
    complement. `completion.was_already_complete` tells the caller whether
    the completion step actually changed anything."""
    completion = complete_dfa(dfa)
    complement = complement_dfa(completion.dfa)
    return ComplementWithCompletionResult(completion, complement)


# ============================================================================
# Product construction (intersection / union / difference), pair-state
# identity, only REACHABLE pairs (never the full cross product blindly).
# ============================================================================


@dataclass(frozen=True)
class ProductResult:
    dfa: dm.DFA
    mode: ProductMode
    pair_of_state: dict[str, tuple[str, str]]   # product state label -> (state in A, state in B)
    completion_a: CompletionResult
    completion_b: CompletionResult


def _pair_label(pa: str, pb: str) -> str:
    return f"({pa},{pb})"


def product_dfa(dfa_a: dm.DFA, dfa_b: dm.DFA, mode: ProductMode) -> ProductResult:
    """Builds the product machine over states reachable from
    (start_a, start_b), via BFS in a deterministic, declared order (A's
    alphabet order first for symbol iteration; discovery order for
    states) - never Python set/dict iteration order. Both inputs are
    completed first if necessary (explicitly reported via the two
    CompletionResult objects, never silently)."""
    comp_a = complete_dfa(dfa_a)
    comp_b = complete_dfa(dfa_b)
    a, b = comp_a.dfa, comp_b.dfa
    if a.alphabet != b.alphabet:
        raise ValueError(f"product_dfa requires matching alphabets, got {a.alphabet!r} vs {b.alphabet!r}")
    alphabet = list(a.alphabet)

    start_pair = (a.start, b.start)
    pair_of_state: dict[str, tuple[str, str]] = {}
    label_of: dict[tuple[str, str], str] = {}

    def get_label(pair: tuple[str, str]) -> str:
        if pair not in label_of:
            lbl = _pair_label(*pair)
            label_of[pair] = lbl
            pair_of_state[lbl] = pair
        return label_of[pair]

    start_label = get_label(start_pair)
    states = [start_label]
    transitions: dict[tuple[str, str], str] = {}
    accept: set[str] = set()

    def is_accepting(pair: tuple[str, str]) -> bool:
        sa, sb = pair
        in_a = sa in a.accept
        in_b = sb in b.accept
        if mode == "AND":
            return in_a and in_b
        if mode == "OR":
            return in_a or in_b
        if mode == "DIFFERENCE":
            return in_a and not in_b
        raise ValueError(f"unknown product mode: {mode!r}")

    if is_accepting(start_pair):
        accept.add(start_label)

    discovered = {start_pair}
    worklist = [start_pair]
    while worklist:
        pair = worklist.pop(0)
        src_label = get_label(pair)
        sa, sb = pair
        for sym in alphabet:
            next_pair = (a.transitions[(sa, sym)], b.transitions[(sb, sym)])
            if next_pair not in discovered:
                discovered.add(next_pair)
                worklist.append(next_pair)
                states.append(get_label(next_pair))
                if is_accepting(next_pair):
                    accept.add(get_label(next_pair))
            transitions[(src_label, sym)] = get_label(next_pair)

    meanings = {lbl: f"A is in {pair[0]!r}, B is in {pair[1]!r}." for lbl, pair in pair_of_state.items()}
    product = dm.DFA(states=states, alphabet=alphabet, transitions=transitions,
                      start=start_label, accept=accept, meanings=meanings)
    return ProductResult(product, mode, pair_of_state, comp_a, comp_b)


def independent_product_check(result: ProductResult, dfa_a: dm.DFA, dfa_b: dm.DFA, w: str) -> bool:
    """Cross-checks the product machine's verdict on `w` by INDEPENDENTLY
    executing the two ORIGINAL source DFAs (never by trusting the product
    path itself) - the "independent oracle" discipline this course
    requires for every equivalence/product claim."""
    ra = dm.accepts(dfa_a, w)
    rb = dm.accepts(dfa_b, w)
    ra = False if ra is None else ra
    rb = False if rb is None else rb
    if result.mode == "AND":
        expected = ra and rb
    elif result.mode == "OR":
        expected = ra or rb
    elif result.mode == "DIFFERENCE":
        expected = ra and not rb
    else:
        raise ValueError(f"unknown product mode: {result.mode!r}")
    actual = dm.accepts(result.dfa, w)
    return actual == expected


def union_dfa(dfa_a: dm.DFA, dfa_b: dm.DFA) -> ProductResult:
    return product_dfa(dfa_a, dfa_b, "OR")


def intersection_dfa(dfa_a: dm.DFA, dfa_b: dm.DFA) -> ProductResult:
    return product_dfa(dfa_a, dfa_b, "AND")


def difference_dfa(dfa_a: dm.DFA, dfa_b: dm.DFA) -> dm.DFA:
    """A - B, built EXACTLY as the theory motivates it: A intersected with
    complement(B) - two separate, already-independently-tested
    constructions composed, never a shortcut 'DIFFERENCE mode' shortcut
    alone (that mode still exists on product_dfa for cross-validation -
    see toc_arc8_model_tests.py, which checks the two paths agree)."""
    comp_b = complement_with_completion(dfa_b)
    return product_dfa(dfa_a, comp_b.complement, "AND").dfa


# ============================================================================
# Epsilon-composition (Thompson-style) for union / concat / star / reversal,
# reusing the exact Fragment("one entry, one exit") discipline from
# toc_thompson_model - but operating on ARBITRARY DFAs, not a regex AST.
# ============================================================================


@dataclass(frozen=True)
class Fragment:
    start: str
    accept: str


class _FragmentBuilder:
    """A general-purpose state-disjointification + epsilon-composition
    builder. Every embedded DFA gets entirely FRESH state ids (a
    monotonic counter, exactly like toc_thompson_model's own
    STATE_PREFIX/new_state pattern) - this is the new general-purpose
    renaming utility this module introduces, since no such utility
    existed anywhere else in the codebase before Arc 8."""

    STATE_PREFIX = "C"

    def __init__(self) -> None:
        self.states: list[str] = []
        self.alphabet: set[str] = set()
        self.transitions: dict[tuple[str, str], set[str]] = {}
        self.epsilon_transitions: dict[str, set[str]] = {}
        self._counter = 0

    def new_state(self) -> str:
        s = f"{self.STATE_PREFIX}{self._counter}"
        self._counter += 1
        self.states.append(s)
        return s

    def add_symbol(self, u: str, a: str, v: str) -> None:
        self.alphabet.add(a)
        self.transitions.setdefault((u, a), set()).add(v)

    def add_epsilon(self, u: str, v: str) -> None:
        self.epsilon_transitions.setdefault(u, set()).add(v)

    def embed_dfa(self, dfa: dm.DFA) -> Fragment:
        """Copies `dfa` into this builder under entirely fresh state ids,
        then converges every one of `dfa`'s (possibly many) accept states
        into ONE fresh exit state via epsilon edges - giving the resulting
        Fragment exactly one entry and one exit, matching Thompson's own
        invariant, regardless of how many accept states the source DFA had."""
        rename = {old: self.new_state() for old in dfa.states}
        for (u, a), v in dfa.transitions.items():
            self.add_symbol(rename[u], a, rename[v])
        entry = rename[dfa.start]
        exit_state = self.new_state()
        for old_accept in dfa.accept:
            self.add_epsilon(rename[old_accept], exit_state)
        return Fragment(entry, exit_state)

    def to_nfa(self, fragment: Fragment) -> nm.NFA:
        meanings = {s: f"Closure-construction state {s}." for s in self.states}
        return nm.NFA(
            states=list(self.states), alphabet=sorted(self.alphabet), transitions=self.transitions,
            epsilon_transitions=self.epsilon_transitions, start=fragment.start,
            accept={fragment.accept}, meanings=meanings,
        )


def union_nfa(dfa_a: dm.DFA, dfa_b: dm.DFA) -> nm.NFA:
    """L(A) ∪ L(B) via epsilon composition - independent of `union_dfa`'s
    product construction above, so the two can cross-check each other."""
    b = _FragmentBuilder()
    fa = b.embed_dfa(dfa_a)
    fb = b.embed_dfa(dfa_b)
    s, f = b.new_state(), b.new_state()
    b.add_epsilon(s, fa.start)
    b.add_epsilon(s, fb.start)
    b.add_epsilon(fa.accept, f)
    b.add_epsilon(fb.accept, f)
    return b.to_nfa(Fragment(s, f))


def concat_nfa(dfa_a: dm.DFA, dfa_b: dm.DFA) -> nm.NFA:
    """L(A)·L(B): every string in the concatenation language is some
    string of A immediately followed by some string of B."""
    b = _FragmentBuilder()
    fa = b.embed_dfa(dfa_a)
    fb = b.embed_dfa(dfa_b)
    b.add_epsilon(fa.accept, fb.start)
    return b.to_nfa(Fragment(fa.start, fb.accept))


def star_nfa(dfa: dm.DFA) -> nm.NFA:
    """L(A)* : zero or more repetitions, exactly like Thompson's own star
    construction (skip edge for zero repetitions, repeat edge for two+)."""
    b = _FragmentBuilder()
    fa = b.embed_dfa(dfa)
    s, f = b.new_state(), b.new_state()
    b.add_epsilon(s, fa.start)
    b.add_epsilon(s, f)
    b.add_epsilon(fa.accept, fa.start)
    b.add_epsilon(fa.accept, f)
    return b.to_nfa(Fragment(s, f))


def reversal_nfa(dfa: dm.DFA) -> nm.NFA:
    """L(A)^R : every transition is reversed, every OLD accept state
    becomes a new possible start (via a fresh single ε-start feeding all
    of them, since an NFA needs exactly one declared start), and the OLD
    start becomes the new (unique) accept state. Mathematically careful
    about direction: a transition (u, a, v) in A becomes (v, a, u) in the
    reversal - never merely relabeling states without flipping edges."""
    b = _FragmentBuilder()
    rename = {old: b.new_state() for old in dfa.states}
    for (u, a), v in dfa.transitions.items():
        b.add_symbol(rename[v], a, rename[u])   # edge direction genuinely flipped
    fresh_start = b.new_state()
    for old_accept in dfa.accept:
        b.add_epsilon(fresh_start, rename[old_accept])
    new_accept = rename[dfa.start]
    return b.to_nfa(Fragment(fresh_start, new_accept))


def nfa_to_dfa(nfa: nm.NFA) -> dm.DFA:
    """The one, single, already-tested route from any closure-construction
    NFA back to an executable DFA - never a second subset-construction
    implementation."""
    return sc.build_subset_construction(nfa).dfa
