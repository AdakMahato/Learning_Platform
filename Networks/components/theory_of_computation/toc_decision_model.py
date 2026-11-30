"""Theory of Computation - Arc 8 model layer, part 3 ("Prove It Can't Be
Done": decision procedures as terminating finite algorithms).

Every decision procedure here is a genuine graph/algorithmic computation
over a DFA's transition structure - NEVER brute-force string enumeration
standing in for a proof (spec's explicit prohibition). In particular:

    - emptiness is answered by reachability (BFS from the start state,
      looking for a reachable accepting state) - not by testing strings.
    - finiteness is answered by cycle detection restricted to states that
      are BOTH reachable from the start AND productive (can reach an
      accepting state) - Guardrail 6: a reachable cycle that can never
      reach acceptance must NOT be mistaken for evidence of an infinite
      language.
    - equivalence and inclusion reduce to emptiness of a constructed
      difference/symmetric-difference machine (toc_closure_model), and
      every witness returned is INDEPENDENTLY re-executed against the
      original source DFAs before being reported as verified - never
      trusted from the constructed machine's path alone.

Bounded string generation (`bounded_sample_check`) exists ONLY as a
secondary, explicitly-labeled cross-check for testing - never as the
finiteness algorithm itself, and it is incapable of proving finiteness on
its own (only the cycle-detection algorithm can).
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product as _iproduct

from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_closure_model as cm


# ============================================================================
# Reachability / productivity (the graph primitives every other decision
# procedure here is built from)
# ============================================================================


def reachable_states(dfa: dm.DFA) -> tuple[str, ...]:
    """BFS from dfa.start, symbols visited in the machine's own declared
    alphabet order - deterministic discovery order, never set iteration."""
    if dfa.start is None:
        return ()
    seen = {dfa.start}
    order = [dfa.start]
    queue = [dfa.start]
    while queue:
        u = queue.pop(0)
        for a in dfa.alphabet:
            v = dfa.transitions.get((u, a))
            if v is not None and v not in seen:
                seen.add(v)
                order.append(v)
                queue.append(v)
    return tuple(order)


def productive_states(dfa: dm.DFA) -> frozenset[str]:
    """States that can reach SOME accepting state, via reverse BFS over
    the transition graph starting from every accepting state."""
    reverse: dict[str, set[str]] = {s: set() for s in dfa.states}
    for (u, _a), v in dfa.transitions.items():
        reverse.setdefault(v, set()).add(u)
    productive: set[str] = set()
    queue = [s for s in dfa.states if s in dfa.accept]
    productive.update(queue)
    while queue:
        v = queue.pop(0)
        for u in reverse.get(v, ()):
            if u not in productive:
                productive.add(u)
                queue.append(u)
    return frozenset(productive)


# ============================================================================
# Emptiness (via reachability, with a genuine shortest-witness search)
# ============================================================================


@dataclass(frozen=True)
class EmptinessResult:
    is_empty: bool
    witness: str | None  # a SHORTEST accepted string, if any


def check_emptiness(dfa: dm.DFA) -> EmptinessResult:
    """BFS over (state, path-so-far), symbols in declared alphabet order,
    so the first accepting state discovered yields a genuinely SHORTEST
    witness - never an arbitrary one, and never found by enumerating and
    testing strings independently of the machine's own graph."""
    if dfa.start is None:
        return EmptinessResult(True, None)
    if dfa.start in dfa.accept:
        return EmptinessResult(False, "")
    seen = {dfa.start}
    queue: list[tuple[str, str]] = [(dfa.start, "")]
    while queue:
        u, path = queue.pop(0)
        for a in dfa.alphabet:
            v = dfa.transitions.get((u, a))
            if v is None or v in seen:
                continue
            new_path = path + a
            if v in dfa.accept:
                return EmptinessResult(False, new_path)
            seen.add(v)
            queue.append((v, new_path))
    return EmptinessResult(True, None)


# ============================================================================
# Universality (complement + emptiness)
# ============================================================================


@dataclass(frozen=True)
class UniversalityResult:
    is_universal: bool
    witness: str | None            # a string NOT in the language, if not universal
    witness_verified_independently: bool


