"""Theory of Computation - Arc 4 model layer ("What If There Are Multiple
Possibilities?": NFA and epsilon-NFA).

Pure Python, independent of the Arc 3 DFA model (toc_dfa_model.py) - the two
share no code because their semantics genuinely differ, not because of
duplication for its own sake: a DFA's `transitions` maps (state, symbol) to
ONE destination and must be complete; an NFA's `transitions` maps
(state, symbol) to a SET of destinations (zero is legal - see
`is_valid_structure`, which deliberately has no "missing_transition"
concept at all, unlike toc_dfa_model.validate). Epsilon-moves live in a
completely separate `epsilon_transitions` mapping (state -> set of
destinations), never mixed into `transitions` under a special "epsilon
symbol" value, so "did this step consume input" is always structurally
obvious from which mapping produced it - never something to infer.

Every reference machine below is independently cross-checked against a
plain-Python predicate that never calls this module's own execution logic
(see toc_nfa_model_tests.py) - the same "avoid circular testing" discipline
Arc 3 established.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

EPSILON = "ε"


@dataclass(frozen=True)
class ValidationIssue:
    kind: str
    detail: dict[str, Any]
    message: str


@dataclass
class NFA:
    """An NFA (or epsilon-NFA, if `epsilon_transitions` is non-empty) -
    possibly structurally incomplete mid-construction, exactly like Arc 3's
    DFA. Unlike a DFA, an NFA with ZERO destinations for some (state,
    symbol) pair is not incomplete - it is a normal, legal machine (that
    branch simply has no continuation and disappears at execution time)."""

    states: list[str] = field(default_factory=list)
    alphabet: list[str] = field(default_factory=list)
    transitions: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    epsilon_transitions: dict[str, set[str]] = field(default_factory=dict)
    start: str | None = None
    accept: set[str] = field(default_factory=set)
    meanings: dict[str, str] = field(default_factory=dict)

    def formal_label(self, state: str) -> str:
        """q0, q1, ... assigned purely by position in `states` - never
        meaning-bearing, exactly matching the Arc 3 convention."""
        return f"q{self.states.index(state)}"

    def destinations(self, state: str, symbol: str) -> set[str]:
        return set(self.transitions.get((state, symbol), set()))

    def epsilon_destinations(self, state: str) -> set[str]:
        return set(self.epsilon_transitions.get(state, set()))

    def has_epsilon_transitions(self) -> bool:
        return any(self.epsilon_transitions.values())


# --- Structural validation ---------------------------------------------
#
# Deliberately NOT a copy of toc_dfa_model.validate: there is no
# "missing_transition" issue kind here at all, because zero destinations
# is legal for an NFA. Only genuinely broken references are issues.


def validate(nfa: NFA) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    state_set = set(nfa.states)

    if nfa.start is None:
        issues.append(ValidationIssue("missing_start", {}, "No start state has been chosen yet."))
    elif nfa.start not in state_set:
        issues.append(ValidationIssue("invalid_start", {"start": nfa.start},
                                       f"Start state '{nfa.start}' is not one of the machine's states."))

    for acc in sorted(nfa.accept):
        if acc not in state_set:
            issues.append(ValidationIssue("invalid_accept_ref", {"state": acc},
                                           f"Accepting state '{acc}' is not one of the machine's states."))

    for s in nfa.states:
        if not nfa.meanings.get(s, "").strip():
            issues.append(ValidationIssue("missing_meaning", {"state": s},
                                           f"State '{s}' has no semantic meaning recorded yet."))

    for (s, a), dests in nfa.transitions.items():
        if s not in state_set:
            issues.append(ValidationIssue("unknown_source", {"state": s, "symbol": a},
                                           f"Transition from unknown state '{s}'."))
        if a not in nfa.alphabet:
            issues.append(ValidationIssue("symbol_outside_alphabet", {"state": s, "symbol": a},
                                           f"'{a}' is not in this machine's alphabet."))
        for dest in dests:
            if dest not in state_set:
                issues.append(ValidationIssue(
                    "unknown_destination", {"state": s, "symbol": a, "destination": dest},
                    f"Transition {s}+{a} points to unknown state '{dest}'.",
                ))

    for s, dests in nfa.epsilon_transitions.items():
        if s not in state_set:
            issues.append(ValidationIssue("unknown_epsilon_source", {"state": s},
                                           f"ε-transition from unknown state '{s}'."))
        for dest in dests:
            if dest not in state_set:
                issues.append(ValidationIssue("unknown_epsilon_destination", {"state": s, "destination": dest},
                                               f"ε-transition {s}→ points to unknown state '{dest}'."))

    return issues


def is_valid_structure(nfa: NFA) -> bool:
    """True iff every reference in the machine resolves to a real state and
    a start state is chosen - the NFA analogue of Arc 3's
    is_complete_and_deterministic, but NEVER checks for "every state/symbol
    pair has a destination," because that requirement does not exist for
    an NFA (spec S39: zero, one, or several destinations are all legal)."""
    return not any(i.kind in (
        "missing_start", "invalid_start", "invalid_accept_ref",
        "unknown_source", "symbol_outside_alphabet", "unknown_destination",
        "unknown_epsilon_source", "unknown_epsilon_destination",
    ) for i in validate(nfa))


# --- Epsilon-closure -----------------------------------------------------


def epsilon_closure(nfa: NFA, state: str) -> set[str]:
    """All states reachable from `state` using zero or more ε-transitions,
    INCLUDING `state` itself (zero moves is allowed) - cycle-safe via an
    explicit visited set, never recursion-until-it-blows-up."""
    return epsilon_closure_of_set(nfa, {state})


def epsilon_closure_of_set(nfa: NFA, states: set[str]) -> set[str]:
    """ε-closure of an entire set at once: the union of each member's own
    closure. Implemented as one shared BFS (not "closure of each state
    then union") so a cycle spanning multiple starting states is still
    only ever visited once."""
    closure = set(states)
    frontier = list(states)
    while frontier:
        s = frontier.pop()
        for dest in nfa.epsilon_destinations(s):
            if dest not in closure:
                closure.add(dest)
                frontier.append(dest)
    return closure


# --- Active-set execution --------------------------------------------------


def step_active_set(nfa: NFA, active: set[str], symbol: str) -> set[str]:
    """One symbol-consuming step: the union of every active state's
    destinations on `symbol` - true set union, so two branches landing on
    the same state merge into one occurrence, never a duplicate (spec
    S80). Does NOT apply ε-closure - callers control that separately
    (spec's own closure -> consume -> closure cycle, taught as distinct
    operations before being combined)."""
    result: set[str] = set()
    for s in active:
        result |= nfa.destinations(s, symbol)
    return result


def initial_active_set(nfa: NFA) -> set[str]:
    """{start}'s ε-closure - for a plain NFA with no ε-transitions at all,
    this closure is trivially just {start}, so this same function is
    correct for both NFA and ε-NFA without a mode flag."""
    if nfa.start is None:
        return set()
    return epsilon_closure(nfa, nfa.start)


def run_trace(nfa: NFA, w: str) -> list[dict[str, Any]]:
    """One entry per input symbol (plus a synthetic step 0 for ε-closure of
    the start state). Each entry records the active set BEFORE consuming
    the symbol, the set immediately after consuming it but BEFORE
    ε-closure (spec S10's "input position advanced" moment), and the set
    AFTER ε-closure (what actually becomes "active" going into the next
    symbol) - so a UI can show closure, consumption, and closure again as
    three genuinely distinct moments, never collapsed into one silent
    step."""
    active = initial_active_set(nfa)
    trace: list[dict[str, Any]] = [{
        "position": 0, "symbol": None,
        "active_before": set(), "active_after_symbol": set(), "active_after_closure": set(active),
    }]
    for i, ch in enumerate(w, start=1):
        before = set(active)
        after_symbol = step_active_set(nfa, before, ch)
        after_closure = epsilon_closure_of_set(nfa, after_symbol)
        trace.append({
            "position": i, "symbol": ch,
            "active_before": before, "active_after_symbol": after_symbol, "active_after_closure": after_closure,
        })
        active = after_closure
    return trace


def accepts(nfa: NFA, w: str) -> bool:
    """Existential acceptance: True iff the FINAL active state set (after
    the whole input and its trailing ε-closure) intersects the accepting
    states - "at least one complete path succeeds," never "some path
    visited an accepting state along the way" (spec S13's precise
    misconception target). An NFA never returns None the way an
    incomplete DFA can: an empty active set is a perfectly well-defined
    "no surviving possibility," which is simply a reject, not an
    undefined machine."""
    trace = run_trace(nfa, w)
    return bool(trace[-1]["active_after_closure"] & nfa.accept)


# --- Computation tree (genuine branching, not merged into sets) ----------
#
# Deliberately a SEPARATE representation from the active-set trace above:
# the active-set model merges two branches that land on the same state
# (spec S80's true set semantics), but the computation tree must show
# branches as visually distinct paths even when they reconverge (spec
# S9) - these are two different, both-necessary mental models, not one
# implemented in terms of the other.


@dataclass
class TreeNode:
    state: str
    via: str | None          # None (root), a real symbol, or EPSILON
    position: int            # input cursor position at this node
    children: list["TreeNode"] = field(default_factory=list)

    @property
    def is_accepting(self) -> bool:
        return False  # filled in by caller (needs the NFA's accept set)


def build_computation_tree(nfa: NFA, w: str, max_nodes: int = 200) -> tuple[dict[str, Any], bool]:
    """Build a genuine branching tree of every possible computation path on
    `w`, bounded at `max_nodes` total nodes (spec S68's mandatory bound -
    NFA branching can grow rapidly, so this must never be allowed to
    explode unbounded). Returns (tree_as_plain_dict, was_truncated).

    Each node: {"state", "via", "position", "children": [...]}. ε-children
    are expanded first at a given position, guarded by a per-path visited
    set keyed by (state, position) so an ε-cycle terminates instead of
    recursing forever (a cycle in the TREE, not just in closure - the same
    hazard, guarded the same way: never revisit a (state, position) pair
    already on the current path).
    """
    if nfa.start is None:
        return {"state": None, "via": None, "position": 0, "children": []}, False

    node_count = 0
    truncated = False

    def expand(state: str, position: int, visited_on_path: frozenset[tuple[str, int]]) -> dict[str, Any]:
        nonlocal node_count, truncated
        node: dict[str, Any] = {"state": state, "position": position, "children": []}
        if node_count >= max_nodes:
            truncated = True
            return node
        node_count += 1

        # Epsilon children first (position unchanged) - skip any state
        # already visited at this exact position on this path (cycle guard).
        for dest in sorted(nfa.epsilon_destinations(state)):
            key = (dest, position)
            if key in visited_on_path:
                continue
            if node_count >= max_nodes:
                truncated = True
                break
            child = expand(dest, position, visited_on_path | {key})
            child["via"] = EPSILON
            node["children"].append(child)

        # Symbol children (position advances) - only if input remains.
        if position < len(w):
            symbol = w[position]
            for dest in sorted(nfa.destinations(state, symbol)):
                if node_count >= max_nodes:
                    truncated = True
                    break
                child = expand(dest, position + 1, frozenset({(dest, position + 1)}))
                child["via"] = symbol
                node["children"].append(child)

        return node

    root = expand(nfa.start, 0, frozenset({(nfa.start, 0)}))
    root["via"] = None
    return root, truncated


def tree_leaf_verdicts(nfa: NFA, tree: dict[str, Any], input_length: int) -> list[dict[str, Any]]:
    """Flatten a computation tree into its complete paths (position ==
    input_length) with a verdict for each - "complete and accepting",
    "complete and rejecting", or (for an internal/partial node with no
    children before the input ended) "dead end". Used to teach spec S13's
    exact distinction: an accepting state visited before the input ends is
    neither of the first two categories at all."""
    results: list[dict[str, Any]] = []

    def walk(node: dict[str, Any]) -> None:
        children = node.get("children", [])
        if not children:
            if node["position"] == input_length:
                verdict = "accept" if node["state"] in nfa.accept else "reject"
            else:
                verdict = "dead_end"
            results.append({"state": node["state"], "position": node["position"], "verdict": verdict})
            return
        for c in children:
            walk(c)

    walk(tree)
    return results


# --- Reference machines --------------------------------------------------

# TOC-4.1's minimal branching demonstration: NOT a "useful" pattern-search
# language (that is Arc 4's later construction examples) - purely the
# smallest possible case where branching itself is the entire point:
# "strings of length exactly 2 that start with a", built so that on input
# "ab" one branch (HOPE1) survives and one (HOPE2) dies, and vice versa on
# "aa" - both actually accept, which is exactly the point of spec S16.16
# (one branch dying does not mean the whole machine rejects).
NFA_INTRO_BRANCHING = NFA(
    states=["START", "HOPE1", "HOPE2", "ACCEPT"],
    alphabet=["a", "b"],
    transitions={
        ("START", "a"): {"HOPE1", "HOPE2"},
        ("HOPE1", "b"): {"ACCEPT"},
        ("HOPE2", "a"): {"ACCEPT"},
    },
    start="START",
    accept={"ACCEPT"},
    meanings={
        "START": "No symbols have been read yet.",
        "HOPE1": "One 'a' was just read; guessing the next symbol will be 'b'.",
        "HOPE2": "One 'a' was just read; guessing the next symbol will be 'a'.",
        "ACCEPT": "Exactly two symbols have been read, starting with 'a'.",
    },
)

# TOC-4.5 Example 1 (full guidance): the classic "ends in ab" NFA - a
# permanent SEARCH self-loop plus one nondeterministic guess-branch per
# 'a' encountered.
NFA_ENDS_IN_AB = NFA(
    states=["SEARCH", "SAW_A", "SAW_AB"],
    alphabet=["a", "b"],
    transitions={
        ("SEARCH", "a"): {"SEARCH", "SAW_A"},
        ("SEARCH", "b"): {"SEARCH"},
        ("SAW_A", "b"): {"SAW_AB"},
    },
    start="SEARCH",
    accept={"SAW_AB"},
    meanings={
        "SEARCH": "Still looking for a possible start of the final 'ab'.",
        "SAW_A": "Guessing that the 'a' just read begins the final 'ab'.",
        "SAW_AB": "The guess paid off: the string read so far ends in 'ab'.",
    },
)

# TOC-4.5 Example 2 (partial guidance): the classic "contains 101" NFA.
NFA_CONTAINS_101 = NFA(
    states=["SEARCH", "SAW_1", "SAW_10", "FOUND"],
    alphabet=["0", "1"],
    transitions={
        ("SEARCH", "0"): {"SEARCH"},
        ("SEARCH", "1"): {"SEARCH", "SAW_1"},
        ("SAW_1", "0"): {"SAW_10"},
        ("SAW_10", "1"): {"FOUND"},
        ("FOUND", "0"): {"FOUND"},
        ("FOUND", "1"): {"FOUND"},
    },
    start="SEARCH",
    accept={"FOUND"},
    meanings={
        "SEARCH": "Still looking for a possible start of '101'.",
        "SAW_1": "Guessing this '1' begins '101'.",
        "SAW_10": "Guessing this '10' begins '101'.",
        "FOUND": "'101' has already appeared - it stays found no matter what comes next.",
    },
)

# TOC-4.5 Example 3 (independent guidance): "contains ab OR ends in 01" -
# genuinely two independent sub-machines, joined only by an ε-fork at the
# start. This is the arc's motivating example for WHY ε-transitions are
# useful, not merely how they work: representing a language union.
NFA_ALTERNATIVE = NFA(
    states=["START", "SEARCH_AB", "SAW_A", "FOUND_AB", "SEARCH_01", "LAST_0", "FOUND_01"],
    alphabet=["a", "b"],
    transitions={
        ("SEARCH_AB", "a"): {"SEARCH_AB", "SAW_A"},
        ("SEARCH_AB", "b"): {"SEARCH_AB"},
        ("SAW_A", "b"): {"FOUND_AB"},
        ("FOUND_AB", "a"): {"FOUND_AB"},
        ("FOUND_AB", "b"): {"FOUND_AB"},
        ("SEARCH_01", "a"): {"SEARCH_01"},
        ("SEARCH_01", "b"): {"LAST_0"},
        ("LAST_0", "a"): {"FOUND_01"},
        ("LAST_0", "b"): {"LAST_0"},
        ("FOUND_01", "a"): {"SEARCH_01"},
        ("FOUND_01", "b"): {"LAST_0"},
    },
    epsilon_transitions={"START": {"SEARCH_AB", "SEARCH_01"}},
    start="START",
    accept={"FOUND_AB", "FOUND_01"},
    meanings={
        "START": "Not yet committed to checking for 'ab' or for ending in 'ba' (using a,b in place of 0,1).",
        "SEARCH_AB": "Checking the 'contains ab' branch: still searching.",
        "SAW_A": "Checking the 'contains ab' branch: guessing this 'a' begins 'ab'.",
        "FOUND_AB": "The 'contains ab' branch has already succeeded.",
        "SEARCH_01": "Checking the 'ends in ba' branch: last symbol was not the start of 'ba'.",
        "LAST_0": "Checking the 'ends in ba' branch: the most recent symbol was 'b'.",
        "FOUND_01": "Checking the 'ends in ba' branch: the string so far ends in 'ba'.",
    },
)

# TOC-4.4's dedicated epsilon-chain example (spec S12's exact case):
# q0 -eps-> q1 -eps-> q2, q1 -eps-> q3.
NFA_EPSILON_CHAIN = NFA(
    states=["Q0", "Q1", "Q2", "Q3"],
    alphabet=["a"],
    transitions={("Q3", "a"): {"Q3"}},
    epsilon_transitions={"Q0": {"Q1"}, "Q1": {"Q2", "Q3"}},
    start="Q0",
    accept={"Q3"},
    meanings={
        "Q0": "Start - before following any ε-transition.",
        "Q1": "Reached from Q0 using one ε-transition.",
        "Q2": "Reached from Q1 using one more ε-transition (two total from Q0).",
        "Q3": "Reached from Q1 using one more ε-transition (two total from Q0) - and accepting.",
    },
)

# TOC-4.4's dedicated epsilon-cycle example (spec S14): Q1 <-eps-> Q2, with
# no symbol transitions at all, so any non-empty input kills every branch
# immediately - isolates the cycle-safety property from everything else.
NFA_EPSILON_CYCLE = NFA(
    states=["Q1", "Q2"],
    alphabet=["a"],
    transitions={},
    epsilon_transitions={"Q1": {"Q2"}, "Q2": {"Q1"}},
    start="Q1",
    accept={"Q1"},
    meanings={
        "Q1": "Start - part of a two-state ε-cycle with Q2.",
        "Q2": "ε-reachable from Q1, and Q1 is in turn ε-reachable from Q2.",
    },
)

# Capstone: "contains 101 OR ends in 00" - same ε-fork-of-two-sub-machines
# technique as NFA_ALTERNATIVE, but the learner builds this one entirely
# unaided (spec S22-25).
NFA_CAPSTONE = NFA(
    states=["START", "SEARCH_101", "SAW_1", "SAW_10", "FOUND_101", "SEARCH_00", "LAST_0", "FOUND_00"],
    alphabet=["0", "1"],
    transitions={
        ("SEARCH_101", "0"): {"SEARCH_101"},
        ("SEARCH_101", "1"): {"SEARCH_101", "SAW_1"},
        ("SAW_1", "0"): {"SAW_10"},
        ("SAW_10", "1"): {"FOUND_101"},
        ("FOUND_101", "0"): {"FOUND_101"},
        ("FOUND_101", "1"): {"FOUND_101"},
        ("SEARCH_00", "1"): {"SEARCH_00"},
        ("SEARCH_00", "0"): {"SEARCH_00", "LAST_0"},
        ("LAST_0", "0"): {"FOUND_00"},
        ("LAST_0", "1"): {"SEARCH_00"},
        ("FOUND_00", "0"): {"FOUND_00"},
        ("FOUND_00", "1"): {"SEARCH_00"},
    },
    epsilon_transitions={"START": {"SEARCH_101", "SEARCH_00"}},
    start="START",
    accept={"FOUND_101", "FOUND_00"},
    meanings={
        "START": "Not yet committed to checking for '101' or for ending in '00'.",
        "SEARCH_101": "Checking the 'contains 101' branch: still searching.",
        "SAW_1": "Checking the 'contains 101' branch: guessing this '1' begins '101'.",
        "SAW_10": "Checking the 'contains 101' branch: guessing this '10' begins '101'.",
        "FOUND_101": "The 'contains 101' branch has already succeeded.",
        "SEARCH_00": "Checking the 'ends in 00' branch: no unconfirmed '0' pending.",
        "LAST_0": "Checking the 'ends in 00' branch: guessing this '0' begins the final '00'.",
        "FOUND_00": "Checking the 'ends in 00' branch: the string so far ends in '00'.",
    },
)

ALL_REFERENCE_NFAS: dict[str, NFA] = {
    "intro_branching": NFA_INTRO_BRANCHING,
    "ends_in_ab": NFA_ENDS_IN_AB,
    "contains_101": NFA_CONTAINS_101,
    "alternative": NFA_ALTERNATIVE,
    "epsilon_chain": NFA_EPSILON_CHAIN,
    "epsilon_cycle": NFA_EPSILON_CYCLE,
    "capstone": NFA_CAPSTONE,
}

# --- Ground-truth predicates - never call this module's own execution ----

INDEPENDENT_PREDICATES: dict[str, Any] = {
    "intro_branching": lambda w: len(w) == 2 and w[0] == "a",
    "ends_in_ab": lambda w: w.endswith("ab"),
    "contains_101": lambda w: "101" in w,
    "alternative": lambda w: "ab" in w or w.endswith("ba"),
    "epsilon_chain": lambda w: True,  # Q3 is already in the start closure
    "epsilon_cycle": lambda w: w == "",  # no symbol transitions exist at all
    "capstone": lambda w: "101" in w or w.endswith("00"),
}

LANGUAGE_DESCRIPTIONS: dict[str, str] = {
    "intro_branching": "strings of length exactly 2 that start with a",
    "ends_in_ab": "strings over {a,b} ending in ab",
    "contains_101": "binary strings containing 101 somewhere inside them",
    "alternative": "strings over {a,b} that contain ab, or that end in ba",
    "epsilon_chain": "every string (Q3 is already epsilon-reachable from the start)",
    "epsilon_cycle": "only the empty string (no symbol transitions exist at all)",
    "capstone": "binary strings that contain 101, or that end in 00",
}


# --- Faulty machines (spec S51) - used by both tests and the UI debugger -


def faulty_missing_branch() -> NFA:
    """NFA_ENDS_IN_AB with the SEARCH->SAW_A guess-branch removed on 'a' -
    SEARCH only keeps searching, never guesses, so the machine can never
    accept anything."""
    from dataclasses import replace
    broken_transitions = dict(NFA_ENDS_IN_AB.transitions)
    broken_transitions[("SEARCH", "a")] = {"SEARCH"}
    return replace(NFA_ENDS_IN_AB, transitions=broken_transitions)


def faulty_wrong_destination() -> NFA:
    """NFA_CONTAINS_101 with SAW_10's '1' destination wrongly pointing back
    to SEARCH instead of FOUND - '101' is detected but promptly forgotten."""
    from dataclasses import replace
    broken_transitions = dict(NFA_CONTAINS_101.transitions)
    broken_transitions[("SAW_10", "1")] = {"SEARCH"}
    return replace(NFA_CONTAINS_101, transitions=broken_transitions)


def faulty_missing_accept() -> NFA:
    """NFA_CONTAINS_101 with FOUND removed from the accepting set entirely."""
    from dataclasses import replace
    return replace(NFA_CONTAINS_101, accept=set())


def faulty_extra_accept() -> NFA:
    """NFA_CONTAINS_101 with SEARCH incorrectly also marked accepting -
    now every string is accepted (SEARCH is always reachable)."""
    from dataclasses import replace
    return replace(NFA_CONTAINS_101, accept={"FOUND", "SEARCH"})


def faulty_epsilon_stops_early() -> NFA:
    """NFA_EPSILON_CHAIN with Q1's second ε-destination (Q3) removed - the
    closure now stops one hop early and misses the accepting state."""
    from dataclasses import replace
    broken_eps = dict(NFA_EPSILON_CHAIN.epsilon_transitions)
    broken_eps["Q1"] = {"Q2"}
    return replace(NFA_EPSILON_CHAIN, epsilon_transitions=broken_eps)
