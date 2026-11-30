"""Theory of Computation - Arc 3 model layer ("Build the Checker": DFAs).

Pure Python: a genuine formal DFA object (states, alphabet, transition map,
start state, accepting states) with structured validation (determinism,
completeness), execution/trace, and acceptance - independent of Arc 1/2's
rule-based language evaluator, but every reference machine below is
cross-checked against it (see toc_dfa_model_tests.py) so a DFA's verdict
is never assumed correct just because it "looks right."

DESIGN NOTE (deliberate spec deviation, documented): the Arc 3
specification's Construction Example 4 ("ends in 1 and contains an even
number of 0s") and its Final Capstone Language ("contains an even number
of 0s and ends in 1") describe the IDENTICAL language. Teaching the
capstone on a language the learner just watched fully constructed step by
step would make it not a capstone at all - no genuine transfer, matching
against a memorized example. The smallest-possible fix that preserves
every other requirement (same combined-memory technique, same difficulty
class, minimal scaffolding, genuine construction) is to flip the specific
symbol/parity/ending: the capstone language here is "an odd number of 1s,
ending in 0" - structurally the same kind of problem (parity x ending
combination), with different concrete values, so the technique transfers
but the answer does not.

A learner-built machine in the construction workbench is very often
INCOMPLETE or nondeterministic mid-construction - that is not an error
condition, it is the normal, expected state while building. validate()
therefore returns a list of structured diagnostics rather than raising,
and step()/run_trace() can represent "the machine has no defined move
here" explicitly (a real, teachable situation - see Arc 3 spec S10 on
completeness) rather than crashing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ValidationIssue:
    kind: str  # see _ISSUE_MESSAGES keys
    detail: dict[str, Any]
    message: str


@dataclass
class DFA:
    """A DFA - possibly incomplete/nondeterministic mid-construction.

    `states` is an ORDERED list (not a set) so formal q-labels and graph
    layout are deterministic across reruns. `transitions` maps
    (state, symbol) -> destination for however much of the machine has
    been defined so far; a missing key means "no transition defined yet,"
    never an implicit reject.
    """
    states: list[str] = field(default_factory=list)
    alphabet: list[str] = field(default_factory=list)
    transitions: dict[tuple[str, str], str] = field(default_factory=dict)
    start: str | None = None
    accept: set[str] = field(default_factory=set)
    meanings: dict[str, str] = field(default_factory=dict)

    def formal_label(self, state: str) -> str:
        """q0, q1, ... assigned purely by position in `states` - a short
        name, never the source of a state's meaning (spec S8/S15)."""
        return f"q{self.states.index(state)}"

    def transition_defined(self, state: str, symbol: str) -> bool:
        return (state, symbol) in self.transitions

    def coverage_matrix(self) -> dict[str, dict[str, bool]]:
        """state -> symbol -> whether a transition is defined - the data
        behind the completeness/coverage-matrix teaching visual."""
        return {s: {a: self.transition_defined(s, a) for a in self.alphabet} for s in self.states}


def validate(dfa: DFA) -> list[ValidationIssue]:
    """Structured diagnostics, never an exception - a partially-built
    machine is a normal state for the construction workbench, not a bug.
    """
    issues: list[ValidationIssue] = []
    state_set = set(dfa.states)

    if dfa.start is None:
        issues.append(ValidationIssue("missing_start", {}, "No start state has been chosen yet."))
    elif dfa.start not in state_set:
        issues.append(ValidationIssue("invalid_start", {"start": dfa.start},
                                       f"Start state '{dfa.start}' is not one of the machine's states."))

    for acc in sorted(dfa.accept):
        if acc not in state_set:
            issues.append(ValidationIssue("invalid_accept_ref", {"state": acc},
                                           f"Accepting state '{acc}' is not one of the machine's states."))

    for s in dfa.states:
        if not dfa.meanings.get(s, "").strip():
            issues.append(ValidationIssue("missing_meaning", {"state": s},
                                           f"State '{s}' has no semantic meaning recorded yet."))

    for s in dfa.states:
        for a in dfa.alphabet:
            if (s, a) not in dfa.transitions:
                issues.append(ValidationIssue(
                    "missing_transition", {"state": s, "symbol": a},
                    f"No destination defined for state '{s}' on symbol '{a}'.",
                ))

    for (s, a), dest in dfa.transitions.items():
        if s not in state_set:
            issues.append(ValidationIssue("unknown_source", {"state": s, "symbol": a},
                                           f"Transition from unknown state '{s}'."))
        if a not in dfa.alphabet:
            issues.append(ValidationIssue("symbol_outside_alphabet", {"state": s, "symbol": a},
                                           f"'{a}' is not in this machine's alphabet."))
        if dest not in state_set:
            issues.append(ValidationIssue("unknown_destination", {"state": s, "symbol": a, "destination": dest},
                                           f"Transition {s}+{a} points to unknown state '{dest}'."))

    return issues


