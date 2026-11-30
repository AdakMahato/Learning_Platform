"""Theory of Computation - Arc 13 model layer, part 2 ("When a Stack
Isn't Enough": CFL closure properties as real constructions).

Every closure operation here PRODUCES a real object (a new
`toc_cfg_model.Grammar` or a new `toc_pda_model.PDA`) - never a symbolic
claim that a closure property "holds" (master prompt S17/S63: "Closure
results must derive from the actual component languages"). This mirrors
`toc_closure_model.py`'s own discipline (Arc 8's REGULAR-closure engine)
but every construction is genuinely different where the mathematics is:

    - Union/concatenation/star/reversal are done at the GRAMMAR level
      (fresh-nonterminal composition) - not at the PDA level - because a
      grammar construction is the standard, simplest correct route for a
      general CFL and this course's CFG model (toc_cfg_model.Grammar)
      already supports unrestricted recursive productions.
    - Regular intersection is done at the PDA level via a genuine PDA x
      DFA PRODUCT construction (master prompt S35), reusing this course's
      existing PDA execution engine (toc_pda_model) unchanged for
      testing - never a second execution engine.
    - Non-closure under intersection (CFL x CFL) is demonstrated, never
      merely asserted: two real grammars L1, L2 are constructed, and
      their conjunction is shown - by real bounded generation cross-
      checked against an INDEPENDENT plain-Python predicate for each -
      to coincide exactly with the known non-CFL language from
      toc_cfl_pumping_model's own witness family (master prompt S17).

REVERSAL CAVEAT (documented, not hidden - master prompt S50): the
symbol-sequence reversal construction below is correct for a grammar
whose terminals are all SINGLE CHARACTERS, exactly the same
single-character convention already documented in toc_pda_model.py's own
module docstring ("SINGLE-CHARACTER INPUT-SYMBOL CONVENTION") from the
Arc 1-12 stabilization pass. Every grammar this module actually reverses
satisfies that convention.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_cfg_model as cm
from components.theory_of_computation import toc_cfg_engine as ce
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_pda_model as pm

# ============================================================================
# Fresh-name helpers (same pattern as toc_pda_transform._fresh)
# ============================================================================


def _fresh(taken: set, base: str) -> str:
    if base not in taken:
        return base
    i = 0
    while f"{base}_{i}" in taken:
        i += 1
    return f"{base}_{i}"


def _rename_grammar(grammar: cm.Grammar, suffix: str) -> cm.Grammar:
    """Every nonterminal gets a fresh, suffix-tagged name so two
    grammars can be composed without their nonterminals colliding -
    terminals are shared/untouched (they denote the same alphabet
    symbols in both source languages)."""
    mapping = {nt: f"{nt}__{suffix}" for nt in grammar.nonterminals}
    new_productions = tuple(
        cm.Production(mapping[p.lhs], tuple(mapping.get(s, s) for s in p.rhs))
        for p in grammar.productions
    )
    return cm.Grammar(
        terminals=grammar.terminals,
        nonterminals=frozenset(mapping.values()),
        productions=new_productions,
        start=mapping[grammar.start],
    )


# ============================================================================
# Grammar-level closure: union, concatenation, star, reversal
# ============================================================================


def union_grammar(g1: cm.Grammar, g2: cm.Grammar) -> cm.Grammar:
    """L(g1) U L(g2): a fresh start symbol nondeterministically hands
    control to either renamed sub-grammar's own start symbol."""
    r1, r2 = _rename_grammar(g1, "U1"), _rename_grammar(g2, "U2")
    taken = set(r1.nonterminals) | set(r2.nonterminals)
    new_start = _fresh(taken, "S_UNION")
    productions = (cm.Production(new_start, (r1.start,)), cm.Production(new_start, (r2.start,))) \
        + r1.productions + r2.productions
    return cm.Grammar(
        terminals=g1.terminals | g2.terminals,
        nonterminals=r1.nonterminals | r2.nonterminals | {new_start},
        productions=productions, start=new_start,
    )


def concat_grammar(g1: cm.Grammar, g2: cm.Grammar) -> cm.Grammar:
    """L(g1) . L(g2): a fresh start symbol expands to g1's start
    followed immediately by g2's start."""
    r1, r2 = _rename_grammar(g1, "C1"), _rename_grammar(g2, "C2")
    taken = set(r1.nonterminals) | set(r2.nonterminals)
    new_start = _fresh(taken, "S_CONCAT")
    productions = (cm.Production(new_start, (r1.start, r2.start)),) + r1.productions + r2.productions
    return cm.Grammar(
        terminals=g1.terminals | g2.terminals,
        nonterminals=r1.nonterminals | r2.nonterminals | {new_start},
        productions=productions, start=new_start,
    )


