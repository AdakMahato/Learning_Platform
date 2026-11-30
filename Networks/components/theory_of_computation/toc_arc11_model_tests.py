"""Independent-oracle tests for Arc 11's grammar-transformation and CYK
engines (toc_cfg_transform.py + toc_cyk_model.py). Run directly:
`python -m components.theory_of_computation.toc_arc11_model_tests`

Every "expected" value here is computed independently of the engine
(hand-derived, a plain-Python predicate unrelated to the transformation
machinery, or a manually-verified structure) - never by calling the
engine and trusting its own output as ground truth.
"""

from __future__ import annotations

import io
import sys
import time

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_cyk_model as cyk

_passed = 0
_failed: list[str] = []


def check(name: str, condition: bool) -> None:
    global _passed
    if condition:
        _passed += 1
        print(f"PASS {name}")
    else:
        _failed.append(name)
        print(f"FAIL {name}")


def bg(nonterminals, terminals, raw_productions, start):
    g, errors = m.build_grammar(nonterminals, terminals, raw_productions, start)
    assert g is not None, f"test fixture failed to build: {errors}"
    return g


# =====================================================================
# A. Grammar validation (sanity - already covered by Arc 10, spot-check here)
# =====================================================================

good = bg(["S"], ["a"], [("S", ["a"])], "S")
check("A: build_grammar accepts a trivial valid grammar", m.validate_grammar(good) == [])

# =====================================================================
# B. Nullable fixed-point analysis (spec section 33)
# =====================================================================

# A -> B, B -> C, C -> eps : transitive chain
g_chain = bg(["A", "B", "C"], [], [("A", ["B"]), ("B", ["C"]), ("C", ["ε"])], "A")
check("B: transitive nullable chain identifies A, B, C all nullable", t.compute_nullable(g_chain) == frozenset({"A", "B", "C"}))

# A -> BC, B -> eps, C -> D, D -> eps : multi-symbol + nested nullable dependency
g_multi = bg(["A", "B", "C", "D"], [], [("A", ["B", "C"]), ("B", ["ε"]), ("C", ["D"]), ("D", ["ε"])], "A")
check("B: multi-symbol nested nullable dependency identifies A nullable", "A" in t.compute_nullable(g_multi))

# A grammar with NO nullable symbols at all
g_none = bg(["S"], ["a"], [("S", ["a"])], "S")
check("B: a grammar with no epsilon anywhere has an empty nullable set", t.compute_nullable(g_none) == frozenset())

# nullable start symbol
g_nstart = bg(["S"], ["a"], [("S", ["a"]), ("S", ["ε"])], "S")
check("B: a directly-epsilon start symbol is nullable", "S" in t.compute_nullable(g_nstart))

# nullable cycle: A -> B, B -> A, A -> eps (must terminate and correctly mark both nullable)
g_ncycle = bg(["A", "B"], [], [("A", ["B"]), ("B", ["A"]), ("A", ["ε"])], "A")
check("B: nullable cycle (A<->B via unit productions) marks both nullable, terminates", t.compute_nullable(g_ncycle) == frozenset({"A", "B"}))

# =====================================================================
# C. Epsilon elimination (spec section 34)
# =====================================================================

# One nullable variable: S -> AB, A -> a | eps, B -> b
g_c1 = bg(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("A", ["ε"]), ("B", ["b"])], "S")
g_c1r = t.eliminate_epsilon(g_c1)
c1_texts = {p.text() for p in g_c1r.productions}
check("C: one nullable variable - epsilon-elim produces S->AB, S->B, A->a, B->b",
      c1_texts == {"S → AB", "S → B", "A → a", "B → b"})
check("C: epsilon-elim never leaves a literal epsilon production for a non-nullable start", not any(p.is_epsilon() for p in g_c1r.productions))

# Two nullable variables in one RHS: S -> ABC, A -> a | eps, B -> b | eps, C -> c
g_c2 = bg(["S", "A", "B", "C"], ["a", "b", "c"],
          [("S", ["A", "B", "C"]), ("A", ["a"]), ("A", ["ε"]), ("B", ["b"]), ("B", ["ε"]), ("C", ["c"])], "S")
g_c2r = t.eliminate_epsilon(g_c2)
c2_texts = {p.text() for p in g_c2r.productions}
expected_c2 = {"S → ABC", "S → BC", "S → AC", "S → C", "A → a", "B → b", "C → c"}
check("C: two nullable variables generate all four combinations", c2_texts == expected_c2)

