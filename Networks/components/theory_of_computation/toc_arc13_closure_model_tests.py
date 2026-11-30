"""Independent-oracle test suite for toc_cfl_closure_model.py (Arc 13's
CFL closure-property engine).

Run via:

    python -m components.theory_of_computation.toc_arc13_closure_model_tests
"""

from __future__ import annotations

import io
import sys
import itertools

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_cfl_closure_model as cl
from components.theory_of_computation import toc_cfg_model as cm
from components.theory_of_computation import toc_cfg_engine as ce
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_finite_memory_model as fm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


GRAMMAR_ANBN = cm.GRAMMAR_ANBN            # 0^n 1^n
GRAMMAR_PARENS = cm.GRAMMAR_BALANCED_PARENS


def member(grammar: cm.Grammar, s: str, max_depth: int = 18, max_states: int = 10000) -> bool:
    target = tuple(s) if s else ()
    result = ce.generates_string(grammar, target, max_depth=max_depth, max_states=max_states)
    return result.status == ce.SearchStatus.FOUND


# --- Union ------------------------------------------------------------------

union_g = cl.union_grammar(GRAMMAR_ANBN, GRAMMAR_PARENS)
for s in ["", "0011", "01", "()", "(())", "()()"]:
    expected = fm.zero_n_one_n(s) or fm.balanced_parentheses(s)
    actual = member(union_g, s)
    check(f"union_grammar: {s!r} membership matches OR of the two sources", actual == expected,
          f"expected {expected} got {actual}")
for s in ["0101", "((", "010"]:
    expected = fm.zero_n_one_n(s) or fm.balanced_parentheses(s)
    actual = member(union_g, s)
    check(f"union_grammar: {s!r} (expected NOT in union) correctly rejected", actual == expected)


# --- Concatenation -----------------------------------------------------------

concat_g = cl.concat_grammar(GRAMMAR_ANBN, GRAMMAR_PARENS)


def is_concat_anbn_parens(w: str) -> bool:
    for i in range(len(w) + 1):
        if fm.zero_n_one_n(w[:i]) and fm.balanced_parentheses(w[i:]):
            return True
    return False


for s in ["", "0011()", "01()()", "()", "0011", "0011(())"]:
    expected = is_concat_anbn_parens(s)
    actual = member(concat_g, s)
    check(f"concat_grammar: {s!r} membership matches independent concat predicate", actual == expected,
          f"expected {expected} got {actual}")
for s in ["()0011", "0(1)"]:
    expected = is_concat_anbn_parens(s)
    actual = member(concat_g, s)
    check(f"concat_grammar: {s!r} (order matters) correctly classified", actual == expected)


# --- Star ---------------------------------------------------------------------

star_g = cl.star_grammar(GRAMMAR_ANBN)


def is_star_anbn(w: str, max_pieces: int = 4) -> bool:
    if w == "":
        return True
    # brute force: try every way to split w into 1..max_pieces nonempty
    # pieces, each matching zero_n_one_n (which itself accepts "").
    n = len(w)

    def rec(start):
        if start == n:
            return True
        for end in range(start + 1, n + 1):
            if fm.zero_n_one_n(w[start:end]) and rec(end):
                return True
        return False
    return rec(0)


for s in ["", "01", "0101", "0011", "010011", "00110101"]:
    expected = is_star_anbn(s)
    actual = member(star_g, s)
    check(f"star_grammar: {s!r} membership matches independent star predicate", actual == expected,
          f"expected {expected} got {actual}")
for s in ["10", "011"]:
    expected = is_star_anbn(s)
    actual = member(star_g, s)
    check(f"star_grammar: {s!r} (expected NOT in star) correctly rejected", actual == expected)


# --- Reversal -----------------------------------------------------------------

rev_g = cl.reversal_grammar(GRAMMAR_PARENS)  # balanced parens is its own reversal-closed language structurally different check needed
mirror_g = cl.reversal_grammar(cm.GRAMMAR_MIRROR_SEPARATOR)

for s in ["", "010#010", "0110#0110", "1#1"]:
    expected = fm.mirror_across_separator(s[::-1].replace("#", "#"))  # reverse of w#w^R
    # Simplest independent check: reverse(s) should be a genuine w#w^R string.
    expected = fm.mirror_across_separator(s[::-1])
    actual = member(mirror_g, s)
    check(f"reversal_grammar (on w#w^R): {s!r} in reversed language iff reverse(s) is in original",
          actual == expected, f"expected {expected} got {actual}")


# --- verify_closure_construction helper --------------------------------------

check_result = cl.verify_closure_construction(
    union_g, lambda s: fm.zero_n_one_n(s) or fm.balanced_parentheses(s), ["", "0011", "()", "01", "(("],
)
check("verify_closure_construction reports all_agree for a correct construction", check_result.all_agree)


# --- normalize_empty_stack_to_final_state + intersect_pda_with_dfa ----------

pda01 = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
pda_fs, log = cl.normalize_empty_stack_to_final_state(pda01)
check("normalize_empty_stack_to_final_state produces exactly one accept state", len(pda_fs.accept) == 1)