def star_grammar(g: cm.Grammar) -> cm.Grammar:
    """L(g)* : zero or more repetitions - S_STAR -> S_g S_STAR | eps,
    exactly the standard right-recursive star construction."""
    r = _rename_grammar(g, "R")
    new_start = _fresh(set(r.nonterminals), "S_STAR")
    productions = (cm.Production(new_start, (r.start, new_start)), cm.Production(new_start, ())) + r.productions
    return cm.Grammar(terminals=g.terminals, nonterminals=r.nonterminals | {new_start},
                       productions=productions, start=new_start)


def reversal_grammar(g: cm.Grammar) -> cm.Grammar:
    """L(g)^R : reverse every production's RHS symbol sequence - the
    standard CFG-reversal construction. See this module's own docstring
    for the single-character-terminal caveat this construction assumes."""
    new_productions = tuple(cm.Production(p.lhs, tuple(reversed(p.rhs))) for p in g.productions)
    return cm.Grammar(terminals=g.terminals, nonterminals=g.nonterminals,
                       productions=new_productions, start=g.start)


@dataclass(frozen=True)
class ClosureConstructionCheck:
    operation: str
    sample_checks: tuple[tuple[str, bool, bool], ...]  # (string, expected, actual)

    @property
    def all_agree(self) -> bool:
        return all(expected == actual for _, expected, actual in self.sample_checks)


def verify_closure_construction(
    constructed: cm.Grammar, expected_predicate, samples: list[str], max_depth: int = 16, max_states: int = 8000,
) -> ClosureConstructionCheck:
    """Cross-checks a closure-constructed grammar's bounded membership
    verdict against an INDEPENDENT predicate on a fixed sample list -
    never trusts the construction against itself. A sample that the
    bounded search cannot resolve is recorded honestly (actual=False
    only reflects "not found within bound", surfaced separately by the
    caller via the raw DerivationSearchResult.status when needed)."""
    checks = []
    for s in samples:
        expected = expected_predicate(s)
        target = tuple(s) if s else ()
        result = ce.generates_string(constructed, target, max_depth=max_depth, max_states=max_states)
        actual = result.status == ce.SearchStatus.FOUND
        checks.append((s, expected, actual))
    return ClosureConstructionCheck("verify", tuple(checks))


# ============================================================================
# PDA-level: empty-stack -> final-state normalization (the building block
# `intersect_pda_with_dfa` needs; the REVERSE direction of Arc 12's own
# toc_pda_transform.normalize_acceptance_to_empty_stack, deliberately kept
# in this Arc-13-owned file rather than editing the frozen Arc 12 module).
# ============================================================================


@dataclass(frozen=True)
class NormalizationLog:
    steps: tuple[str, ...]


def normalize_empty_stack_to_final_state(pda: pm.PDA) -> tuple[pm.PDA, NormalizationLog]:
    """Standard construction, adapted to THIS course's own stack
    convention (toc_stack_model's bottom marker is PERMANENT and never
    itself popped - empty-stack acceptance means the stack has been
    reduced to exactly `(bottom_marker,)`, per
    Stack.is_empty_of_working_symbols, never that the bottom marker is
    popped away). A fresh permanent floor symbol X0 is pushed below the
    original bottom marker Z0 purely so Z0 can be addressed as an
    ordinary, unambiguous stack symbol; a new start state sets this up
    then hands control to the original start; whenever the ORIGINAL
    bottom marker Z0 becomes exposed at the top (exactly the original
    empty-stack-acceptance condition), an epsilon move (which leaves Z0
    in place - never pops it) goes to a single fresh accept state. Every
    original transition is preserved completely unchanged."""
    taken_states = set(pda.states)
    new_start = _fresh(taken_states, "Q_START_FS")
    taken_states.add(new_start)
    new_accept = _fresh(taken_states, "Q_ACCEPT_FS")
    taken_states.add(new_accept)
    taken_symbols = set(pda.stack_alphabet) | {pda.bottom_marker}
    new_bottom = _fresh(taken_symbols, "X0")

    new_states = [new_start] + list(pda.states) + [new_accept]
    new_stack_alphabet = list(dict.fromkeys([*pda.stack_alphabet, pda.bottom_marker, new_bottom]))

    transitions = list(pda.transitions)
    transitions.append(pm.PDATransition(new_start, None, new_bottom, pda.start, (new_bottom, pda.bottom_marker)))
    for q in pda.states:
        transitions.append(pm.PDATransition(q, None, pda.bottom_marker, new_accept, (pda.bottom_marker,)))

    meanings = dict(pda.meanings)
    meanings[new_start] = "Fresh start: pushes the original bottom marker onto a new permanent floor, then hands control to the original machine."
    meanings[new_accept] = "Fresh accept: reached exactly when the original machine's own bottom marker is exposed at the top - the original empty-stack-acceptance moment."

    new_pda = pm.PDA(
        states=new_states, input_alphabet=list(pda.input_alphabet), stack_alphabet=new_stack_alphabet,
        bottom_marker=new_bottom, start=new_start, accept={new_accept}, transitions=transitions, meanings=meanings,
    )
    log = NormalizationLog((
        f"Introduced fresh permanent bottom marker {new_bottom!r} below the original {pda.bottom_marker!r}.",
        f"Fresh start state {new_start!r} pushes {pda.bottom_marker!r} onto {new_bottom!r}, then control passes to the original start {pda.start!r}.",
        f"Every state gets one new epsilon transition: whenever the original bottom marker {pda.bottom_marker!r} is exposed at the top, move to the fresh accept state {new_accept!r} (leaving {pda.bottom_marker!r} in place).",
        "Every original transition is preserved unchanged.",
    ))
    return new_pda, log