def check_universality(dfa: dm.DFA) -> UniversalityResult:
    completion = cm.complement_with_completion(dfa)
    emptiness = check_emptiness(completion.complement)
    if emptiness.is_empty:
        return UniversalityResult(True, None, True)
    w = emptiness.witness
    verified = dm.accepts(completion.completion.dfa, w) is False
    return UniversalityResult(False, w, verified)


# ============================================================================
# Finiteness (reachable-AND-productive cycle detection - Guardrail 6)
# ============================================================================


@dataclass(frozen=True)
class FinitenessResult:
    is_finite: bool
    cycle_witness_states: tuple[str, ...] | None   # a real cycle, if is_finite is False
    reachable_count: int
    productive_count: int
    reachable_and_productive_count: int


def check_finiteness(dfa: dm.DFA) -> FinitenessResult:
    """The language is infinite iff there is a cycle among states that are
    BOTH reachable from the start AND productive (can still reach
    acceptance). A cycle that only exists among reachable-but-unproductive
    states (e.g. a dead trap region with a self-loop) must NOT be treated
    as evidence of an infinite language - restricting the graph to
    reachable ∩ productive before running cycle detection is exactly how
    this guardrail is enforced, not an afterthought check bolted on."""
    reachable = set(reachable_states(dfa))
    productive = productive_states(dfa)
    core = reachable & productive

    # Restrict the transition graph to edges strictly within `core`.
    adjacency: dict[str, list[str]] = {s: [] for s in core}
    for a in dfa.alphabet:
        for u in core:
            v = dfa.transitions.get((u, a))
            if v is not None and v in core:
                adjacency[u].append(v)

    WHITE, GRAY, BLACK = 0, 1, 2
    color = {s: WHITE for s in core}
    stack_path: list[str] = []
    cycle: tuple[str, ...] | None = None

    def dfs(u: str) -> bool:
        nonlocal cycle
        color[u] = GRAY
        stack_path.append(u)
        for v in adjacency[u]:
            if color[v] == GRAY:
                idx = stack_path.index(v)
                cycle = tuple(stack_path[idx:])
                return True
            if color[v] == WHITE and dfs(v):
                return True
        stack_path.pop()
        color[u] = BLACK
        return False

    found_cycle = False
    for s in sorted(core):  # deterministic scan order over a set
        if color[s] == WHITE:
            if dfs(s):
                found_cycle = True
                break

    return FinitenessResult(
        is_finite=not found_cycle, cycle_witness_states=cycle,
        reachable_count=len(reachable), productive_count=len(productive),
        reachable_and_productive_count=len(core),
    )


def bounded_sample_check(dfa: dm.DFA, max_length: int) -> tuple[int, tuple[str, ...]]:
    """SECONDARY, explicitly-non-authoritative cross-check only: counts and
    lists accepted strings up to `max_length`. Finding many/zero accepted
    strings within a bound proves NOTHING about finiteness on its own -
    this exists purely so tests can sanity-check `check_finiteness`
    against a completely independent (brute-force) computation, never as
    an alternative decision procedure."""
    accepted: list[str] = []
    for n in range(0, max_length + 1):
        for tup in _iproduct(dfa.alphabet, repeat=n):
            w = "".join(tup)
            if dm.accepts(dfa, w):
                accepted.append(w)
    return len(accepted), tuple(accepted)


# ============================================================================
# Equivalence and inclusion (symmetric difference / difference + emptiness,
# with mandatory independent witness verification against the ORIGINAL
# source machines)
# ============================================================================


@dataclass(frozen=True)
class EquivalenceResult:
    equivalent: bool
    witness: str | None
    witness_verified_independently: bool


def check_equivalence(dfa_a: dm.DFA, dfa_b: dm.DFA) -> EquivalenceResult:
    diff_ab = cm.difference_dfa(dfa_a, dfa_b)
    diff_ba = cm.difference_dfa(dfa_b, dfa_a)
    sym_diff = cm.product_dfa(diff_ab, diff_ba, "OR").dfa
    emptiness = check_emptiness(sym_diff)
    if emptiness.is_empty:
        return EquivalenceResult(True, None, True)
    w = emptiness.witness
    ra = dm.accepts(dfa_a, w)
    rb = dm.accepts(dfa_b, w)
    verified = (bool(ra) != bool(rb))
    return EquivalenceResult(False, w, verified)


