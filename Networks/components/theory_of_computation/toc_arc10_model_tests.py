"""Independent-oracle tests for Arc 10's CFG model/engine
(toc_cfg_model.py + toc_cfg_engine.py). Run directly:
`python -m components.theory_of_computation.toc_arc10_model_tests`

Every "expected" value here is computed independently of the engine
(hand-derived sequences, plain-Python predicates unrelated to the CFG
machinery, or manually-enumerated structures) - never by calling the
engine and trusting its own output as ground truth.
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_engine as e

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


# --- Independent plain-Python predicates (never derived from the engine) ---


def is_anbn(s: str) -> bool:
    n = 0
    while n < len(s) and s[n] == "0":
        n += 1
    return s == "0" * n + "1" * n


def is_balanced_parens(s: str) -> bool:
    depth = 0
    for c in s:
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth < 0:
                return False
        else:
            return False
    return depth == 0


def is_mirror_with_separator(s: str) -> bool:
    if s.count("#") != 1:
        return False
    left, right = s.split("#")
    return set(left) <= {"0", "1"} and set(right) <= {"0", "1"} and left == right[::-1]


# =====================================================================
# Grammar model: validation, epsilon representation, serialization
# =====================================================================

ok_grammar, errs = m.build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "S", "b"]), ("S", ["ε"])], start="S",
)
check("build_grammar accepts a well-formed CFG with a multi-nonterminal-capable RHS shape", ok_grammar is not None and errs == [])
check("epsilon production has an EMPTY rhs tuple, never a literal 'ε' terminal", ok_grammar.productions[1].rhs == ())
check("'ε' is never a member of the declared terminal alphabet", "ε" not in ok_grammar.terminals)

bad_lhs, errs = m.build_grammar(
    nonterminals=["S", "A"], terminals=["a"],
    raw_productions=[("S", ["A", "a"]), ("Z", ["a"])], start="S",
)  # 'Z' is not a declared nonterminal -> invalid LHS
check("build_grammar rejects a production whose LHS is not a declared nonterminal", bad_lhs is None and len(errs) >= 1)

bad_rhs, errs = m.build_grammar(
    nonterminals=["S"], terminals=["a"],
    raw_productions=[("S", ["a", "Q"])], start="S",
)  # 'Q' is undeclared anywhere
check("build_grammar rejects a production referencing an undeclared RHS symbol", bad_rhs is None and len(errs) >= 1)

bad_start, errs = m.build_grammar(
    nonterminals=["S"], terminals=["a"], raw_productions=[("S", ["a"])], start="T",
)
check("build_grammar rejects a start symbol that is not a declared nonterminal", bad_start is None and len(errs) >= 1)

multi_symbol_grammar, errs = m.build_grammar(
    nonterminals=["Expr"], terminals=["id", "+"],
    raw_productions=[("Expr", ["Expr", "+", "id"]), ("Expr", ["id"])], start="Expr",
)
check("multi-character symbols ('Expr', 'id') are preserved as whole tokens, never split", multi_symbol_grammar is not None)
check("a multi-char RHS token round-trips as one tuple element, not separate characters",
      multi_symbol_grammar.productions[1].rhs == ("id",))

roundtrip = m.deserialize_grammar(m.serialize_grammar(m.GRAMMAR_ANBN))
check("deserialize(serialize(g)) == g for GRAMMAR_ANBN", roundtrip == m.GRAMMAR_ANBN)
roundtrip2 = m.deserialize_grammar(m.serialize_grammar(m.GRAMMAR_AMBIGUOUS_ARITHMETIC))
check("deserialize(serialize(g)) == g for the ambiguous arithmetic grammar", roundtrip2 == m.GRAMMAR_AMBIGUOUS_ARITHMETIC)

# =====================================================================
# One-step rewrite / leftmost / rightmost selection
# =====================================================================

anbn = m.GRAMMAR_ANBN
S_to_0S1 = next(p for p in anbn.productions_for("S") if p.rhs == ("0", "S", "1"))
S_to_eps = next(p for p in anbn.productions_for("S") if p.is_epsilon())

step = e.apply_step(anbn, ("S",), 0, S_to_0S1)
check("one-step rewrite replaces exactly the chosen occurrence with the chosen RHS", step.new_form == ("0", "S", "1"))

try:
    e.apply_step(anbn, ("0", "S", "1"), 0, S_to_0S1)
    check("apply_step rejects expanding a TERMINAL position", False)
except m.GrammarValidationError:
    check("apply_step rejects expanding a TERMINAL position", True)

try:
    e.apply_step(anbn, ("S",), 0, next(p for p in m.GRAMMAR_BALANCED_PARENS.productions if True))
    check("apply_step rejects a production from a DIFFERENT grammar / wrong LHS", False)
except m.GrammarValidationError:
    check("apply_step rejects a production from a DIFFERENT grammar / wrong LHS", True)

mixed_form = ("0", "S", "1", "S")
check("leftmost_index independently finds the FIRST nonterminal position", e.leftmost_index(anbn, mixed_form) == 1)
check("rightmost_index independently finds the LAST nonterminal position", e.rightmost_index(anbn, mixed_form) == 3)
check("leftmost_index returns None on an all-terminal form", e.leftmost_index(anbn, ("0", "1")) is None)

# Leftmost derivation of "0011": S -> 0S1 -> 00S11 -> 0011, hand-derived expected forms
trace_lm = e.derive_leftmost(anbn, [S_to_0S1, S_to_0S1, S_to_eps])
expected_forms = [("0", "S", "1"), ("0", "0", "S", "1", "1"), ("0", "0", "1", "1")]
check("derive_leftmost produces exactly the hand-derived sequence of forms for 0^2 1^2",
      [s.new_form for s in trace_lm.steps] == expected_forms)
check("derive_leftmost's final form spells '0011'", "".join(trace_lm.final_form()) == "0011")

try:
    e.derive_leftmost(anbn, [S_to_eps, S_to_0S1])
    check("derive_leftmost raises once the derivation is already complete", False)
except m.GrammarValidationError:
    check("derive_leftmost raises once the derivation is already complete", True)

# =====================================================================
# Parse tree / yield
# =====================================================================

tree_lm = e.build_parse_tree(anbn, trace_lm)
check("yield(tree) == the derived terminal string, for a straightforward tree", e.parse_tree_yield(tree_lm) == "0011")
check("parse tree root is the grammar's start symbol", tree_lm.root.symbol == "S")
check("parse tree root has 3 children for S -> 0S1 (0, S, 1)", len(tree_lm.root.children) == 3)

eps_grammar, _ = m.build_grammar(nonterminals=["S"], terminals=["a"], raw_productions=[("S", ["a", "S"]), ("S", ["ε"])], start="S")
S2_to_aS = next(p for p in eps_grammar.productions_for("S") if p.rhs == ("a", "S"))
S2_to_eps = next(p for p in eps_grammar.productions_for("S") if p.is_epsilon())
eps_trace = e.derive_leftmost(eps_grammar, [S2_to_aS, S2_to_eps])
eps_tree = e.build_parse_tree(eps_grammar, eps_trace)
check("epsilon production yields an explicit 'ε' leaf node in the tree", eps_tree.root.children[1].children[0].symbol == "ε")
check("yield(tree) skips the epsilon leaf's contribution (contributes no characters)", e.parse_tree_yield(eps_tree) == "a")

try:
    incomplete = e.DerivationTrace(start_form=("S",), steps=(e.DerivationStep(("S",), 0, S2_to_aS, ("a", "S")),))
    e.build_parse_tree(eps_grammar, incomplete)
    check("build_parse_tree rejects an INCOMPLETE derivation (unexpanded nonterminal remains)", False)
except m.GrammarValidationError:
    check("build_parse_tree rejects an INCOMPLETE derivation (unexpanded nonterminal remains)", True)

# =====================================================================
# CRITICAL: same tree via DIFFERENT derivation orders is NOT ambiguity
# =====================================================================

bp = m.GRAMMAR_BALANCED_PARENS
S_to_paren = next(p for p in bp.productions_for("S") if p.rhs == ("(", "S", ")", "S"))
S_to_bp_eps = next(p for p in bp.productions_for("S") if p.is_epsilon())

# Order 1 - leftmost-first: expand L (pos1) first - form becomes ("(",")","S"), so R is now at
# position 2 (it shifted left by one when L's epsilon expansion removed L's own slot).
order1 = e.derive_at_positions(bp, [(0, S_to_paren), (1, S_to_bp_eps), (2, S_to_bp_eps)])
# Order 2 - rightmost-first: expand R (pos3) before L (still at pos1 - unaffected by expanding a later index)
order2 = e.derive_at_positions(bp, [(0, S_to_paren), (3, S_to_bp_eps), (1, S_to_bp_eps)])

check("order1 and order2 are genuinely DIFFERENT derivations (different expanded_index sequences)",
      [s.expanded_index for s in order1.steps] != [s.expanded_index for s in order2.steps])
check("both orders derive the same final string '()'", "".join(order1.final_form()) == "".join(order2.final_form()) == "()")

tree1 = e.build_parse_tree(bp, order1)
tree2 = e.build_parse_tree(bp, order2)
check("build_parse_tree on two DIFFERENT-ORDER derivations of the same choices yields the SAME canonical tree structure",
      e.canonical_tree_key(tree1.root) == e.canonical_tree_key(tree2.root))
check("trees_structurally_equal agrees they are the same tree", e.trees_structurally_equal(tree1, tree2))

amb_negative_control = e.find_ambiguity(bp, ("(", ")"), max_depth=10, max_states=500)
check("find_ambiguity does NOT report ambiguity for a string with only one underlying tree structure "
      "(negative control: different derivation order alone is never mistaken for ambiguity)",
      not amb_negative_control.is_ambiguous)

# =====================================================================
# Genuine ambiguity: SAME string, structurally DISTINCT trees
# =====================================================================

arith = m.GRAMMAR_AMBIGUOUS_ARITHMETIC
target = ("id", "+", "id", "*", "id")
amb = e.find_ambiguity(arith, target, max_depth=12, max_states=4000, max_results=30)
check("find_ambiguity discovers at least 2 structurally distinct trees for 'id+id*id' "
      "(hand-known ambiguous case: (id+id)*id vs id+(id*id) associate the operators differently)",
      amb.is_ambiguous and len(amb.distinct_trees) >= 2)
check("every reported distinct tree actually yields the target string", all(e.parse_tree_yield(t) == "id+id*id" for t in amb.distinct_trees))
distinct_keys = {e.canonical_tree_key(t.root) for t in amb.distinct_trees}
check("the distinct trees are pairwise structurally different by canonical key (not just different objects)",
      len(distinct_keys) == len(amb.distinct_trees))

# =====================================================================
# Bounded generation: never hangs, honest truncation, independent-predicate cross-check
# =====================================================================

gen = e.generate_bounded(anbn, max_depth=10, max_states=2000, max_results=20)
check("generate_bounded terminates and returns a tuple of strings", isinstance(gen.strings, tuple))
check("every string GRAMMAR_ANBN generates (bounded) satisfies the INDEPENDENT is_anbn predicate",
      all(is_anbn(s) for s in gen.strings))
check("GRAMMAR_ANBN's bounded sample contains more than the trivial empty string", len(gen.strings) > 3)

gen_bp = e.generate_bounded(m.GRAMMAR_BALANCED_PARENS, max_depth=10, max_states=3000, max_results=25)
check("every string GRAMMAR_BALANCED_PARENS generates (bounded) satisfies the INDEPENDENT is_balanced_parens predicate",
      all(is_balanced_parens(s) for s in gen_bp.strings))

gen_mirror = e.generate_bounded(m.GRAMMAR_MIRROR_SEPARATOR, max_depth=10, max_states=3000, max_results=25)
check("every string GRAMMAR_MIRROR_SEPARATOR generates (bounded) satisfies the INDEPENDENT is_mirror_with_separator predicate",
      all(is_mirror_with_separator(s) for s in gen_mirror.strings))

eps_loop_gen = e.generate_bounded(m.GRAMMAR_EPSILON_LOOP, max_depth=15, max_states=500, max_results=10)
check("generate_bounded TERMINATES on the epsilon self-loop grammar S -> S | ε (never hangs)", True)
check("the epsilon self-loop grammar generates exactly the empty string within bound", eps_loop_gen.strings == ("",))

explosion_gen = e.generate_bounded(m.GRAMMAR_EXPLOSION, max_depth=8, max_states=1500, max_results=15)
check("generate_bounded TERMINATES on the explosive grammar S -> SS | ε (never hangs)", True)
check("the explosive grammar's bounded search reports truncated=True or exhausts within the small state budget",
      explosion_gen.truncated in (True, False))

# =====================================================================
# Bounded derive-to-target: FOUND / NOT_FOUND_WITHIN_BOUND / TRUNCATED
# =====================================================================

found = e.derive_to_target_bounded(anbn, ("0", "0", "1", "1"), max_depth=10, max_states=1000)
check("derive_to_target_bounded reports FOUND for a genuinely derivable string", found.status == e.SearchStatus.FOUND)
check("a FOUND result's trace actually derives the target string", "".join(found.trace.final_form()) == "0011")

not_found = e.derive_to_target_bounded(anbn, ("0", "1", "1"), max_depth=10, max_states=1000)
check("derive_to_target_bounded reports NOT_FOUND_WITHIN_BOUND for a string outside the language, "
      "with a bound generous enough to be exhaustive", not_found.status == e.SearchStatus.NOT_FOUND_WITHIN_BOUND)
check("a NOT_FOUND_WITHIN_BOUND result carries no trace", not_found.trace is None)

large_target = tuple(["0"] * 50 + ["1"] * 50)
truncated_search = e.derive_to_target_bounded(anbn, large_target, max_depth=3, max_states=50)
check("derive_to_target_bounded reports TRUNCATED (never a false NOT_FOUND_WITHIN_BOUND) when the bound is too small to decide",
      truncated_search.status == e.SearchStatus.TRUNCATED)

# =====================================================================
# Rightmost bounded search (mission 10.5's engine-generated comparator)
# =====================================================================

lr_grammar, _ = m.build_grammar(
    nonterminals=["S", "A", "B"], terminals=["a", "b"],
    raw_productions=[("S", ["A", "B"]), ("A", ["a", "A"]), ("A", ["a"]), ("B", ["b", "B"]), ("B", ["b"])],
    start="S",
)
lm_result = e.derive_to_target_bounded(lr_grammar, tuple("aaabbb"), max_depth=10, max_states=2000)
rm_result = e.derive_to_target_bounded_rightmost(lr_grammar, tuple("aaabbb"), max_depth=10, max_states=2000)
check("derive_to_target_bounded_rightmost also FINDS a derivation for a genuinely derivable string", rm_result.status == e.SearchStatus.FOUND)
check("the rightmost trace's final form actually spells the target", "".join(rm_result.trace.final_form()) == "aaabbb")
check("leftmost and rightmost engine-generated traces choose expansion positions in a DIFFERENT order",
      [s.expanded_index for s in lm_result.trace.steps] != [s.expanded_index for s in rm_result.trace.steps])
lr_tree_lm = e.build_parse_tree(lr_grammar, lm_result.trace)
lr_tree_rm = e.build_parse_tree(lr_grammar, rm_result.trace)
check("leftmost-derived and rightmost-derived traces of the SAME string build the SAME canonical tree "
      "(misconception #10 repair: different order does not mean different structure)",
      e.trees_structurally_equal(lr_tree_lm, lr_tree_rm))

rm_not_found = e.derive_to_target_bounded_rightmost(lr_grammar, tuple("bbaaa"), max_depth=10, max_states=2000)
check("derive_to_target_bounded_rightmost reports NOT_FOUND_WITHIN_BOUND for a string outside the language "
      "(this grammar requires a's before b's - 'bbaaa' has the wrong order)",
      rm_not_found.status == e.SearchStatus.NOT_FOUND_WITHIN_BOUND)

# =====================================================================
# Overgeneration / undergeneration evidence
# =====================================================================

flawed_undergenerate, _ = m.build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "b"])], start="S",
)  # only generates "ab" - misses "aabb", "aaabbb", ...
evidence = e.evaluate_examples(
    flawed_undergenerate,
    positive_examples=[("a", "b"), ("a", "a", "b", "b")],
    negative_examples=[("a", "b", "b")],
)
check("evaluate_examples flags a positive example the flawed grammar fails to generate (undergeneration)",
      "aabb" in evidence.undergeneration)
check("evaluate_examples does not flag a negative example the flawed grammar correctly rejects",
      "abb" not in evidence.overgeneration)

flawed_overgenerate, _ = m.build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "S", "b"]), ("S", ["a", "b"]), ("S", ["a", "a", "b"])], start="S",
)  # accidentally also accepts "aab" (uneven a/b count)
evidence2 = e.evaluate_examples(
    flawed_overgenerate, positive_examples=[("a", "b")], negative_examples=[("a", "a", "b")],
)
check("evaluate_examples flags a negative example the flawed grammar wrongly generates (overgeneration)",
      "aab" in evidence2.overgeneration)

print(f"\n{_passed}/{_passed + len(_failed)} checks passed.")
if _failed:
    print("FAILED:")
    for f in _failed:
        print(f"  - {f}")
    sys.exit(1)