def is_complete_and_deterministic(dfa: DFA) -> bool:
    """True iff `dfa` has exactly one destination for every (state, symbol)
    pair - a Python dict already enforces "at most one" by construction
    (a second write to the same key overwrites, it cannot coexist as a
    conflict), so the only remaining thing to check is "at least one" for
    every pair, i.e. no missing_transition/invalid-reference issues."""
    return not any(i.kind in (
        "missing_start", "invalid_start", "invalid_accept_ref", "missing_transition",
        "unknown_source", "symbol_outside_alphabet", "unknown_destination",
    ) for i in validate(dfa))


def step(dfa: DFA, state: str, symbol: str) -> str | None:
    """The next state, or None if this (state, symbol) pair has no
    defined transition yet - an explicit, inspectable "undefined," never
    a silent reject and never a crash."""
    return dfa.transitions.get((state, symbol))


def run_trace(dfa: DFA, w: str) -> list[dict[str, Any]]:
    """One entry per step (plus a synthetic step 0 for the start state),
    exactly like toc_memory_model.MemoryMachine.run_trace. Stops early
    (further entries omitted) the first time a transition is undefined -
    the trace itself is the evidence of where the machine broke down."""
    trace: list[dict[str, Any]] = [{"position": 0, "symbol": None, "prev_state": None, "next_state": dfa.start, "defined": True}]
    if dfa.start is None:
        return trace
    s = dfa.start
    for i, ch in enumerate(w, start=1):
        nxt = step(dfa, s, ch)
        if nxt is None:
            trace.append({"position": i, "symbol": ch, "prev_state": s, "next_state": None, "defined": False})
            return trace
        trace.append({"position": i, "symbol": ch, "prev_state": s, "next_state": nxt, "defined": True})
        s = nxt
    return trace


def accepts(dfa: DFA, w: str) -> bool | None:
    """True/False, or None if the machine has no defined path for `w`
    (an incomplete machine) - never silently treated as reject."""
    trace = run_trace(dfa, w)
    last = trace[-1]
    if not last["defined"]:
        return None
    return last["next_state"] in dfa.accept


# --- Reference machines -----------------------------------------------
#
# Each is independently cross-checked (toc_dfa_model_tests.py) against
# the corresponding toc_model.Rule/toc_memory_model.MemoryMachine for
# every string up to a bounded length - never assumed correct.

DFA_EVEN_ONES = DFA(
    states=["EVEN", "ODD"],
    alphabet=["0", "1"],
    transitions={
        ("EVEN", "0"): "EVEN", ("EVEN", "1"): "ODD",
        ("ODD", "0"): "ODD", ("ODD", "1"): "EVEN",
    },
    start="EVEN",
    accept={"EVEN"},
    meanings={
        "EVEN": "An even number of 1s have been seen so far.",
        "ODD": "An odd number of 1s have been seen so far.",
    },
)

DFA_ENDS_IN_B = DFA(
    states=["START", "LAST_A", "LAST_B"],
    alphabet=["a", "b"],
    transitions={
        ("START", "a"): "LAST_A", ("START", "b"): "LAST_B",
        ("LAST_A", "a"): "LAST_A", ("LAST_A", "b"): "LAST_B",
        ("LAST_B", "a"): "LAST_A", ("LAST_B", "b"): "LAST_B",
    },
    start="START",
    accept={"LAST_B"},
    meanings={
        "START": "No symbols have been read yet.",
        "LAST_A": "At least one symbol has been read, and the most recent one was a.",
        "LAST_B": "At least one symbol has been read, and the most recent one was b.",
    },
)

DFA_EXACTLY_TWO_A = DFA(
    states=["ZERO", "ONE", "TWO", "MORE_THAN_TWO"],
    alphabet=["a", "b"],
    transitions={
        ("ZERO", "a"): "ONE", ("ZERO", "b"): "ZERO",
        ("ONE", "a"): "TWO", ("ONE", "b"): "ONE",
        ("TWO", "a"): "MORE_THAN_TWO", ("TWO", "b"): "TWO",
        ("MORE_THAN_TWO", "a"): "MORE_THAN_TWO", ("MORE_THAN_TWO", "b"): "MORE_THAN_TWO",
    },
    start="ZERO",
    accept={"TWO"},
    meanings={
        "ZERO": "Zero a's have been seen so far.",
        "ONE": "Exactly one a has been seen so far.",
        "TWO": "Exactly two a's have been seen so far.",
        "MORE_THAN_TWO": "More than two a's have been seen so far - no future input can undo this.",
    },
)