@dataclass(frozen=True)
class InclusionResult:
    is_subset: bool
    witness: str | None      # a string accepted by A but not B, if not a subset
    witness_verified_independently: bool


def check_inclusion(dfa_a: dm.DFA, dfa_b: dm.DFA) -> InclusionResult:
    """A ⊆ B iff A - B is empty."""
    diff = cm.difference_dfa(dfa_a, dfa_b)
    emptiness = check_emptiness(diff)
    if emptiness.is_empty:
        return InclusionResult(True, None, True)
    w = emptiness.witness
    ra = dm.accepts(dfa_a, w)
    rb = dm.accepts(dfa_b, w)
    verified = (ra is True and rb is False)
    return InclusionResult(False, w, verified)


# ============================================================================
# Membership - a thin, explicit wrapper (the algorithm itself is
# toc_dfa_model.accepts) so the Decision Graph Lab's tool-selection menu
# has one uniform entry point per decision problem.
# ============================================================================


def check_membership(dfa: dm.DFA, w: str) -> bool | None:
    return dm.accepts(dfa, w)


# ============================================================================
# Decision Pipeline structured builder/validator (spec: a Proof-Builder-
# style ordered sequence per decision problem, never free-text grading).
# ============================================================================

DECISION_PROBLEMS: tuple[str, ...] = (
    "MEMBERSHIP", "EMPTINESS", "UNIVERSALITY", "FINITENESS", "EQUIVALENCE", "INCLUSION",
)

DECISION_PIPELINES: dict[str, tuple[str, ...]] = {
    "MEMBERSHIP": ("RUN_MACHINE_ON_STRING", "READ_FINAL_STATE", "CONCLUDE"),
    "EMPTINESS": ("BUILD_REACHABILITY_SEARCH", "CHECK_FOR_REACHABLE_ACCEPT_STATE", "CONCLUDE"),
    "UNIVERSALITY": ("COMPLETE_IF_NEEDED", "COMPLEMENT", "CHECK_EMPTINESS_OF_COMPLEMENT", "CONCLUDE"),
    "FINITENESS": (
        "COMPUTE_REACHABLE_STATES", "COMPUTE_PRODUCTIVE_STATES",
        "RESTRICT_TO_REACHABLE_AND_PRODUCTIVE", "CHECK_FOR_CYCLE", "CONCLUDE",
    ),
    "EQUIVALENCE": (
        "CONSTRUCT_SYMMETRIC_DIFFERENCE", "CHECK_EMPTINESS",
        "EXTRACT_WITNESS_IF_NONEMPTY", "INDEPENDENTLY_VERIFY_WITNESS", "CONCLUDE",
    ),
    "INCLUSION": (
        "CONSTRUCT_DIFFERENCE_A_MINUS_B", "CHECK_EMPTINESS",
        "EXTRACT_WITNESS_IF_NONEMPTY", "INDEPENDENTLY_VERIFY_WITNESS", "CONCLUDE",
    ),
}


def validate_pipeline_order(problem_id: str, steps: tuple[str, ...]) -> bool:
    expected = DECISION_PIPELINES.get(problem_id)
    if expected is None:
        raise ValueError(f"unknown decision problem: {problem_id!r}")
    return tuple(steps) == expected


def diagnose_pipeline_order(problem_id: str, steps: tuple[str, ...]) -> list[str]:
    expected = DECISION_PIPELINES[problem_id]
    errors = []
    for i, exp in enumerate(expected):
        actual = steps[i] if i < len(steps) else None
        if actual != exp:
            errors.append(f"Position {i + 1}: expected '{exp}', got {actual!r}.")
    if len(steps) != len(expected):
        errors.append(f"Expected {len(expected)} steps, got {len(steps)}.")
    return errors