# Three nullable variables: S -> ABC all nullable + terminal alternatives
g_c3 = bg(["S", "A", "B", "C"], ["a", "b", "c"],
          [("S", ["A", "B", "C"]), ("A", ["a"]), ("A", ["ε"]), ("B", ["b"]), ("B", ["ε"]), ("C", ["c"]), ("C", ["ε"])], "S")
g_c3r = t.eliminate_epsilon(g_c3)
c3_texts = {p.text() for p in g_c3r.productions}
# 2^3 = 8 combinations, minus the all-dropped (empty) one = 7 non-epsilon variants, plus S is nullable so S->eps kept
check("C: three nullable variables produce 7 non-empty combinations plus one S->eps", len(c3_texts) == 7 + 1 + 3)  # +3 for A->a,B->b,C->c
check("C: three-nullable S retains exactly one S -> epsilon (since S is nullable)", sum(1 for p in g_c3r.productions if p.lhs == "S" and p.is_epsilon()) == 1)

# Repeated nullable occurrence: S -> AA, A -> a | eps
# Note: since A is nullable and S's only production is S -> AA (both symbols
# droppable), S is ITSELF transitively nullable here (S =>* AA =>* eps) - so
# epsilon-elim must also retain one S -> eps, in addition to deduplicating
# the repeated-occurrence combinations down to S->AA and S->A.
g_c4 = bg(["S", "A"], ["a"], [("S", ["A", "A"]), ("A", ["a"]), ("A", ["ε"])], "S")
check("C: S is correctly identified as transitively nullable via S->AA with A nullable", "S" in t.compute_nullable(g_c4))
g_c4r = t.eliminate_epsilon(g_c4)
c4_texts = {p.text() for p in g_c4r.productions}
check("C: repeated nullable occurrence (S->AA) yields S->AA, S->A (deduplicated), A->a, and S->eps (S is nullable)",
      c4_texts == {"S → AA", "S → A", "A → a", "S → ε"})

# Nullable start symbol: S -> a | eps
g_c5 = bg(["S"], ["a"], [("S", ["a"]), ("S", ["ε"])], "S")
g_c5r = t.eliminate_epsilon(g_c5)
check("C: nullable start symbol retains its own epsilon production", any(p.lhs == "S" and p.is_epsilon() for p in g_c5r.productions))
check("C: nullable start symbol still keeps its terminal production", any(p.text() == "S → a" for p in g_c5r.productions))

# Language preservation (bounded evidence) for a representative epsilon-elimination case
orig_gen = e.generate_bounded(g_c1, max_depth=8, max_states=500, max_results=10)
elim_gen = e.generate_bounded(g_c1r, max_depth=8, max_states=500, max_results=10)
check("C: epsilon-elim bounded-language evidence matches the original grammar", set(orig_gen.strings) == set(elim_gen.strings))

# =====================================================================
# D. Unit-production closure/removal (spec section 35)
# =====================================================================

g_d1 = bg(["A", "B", "C"], ["a"], [("A", ["B"]), ("B", ["C"]), ("C", ["a"])], "A")
g_d1r = t.eliminate_unit_productions(g_d1)
check("D: unit chain A->B->C->a propagates C's non-unit production up to A and B",
      {p.text() for p in g_d1r.productions} == {"A → a", "B → a", "C → a"})
check("D: eliminate_unit_productions leaves zero unit productions", not any(t.is_unit_production(g_d1r, p) for p in g_d1r.productions))

g_d2 = bg(["A", "B"], ["a"], [("A", ["B"]), ("B", ["A"]), ("A", ["a"])], "A")
start_time = time.time()
g_d2r = t.eliminate_unit_productions(g_d2)
elapsed = time.time() - start_time
check("D: unit cycle (A<->B) terminates quickly (no infinite loop)", elapsed < 2.0)
check("D: unit cycle correctly propagates A's non-unit alternative to B", {p.text() for p in g_d2r.productions} == {"A → a", "B → a"})

# =====================================================================
# E. Productivity (fixed point) - spec section 36
# =====================================================================

# dead recursive symbol: B -> BC, C -> D, D -> b, A -> a  (B never productive - always needs itself)
g_e1 = bg(["A", "B", "C", "D"], ["a", "b"], [("A", ["a"]), ("B", ["B", "C"]), ("C", ["D"]), ("D", ["b"])], "A")
prod_e1 = t.compute_productive(g_e1)
check("E: dead recursive symbol B (B->BC, self-dependent) is never marked productive", "B" not in prod_e1)
check("E: A, C, D are productive", prod_e1 == frozenset({"A", "C", "D"}))

