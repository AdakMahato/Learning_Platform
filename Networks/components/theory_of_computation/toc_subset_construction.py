"""Theory of Computation - Arc 6 model layer ("Turn One Machine Into
Another": subset construction, ε-NFA -> DFA).

Deliberately reuses Arc 4's OWN epsilon/active-set semantics
(toc_nfa_model.epsilon_closure_of_set / step_active_set /
initial_active_set) rather than re-deriving a second, subtly different
epsilon engine - the spec's own core continuity claim ("Arc 4 taught that
an NFA can maintain a SET of possible current states; Arc 6 now makes that
set itself into one DFA state") is made literally true in code, not just
in prose: this module's start subset IS
`toc_nfa_model.initial_active_set(nfa)`, and every subsequent subset comes
from the exact same `step_active_set` + `epsilon_closure_of_set` calls the
Arc 4 execution engine already uses.

A subset's canonical identity is a `frozenset[str]` - never list order,
never insertion order - so "two different paths reach the same subset"
(spec 6.3.10) is a real dict/set lookup, not string comparison.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.theory_of_computation.toc_nfa_model import (
    NFA,
    epsilon_closure_of_set,
    initial_active_set,
    step_active_set,
)
from components.theory_of_computation.toc_dfa_model import DFA

EMPTY_SUBSET_LABEL = "∅"


def subset_label(subset: frozenset[str], nfa_state_order: list[str]) -> str:
    """A stable, deterministic display label for a subset - states appear
    in the NFA's own declared order, never arbitrary set-iteration order
    (spec's Trace Determinism requirement), so the same subset always
    renders identically across reruns."""
    if not subset:
        return EMPTY_SUBSET_LABEL
    ordered = [s for s in nfa_state_order if s in subset]
    return "{" + ",".join(ordered) + "}"


@dataclass(frozen=True)
class SubsetStep:
    """One (subset, symbol) transition discovery, in genuine worklist
    order - the exact sequence a learner following "freeze the frontier ->
    move -> close again -> build one DFA transition" would produce."""
    source_subset: frozenset[str]
    source_label: str
    symbol: str
    move_result: frozenset[str]          # move(S, a), BEFORE epsilon-closure
    closure_result: frozenset[str]       # epsilon_closure(move(S, a)) - the actual destination
    destination_label: str
    is_new_subset: bool                  # True the first time closure_result was ever discovered


@dataclass(frozen=True)
class SubsetConstructionResult:
    dfa: DFA
    subset_of_state: dict[str, frozenset[str]]   # DFA state name -> underlying NFA subset (provenance, spec S11)
    steps: list[SubsetStep]
    dead_state_label: str | None                 # a reachable, non-accepting subset whose every transition
                                                  # (including on every symbol) loops back to itself, if any


def build_subset_construction(nfa: NFA) -> SubsetConstructionResult:
    """The real algorithm: start = epsilon_closure({nfa.start}); for every
    reachable subset S and symbol a, T = epsilon_closure(move(S, a)); add T
    if new. Only REACHABLE subsets ever become DFA states (a worklist, not
    the full powerset) - spec 6.3.9's explicit requirement."""
    order = list(nfa.states)
    alphabet = list(nfa.alphabet)

    label_of: dict[frozenset[str], str] = {}

    def get_label(subset: frozenset[str]) -> str:
        if subset not in label_of:
            label_of[subset] = subset_label(subset, order)
        return label_of[subset]

    start_subset = frozenset(initial_active_set(nfa))
    get_label(start_subset)

    discovered: set[frozenset[str]] = {start_subset}
    worklist: list[frozenset[str]] = [start_subset]
    steps: list[SubsetStep] = []
    dfa_states: list[str] = [get_label(start_subset)]
    dfa_transitions: dict[tuple[str, str], str] = {}
    dfa_accept: set[str] = set()
    if start_subset & nfa.accept:
        dfa_accept.add(get_label(start_subset))

    while worklist:
        subset = worklist.pop(0)
        src_label = get_label(subset)
        for a in alphabet:
            moved = step_active_set(nfa, subset, a)
            moved_frozen = frozenset(moved)
            closed = frozenset(epsilon_closure_of_set(nfa, moved)) if moved else frozenset()
            is_new = closed not in discovered
            if is_new:
                discovered.add(closed)
                worklist.append(closed)
                dfa_states.append(get_label(closed))
                # A subset is accepting iff it contains AT LEAST ONE NFA
                # accepting state - never "every member must be accepting"
                # (spec 6.3.8's explicitly-targeted misconception).
                if closed & nfa.accept:
                    dfa_accept.add(get_label(closed))
            dest_label = get_label(closed)
            dfa_transitions[(src_label, a)] = dest_label
            steps.append(SubsetStep(subset, src_label, a, moved_frozen, closed, dest_label, is_new))

    dead_label = None
    for lbl in dfa_states:
        if lbl in dfa_accept:
            continue
        if alphabet and all(dfa_transitions.get((lbl, a)) == lbl for a in alphabet):
            dead_label = lbl
            break

    meanings = {
        lbl: (f"The set of NFA states {lbl} that could all be currently active." if lbl != EMPTY_SUBSET_LABEL
              else "No NFA state can possibly be active here - every branch has died.")
        for lbl in dfa_states
    }
    dfa = DFA(
        states=dfa_states,
        alphabet=alphabet,
        transitions=dfa_transitions,
        start=get_label(start_subset),
        accept=dfa_accept,
        meanings=meanings,
    )
    subset_of_state = {lbl: subset for subset, lbl in label_of.items() if lbl in dfa_states}
    return SubsetConstructionResult(dfa=dfa, subset_of_state=subset_of_state, steps=steps, dead_state_label=dead_label)
