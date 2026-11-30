"""Theory of Computation - Arc 6 model layer ("Turn One Machine Into
Another": DFA minimization).

Two independent algorithms are implemented and cross-tested against each
other (see toc_arc6_model_tests.py), per the spec's own instruction
that a second minimization engine is only worth building if it is actually
tested against the first:

    table_filling()         - the learner-facing distinguishability/
                               table-filling algorithm (6.4.6-6.4.10)
    partition_refinement()  - the alternate compact view (6.4.12)

Both operate purely on toc_dfa_model.DFA - never a second DFA
representation - and both require the caller to pass an already-REACHABLE
DFA (see build_reachable_dfa / reachable_states below): reachability is a
structurally separate, PRIOR step (spec 6.4.2/6.4.3 - "reachability
first"), not folded into distinguishability.

This module deliberately avoids Myhill-Nerode terminology (spec 6.4.4/
6.4.9): "distinguishable" here means only "some finite continuation drives
these two states to different accept/reject outcomes," stated and used
operationally, never as a cited theorem name.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.theory_of_computation.toc_dfa_model import DFA


# --- Reachability (a separate, prior step - spec 6.4.2/6.4.3) -------------


def reachable_states(dfa: DFA) -> list[str]:
    """States reachable from `dfa.start` via defined transitions, in the
    DFA's own declared state order (never insertion/BFS-visit order) - the
    Trace Determinism requirement applies here too."""
    if dfa.start is None:
        return []
    seen = {dfa.start}
    frontier = [dfa.start]
    while frontier:
        s = frontier.pop()
        for a in dfa.alphabet:
            dest = dfa.transitions.get((s, a))
            if dest is not None and dest not in seen:
                seen.add(dest)
                frontier.append(dest)
    return [s for s in dfa.states if s in seen]


def unreachable_states(dfa: DFA) -> list[str]:
    reach = set(reachable_states(dfa))
    return [s for s in dfa.states if s not in reach]


def build_reachable_dfa(dfa: DFA) -> DFA:
    """Actually rebuilds the machine restricted to reachable states - never
    merely "grays out" unreachable ones (spec 6.4.3's explicit requirement)."""
    reach = reachable_states(dfa)
    reach_set = set(reach)
    transitions = {(s, a): d for (s, a), d in dfa.transitions.items() if s in reach_set}
    accept = {s for s in dfa.accept if s in reach_set}
    meanings = {s: dfa.meanings.get(s, "") for s in reach}
    return DFA(states=reach, alphabet=list(dfa.alphabet), transitions=transitions,
               start=dfa.start, accept=accept, meanings=meanings)


# --- Table filling / distinguishability marking ---------------------------


def _pair_key(a: str, b: str, order_index: dict[str, int]) -> tuple[str, str]:
    """Canonical (min, max) ordering by the DFA's own declared state order
    - never Python string comparison on arbitrary learner-chosen names, and
    never dependent on dict/set iteration order (spec 13's explicit
    "make state pair canonical" requirement)."""
    if order_index[a] <= order_index[b]:
        return (a, b)
    return (b, a)


@dataclass(frozen=True)
class MarkEvent:
    """Why one pair got marked distinguishable - either the accept/reject
    base case, or a witness symbol whose destination pair was ALREADY
    marked (spec 6.4.8's "visual witness chain")."""
    pair: tuple[str, str]
    round: int
    reason: str                              # "base_case" | "propagation"
    witness_symbol: str | None
    destination_pair: tuple[str, str] | None


@dataclass(frozen=True)
class TableFillingResult:
    pairs: list[tuple[str, str]]
    marked: dict[tuple[str, str], bool]
    events: list[MarkEvent]
    equivalence_classes: list[list[str]]     # groups of mutually-unmarked (indistinguishable) states


def table_filling(dfa: DFA) -> TableFillingResult:
    """The real algorithm - `dfa` must already be reachable-only (call
    build_reachable_dfa first; this function does not filter unreachable
    states itself, since reachability is a distinct, prior concept, not
    something distinguishability quietly absorbs).

    Base case: an accepting/nonaccepting pair is distinguishable by the
    empty continuation (spec 6.4.5) - marked at round 0.
    Propagation: for unmarked (p, q), if some symbol a sends (p, q) to an
    ALREADY-marked destination pair, then (p, q) is marked too (spec 6.4.8)
    - repeated to a fixpoint, which is guaranteed to terminate because
    there are only finitely many pairs and marking is monotonic (a pair
    once marked is never unmarked)."""
    states = list(dfa.states)
    order_index = {s: i for i, s in enumerate(states)}
    pairs = [_pair_key(states[i], states[j], order_index)
             for i in range(len(states)) for j in range(i + 1, len(states))]
    marked: dict[tuple[str, str], bool] = {p: False for p in pairs}
    events: list[MarkEvent] = []

    for p in pairs:
        a, b = p
        if (a in dfa.accept) != (b in dfa.accept):
            marked[p] = True
            events.append(MarkEvent(p, 0, "base_case", None, None))

    rnd = 1
    changed = True
    while changed:
        changed = False
        for p in pairs:
            if marked[p]:
                continue
            a, b = p
            for sym in dfa.alphabet:
                da = dfa.transitions.get((a, sym))
                db = dfa.transitions.get((b, sym))
                if da is None or db is None or da == db:
                    continue
                dest_pair = _pair_key(da, db, order_index)
                if marked.get(dest_pair, False):
                    marked[p] = True
                    events.append(MarkEvent(p, rnd, "propagation", sym, dest_pair))
                    changed = True
                    break
        rnd += 1

    parent = {s: s for s in states}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[rx] = ry

    for p in pairs:
        if not marked[p]:
            union(p[0], p[1])

    groups: dict[str, list[str]] = {}
    for s in states:
        groups.setdefault(find(s), []).append(s)
    equivalence_classes = [sorted(v, key=lambda s: order_index[s]) for v in groups.values()]
    equivalence_classes.sort(key=lambda grp: order_index[grp[0]])

    return TableFillingResult(pairs=pairs, marked=marked, events=events, equivalence_classes=equivalence_classes)


def build_minimized_dfa(dfa: DFA, result: TableFillingResult) -> DFA:
    """Actually constructs the quotient DFA from `result`'s equivalence
    classes - one representative state per class (the class's first member
    in the DFA's own declared order, so the result is deterministic)."""
    rep_of: dict[str, str] = {}
    for grp in result.equivalence_classes:
        rep = grp[0]
        for s in grp:
            rep_of[s] = rep
    new_states = [grp[0] for grp in result.equivalence_classes]
    new_transitions: dict[tuple[str, str], str] = {}
    for grp in result.equivalence_classes:
        rep = grp[0]
        for a in dfa.alphabet:
            dest = dfa.transitions.get((rep, a))
            if dest is not None:
                new_transitions[(rep, a)] = rep_of[dest]
    new_accept = {rep_of[s] for s in dfa.accept if s in rep_of}
    new_start = rep_of.get(dfa.start) if dfa.start is not None else None
    meanings: dict[str, str] = {}
    for grp in result.equivalence_classes:
        rep = grp[0]
        distinct_meanings = sorted({dfa.meanings.get(s, "") for s in grp if dfa.meanings.get(s, "")})
        meanings[rep] = " / ".join(distinct_meanings) if distinct_meanings else rep
    return DFA(states=new_states, alphabet=list(dfa.alphabet), transitions=new_transitions,
               start=new_start, accept=new_accept, meanings=meanings)


def minimize(dfa: DFA) -> tuple[DFA, list[str], TableFillingResult, DFA]:
    """Convenience end-to-end pipeline: (reachable_dfa, unreachable_removed,
    table_filling_result, minimized_dfa) - unreachable states are removed
    FIRST, distinguishability runs only over what remains, exactly matching
    the mission's own required ordering."""
    unreachable = unreachable_states(dfa)
    reachable_dfa = build_reachable_dfa(dfa)
    tf_result = table_filling(reachable_dfa)
    minimized = build_minimized_dfa(reachable_dfa, tf_result)
    return reachable_dfa, unreachable, tf_result, minimized


# --- Partition refinement (alternate compact view, spec 6.4.12) ----------


def partition_refinement(dfa: DFA) -> list[list[str]]:
    """Moore's partition-refinement algorithm, starting from {accepting} /
    {nonaccepting} and repeatedly splitting any block whose members lead
    to different blocks on some symbol - a genuinely different algorithm
    from table_filling(), used only to cross-validate it (see
    toc_arc6_model_tests.py), never presented as a second unrelated
    minimization engine on its own. `dfa` must already be reachable-only,
    exactly like table_filling()."""
    states = list(dfa.states)
    accept = set(dfa.accept)
    partition = [blk for blk in (
        [s for s in states if s in accept],
        [s for s in states if s not in accept],
    ) if blk]

    changed = True
    while changed:
        changed = False
        block_index: dict[str, int] = {}
        for i, block in enumerate(partition):
            for s in block:
                block_index[s] = i
        new_partition: list[list[str]] = []
        for block in partition:
            groups: dict[tuple[int, ...], list[str]] = {}
            for s in block:
                signature = tuple(block_index.get(dfa.transitions.get((s, a), None), -1) for a in dfa.alphabet)
                groups.setdefault(signature, []).append(s)
            if len(groups) > 1:
                changed = True
            for members in groups.values():
                new_partition.append(members)
        partition = new_partition

    order_index = {s: i for i, s in enumerate(states)}
    partition = [sorted(blk, key=lambda s: order_index[s]) for blk in partition]
    partition.sort(key=lambda blk: order_index[blk[0]])
    return partition