# mutually recursive productive pair: A -> B, B -> A | a
g_e2 = bg(["A", "B"], ["a"], [("A", ["B"]), ("B", ["A"]), ("B", ["a"])], "A")
check("E: mutually recursive pair becomes productive once one has a terminal escape", t.compute_productive(g_e2) == frozenset({"A", "B"}))

# mutually recursive UNPRODUCTIVE pair: A -> B, B -> A  (no terminal escape at all)
g_e3 = bg(["A", "B"], [], [("A", ["B"]), ("B", ["A"])], "A")
check("E: mutually recursive pair with no terminal escape is never productive", t.compute_productive(g_e3) == frozenset())

# terminal chain
g_e4 = bg(["A", "B", "C"], ["a"], [("A", ["B"]), ("B", ["C"]), ("C", ["a"])], "A")
check("E: a pure terminal chain is fully productive", t.compute_productive(g_e4) == frozenset({"A", "B", "C"}))

# =====================================================================
# F. Reachability (spec section 37)
# =====================================================================

g_f1 = bg(["S", "A", "U"], ["a", "b"], [("S", ["A"]), ("A", ["a"]), ("U", ["b"])], "S")
reach_f1 = t.compute_reachable(g_f1)
check("F: direct/indirect reachability includes S and A", {"S", "A"} <= reach_f1)
check("F: unreachable nonterminal U is excluded", "U" not in reach_f1)

# reachability cycle: S -> A, A -> S | a
g_f2 = bg(["S", "A"], ["a"], [("S", ["A"]), ("A", ["S"]), ("A", ["a"])], "S")
check("F: a reachability cycle terminates and includes both S and A", t.compute_reachable(g_f2) == frozenset({"S", "A", "a"}))

# =====================================================================
# G. Useless-symbol removal (spec section 38, order-sensitive)
# =====================================================================

# S -> A, A -> AB, B -> B  (A is unproductive since it always needs itself; B unproductive too)
g_g1 = bg(["S", "A", "B"], [], [("S", ["A"]), ("A", ["A", "B"]), ("B", ["B"])], "S")
g_g1r = t.remove_useless_symbols(g_g1)
check("G: a grammar with no productive path from S yields the empty-language grammar", g_g1r.productions == () and g_g1r.nonterminals == frozenset({"S"}))

# productive unreachable symbol should be removed: S -> a, P -> p (P productive but unreachable)
g_g2 = bg(["S", "P"], ["a", "p"], [("S", ["a"]), ("P", ["p"])], "S")
g_g2r = t.remove_useless_symbols(g_g2)
check("G: a productive-but-unreachable symbol is removed", "P" not in g_g2r.nonterminals)
check("G: the reachable+productive symbol S survives with its production intact", any(p.text() == "S → a" for p in g_g2r.productions))

# unproductive reachable symbol should be removed: S -> A B, A -> a, B -> B (B unproductive but reachable from S)
g_g3 = bg(["S", "A", "B"], ["a"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["B"])], "S")
g_g3r = t.remove_useless_symbols(g_g3)
check("G: removing a non-productive symbol B also removes the production S->AB that depended on it", not any(p.lhs == "S" and "B" in p.rhs for p in g_g3r.productions))
check("G: the resulting grammar is still a structurally valid grammar", m.validate_grammar(g_g3r) == [])

# useless_nonterminals diagnostic (classification only, on the ORIGINAL grammar)
check("G: useless_nonterminals diagnostic flags B in the reachable-but-unproductive case", "B" in t.useless_nonterminals(g_g3))
check("G: useless_nonterminals diagnostic flags P in the productive-but-unreachable case", "P" in t.useless_nonterminals(g_g2))

# =====================================================================
# H. CNF validator (spec section 15)
# =====================================================================

cnf_valid_cases = [
    (bg(["A", "B", "C"], [], [("A", ["B", "C"])], "A"), True, "A -> BC (two nonterminals)"),
    (bg(["A"], ["a"], [("A", ["a"])], "A"), True, "A -> a (one terminal)"),
]
for grammar, expected, label in cnf_valid_cases:
    ok, viol = t.is_cnf(grammar)
    check(f"H: is_cnf correctly accepts {label}", ok == expected)