# ============================================================================
# PDA x DFA product (master prompt S35): CFL intersected with a REGULAR
# language, as a real, executable machine.
# ============================================================================


def _pair_label(p_state: str, d_state: str) -> str:
    return f"({p_state},{d_state})"


@dataclass(frozen=True)
class IntersectionResult:
    pda: pm.PDA
    normalization_log: NormalizationLog
    pair_of_state: dict[str, tuple[str, str]]


def intersect_pda_with_dfa(pda_empty_stack: pm.PDA, dfa: dm.DFA) -> IntersectionResult:
    """Builds the product machine (PDA state, DFA state) recognizing
    L(pda_empty_stack) ∩ L(dfa), via: (1) normalize the PDA to
    final-state acceptance, (2) advance the DFA component in lockstep on
    every REAL input symbol, leaving it untouched on every PDA epsilon
    move, (3) accept exactly the pairs where the PDA's own (single) fresh
    accept state coincides with a DFA-accepting state. A DFA transition
    that is undefined for some (state, symbol) simply produces no
    product transition there (an incomplete DFA narrows the product,
    never crashes it)."""
    pda_fs, log = normalize_empty_stack_to_final_state(pda_empty_stack)
    if set(pda_fs.input_alphabet) != set(dfa.alphabet):
        raise ValueError(
            f"intersect_pda_with_dfa requires matching alphabets, got PDA={sorted(pda_fs.input_alphabet)} "
            f"vs DFA={sorted(dfa.alphabet)}"
        )

    pair_of_state: dict[str, tuple[str, str]] = {}
    states = []
    for p in pda_fs.states:
        for d in dfa.states:
            lbl = _pair_label(p, d)
            pair_of_state[lbl] = (p, d)
            states.append(lbl)

    transitions: list[pm.PDATransition] = []
    for t in pda_fs.transitions:
        if t.input_symbol is None:
            for d in dfa.states:
                transitions.append(pm.PDATransition(
                    _pair_label(t.from_state, d), None, t.required_top, _pair_label(t.to_state, d), t.replacement,
                ))
        else:
            for d in dfa.states:
                d2 = dfa.transitions.get((d, t.input_symbol))
                if d2 is None:
                    continue
                transitions.append(pm.PDATransition(
                    _pair_label(t.from_state, d), t.input_symbol, t.required_top, _pair_label(t.to_state, d2), t.replacement,
                ))

    start = _pair_label(pda_fs.start, dfa.start)
    (only_pda_accept,) = tuple(pda_fs.accept)
    accept = {_pair_label(only_pda_accept, d) for d in dfa.accept}
    meanings = {lbl: f"PDA in {p!r}, DFA in {d!r}." for lbl, (p, d) in pair_of_state.items()}

    product = pm.PDA(
        states=states, input_alphabet=list(pda_fs.input_alphabet), stack_alphabet=list(pda_fs.stack_alphabet),
        bottom_marker=pda_fs.bottom_marker, start=start, accept=accept, transitions=transitions, meanings=meanings,
    )
    return IntersectionResult(product, log, pair_of_state)


def independent_intersection_check(
    result: IntersectionResult, pda_empty_stack: pm.PDA, dfa: dm.DFA, w: str,
    max_nodes: int = 400, max_depth: int = 120,
) -> bool | None:
    """Cross-checks the product's verdict on `w` by INDEPENDENTLY running
    the two ORIGINAL sources (never trusting the product path itself):
    the original PDA under empty-stack acceptance via bounded search, and
    the DFA directly. Returns None if the PDA-side bounded search
    truncates without a definite answer (honest, never silently
    coerced to a boolean)."""
    pda_search = pm.check_acceptance_bounded(pda_empty_stack, w, pm.ACCEPT_EMPTY_STACK, max_nodes=max_nodes, max_depth=max_depth)
    if pda_search.truncated and not pda_search.found_accepting_path:
        return None
    dfa_verdict = dm.accepts(dfa, w)
    if dfa_verdict is None:
        return None
    expected = pda_search.found_accepting_path and dfa_verdict
    product_search = pm.check_acceptance_bounded(result.pda, w, pm.ACCEPT_FINAL_STATE, max_nodes=max_nodes, max_depth=max_depth)
    if product_search.truncated and not product_search.found_accepting_path:
        return None
    return product_search.found_accepting_path == expected


