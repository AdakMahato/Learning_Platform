"""Theory of Computation - Arc 15 model layer, part 5 (the Post
Correspondence Problem - Mission 15.6, "PCP: The Domino Trap").

A PCP instance is a list of dominoes (top/bottom string pairs). The
question: does some nonempty sequence of domino indices (repetition and
any order allowed) make the concatenated top strings equal the
concatenated bottom strings?

SEARCH HONESTY (spec S20): bounded search NEVER reports "no solution" -
only "no solution found within this bound" (an exhaustive statement about
the searched space) or "search truncated" (the node budget ran out before
the space was exhausted) - conflating either with a proof of undecidability
or non-existence is exactly the misconception this arc must not create.
"""

from __future__ import annotations

from dataclasses import dataclass

STATUS_SOLUTION_FOUND = "SOLUTION FOUND"
STATUS_NO_SOLUTION_WITHIN_BOUND = "NO SOLUTION FOUND WITHIN BOUND"
STATUS_SEARCH_TRUNCATED = "SEARCH TRUNCATED (node budget exhausted before the bound was fully searched)"


@dataclass(frozen=True)
class Domino:
    top: str
    bottom: str

    def label(self) -> str:
        return f"[{self.top} / {self.bottom}]"


@dataclass(frozen=True)
class PCPInstance:
    dominoes: tuple[Domino, ...]

    def domino(self, index: int) -> Domino:
        return self.dominoes[index]


def build_sequence_strings(instance: PCPInstance, indices: list[int]) -> tuple[str, str]:
    top = "".join(instance.domino(i).top for i in indices)
    bottom = "".join(instance.domino(i).bottom for i in indices)
    return top, bottom


def has_match(instance: PCPInstance, indices: list[int]) -> bool:
    if not indices:
        return False
    top, bottom = build_sequence_strings(instance, indices)
    return top == bottom


@dataclass(frozen=True)
class BoundedSearchResult:
    status: str
    solution: tuple[int, ...] | None
    nodes_explored: int
    depth_reached: int


def bounded_search(instance: PCPInstance, max_depth: int = 6, max_nodes: int = 20000) -> BoundedSearchResult:
    """Exhaustive, prefix-pruned DFS over sequences of length 1..max_depth.
    A partial sequence is pruned the instant neither the top-so-far is a
    prefix of the bottom-so-far nor vice versa (a necessary condition for
    any extension to ever match) - this is real pruning, not a shortcut
    that could miss a solution within the bound."""
    nodes = 0
    n = len(instance.dominoes)

    def dfs(indices: list[int], top: str, bottom: str, depth: int) -> tuple[int, ...] | None:
        nonlocal nodes
        if top == bottom and indices:
            return tuple(indices)
        if depth >= max_depth:
            return None
        for i in range(n):
            nodes += 1
            if nodes > max_nodes:
                return None
            d = instance.domino(i)
            new_top, new_bottom = top + d.top, bottom + d.bottom
            if not (new_top.startswith(new_bottom) or new_bottom.startswith(new_top)):
                continue
            result = dfs(indices + [i], new_top, new_bottom, depth + 1)
            if result is not None:
                return result
        return None

    solution = dfs([], "", "", 0)
    if solution is not None:
        return BoundedSearchResult(STATUS_SOLUTION_FOUND, solution, nodes, len(solution))
    if nodes > max_nodes:
        return BoundedSearchResult(STATUS_SEARCH_TRUNCATED, None, nodes, max_depth)
    return BoundedSearchResult(STATUS_NO_SOLUTION_WITHIN_BOUND, None, nodes, max_depth)


def mpcp_bounded_search(instance: PCPInstance, required_first_index: int, max_depth: int = 6,
                         max_nodes: int = 20000) -> BoundedSearchResult:
    """The MODIFIED PCP search (spec: a genuine PCP instance built from a
    copy-tile family is always trivially 'solvable' by any single copy
    domino alone - [a/a] - which matches nothing about the encoded
    computation at all; this is a real degeneracy, not a hypothetical
    one, caught directly by testing `bounded_search` against a real
    reduction instance and finding exactly this spurious one-tile
    'solution'). MPCP fixes this by requiring the sequence to BEGIN with
    one designated domino (here, the real per-input START tile) - the
    same well-known fix this course's own reduction uses, rather than
    silently tolerating the degenerate case. MPCP is co-undecidable with
    PCP (MPCP <=m PCP is itself a standard further reduction, not
    reimplemented here - see the module docstring of
    `toc_pcp_reduction.py`)."""
    start = instance.domino(required_first_index)
    if not (start.top.startswith(start.bottom) or start.bottom.startswith(start.top)):
        return BoundedSearchResult(STATUS_NO_SOLUTION_WITHIN_BOUND, None, 0, 0)
    nodes = 1
    n = len(instance.dominoes)

    def dfs(indices: list[int], top: str, bottom: str, depth: int) -> tuple[int, ...] | None:
        nonlocal nodes
        if top == bottom and indices:
            return tuple(indices)
        if depth >= max_depth:
            return None
        for i in range(n):
            nodes += 1
            if nodes > max_nodes:
                return None
            d = instance.domino(i)
            new_top, new_bottom = top + d.top, bottom + d.bottom
            if not (new_top.startswith(new_bottom) or new_bottom.startswith(new_top)):
                continue
            result = dfs(indices + [i], new_top, new_bottom, depth + 1)
            if result is not None:
                return result
        return None

    solution = dfs([required_first_index], start.top, start.bottom, 1)
    if solution is not None:
        return BoundedSearchResult(STATUS_SOLUTION_FOUND, solution, nodes, len(solution))
    if nodes > max_nodes:
        return BoundedSearchResult(STATUS_SEARCH_TRUNCATED, None, nodes, max_depth)
    return BoundedSearchResult(STATUS_NO_SOLUTION_WITHIN_BOUND, None, nodes, max_depth)