# Construction Example 4: "ends in 1 and contains an even number of 0s."
DFA_COMBINED_EVEN0_END1 = DFA(
    states=["START", "EVEN_LAST0", "EVEN_LAST1", "ODD_LAST0", "ODD_LAST1"],
    alphabet=["0", "1"],
    transitions={
        ("START", "0"): "ODD_LAST0", ("START", "1"): "EVEN_LAST1",
        ("EVEN_LAST0", "0"): "ODD_LAST0", ("EVEN_LAST0", "1"): "EVEN_LAST1",
        ("EVEN_LAST1", "0"): "ODD_LAST0", ("EVEN_LAST1", "1"): "EVEN_LAST1",
        ("ODD_LAST0", "0"): "EVEN_LAST0", ("ODD_LAST0", "1"): "ODD_LAST1",
        ("ODD_LAST1", "0"): "EVEN_LAST0", ("ODD_LAST1", "1"): "ODD_LAST1",
    },
    start="START",
    accept={"EVEN_LAST1"},
    meanings={
        "START": "No symbols have been read yet (ε has no 'last symbol').",
        "EVEN_LAST0": "An even number of 0s have been seen; the most recent symbol was 0.",
        "EVEN_LAST1": "An even number of 0s have been seen; the most recent symbol was 1.",
        "ODD_LAST0": "An odd number of 0s have been seen; the most recent symbol was 0.",
        "ODD_LAST1": "An odd number of 0s have been seen; the most recent symbol was 1.",
    },
)

# Capstone (deliberately distinct from the example above - see module
# docstring): "an odd number of 1s, ending in 0."
DFA_CAPSTONE = DFA(
    states=["START", "EVEN_LAST0", "EVEN_LAST1", "ODD_LAST0", "ODD_LAST1"],
    alphabet=["0", "1"],
    transitions={
        ("START", "0"): "EVEN_LAST0", ("START", "1"): "ODD_LAST1",
        ("EVEN_LAST0", "0"): "EVEN_LAST0", ("EVEN_LAST0", "1"): "ODD_LAST1",
        ("EVEN_LAST1", "0"): "EVEN_LAST0", ("EVEN_LAST1", "1"): "ODD_LAST1",
        ("ODD_LAST0", "0"): "ODD_LAST0", ("ODD_LAST0", "1"): "EVEN_LAST1",
        ("ODD_LAST1", "0"): "ODD_LAST0", ("ODD_LAST1", "1"): "EVEN_LAST1",
    },
    start="START",
    accept={"ODD_LAST0"},
    meanings={
        "START": "No symbols have been read yet (ε has no 'last symbol').",
        "EVEN_LAST0": "An even number of 1s have been seen; the most recent symbol was 0.",
        "EVEN_LAST1": "An even number of 1s have been seen; the most recent symbol was 1.",
        "ODD_LAST0": "An odd number of 1s have been seen; the most recent symbol was 0.",
        "ODD_LAST1": "An odd number of 1s have been seen; the most recent symbol was 1.",
    },
)

# A dead-state contrast case for TOC-3.2 (spec S13's "at most two a's"):
# same underlying state/transition structure as DFA_EXACTLY_TWO_A, but a
# different accept set (ZERO/ONE/TWO all satisfy "at most two"), showing
# that dead-state status depends on the language, not the state shape.
DFA_AT_MOST_TWO_A = DFA(
    states=list(DFA_EXACTLY_TWO_A.states),
    alphabet=list(DFA_EXACTLY_TWO_A.alphabet),
    transitions=dict(DFA_EXACTLY_TWO_A.transitions),
    start=DFA_EXACTLY_TWO_A.start,
    accept={"ZERO", "ONE", "TWO"},
    meanings=dict(DFA_EXACTLY_TWO_A.meanings),
)

ALL_REFERENCE_DFAS: dict[str, DFA] = {
    "case_a": DFA_EVEN_ONES,
    "ends_in_b": DFA_ENDS_IN_B,
    "case_c": DFA_EXACTLY_TWO_A,
    "at_most_two_a": DFA_AT_MOST_TWO_A,
    "combined_even0_end1": DFA_COMBINED_EVEN0_END1,
    "capstone": DFA_CAPSTONE,
}

# --- Ground-truth language predicates (independent of any DFA object) ----
#
# Plain closed-form Python, never calling accepts()/run_trace() - used to
# BEHAVIORALLY validate a LEARNER-BUILT machine (whose state names the
# learner chose themselves, so structural name-matching against a
# reference DFA is meaningless) and, in tests, to independently cross-
# check every reference DFA above. One definition, reused both places, so
# the two can never silently drift apart.
INDEPENDENT_PREDICATES: dict[str, Any] = {
    "case_a": lambda w: w.count("1") % 2 == 0,
    "ends_in_b": lambda w: w.endswith("b"),
    "case_c": lambda w: w.count("a") == 2,
    "at_most_two_a": lambda w: w.count("a") <= 2,
    "combined_even0_end1": lambda w: w.count("0") % 2 == 0 and w.endswith("1"),
    "capstone": lambda w: w.count("1") % 2 == 1 and w.endswith("0"),
}

LANGUAGE_DESCRIPTIONS: dict[str, str] = {
    "case_a": "binary strings containing an even number of 1s",
    "ends_in_b": "strings over {a,b} ending in b",
    "case_c": "strings over {a,b} containing exactly two a's",
    "at_most_two_a": "strings over {a,b} containing at most two a's",
    "combined_even0_end1": "binary strings that end in 1 and contain an even number of 0s",
    "capstone": "binary strings that contain an odd number of 1s and end in 0",
}