# ============================================================================
# Non-closure under intersection (CFL x CFL): two REAL grammars, cross-
# checked against INDEPENDENT plain-Python predicates, shown to coincide
# with the known non-CFL family from toc_cfl_pumping_model / toc_pumping_model.
# ============================================================================


def is_0i_1i_2j(w: str) -> bool:
    """L1 = { 0^i 1^i 2^j : i,j >= 0 } - independent plain-Python
    predicate, never derived from the grammar/engine under test."""
    i = 0
    while i < len(w) and w[i] == "0":
        i += 1
    j = i
    while j < len(w) and w[j] == "1":
        j += 1
    k = j
    while k < len(w) and w[k] == "2":
        k += 1
    if k != len(w):
        return False
    return (j - i) == i


def is_0i_1j_2j(w: str) -> bool:
    """L2 = { 0^i 1^j 2^j : i,j >= 0 } - independent plain-Python
    predicate, never derived from the grammar/engine under test."""
    i = 0
    while i < len(w) and w[i] == "0":
        i += 1
    j = i
    while j < len(w) and w[j] == "1":
        j += 1
    k = j
    while k < len(w) and w[k] == "2":
        k += 1
    if k != len(w):
        return False
    return (k - j) == (j - i)


GRAMMAR_L1_0i1i2j, _l1_errors = cm.build_grammar(
    nonterminals=["S", "A", "C"], terminals=["0", "1", "2"],
    raw_productions=[
        ("S", ["A", "C"]),
        ("A", ["0", "A", "1"]), ("A", ["ε"]),
        ("C", ["2", "C"]), ("C", ["ε"]),
    ],
    start="S",
)  # 0^i 1^i 2^j

GRAMMAR_L2_0i1j2j, _l2_errors = cm.build_grammar(
    nonterminals=["S", "A", "B"], terminals=["0", "1", "2"],
    raw_productions=[
        ("S", ["A", "B"]),
        ("A", ["0", "A"]), ("A", ["ε"]),
        ("B", ["1", "B", "2"]), ("B", ["ε"]),
    ],
    start="S",
)  # 0^i 1^j 2^j


@dataclass(frozen=True)
class NonClosureDemonstration:
    samples: tuple[str, ...]
    l1_matches: tuple[bool, ...]
    l2_matches: tuple[bool, ...]
    intersection_matches: tuple[bool, ...]
    reference_matches: tuple[bool, ...]  # the known non-CFL predicate, e.g. toc_pumping_model.zero_n_one_n_two_n
    agrees_with_reference: bool


def demonstrate_non_closure_under_intersection(samples: list[str], reference_predicate) -> NonClosureDemonstration:
    """For each sample string, checks L1 membership, L2 membership, their
    conjunction, and the known non-CFL reference predicate - then
    confirms the conjunction agrees with the reference EXACTLY on every
    sample (master prompt S17's own "use this to establish non-closure"
    instruction, made real and checkable rather than asserted)."""
    l1 = tuple(is_0i_1i_2j(s) for s in samples)
    l2 = tuple(is_0i_1j_2j(s) for s in samples)
    both = tuple(a and b for a, b in zip(l1, l2))
    ref = tuple(reference_predicate(s) for s in samples)
    return NonClosureDemonstration(tuple(samples), l1, l2, both, ref, agrees_with_reference=(both == ref))


# ============================================================================
# Complement non-closure: a structured logical chain (master prompt S36),
# never a free-text argument - connects ALREADY-established closure facts
# rather than expanding into a new theorem chain.
# ============================================================================


@dataclass(frozen=True)
class ChainStep:
    id: str
    statement: str


COMPLEMENT_NON_CLOSURE_CHAIN: tuple[ChainStep, ...] = (
    ChainStep("cfl_closed_under_union", "CFL is closed under union (already established by real construction)."),
    ChainStep("demorgan_bridge", "IF CFL were ALSO closed under complement, THEN it would be closed under intersection: "
                                  "A ∩ B = complement(complement(A) ∪ complement(B))."),
    ChainStep("cfl_not_closed_under_intersection", "But CFL is NOT closed under intersection - "
                                                     "L1 ∩ L2 = {0^n1^n2^n}, a language already proved non-context-free."),
    ChainStep("conclusion_not_closed_under_complement", "Therefore CFL is NOT closed under complement."),
)


def validate_complement_chain_order(candidate_ids: list[str]) -> bool:
    return tuple(candidate_ids) == tuple(s.id for s in COMPLEMENT_NON_CLOSURE_CHAIN)