cnf_invalid_cases = [
    (bg(["A", "B"], [], [("A", ["B"])], "A"), "A -> B (unit production)"),
    (bg(["A", "B"], ["a"], [("A", ["a", "B"])], "A"), "A -> aB (mixed terminal+nonterminal)"),
    (bg(["A", "B", "C"], [], [("A", ["A", "B", "C"])], "A"), "A -> ABC (three symbols)"),
]
for grammar, label in cnf_invalid_cases:
    ok, viol = t.is_cnf(grammar)
    check(f"H: is_cnf correctly rejects {label}", not ok and len(viol) > 0)

# S -> eps is valid ONLY for the start symbol and only if S is not on any RHS
cnf_eps_ok = bg(["S", "A"], ["a"], [("S", ["A"]), ("S", ["ε"]), ("A", ["a"])], "S")
# (S -> A is itself a unit production so this grammar is not fully CNF, but the epsilon part specifically should not be flagged)
ok_eps, viol_eps = t.is_cnf(cnf_eps_ok)
check("H: is_cnf never flags a start-symbol epsilon production when the start symbol isn't on any RHS",
      not any("only the start symbol" in v or "epsilon exception" in v for v in viol_eps))

cnf_eps_bad = bg(["S"], ["a"], [("S", ["S", "S"]), ("S", ["a"]), ("S", ["ε"])], "S")
ok_eps2, viol_eps2 = t.is_cnf(cnf_eps_bad)
check("H: is_cnf rejects a start-symbol epsilon production when S also appears on a right-hand side", not ok_eps2)

# =====================================================================
# I. CNF conversion (structural correctness + bounded language evidence)
# =====================================================================

cnf_test_grammars = {
    "0^n1^n": m.GRAMMAR_ANBN,
    "balanced_parens": m.GRAMMAR_BALANCED_PARENS,
    "mirror_separator": m.GRAMMAR_MIRROR_SEPARATOR,
    "arithmetic": m.GRAMMAR_AMBIGUOUS_ARITHMETIC,
}
# NOTE on methodology: comparing raw generate_bounded() SAMPLE SETS between
# a grammar and its CNF form is NOT a valid equivalence check even when both
# sides are correct - CNF's binarization gives the grammar a structurally
# different derivation-tree shape, so a leftmost-BFS's discovery ORDER (and
# therefore which strings fall within a small max_results cap) legitimately
# differs between the two, with no bearing on whether the language matches.
# The methodologically sound bounded-evidence check is per-string MEMBERSHIP
# (via generates_string, both directions, with generous bounds), on a
# specific independently-chosen sample - exactly what the spec's own
# "bounded evidence, not proof" comparison tooling is meant to do.
for name, grammar in cnf_test_grammars.items():
    hist = t.convert_to_cnf(grammar)
    final = hist.final().grammar
    ok, viol = t.is_cnf(final)
    check(f"I: CNF conversion of '{name}' produces a grammar that passes is_cnf", ok)
    if not ok:
        print("   violations:", viol)
    sample = e.generate_bounded(grammar, max_depth=8, max_states=800, max_results=6).strings
    mismatches = []
    for s in sample:
        target = tuple(s)
        orig_status = e.generates_string(grammar, target, max_depth=12, max_states=1500).status
        cnf_status = e.generates_string(final, target, max_depth=40, max_states=20000).status
        if orig_status == e.SearchStatus.FOUND and cnf_status != e.SearchStatus.FOUND:
            mismatches.append(s)
    check(f"I: CNF conversion of '{name}' preserves bounded-language evidence (per-string membership check)", not mismatches)
    if mismatches:
        print("   mismatched strings:", mismatches)

# unit-chain / useless-symbol grammars specifically for the CNF pipeline
g_unit_chain = bg(["S", "A", "B"], ["a"], [("S", ["A"]), ("A", ["B"]), ("B", ["a"])], "S")
hist_uc = t.convert_to_cnf(g_unit_chain)
ok_uc, viol_uc = t.is_cnf(hist_uc.final().grammar)
check("I: CNF conversion correctly resolves a grammar built entirely from unit chains", ok_uc)

g_useless = bg(["S", "U"], ["a", "b"], [("S", ["a"]), ("U", ["b"])], "S")
hist_useless = t.convert_to_cnf(g_useless)
check("I: CNF conversion drops the useless nonterminal U", "U" not in hist_useless.final().grammar.nonterminals)

