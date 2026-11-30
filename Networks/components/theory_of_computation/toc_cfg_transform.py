"""Arc 11's grammar-transformation engine ("Make the Rules Computable"),
operating over Arc 10's `toc_cfg_model.Grammar` - the SAME authoritative
CFG model, never a second one. Pure model layer, no Streamlit here,
mirroring `toc_cfg_engine.py`'s discipline.

Central invariant (spec, non-negotiable): every transformation changes a
grammar's REPRESENTATION while preserving the LANGUAGE it describes. This
module never claims "language preserved!" merely because a few bounded
test strings happened to match - see `bounded_language_comparison` in
`toc_cyk_model.py`'s sibling module for the evidence-vs-proof-labeled
comparison tooling; the transformation functions here only document, in
plain language, what a given transformation is a FORMAL GUARANTEE for.

CNF convention used throughout this arc (stated once, used consistently):
    A -> B C      (exactly two nonterminals)
    A -> a        (exactly one terminal)
    S -> epsilon  (ONLY the start symbol, ONLY if epsilon is in the
                   language, and ONLY if the start symbol does not appear
                   on the right-hand side of any production)

GNF convention used throughout this arc:
    A -> a alpha  (one leading terminal, followed by zero or more
                   nonterminals - the same epsilon/start-symbol exception
                   as CNF applies)

GNF conversion is deliberately SCOPE-LIMITED (spec section 96, explicit
non-negotiable honesty requirement): `convert_to_gnf` only supports CNF
input with no left recursion (direct or indirect) among nonterminals. It
detects left recursion and returns `(None, explanation)` rather than ever
emitting an incorrect "GNF" grammar. `is_gnf`, by contrast, is fully
general and correct for classifying ANY grammar's productions - that is
this arc's primary GNF teaching tool (the "GNF Lens").
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from components.theory_of_computation.toc_cfg_model import (
    Grammar,
    GrammarSymbol,
    GrammarValidationError,
    Production,
)

# ============================================================
# Deterministic ordering helper (never iterate a frozenset directly for
# anything a learner will see or a test will assert against - matches
# the repository's established "never Python set/dict iteration order"
# discipline).
# ============================================================


def canonical_nonterminal_order(grammar: Grammar) -> tuple[GrammarSymbol, ...]:
    """Start symbol first, then every other nonterminal in first-LHS-
    appearance order within `grammar.productions`, then any remaining
    (RHS-only / never-declared-as-LHS) nonterminal in sorted order as a
    final deterministic fallback."""
    seen: list[GrammarSymbol] = []
    seen_set: set[GrammarSymbol] = set()
    if grammar.start in grammar.nonterminals:
        seen.append(grammar.start)
        seen_set.add(grammar.start)
    for p in grammar.productions:
        if p.lhs not in seen_set:
            seen.append(p.lhs)
            seen_set.add(p.lhs)
    remaining = sorted(grammar.nonterminals - seen_set)
    return tuple(seen) + tuple(remaining)


def _fresh_symbol(taken: set[GrammarSymbol], base: str) -> GrammarSymbol:
    """Deterministic fresh-symbol allocator (spec section 40): `base` if
    free, else `base_1`, `base_2`, ... - never collides with anything
    already in `taken` (which the caller must keep updated)."""
    if base not in taken:
        return base
    i = 1
    while f"{base}_{i}" in taken:
        i += 1
    return f"{base}_{i}"


# ============================================================
# Nullable analysis (fixed point) - spec section 33
# ============================================================


def compute_nullable(grammar: Grammar) -> frozenset[GrammarSymbol]:
    """Every nonterminal that can derive epsilon, directly or
    transitively (e.g. A -> B, B -> C, C -> epsilon must mark A nullable;
    A -> BC with B, C both nullable must mark A nullable too). A fixed
    point over `grammar.productions`, iterated until no change - never
    just a one-pass check of direct epsilon productions."""
    nullable: set[GrammarSymbol] = set()
    changed = True
    while changed:
        changed = False
        for p in grammar.productions:
            if p.lhs in nullable:
                continue
            if all(sym in nullable for sym in p.rhs):
                nullable.add(p.lhs)
                changed = True
    return frozenset(nullable)


# ============================================================
# Epsilon elimination - spec section 34
# ============================================================


def eliminate_epsilon(grammar: Grammar) -> Grammar:
    """Remove epsilon productions, generating every combination of
    nullable right-hand-side occurrences being present/absent (never
    naive string replacement). If the start symbol is nullable (i.e.
    epsilon is in the language), keep exactly ONE `start -> epsilon`
    production to preserve it - this is the standard convention that
    avoids silently losing epsilon from the language."""
    nullable = compute_nullable(grammar)
    new_productions: list[Production] = []
    seen: set[tuple[GrammarSymbol, tuple[GrammarSymbol, ...]]] = set()

    for p in grammar.productions:
        if p.is_epsilon():
            continue
        nullable_positions = [i for i, s in enumerate(p.rhs) if s in nullable]
        num_combos = 1 << len(nullable_positions)
        for mask in range(num_combos):
            drop = {pos for bit, pos in enumerate(nullable_positions) if (mask >> bit) & 1}
            new_rhs = tuple(s for i, s in enumerate(p.rhs) if i not in drop)
            if len(new_rhs) == 0:
                continue  # the all-dropped combination IS the epsilon production - already excluded above
            key = (p.lhs, new_rhs)
            if key not in seen:
                seen.add(key)
                new_productions.append(Production(p.lhs, new_rhs))

    if grammar.start in nullable:
        key = (grammar.start, ())
        if key not in seen:
            new_productions.append(Production(grammar.start, ()))

    return Grammar(
        terminals=grammar.terminals, nonterminals=grammar.nonterminals,
        productions=tuple(new_productions), start=grammar.start,
    )


# ============================================================
# Unit production elimination - spec section 35
# ============================================================


def is_unit_production(grammar: Grammar, p: Production) -> bool:
    """A -> B where B is a SINGLE nonterminal - never confused with any
    other short production (spec misconception #14: 'unit production
    means any short production')."""
    return len(p.rhs) == 1 and grammar.is_nonterminal(p.rhs[0])


def unit_pairs(grammar: Grammar) -> dict[GrammarSymbol, frozenset[GrammarSymbol]]:
    """For each nonterminal A, the fixed-point closure of nonterminals B
    (including A itself) reachable purely via a chain of unit
    productions A =>* B. Terminates safely on cycles (A -> B, B -> A)
    since each nonterminal's own closure set is bounded by |V|."""
    order = canonical_nonterminal_order(grammar)
    pairs: dict[GrammarSymbol, set[GrammarSymbol]] = {nt: {nt} for nt in order}
    changed = True
    while changed:
        changed = False
        for p in grammar.productions:
            if is_unit_production(grammar, p):
                b = p.rhs[0]
                before = len(pairs[p.lhs])
                pairs[p.lhs] |= pairs.get(b, {b})
                if len(pairs[p.lhs]) != before:
                    changed = True
    return {k: frozenset(v) for k, v in pairs.items()}


def eliminate_unit_productions(grammar: Grammar) -> Grammar:
    """Remove unit productions by propagating each reachable
    nonterminal's NON-unit productions back up the unit-pair closure -
    the standard, cycle-safe unit-pair-removal algorithm."""
    closure = unit_pairs(grammar)
    order = canonical_nonterminal_order(grammar)
    new_productions: list[Production] = []
    seen: set[tuple[GrammarSymbol, tuple[GrammarSymbol, ...]]] = set()

    for a in order:
        for b in [x for x in order if x in closure[a]]:
            for p in grammar.productions_for(b):
                if is_unit_production(grammar, p):
                    continue
                key = (a, p.rhs)
                if key not in seen:
                    seen.add(key)
                    new_productions.append(Production(a, p.rhs))

    return Grammar(
        terminals=grammar.terminals, nonterminals=grammar.nonterminals,
        productions=tuple(new_productions), start=grammar.start,
    )


# ============================================================
# Productivity analysis (fixed point) - spec section 36
# ============================================================


def compute_productive(grammar: Grammar) -> frozenset[GrammarSymbol]:
    """Every nonterminal that can derive SOME terminal string. A -> a
    (terminal) makes A productive immediately; A -> BC makes A
    productive once BOTH B and C are productive; A -> epsilon makes A
    productive immediately (epsilon is a terminal string). Fixed point -
    never a one-pass check (spec misconception #13: 'a recursive symbol
    is automatically productive' - e.g. A -> AB, B -> B is never marked
    productive by this fixed point, correctly)."""
    productive: set[GrammarSymbol] = set()
    changed = True
    while changed:
        changed = False
        for p in grammar.productions:
            if p.lhs in productive:
                continue
            if all(grammar.is_terminal(s) or s in productive for s in p.rhs):
                productive.add(p.lhs)
                changed = True
    return frozenset(productive)


# ============================================================
# Reachability analysis - spec section 37
# ============================================================


def compute_reachable(grammar: Grammar) -> frozenset[GrammarSymbol]:
    """Every symbol (terminal AND nonterminal) reachable from the start
    symbol by following production right-hand sides - distinct from
    productivity (spec misconception #12: 'reachable and productive mean
    the same thing')."""
    reachable: set[GrammarSymbol] = {grammar.start}
    changed = True
    while changed:
        changed = False
        for p in grammar.productions:
            if p.lhs in reachable:
                for s in p.rhs:
                    if s not in reachable:
                        reachable.add(s)
                        changed = True
    return frozenset(reachable)


def useless_nonterminals(grammar: Grammar) -> frozenset[GrammarSymbol]:
    """Diagnostic classification on the ORIGINAL grammar: nonterminals
    that are not BOTH productive and reachable (computed independently
    of each other, on the grammar as given) - for learner inspection.
    This is NOT the same procedure as `remove_useless_symbols` below,
    which must use a specific two-phase ORDER to be fully correct; this
    function only classifies, it does not transform."""
    productive = compute_productive(grammar)
    reachable = compute_reachable(grammar)
    useful = productive & reachable & grammar.nonterminals
    return grammar.nonterminals - useful


# ============================================================
# Useless-symbol removal - spec section 38 (order-sensitive!)
# ============================================================


def remove_useless_symbols(grammar: Grammar) -> Grammar:
    """Remove non-productive symbols FIRST, then unreachable symbols on
    the RESULT - this specific order (never the reverse, and never a
    single-pass AND of independently-computed sets) is what the classical
    algorithm requires for full correctness: removing non-productive
    symbols can itself make other symbols unreachable, but the reverse
    recomputation is not needed since reachability is computed fresh on
    the already-productive-filtered grammar."""
    productive = compute_productive(grammar)
    if grammar.start not in productive:
        # the grammar generates no strings at all from S - degenerate but
        # well-defined empty-language grammar, never an exception
        return Grammar(terminals=grammar.terminals, nonterminals=frozenset({grammar.start}), productions=(), start=grammar.start)

    step1_nonterminals = grammar.nonterminals & productive
    step1_productions = tuple(
        p for p in grammar.productions
        if p.lhs in productive and all(grammar.is_terminal(s) or s in productive for s in p.rhs)
    )
    step1 = Grammar(terminals=grammar.terminals, nonterminals=step1_nonterminals, productions=step1_productions, start=grammar.start)

    reachable = compute_reachable(step1)
    step2_nonterminals = step1_nonterminals & reachable
    step2_productions = tuple(p for p in step1_productions if p.lhs in reachable)

    return Grammar(terminals=grammar.terminals, nonterminals=step2_nonterminals, productions=step2_productions, start=grammar.start)


# ============================================================
# Transformation history (spec sections 7, 9)
# ============================================================


class TransformationType(Enum):
    ORIGINAL = "ORIGINAL"
    NEW_START_SYMBOL = "NEW_START_SYMBOL"
    EPSILON_ELIMINATION = "EPSILON_ELIMINATION"
    UNIT_ELIMINATION = "UNIT_ELIMINATION"
    USELESS_SYMBOL_REMOVAL = "USELESS_SYMBOL_REMOVAL"
    TERMINAL_ISOLATION = "TERMINAL_ISOLATION"
    BINARIZATION = "BINARIZATION"
    GNF_SUBSTITUTION = "GNF_SUBSTITUTION"


@dataclass(frozen=True)
class GrammarState:
    grammar: Grammar
    transformation_type: TransformationType
    parent: "GrammarState | None"
    productions_added: tuple[Production, ...]
    productions_removed: tuple[Production, ...]
    explanation: str
    metadata: dict


@dataclass(frozen=True)
class TransformationHistory:
    states: tuple[GrammarState, ...]  # states[0] is always the ORIGINAL state

    def final(self) -> GrammarState:
        return self.states[-1]


def _diff_productions(before: Grammar, after: Grammar) -> tuple[tuple[Production, ...], tuple[Production, ...]]:
    before_set = set(before.productions)
    after_set = set(after.productions)
    added = tuple(p for p in after.productions if p not in before_set)
    removed = tuple(p for p in before.productions if p not in after_set)
    return added, removed


def initial_state(grammar: Grammar) -> GrammarState:
    return GrammarState(
        grammar=grammar, transformation_type=TransformationType.ORIGINAL, parent=None,
        productions_added=(), productions_removed=(), explanation="Original grammar.", metadata={},
    )


def make_state(parent: GrammarState, new_grammar: Grammar, ttype: TransformationType, explanation: str, metadata: dict | None = None) -> GrammarState:
    added, removed = _diff_productions(parent.grammar, new_grammar)
    return GrammarState(
        grammar=new_grammar, transformation_type=ttype, parent=parent,
        productions_added=added, productions_removed=removed, explanation=explanation, metadata=metadata or {},
    )


def find_production_origin(history: TransformationHistory, production: Production) -> GrammarState | None:
    """The earliest state in which `production` was newly added - lets a
    UI answer 'how did this production arise?' (spec section 9)."""
    for state in history.states:
        if production in state.productions_added:
            return state
    return None


def apply_epsilon_elimination(state: GrammarState) -> GrammarState:
    nullable = compute_nullable(state.grammar)
    new_g = eliminate_epsilon(state.grammar)
    order = canonical_nonterminal_order(state.grammar)
    nullable_ordered = [nt for nt in order if nt in nullable]
    return make_state(
        state, new_g, TransformationType.EPSILON_ELIMINATION,
        f"Removed epsilon productions after computing the nullable set {nullable_ordered}.",
        metadata={"nullable": nullable_ordered},
    )


def apply_unit_elimination(state: GrammarState) -> GrammarState:
    new_g = eliminate_unit_productions(state.grammar)
    return make_state(
        state, new_g, TransformationType.UNIT_ELIMINATION,
        "Removed unit productions (A -> B) by propagating B's non-unit alternatives back to A.",
    )


def apply_useless_removal(state: GrammarState) -> GrammarState:
    new_g = remove_useless_symbols(state.grammar)
    return make_state(
        state, new_g, TransformationType.USELESS_SYMBOL_REMOVAL,
        "Removed non-productive symbols first, then unreachable symbols on the result.",
    )


def simplify_grammar(grammar: Grammar) -> TransformationHistory:
    """The canonical simplification pipeline order (spec section 13,
    verified, not assumed): epsilon elimination -> unit elimination ->
    useless-symbol removal."""
    s0 = initial_state(grammar)
    s1 = apply_epsilon_elimination(s0)
    s2 = apply_unit_elimination(s1)
    s3 = apply_useless_removal(s2)
    return TransformationHistory(states=(s0, s1, s2, s3))


# ============================================================
# CNF conversion - spec sections 14, 39, 40, 41
# ============================================================


def add_new_start_symbol(grammar: Grammar) -> Grammar:
    """Introduce a fresh start symbol S0 -> S, so the ORIGINAL start
    symbol can safely appear on a right-hand side elsewhere without
    violating CNF's epsilon/start-symbol exception. Always done (harmless
    even when unnecessary), sidestepping a fragile conditional check."""
    taken = set(grammar.nonterminals) | set(grammar.terminals)
    new_start = _fresh_symbol(taken, "S0")
    new_prod = Production(new_start, (grammar.start,))
    return Grammar(
        terminals=grammar.terminals,
        nonterminals=grammar.nonterminals | {new_start},
        productions=(new_prod,) + grammar.productions,
        start=new_start,
    )


def isolate_terminals(grammar: Grammar) -> tuple[Grammar, dict[str, str]]:
    """For any production whose right-hand side has length >= 2 and
    contains a terminal, replace each such terminal with a fresh helper
    nonterminal T_x -> x. Returns (new_grammar, origin_map) where
    origin_map[new_production.text()] explains how that production arose
    (spec section 9's 'click a production, see how it arose')."""
    taken = set(grammar.nonterminals) | set(grammar.terminals)
    new_nonterminals = set(grammar.nonterminals)
    helper_for: dict[GrammarSymbol, GrammarSymbol] = {}
    helper_productions: list[Production] = []
    main_productions: list[Production] = []
    origins: dict[str, str] = {}

    def helper_for_terminal(t: GrammarSymbol) -> GrammarSymbol:
        if t in helper_for:
            return helper_for[t]
        name = _fresh_symbol(taken, f"T_{t}")
        taken.add(name)
        helper_for[t] = name
        new_nonterminals.add(name)
        hp = Production(name, (t,))
        helper_productions.append(hp)
        origins[hp.text()] = f"Introduced to isolate the terminal '{t}' inside a multi-symbol production."
        return name

    for p in grammar.productions:
        if len(p.rhs) < 2:
            main_productions.append(p)
            continue
        new_rhs = tuple(helper_for_terminal(s) if grammar.is_terminal(s) else s for s in p.rhs)
        if new_rhs != p.rhs:
            new_p = Production(p.lhs, new_rhs)
            origins[new_p.text()] = f"Rewritten from '{p.text()}' to isolate its terminal symbol(s)."
            main_productions.append(new_p)
        else:
            main_productions.append(p)

    new_grammar = Grammar(
        terminals=grammar.terminals, nonterminals=frozenset(new_nonterminals),
        productions=tuple(main_productions) + tuple(helper_productions), start=grammar.start,
    )
    return new_grammar, origins


def binarize(grammar: Grammar) -> tuple[Grammar, dict[str, str]]:
    """Decompose every right-hand side longer than two symbols into a
    chain of binary productions using fresh helper nonterminals (spec
    section 41). Assumes `isolate_terminals` has already run, so any
    RHS of length >= 2 here is pure nonterminals."""
    taken = set(grammar.nonterminals) | set(grammar.terminals)
    new_nonterminals = set(grammar.nonterminals)
    new_productions: list[Production] = []
    origins: dict[str, str] = {}

    for p in grammar.productions:
        if len(p.rhs) <= 2:
            new_productions.append(p)
            continue
        symbols = list(p.rhs)
        current_lhs = p.lhs
        while len(symbols) > 2:
            first = symbols.pop(0)
            helper = _fresh_symbol(taken, "X")
            taken.add(helper)
            new_nonterminals.add(helper)
            new_p = Production(current_lhs, (first, helper))
            origins[new_p.text()] = f"Created during long-RHS binary decomposition from: {p.text()}"
            new_productions.append(new_p)
            current_lhs = helper
        tail_p = Production(current_lhs, tuple(symbols))
        origins[tail_p.text()] = f"Created during long-RHS binary decomposition from: {p.text()}"
        new_productions.append(tail_p)

    new_grammar = Grammar(
        terminals=grammar.terminals, nonterminals=frozenset(new_nonterminals),
        productions=tuple(new_productions), start=grammar.start,
    )
    return new_grammar, origins


def convert_to_cnf(grammar: Grammar) -> TransformationHistory:
    """The full CNF pipeline (spec section 39), in the mathematically
    required order: new start symbol -> epsilon elimination -> unit
    elimination -> useless-symbol removal -> terminal isolation ->
    binarization. Each step is its own inspectable `GrammarState`."""
    s0 = initial_state(grammar)

    g1 = add_new_start_symbol(s0.grammar)
    s1 = make_state(
        s0, g1, TransformationType.NEW_START_SYMBOL,
        f"Introduced a fresh start symbol '{g1.start}' so the original start symbol can safely appear on a right-hand side.",
    )

    s2 = apply_epsilon_elimination(s1)
    s3 = apply_unit_elimination(s2)
    s4 = apply_useless_removal(s3)

    g5, origins5 = isolate_terminals(s4.grammar)
    s5 = make_state(
        s4, g5, TransformationType.TERMINAL_ISOLATION,
        "Replaced terminals inside multi-symbol right-hand sides with fresh helper nonterminals.",
        metadata={"production_origins": origins5},
    )

    g6, origins6 = binarize(g5)
    s6 = make_state(
        s5, g6, TransformationType.BINARIZATION,
        "Decomposed right-hand sides longer than two symbols into a chain of binary productions.",
        metadata={"production_origins": origins6},
    )

    return TransformationHistory(states=(s0, s1, s2, s3, s4, s5, s6))


def is_cnf(grammar: Grammar) -> tuple[bool, list[str]]:
    """Semantic CNF validator (spec section 15) - inspects grammar
    structure, never display strings. Returns (is_cnf, violation
    messages); an empty violation list means the grammar IS in CNF."""
    violations: list[str] = []
    start_appears_on_rhs = any(grammar.start in p.rhs for p in grammar.productions)
    for p in grammar.productions:
        if p.is_epsilon():
            if p.lhs != grammar.start:
                violations.append(f"'{p.text()}' - only the start symbol may have an epsilon production in CNF.")
            elif start_appears_on_rhs:
                violations.append(
                    f"'{p.text()}' - the start symbol has an epsilon production but also appears on a "
                    "right-hand side elsewhere, which CNF's epsilon exception forbids."
                )
            continue
        if len(p.rhs) == 1:
            if not grammar.is_terminal(p.rhs[0]):
                violations.append(f"'{p.text()}' - a single-symbol right-hand side must be a terminal in CNF (this is a unit production).")
            continue
        if len(p.rhs) == 2:
            if not all(grammar.is_nonterminal(s) for s in p.rhs):
                violations.append(f"'{p.text()}' - a two-symbol right-hand side must be TWO NONTERMINALS in CNF (this mixes in a terminal).")
            continue
        violations.append(f"'{p.text()}' - right-hand side has {len(p.rhs)} symbols; CNF permits at most two.")
    return len(violations) == 0, violations


# ============================================================
# GNF - spec sections 17, 18, 43, 96 (scope-limited conversion, honestly)
# ============================================================


def is_gnf(grammar: Grammar) -> tuple[bool, list[str]]:
    """Semantic GNF validator, fully general for ANY grammar (this arc's
    primary GNF teaching tool - the 'GNF Lens'). A production is GNF-
    shaped iff it starts with a terminal followed by zero or more
    nonterminals, or is the start symbol's epsilon exception (same
    convention as CNF). Never confuses 'starts with a terminal' with
    merely 'contains a terminal somewhere' (spec misconception #15)."""
    violations: list[str] = []
    start_appears_on_rhs = any(grammar.start in p.rhs for p in grammar.productions)
    for p in grammar.productions:
        if p.is_epsilon():
            if p.lhs != grammar.start:
                violations.append(f"'{p.text()}' - only the start symbol may have an epsilon production in GNF.")
            elif start_appears_on_rhs:
                violations.append(f"'{p.text()}' - the epsilon start-symbol exception requires the start symbol not appear on any right-hand side.")
            continue
        first, rest = p.rhs[0], p.rhs[1:]
        if not grammar.is_terminal(first):
            violations.append(f"'{p.text()}' - a GNF production must BEGIN with a terminal (this one begins with a nonterminal).")
            continue
        if not all(grammar.is_nonterminal(s) for s in rest):
            violations.append(f"'{p.text()}' - after the leading terminal, every remaining symbol must be a nonterminal.")
    return len(violations) == 0, violations


def _leading_nonterminal_graph(grammar: Grammar) -> dict[GrammarSymbol, set[GrammarSymbol]]:
    graph: dict[GrammarSymbol, set[GrammarSymbol]] = {nt: set() for nt in grammar.nonterminals}
    for p in grammar.productions:
        if p.rhs and grammar.is_nonterminal(p.rhs[0]):
            graph[p.lhs].add(p.rhs[0])
    return graph


def has_left_recursion(grammar: Grammar) -> bool:
    """True iff there is a cycle (direct or indirect) in the
    leading-nonterminal graph - i.e. some A =>+ A... Detected via
    depth-first-search coloring; used to decide whether this course's
    scope-limited `convert_to_gnf` can safely proceed."""
    graph = _leading_nonterminal_graph(grammar)
    order = canonical_nonterminal_order(grammar)
    WHITE, GRAY, BLACK = 0, 1, 2
    color: dict[GrammarSymbol, int] = {nt: WHITE for nt in order}

    def visit(node: GrammarSymbol) -> bool:
        color[node] = GRAY
        for nxt in sorted(graph.get(node, ())):
            if color.get(nxt, WHITE) == GRAY:
                return True
            if color.get(nxt, WHITE) == WHITE and visit(nxt):
                return True
        color[node] = BLACK
        return False

    return any(visit(nt) for nt in order if color[nt] == WHITE)


def convert_to_gnf(cnf_grammar: Grammar) -> tuple[Grammar | None, str]:
    """Scope-limited GNF conversion (spec section 96, non-negotiable
    honesty): requires `cnf_grammar` to already be in this course's CNF,
    and requires NO left recursion (direct or indirect). Returns
    (None, explanation) rather than ever emitting an incorrect "GNF"
    grammar when the input falls outside this scope - general GNF
    conversion (with left-recursion elimination) is out of scope for
    this arc's teaching goals."""
    cnf_ok, _ = is_cnf(cnf_grammar)
    if not cnf_ok:
        return None, "GNF conversion in this course requires a grammar already in CNF; the given grammar is not in CNF."
    if has_left_recursion(cnf_grammar):
        return None, (
            "This grammar contains left recursion (direct or indirect), which requires a more advanced "
            "elimination technique outside this course's supported GNF-conversion scope. Use the GNF Lens "
            "to classify individual productions instead."
        )

    graph = _leading_nonterminal_graph(cnf_grammar)
    order = canonical_nonterminal_order(cnf_grammar)
    productions_by_lhs: dict[GrammarSymbol, list[Production]] = {nt: list(cnf_grammar.productions_for(nt)) for nt in order}

    done: set[GrammarSymbol] = set()
    result_order: list[GrammarSymbol] = []

    def topo_visit(node: GrammarSymbol) -> None:
        if node in done:
            return
        done.add(node)
        for nxt in sorted(graph.get(node, ())):
            if nxt != node:
                topo_visit(nxt)
        result_order.append(node)

    for nt in order:
        topo_visit(nt)

    for nt in result_order:
        new_prods: list[Production] = []
        for p in productions_by_lhs[nt]:
            if p.is_epsilon() or (p.rhs and cnf_grammar.is_terminal(p.rhs[0])):
                new_prods.append(p)
            else:
                b = p.rhs[0]
                rest = p.rhs[1:]
                for bp in productions_by_lhs[b]:
                    if bp.is_epsilon():
                        continue  # only the start symbol may carry epsilon; b's epsilon (if any) is not substitutable here
                    new_prods.append(Production(nt, bp.rhs + rest))
        productions_by_lhs[nt] = new_prods

    final_productions = tuple(p for nt in order for p in productions_by_lhs[nt])
    new_grammar = Grammar(terminals=cnf_grammar.terminals, nonterminals=cnf_grammar.nonterminals, productions=final_productions, start=cnf_grammar.start)

    ok, violations = is_gnf(new_grammar)
    if not ok:
        raise GrammarValidationError(f"Internal GNF conversion error - result failed validation: {violations}")
    return new_grammar, "Converted via terminal-leading substitution (no left recursion was present)."