strings01 = [w for n in range(6) for w in ["0" * n + "1" * n]] + ["", "0", "1", "01", "10", "0011", "0110", "00", "11"]
for w in strings01:
    original = pm.run_deterministic(pda01, w, pm.ACCEPT_EMPTY_STACK).status == "accepted" \
        if pm.is_deterministic(pda01) else pm.check_acceptance_bounded(pda01, w, pm.ACCEPT_EMPTY_STACK).found_accepting_path
    converted = pm.run_deterministic(pda_fs, w, pm.ACCEPT_FINAL_STATE).status == "accepted" \
        if pm.is_deterministic(pda_fs) else pm.check_acceptance_bounded(pda_fs, w, pm.ACCEPT_FINAL_STATE).found_accepting_path
    check(f"normalize_empty_stack_to_final_state: {w!r} verdict unchanged after conversion (empty-stack={original}, final-state={converted})",
          original == converted)

# DFA: length is a multiple of 4 (a tiny 4-state mod-4 length counter)
mod4_dfa = dm.DFA(
    states=["q0", "q1", "q2", "q3"], alphabet=["0", "1"],
    transitions={(f"q{i}", a): f"q{(i + 1) % 4}" for i in range(4) for a in ("0", "1")},
    start="q0", accept={"q0"}, meanings={f"q{i}": f"length so far ≡ {i} (mod 4)" for i in range(4)},
)

result = cl.intersect_pda_with_dfa(pda01, mod4_dfa)
for w in strings01:
    ok = cl.independent_intersection_check(result, pda01, mod4_dfa, w)
    if ok is None:
        continue  # bounded search truncated - honestly skipped, never asserted either way
    check(f"intersect_pda_with_dfa: {w!r} product verdict matches independent (PDA AND DFA) cross-check", ok)

# Sanity: the product should accept exactly {0^n 1^n : n even, n>0} plus "".
expected_lengths_multiple_of_4 = {w for w in strings01 if fm.zero_n_one_n(w) and len(w) % 4 == 0}
for w in strings01:
    verdict = pm.check_acceptance_bounded(result.pda, w, pm.ACCEPT_FINAL_STATE, max_nodes=500, max_depth=150).found_accepting_path
    expected = w in expected_lengths_multiple_of_4
    check(f"intersect_pda_with_dfa sanity: {w!r} product accept={verdict} matches expected={expected}",
          verdict == expected)


# --- Non-closure under intersection ------------------------------------------

check("is_0i_1i_2j and is_0i_1j_2j are genuinely different predicates (not accidentally identical)",
      cl.is_0i_1i_2j("011") != cl.is_0i_1j_2j("011") or cl.is_0i_1i_2j("0122") != cl.is_0i_1j_2j("0122"))

samples = ["", "0", "1", "2", "01", "12", "012", "0011", "0112", "0122", "00112", "001122", "0001112222", "0112222"]
demo = cl.demonstrate_non_closure_under_intersection(samples, tpm.zero_n_one_n_two_n)
check("demonstrate_non_closure_under_intersection: L1 ∩ L2 agrees with the known non-CFL predicate on every sample",
      demo.agrees_with_reference, str(list(zip(samples, demo.intersection_matches, demo.reference_matches))))

# Cross-check the demonstration's plain-Python predicates against the REAL
# constructed grammars (bounded generation), confirming L1/L2 are genuinely
# realizable as CFGs, not just claimed-context-free by assertion.
for s in ["", "011", "0011", "0122", "01122", "0112222", "001122"]:
    l1_grammar_says = member(cl.GRAMMAR_L1_0i1i2j, s)
    l1_predicate_says = cl.is_0i_1i_2j(s)
    check(f"GRAMMAR_L1_0i1i2j: {s!r} grammar-membership matches independent predicate is_0i_1i_2j",
          l1_grammar_says == l1_predicate_says, f"grammar={l1_grammar_says} predicate={l1_predicate_says}")
    l2_grammar_says = member(cl.GRAMMAR_L2_0i1j2j, s)
    l2_predicate_says = cl.is_0i_1j_2j(s)
    check(f"GRAMMAR_L2_0i1j2j: {s!r} grammar-membership matches independent predicate is_0i_1j_2j",
          l2_grammar_says == l2_predicate_says, f"grammar={l2_grammar_says} predicate={l2_predicate_says}")


# --- Complement non-closure chain --------------------------------------------

correct_chain = [s.id for s in cl.COMPLEMENT_NON_CLOSURE_CHAIN]
check("validate_complement_chain_order accepts the correct order", cl.validate_complement_chain_order(correct_chain))
check("validate_complement_chain_order rejects a shuffled order", not cl.validate_complement_chain_order(correct_chain[::-1]))
check("COMPLEMENT_NON_CLOSURE_CHAIN references the intersection non-closure fact explicitly",
      any("intersection" in s.statement for s in cl.COMPLEMENT_NON_CLOSURE_CHAIN))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