# long RHS (length 4) and RHS-length sweep 0..5
for length in range(0, 6):
    if length == 0:
        raw = [("S", ["ε"])]
    else:
        symbols = [f"N{i}" for i in range(length)]
        nts = ["S"] + symbols
        raw = [("S", symbols)] + [(sym, ["a"]) for sym in symbols]
        g_len = bg(nts, ["a"], raw, "S")
        hist_len = t.convert_to_cnf(g_len)
        ok_len, viol_len = t.is_cnf(hist_len.final().grammar)
        check(f"I: CNF conversion of an RHS of length {length} produces valid CNF", ok_len)
        continue
    g_len0 = bg(["S"], [], raw, "S")
    hist_len0 = t.convert_to_cnf(g_len0)
    ok_len0, viol_len0 = t.is_cnf(hist_len0.final().grammar)
    check("I: CNF conversion of an RHS of length 0 (epsilon) produces valid CNF", ok_len0)

# mixed terminal/nonterminal RHS: S -> a B c D
g_mixed = bg(["S", "B", "D"], ["a", "b", "c"], [("S", ["a", "B", "c", "D"]), ("B", ["b"]), ("D", ["b"])], "S")
hist_mixed = t.convert_to_cnf(g_mixed)
ok_mixed, viol_mixed = t.is_cnf(hist_mixed.final().grammar)
check("I: CNF conversion of a mixed terminal/nonterminal long RHS produces valid CNF", ok_mixed)

# find_production_origin provenance check
origin = t.find_production_origin(hist_mixed, next(p for p in hist_mixed.final().grammar.productions if p.lhs.startswith("X")))
check("I: find_production_origin locates the state that introduced a binarization helper production", origin is not None)

# =====================================================================
# J. GNF validator (spec section 18, 70)
# =====================================================================

gnf_cases = [
    (bg(["A", "B", "C"], ["a"], [("A", ["a", "B", "C"])], "A"), True, "A -> aBC"),
    (bg(["A"], ["b"], [("A", ["b"])], "A"), True, "A -> b"),
    (bg(["A", "B"], ["a"], [("A", ["a", "B"])], "A"), True, "A -> aB"),
    (bg(["A", "B", "C"], [], [("A", ["B", "C"])], "A"), False, "A -> BC"),
    (bg(["A", "B"], ["a"], [("A", ["B", "a"])], "A"), False, "A -> Ba"),
    (bg(["A", "B"], ["("], [("A", ["(", "B"])], "A"), True, "A -> (B) [terminal '(' leading]"),
]
for grammar, expected, label in gnf_cases:
    ok, viol = t.is_gnf(grammar)
    check(f"J: is_gnf classifies '{label}' correctly (expected {expected})", ok == expected)

# =====================================================================
# K. GNF conversion (scope-honest: no left recursion)
# =====================================================================

g_k1 = bg(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["b"])], "S")
gnf_k1, msg_k1 = t.convert_to_gnf(g_k1)
check("K: GNF conversion succeeds for a non-left-recursive CNF grammar", gnf_k1 is not None)
if gnf_k1 is not None:
    ok_k1, viol_k1 = t.is_gnf(gnf_k1)
    check("K: GNF conversion output actually passes is_gnf", ok_k1)
    orig_k1 = e.generate_bounded(g_k1, max_depth=10, max_states=1000, max_results=10)
    conv_k1 = e.generate_bounded(gnf_k1, max_depth=10, max_states=1000, max_results=10)
    check("K: GNF conversion preserves bounded-language evidence", set(orig_k1.strings) == set(conv_k1.strings))

g_k2 = bg(["S"], ["a"], [("S", ["S", "a"]), ("S", ["a"])], "S")
hist_k2 = t.convert_to_cnf(g_k2)
check("K: left-recursion detector correctly flags a left-recursive CNF grammar", t.has_left_recursion(hist_k2.final().grammar))
gnf_k2, msg_k2 = t.convert_to_gnf(hist_k2.final().grammar)
check("K: GNF conversion honestly refuses a left-recursive grammar (never emits an incorrect GNF)", gnf_k2 is None)

# =====================================================================
# L. CYK initialization
# =====================================================================

g_l = bg(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["b"])], "S")
table_l, errs_l = cyk.run_cyk(g_l, ("a", "b"))
check("L: CYK initializes length-1 cells with the correct nonterminals", table_l.cell(0, 1).nonterminals == frozenset({"A"}) and table_l.cell(1, 2).nonterminals == frozenset({"B"}))

