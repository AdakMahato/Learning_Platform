"""Compiler Construction Arc 4's grammar-transformation engine: left
recursion detection/elimination and left factoring (Parts 17/50/55).

Both transformations are BOUNDED and DETERMINISTIC (Part 55/56): helper
nonterminal names are derived deterministically from the original
nonterminal's name (`f"{A}_prime"`), never from a random/incrementing
counter, so that any UI built on top of these results is immune to the
exact class of Arc-3 node_id-instability bug Part 56 explicitly calls out.

This module builds educational, bounded transformations of small example
grammars (direct left recursion, indirect left recursion, shared-prefix
factoring) - it is not a general industrial grammar-transformation engine
(Part 55's explicit scope limit).
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production


# ---------------------------------------------------------------------------
# Left recursion
# ---------------------------------------------------------------------------


def has_direct_left_recursion(grammar: Grammar, nonterminal: str) -> bool:
    """A -> A alpha for some production of A (alpha may be empty, though a
    production A -> A alone with alpha=() would never terminate; ForgeLang
    and every fixture in this arc only uses alpha nonempty)."""
    return any(p.rhs and p.rhs[0] == nonterminal for p in grammar.productions_for(nonterminal))


@dataclass(frozen=True)
class DirectRecursionElimination:
    nonterminal: str
    prime_nonterminal: str
    recursive_productions: tuple[Production, ...]   # A -> A alpha
    base_productions: tuple[Production, ...]         # A -> beta (beta does not start with A)
    new_productions: tuple[Production, ...]          # replacement productions for A and A'
    steps: tuple[str, ...]                            # learner-facing explanation of each step


def eliminate_direct_left_recursion(grammar: Grammar, nonterminal: str) -> DirectRecursionElimination | None:
    """Classic transformation (Part 50):

        A -> A alpha1 | A alpha2 | ... | beta1 | beta2 | ...

    becomes:

        A  -> beta1 A' | beta2 A' | ...
        A' -> alpha1 A' | alpha2 A' | ... | ε

    Returns None if `nonterminal` has no direct left recursion."""
    prods = grammar.productions_for(nonterminal)
    recursive = tuple(p for p in prods if p.rhs and p.rhs[0] == nonterminal)
    base = tuple(p for p in prods if not (p.rhs and p.rhs[0] == nonterminal))
    if not recursive:
        return None
    prime = f"{nonterminal}_prime"
    steps: list[str] = [
        f"Identify recursive productions: {', '.join(nonterminal + ' -> ' + p.rhs_display() for p in recursive)}",
        f"Identify base productions: {', '.join(nonterminal + ' -> ' + p.rhs_display() for p in base) if base else '(none found)'}",
        f"Introduce helper nonterminal {prime} to carry the repetition.",
    ]
    new_productions: list[Production] = []
    for b in base:
        new_productions.append(Production(nonterminal, b.rhs + (prime,)))
        steps.append(f"{nonterminal} -> {b.rhs_display()} {prime}  (base production, {prime} appended)")
    for r in recursive:
        alpha = r.rhs[1:]
        alpha_display = " ".join(alpha) if alpha else "ε"
        new_productions.append(Production(prime, alpha + (prime,)))
        steps.append(f"{prime} -> {alpha_display} {prime}  (recursive tail moved right, after {prime})")
    new_productions.append(Production(prime, ()))
    steps.append(f"{prime} -> ε  (base case: the repetition can stop)")
    return DirectRecursionElimination(
        nonterminal=nonterminal, prime_nonterminal=prime,
        recursive_productions=recursive, base_productions=base,
        new_productions=tuple(new_productions), steps=tuple(steps),
    )


def apply_direct_left_recursion_elimination(grammar: Grammar, elimination: DirectRecursionElimination) -> Grammar:
    """Return a NEW Grammar with `elimination.nonterminal`'s productions
    replaced and `elimination.prime_nonterminal` added - never mutates the
    input grammar (so canonical/experimental copies never alias)."""
    kept = tuple(p for p in grammar.productions if p.lhs != elimination.nonterminal)
    productions = kept + elimination.new_productions
    nonterminals = grammar.nonterminals | {elimination.prime_nonterminal}
    return Grammar(terminals=grammar.terminals, nonterminals=nonterminals,
                    productions=productions, start_symbol=grammar.start_symbol)


@dataclass(frozen=True)
class IndirectRecursionCycle:
    cycle: tuple[str, ...]   # e.g. ("A", "B", "A") - the leftmost-symbol chain that returns to A


def detect_indirect_left_recursion(grammar: Grammar, max_depth: int = 25) -> tuple[IndirectRecursionCycle, ...]:
    """Bounded cycle search (Part 62's mandated safety bound - visited
    sets, capped depth, no unbounded recursion) over the "leftmost symbol"
    graph: nonterminal A has an edge to nonterminal B if some production of
    A begins with B. A cycle back to a nonterminal that appears earlier in
    the current path (and is a NONTERMINAL, i.e. this is genuinely a
    left-recursive cycle, not just any reachability) is indirect left
    recursion. This is a bounded EDUCATIONAL detector for small example
    grammars (Part 4.5.10's explicit scope limit), not a general grammar
    analysis tool."""
    cycles: list[IndirectRecursionCycle] = []
    seen_cycle_keys: set[frozenset[str]] = set()

    def edges_from(nt: str) -> list[str]:
        out = []
        for p in grammar.productions_for(nt):
            if p.rhs and grammar.is_nonterminal(p.rhs[0]):
                out.append(p.rhs[0])
        return out

    def dfs(start: str, current: str, path: list[str], depth: int) -> None:
        if depth > max_depth:
            return
        for nxt in edges_from(current):
            if nxt == start and len(path) >= 1:
                cycle = tuple(path + [start])
                key = frozenset(cycle)
                if key not in seen_cycle_keys:
                    seen_cycle_keys.add(key)
                    cycles.append(IndirectRecursionCycle(cycle=cycle))
                continue
            if nxt in path:
                continue  # a different cycle not rooted at `start`; skip here
            dfs(start, nxt, path + [nxt], depth + 1)

    for nt in sorted(grammar.nonterminals):
        dfs(nt, nt, [nt], 0)
    return tuple(cycles)


# ---------------------------------------------------------------------------
# Left factoring
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LeftFactoring:
    nonterminal: str
    prime_nonterminal: str
    shared_prefix: tuple[str, ...]
    factored_productions: tuple[Production, ...]   # the group being factored (share the prefix)
    unfactored_productions: tuple[Production, ...]  # this nonterminal's other productions, untouched
    new_productions: tuple[Production, ...]         # full replacement production set for this nonterminal + prime
    steps: tuple[str, ...]


def _longest_common_prefix(sequences: tuple[tuple[str, ...], ...]) -> tuple[str, ...]:
    if not sequences:
        return ()
    prefix = list(sequences[0])
    for seq in sequences[1:]:
        new_len = 0
        for a, b in zip(prefix, seq):
            if a != b:
                break
            new_len += 1
        prefix = prefix[:new_len]
        if not prefix:
            break
    return tuple(prefix)


def _group_by_first_symbol(prods: tuple[Production, ...]) -> dict[str, tuple[Production, ...]]:
    groups: dict[str, list[Production]] = {}
    for p in prods:
        if not p.rhs:
            continue
        groups.setdefault(p.rhs[0], []).append(p)
    return {k: tuple(v) for k, v in groups.items()}


def detect_shared_prefix(grammar: Grammar, nonterminal: str) -> tuple[str, ...] | None:
    """The longest common prefix shared by TWO OR MORE of `nonterminal`'s
    productions that begin with the SAME first symbol (Part 4.5.4: only
    alternatives that genuinely require the same symbol first are a
    prediction problem - `SET IDENTIFIER ...` and `SHOW IDENTIFIER` do not
    share a prefix just because IDENTIFIER appears in both). Returns None
    if no group of 2+ productions shares a prefix of length >= 1."""
    prods = grammar.productions_for(nonterminal)
    for group in _group_by_first_symbol(prods).values():
        if len(group) < 2:
            continue
        prefix = _longest_common_prefix(tuple(p.rhs for p in group))
        if len(prefix) >= 1:
            return prefix
    return None


def left_factor(grammar: Grammar, nonterminal: str) -> LeftFactoring | None:
    """Classic transformation (Part 4.5.5):

        A -> alpha beta | alpha gamma

    becomes:

        A  -> alpha A'
        A' -> beta | gamma

    Only the productions that actually share the longest common prefix are
    factored; any of `nonterminal`'s OTHER productions are left untouched
    and simply carried over."""
    prods = grammar.productions_for(nonterminal)
    prefix = detect_shared_prefix(grammar, nonterminal)
    if prefix is None:
        return None
    factored = tuple(p for p in prods if p.rhs[:len(prefix)] == prefix and p.rhs and p.rhs[0] == prefix[0])
    unfactored = tuple(p for p in prods if p not in factored)
    prime = f"{nonterminal}_prime"
    steps: list[str] = [
        f"Compare alternatives of {nonterminal}: " + " | ".join(p.rhs_display() for p in prods),
        f"Shared prefix found: {' '.join(prefix)}",
        f"Introduce helper nonterminal {prime} for what differs AFTER the shared prefix.",
    ]
    new_alternatives: list[Production] = []
    for p in factored:
        remainder = p.rhs[len(prefix):]
        new_alternatives.append(Production(prime, remainder))
        steps.append(f"{prime} -> {Production(prime, remainder).rhs_display()}  (remainder of {nonterminal} -> {p.rhs_display()})")
    factored_head = Production(nonterminal, prefix + (prime,))
    steps.append(f"{nonterminal} -> {factored_head.rhs_display()}  (shared prefix, then {prime} decides the rest)")
    new_productions = (factored_head,) + unfactored + tuple(new_alternatives)
    return LeftFactoring(
        nonterminal=nonterminal, prime_nonterminal=prime, shared_prefix=prefix,
        factored_productions=factored, unfactored_productions=unfactored,
        new_productions=new_productions, steps=tuple(steps),
    )


def apply_left_factoring(grammar: Grammar, factoring: LeftFactoring) -> Grammar:
    kept = tuple(p for p in grammar.productions if p.lhs != factoring.nonterminal)
    productions = kept + factoring.new_productions
    nonterminals = grammar.nonterminals | {factoring.prime_nonterminal}
    return Grammar(terminals=grammar.terminals, nonterminals=nonterminals,
                    productions=productions, start_symbol=grammar.start_symbol)