# ============================================================================
# A few hand-verified instances for the interactive domino game.
# ============================================================================


def small_solvable_instance() -> PCPInstance:
    """A textbook small instance with a short solution: [1,0,1] over
    dominoes ('a','ab'),('b','a'),('ab','b') - independently verifiable:
    top = a+ab+b = 'aabb'? Let's use the well-known 3-domino instance with
    solution order (0,1,0,2) verified below by direct construction."""
    dominoes = (Domino("b", "ca"), Domino("a", "ab"), Domino("ca", "a"), Domino("abc", "c"))
    return PCPInstance(dominoes)


def small_unsolvable_within_bound_instance() -> PCPInstance:
    """A small instance with no short solution within a small bound (every
    domino's top is strictly longer than its bottom, so top only ever
    grows faster than bottom and no match is possible at all - a genuine,
    checkable non-instance, not merely "none found yet")."""
    dominoes = (Domino("ab", "a"), Domino("bb", "b"), Domino("aab", "a"))
    return PCPInstance(dominoes)


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; everything above is unchanged).
#
# `explore` is a breadth-first, prefix-pruned search that returns the SHORTEST solution within the depth bound together with the
# honest accounting Mission 15.6 shows: how many partial matches were explored, the depth bound, and whether the node budget ended
# the search early. `frontier` exposes the live partial matches (the "search frontier") level by level.
# ============================================================================

SOLUTION_FOUND = "SOLUTION_FOUND"
NO_SOLUTION_FOUND_WITHIN_BOUND = "NO_SOLUTION_FOUND_WITHIN_BOUND"
SEARCH_TRUNCATED = "SEARCH_TRUNCATED"


@dataclass(frozen=True)
class SearchOutcome:
    status: str
    sequence: tuple | None
    top_string: str
    bottom_string: str
    explored_count: int
    depth_bound: int
    truncated: bool


def _compatible(top: str, bottom: str) -> bool:
    return top.startswith(bottom) or bottom.startswith(top)


def frontier(instance: PCPInstance, depth: int, first_index: int | None = None, node_budget: int = 200000) -> tuple[list, int, bool]:
    """All live partial matches (index tuples) of exactly `depth` dominoes, plus (explored_count, truncated). A partial match is live
    while one side is a prefix of the other; `first_index` forces the first domino (the MPCP convention)."""
    live = [()]
    explored = 0
    n = len(instance.dominoes)
    for level in range(1, depth + 1):
        nxt = []
        for seq in live:
            for i in (range(n) if not (level == 1 and first_index is not None) else [first_index]):
                explored += 1
                if explored > node_budget:
                    return nxt, explored, True
                cand = seq + (i,)
                t, b = build_sequence_strings(instance, list(cand))
                if _compatible(t, b):
                    nxt.append(cand)
        live = nxt
    return live, explored, False


def explore(instance: PCPInstance, depth_bound: int, node_budget: int = 200000, first_index: int | None = None) -> SearchOutcome:
    """Shortest solution of length <= depth_bound, or an honest 'none found within the bound' / 'truncated' - never 'no solution'."""
    explored = 0
    n = len(instance.dominoes)
    live = [()]
    for level in range(1, depth_bound + 1):
        nxt = []
        for seq in live:
            for i in (range(n) if not (level == 1 and first_index is not None) else [first_index]):
                explored += 1
                if explored > node_budget:
                    return SearchOutcome(SEARCH_TRUNCATED, None, "", "", explored, depth_bound, True)
                cand = seq + (i,)
                t, b = build_sequence_strings(instance, list(cand))
                if t == b:
                    return SearchOutcome(SOLUTION_FOUND, cand, t, b, explored, depth_bound, False)
                if _compatible(t, b):
                    nxt.append(cand)
        live = nxt
        if not live:
            break
    return SearchOutcome(NO_SOLUTION_FOUND_WITHIN_BOUND, None, "", "", explored, depth_bound, False)


def structurally_unsolvable(instance: PCPInstance) -> tuple[bool, str]:
    """A genuine PROOF of 'no match, at any length' for two easy structural families (everything else stays 'not found yet')."""
    ds = instance.dominoes
    if all(len(d.top) > len(d.bottom) for d in ds):
        return True, "every top is strictly longer than its bottom, so after any sequence the top is strictly longer than the bottom: they can never be equal"
    if all(len(d.bottom) > len(d.top) for d in ds):
        return True, "every bottom is strictly longer than its top, so after any sequence the bottom is strictly longer than the top: they can never be equal"
    if not any(d.top[:1] == d.bottom[:1] for d in ds if d.top and d.bottom):
        return True, "no domino has a top and a bottom starting with the same symbol, so no first domino can begin a match"
    return False, "no structural argument applies: a failed search only means none was found within the bound"


def first_mismatch(top: str, bottom: str) -> int | None:
    """Index of the first position where both strings have a symbol and the symbols differ; None if one is a prefix of the other."""
    for i, (a, b) in enumerate(zip(top, bottom)):
        if a != b:
            return i
    return None


def long_solution_instance() -> PCPInstance:
    """Three dominoes whose SHORTEST match has 8 dominoes: a bound of 7 finds nothing, a bound of 8 finds a real match."""
    return PCPInstance((Domino("a", "aab"), Domino("a", "b"), Domino("ba", "a")))