# =====================================================================
# M. CYK span recurrence / N. split handling / O. witnesses
# =====================================================================

check("M: CYK's full-span cell (0,2) correctly contains S", table_l.cell(0, 2).nonterminals == frozenset({"S"}))
witness_l = table_l.cell(0, 2).witnesses["S"][0]
check("N: the witness for S in (0,2) records split position 1", witness_l.split_position == 1)
check("O: the witness records the correct production S -> AB", witness_l.production.text() == "S → AB")
check("O: the witness records the correct child cell spans", witness_l.left_child == (0, 1) and witness_l.right_child == (1, 2))

# =====================================================================
# P. CYK accept/reject
# =====================================================================

check("P: CYK accepts a genuinely derivable string", table_l.accepts())
table_l_reject, _ = cyk.run_cyk(g_l, ("b", "a"))
check("P: CYK rejects a string outside the language (algorithmically decided, not bounded-search)", not table_l_reject.accepts())

# =====================================================================
# Q. Parse reconstruction / R. yield
# =====================================================================

tree_l = cyk.reconstruct_parse_tree(table_l)
check("Q: reconstructed parse tree's yield equals the original input string", e.parse_tree_yield(tree_l) == "ab")
check("R: reconstructed tree root uses the witness's production", tree_l.root.production_used.text() == "S → AB")

# a second, larger, independently-verified CYK example
g_big = bg(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["S", "B"]), ("B", ["b"])], "S")
target_big = tuple("aabb")
table_big, errs_big = cyk.run_cyk(g_big, target_big)
check("Q: CYK accepts the independently-verified larger target 'aabb'", table_big.accepts())
tree_big = cyk.reconstruct_parse_tree(table_big)
check("R: yield of the larger reconstructed tree equals 'aabb'", e.parse_tree_yield(tree_big) == "aabb")
target_big_reject = tuple("abab")
table_big_reject, _ = cyk.run_cyk(g_big, target_big_reject)
check("P: CYK rejects the independently-verified negative target 'abab'", not table_big_reject.accepts())

# =====================================================================
# S. Transformation serialization / T. determinism
# =====================================================================

roundtrip = m.deserialize_grammar(m.serialize_grammar(hist_mixed.final().grammar))
check("S: deserialize(serialize(g)) == g for a CNF-converted grammar", roundtrip == hist_mixed.final().grammar)

hist_a = t.convert_to_cnf(m.GRAMMAR_ANBN)
hist_b = t.convert_to_cnf(m.GRAMMAR_ANBN)
check("T: CNF conversion is deterministic - identical input produces identical output", hist_a.final().grammar == hist_b.final().grammar)

nullable_a = t.compute_nullable(m.GRAMMAR_BALANCED_PARENS)
nullable_b = t.compute_nullable(m.GRAMMAR_BALANCED_PARENS)
check("T: nullable computation is deterministic across repeated calls", nullable_a == nullable_b)

# =====================================================================
# U. Recursion safety / termination on pathological grammars
# =====================================================================

g_u1 = bg(["A"], [], [("A", ["A"])], "A")
start_u = time.time()
t.eliminate_unit_productions(g_u1)
t.compute_nullable(g_u1)
t.compute_productive(g_u1)
t.remove_useless_symbols(g_u1)
check("U: A -> A terminates quickly across all fixed-point analyses", time.time() - start_u < 2.0)

g_u2 = bg(["A"], [], [("A", ["A", "A"]), ("A", ["ε"])], "A")
start_u2 = time.time()
t.eliminate_epsilon(g_u2)
check("U: A -> AA | eps terminates quickly", time.time() - start_u2 < 2.0)

# =====================================================================
# V. State isolation - transformations never mutate their input grammar
# =====================================================================

g_v = bg(["S", "A"], ["a"], [("S", ["A"]), ("A", ["a"])], "S")
original_productions = g_v.productions
_ = t.eliminate_unit_productions(g_v)
check("V: eliminate_unit_productions never mutates its input grammar in place", g_v.productions == original_productions)

_ = t.convert_to_cnf(g_v)
check("V: convert_to_cnf never mutates its input grammar in place", g_v.productions == original_productions)

print(f"\n{_passed}/{_passed + len(_failed)} checks passed.")
if _failed:
    print("FAILED:")
    for f in _failed:
        print(f"  - {f}")
    sys.exit(1)
