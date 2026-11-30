"""Standalone test suite for Arc 8's model layer (pumping/decomposition,
closure constructions, decision procedures). Run via:

    python -m components.theory_of_computation.toc_arc8_model_tests

Cross-validation discipline mirrored from Arc 7's suite: nothing here is
validated against the same code path that produced it.

    - The pumping model's non-regularity checker is validated against a
      REGULAR reference language too (it must correctly REFUSE to prove
      a regular language non-regular).
    - Closure constructions are validated two independent ways against
      each other (product construction vs. epsilon-composition +
      subset-construction) AND against brute-force predicates that never
      call this module's own code.
    - Decision procedures are validated against independent brute-force
      predicates, and every witness-bearing result additionally
      re-executes the ORIGINAL source DFAs directly (never trusting only
      the constructed machine's path) - and the finiteness Guardrail 6
      case (a reachable-but-unproductive cycle) is a first-class test,
      not an afterthought.
"""

import io
import sys
import itertools

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_pumping_model as pm
from components.theory_of_computation import toc_closure_model as cm
from components.theory_of_computation import toc_decision_model as dec
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_finite_memory_model as fm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool) -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}")


def all_strings(alphabet, max_len: int) -> list[str]:
    out = [""]
    for n in range(1, max_len + 1):
        out += ["".join(p) for p in itertools.product(alphabet, repeat=n)]
    return out


# ============================================================================
# Pumping / decomposition model
# ============================================================================

d_valid = pm.PumpingDecomposition("0", "0", "011")
v = pm.validate_decomposition("00011", 3, d_valid)
check("validate_decomposition: correct split is valid", v.valid)

d_bad_xy = pm.PumpingDecomposition("000", "0", "11")
check("validate_decomposition: |xy|>p is rejected", not pm.validate_decomposition("00011", 3, d_bad_xy).valid)

d_bad_y = pm.PumpingDecomposition("00", "", "011")
check("validate_decomposition: |y|=0 is rejected", not pm.validate_decomposition("00011", 3, d_bad_y).valid)

d_bad_recon = pm.PumpingDecomposition("00", "0", "1")
check("validate_decomposition: xyz != w is rejected", not pm.validate_decomposition("00011", 3, d_bad_recon).valid)

w8, p8 = "00011", 3
decomps = pm.all_valid_decompositions(w8, p8)
expected_count = sum((p8 - lx) for lx in range(0, min(p8, len(w8)) + 1))
check("all_valid_decompositions: exhaustive count matches closed form", len(decomps) == expected_count)
check("all_valid_decompositions: every produced decomposition is individually valid",
      all(pm.validate_decomposition(w8, p8, d).valid for d in decomps))
check("all_valid_decompositions: deterministic order (increasing |x| then |y|)",
      [d.x for d in decomps] == sorted([d.x for d in decomps], key=len))

# The central guardrail: a non-regularity proof must handle EVERY valid
# decomposition, and the checker must never mistake ONE broken
# decomposition for a complete proof.
res_0n1n = pm.check_non_regularity_proof("000111", 3, fm.zero_n_one_n, max_i=4)
check("check_non_regularity_proof: 0^n1^n proof breaks every decomposition", res_0n1n.all_broken)
check("check_non_regularity_proof: total_decompositions matches all_valid_decompositions",
      res_0n1n.total_decompositions == len(pm.all_valid_decompositions("000111", 3)))

res_0n1n2n = pm.check_non_regularity_proof("000111222", 3, pm.zero_n_one_n_two_n, max_i=4)
check("check_non_regularity_proof: fresh 0^n1^n2^n language proof breaks every decomposition", res_0n1n2n.all_broken)

check("double_ones: empty string is a member", pm.double_ones(""))
check("double_ones: '011' (n=1) is a member", pm.double_ones("011"))
check("double_ones: '001111' (n=2) is a member", pm.double_ones("001111"))
check("double_ones: '01' is NOT a member (wrong ratio)", not pm.double_ones("01"))
check("double_ones: '0011' is NOT a member (wrong ratio)", not pm.double_ones("0011"))
res_double = pm.check_non_regularity_proof("0000" + "1" * 8, 4, pm.double_ones, max_i=4)
check("check_non_regularity_proof: fresh double_ones language proof breaks every decomposition", res_double.all_broken)

# GUARDRAIL: a REGULAR language must NOT falsely appear provably
# non-regular - the checker must find at least one decomposition that
# survives every tested pumping amount.
regular_lang = pm.ARC8_LANGUAGES["ends_in_b"]
res_regular = pm.check_non_regularity_proof("aaab", 2, regular_lang.predicate, max_i=4)
check("GUARDRAIL: check_non_regularity_proof correctly fails to 'prove' a regular language non-regular",
      not res_regular.all_broken)

wc_ok = pm.check_witness("000111", 3, fm.zero_n_one_n)
check("check_witness: valid witness is usable", wc_ok.usable)
wc_short = pm.check_witness("01", 3, fm.zero_n_one_n)
check("check_witness: too-short witness is not usable", not wc_short.usable)
wc_not_in_lang = pm.check_witness("010", 3, fm.zero_n_one_n)
check("check_witness: witness not in language is not usable", not wc_not_in_lang.usable)

correct_q_ids = [q.id for q in pm.PUMPING_LEMMA_QUANTIFIERS]
check("quantifier order: canonical order validates", pm.check_quantifier_order(correct_q_ids))
check("quantifier order: reversed order is rejected", not pm.check_quantifier_order(list(reversed(correct_q_ids))))
check("quantifier order: diagnose flags every mismatched position",
      len(pm.diagnose_quantifier_order(list(reversed(correct_q_ids)))) == len(correct_q_ids))

game_ids = [q.id for q in pm.NON_REGULARITY_GAME_STEPS]
check("non-regularity game order: canonical order validates", pm.check_game_order(game_ids))
check("non-regularity game order: scrambled order rejected", not pm.check_game_order(list(reversed(game_ids))))

check("proof block order: canonical order validates", pm.validate_proof_order(pm.PROOF_BLOCK_ROLES))
swapped = list(pm.PROOF_BLOCK_ROLES)
swapped[0], swapped[1] = swapped[1], swapped[0]
check("proof block order: swapped ASSUMPTION/WITNESS rejected", not pm.validate_proof_order(swapped))
check("proof block order: diagnose flags exactly the swapped positions",
      len(pm.diagnose_proof_order(swapped)) == 2)

for cid, case in pm.ALL_ARC8_CASES.items():
    check(f"Arc8 LanguageCase {cid}: id matches registry key", case.id == cid)
    check(f"Arc8 LanguageCase {cid}: has specimens", len(case.specimens) > 0)

for lid, lang in pm.ARC8_LANGUAGES.items():
    if lang.explain_membership:
        sample = "0011" if "0" in lang.alphabet else "ab"
        check(f"Arc8Language {lid}: explain_membership produces text",
              isinstance(lang.explain_membership(sample), str) and len(lang.explain_membership(sample)) > 0)


# ============================================================================
# Closure model
# ============================================================================

A = dm.ALL_REFERENCE_DFAS["ends_in_b"]
B = dm.ALL_REFERENCE_DFAS["case_c"]
pred_a = dm.INDEPENDENT_PREDICATES["ends_in_b"]
pred_b = dm.INDEPENDENT_PREDICATES["case_c"]
ab_strings = all_strings(["a", "b"], 5)

comp = cm.complete_dfa(A)
check("complete_dfa: already-complete DFA is reported as such", comp.was_already_complete)
bare = dm.DFA(states=["s0"], alphabet=["a", "b"], transitions={}, start="s0", accept=set())
comp_bare = cm.complete_dfa(bare)
check("complete_dfa: bare machine is completed and reported not-already-complete", not comp_bare.was_already_complete)
check("complete_dfa: completed machine is genuinely complete", dm.is_complete_and_deterministic(comp_bare.dfa))
check("complete_dfa: trap state name does not collide with existing states",
      comp_bare.trap_state not in bare.states)

try:
    cm.complement_dfa(bare)
    check("complement_dfa: rejects incomplete input", False)
except ValueError:
    check("complement_dfa: rejects incomplete input", True)

comp_a_dfa = cm.complement_dfa(A)
check("complement_dfa: correct on all test strings",
      all(dm.accepts(comp_a_dfa, w) == (not pred_a(w)) for w in ab_strings))

cwc = cm.complement_with_completion(bare)
check("complement_with_completion: reports the completion step", not cwc.completion.was_already_complete)

for mode, expected_fn in [
    ("AND", lambda w: pred_a(w) and pred_b(w)),
    ("OR", lambda w: pred_a(w) or pred_b(w)),
    ("DIFFERENCE", lambda w: pred_a(w) and not pred_b(w)),
]:
    result = cm.product_dfa(A, B, mode)
    ok = all(dm.accepts(result.dfa, w) == expected_fn(w) for w in ab_strings)
    check(f"product_dfa mode={mode}: matches direct predicate on all test strings", ok)
    ok_oracle = all(cm.independent_product_check(result, A, B, w) for w in ab_strings)
    check(f"product_dfa mode={mode}: independent-oracle cross-check agrees", ok_oracle)

diff_direct = cm.difference_dfa(A, B)
diff_via_mode = cm.product_dfa(A, B, "DIFFERENCE").dfa
check("difference_dfa (A ∩ complement(B)) agrees with product DIFFERENCE mode on all test strings",
      all(dm.accepts(diff_direct, w) == dm.accepts(diff_via_mode, w) for w in ab_strings))

union_via_nfa = cm.nfa_to_dfa(cm.union_nfa(A, B))
union_via_product = cm.union_dfa(A, B).dfa
check("union_nfa (epsilon-composition) agrees with product-OR construction on all test strings",
      all(dm.accepts(union_via_nfa, w) == dm.accepts(union_via_product, w) == (pred_a(w) or pred_b(w))
          for w in ab_strings))


def _pred_concat(w, pa, pb):
    return any(pa(w[:i]) and pb(w[i:]) for i in range(len(w) + 1))


concat_dfa_result = cm.nfa_to_dfa(cm.concat_nfa(A, B))
check("concat_nfa matches independent brute-force concatenation predicate on all test strings",
      all(dm.accepts(concat_dfa_result, w) == _pred_concat(w, pred_a, pred_b) for w in ab_strings))


def _pred_star(w, pred, max_pieces=6):
    if w == "":
        return True

    def rec(rest, pieces_left):
        if rest == "":
            return True
        if pieces_left == 0:
            return False
        return any(pred(rest[:i]) and rec(rest[i:], pieces_left - 1) for i in range(1, len(rest) + 1))

    return rec(w, max_pieces)


star_dfa_result = cm.nfa_to_dfa(cm.star_nfa(A))
check("star_nfa matches independent brute-force star predicate on all test strings",
      all(dm.accepts(star_dfa_result, w) == _pred_star(w, pred_a) for w in ab_strings))

rev_dfa_result = cm.nfa_to_dfa(cm.reversal_nfa(A))
check("reversal_nfa matches independent reversed-predicate check on all test strings",
      all(dm.accepts(rev_dfa_result, w) == pred_a(w[::-1]) for w in ab_strings))

empty_lang_dfa = dm.DFA(states=["s0"], alphabet=["a"], transitions={("s0", "a"): "s0"}, start="s0", accept=set())
rev_empty = cm.nfa_to_dfa(cm.reversal_nfa(empty_lang_dfa))
check("reversal_nfa: reversal of an empty language stays empty",
      all(dm.accepts(rev_empty, w) is False for w in ["", "a", "aa", "aaa"]))


# ============================================================================
# Decision model
# ============================================================================

empty_two_state = dm.DFA(states=["s0", "s1"], alphabet=["a"], transitions={("s0", "a"): "s1", ("s1", "a"): "s0"},
                          start="s0", accept=set())
check("check_emptiness: no accept states -> empty", dec.check_emptiness(empty_two_state).is_empty)

r_nonempty = dec.check_emptiness(A)
check("check_emptiness: ends_in_b is nonempty", not r_nonempty.is_empty)
check("check_emptiness: shortest witness is genuinely shortest ('b')", r_nonempty.witness == "b")
check("check_emptiness: witness is actually accepted", dm.accepts(A, r_nonempty.witness) is True)

accept_all_dfa = dm.DFA(states=["s0"], alphabet=["a", "b"], transitions={("s0", "a"): "s0", ("s0", "b"): "s0"},
                         start="s0", accept={"s0"})
check("check_universality: accept-all single state is universal", dec.check_universality(accept_all_dfa).is_universal)
ru2 = dec.check_universality(A)
check("check_universality: ends_in_b is not universal", not ru2.is_universal)
check("check_universality: witness independently verified as rejected",
      ru2.witness_verified_independently and dm.accepts(A, ru2.witness) is False)

finite_with_useless_cycle = dm.DFA(
    states=["S0", "S1", "ACC", "TRAP"], alphabet=["a", "b"],
    transitions={
        ("S0", "a"): "S1", ("S0", "b"): "TRAP",
        ("S1", "a"): "TRAP", ("S1", "b"): "ACC",
        ("ACC", "a"): "TRAP", ("ACC", "b"): "TRAP",
        ("TRAP", "a"): "TRAP", ("TRAP", "b"): "TRAP",
    },
    start="S0", accept={"ACC"},
)
rf = dec.check_finiteness(finite_with_useless_cycle)
check("GUARDRAIL 6: reachable-but-unproductive TRAP cycle does not imply infinite language", rf.is_finite)
_, accepted_only = dec.bounded_sample_check(finite_with_useless_cycle, 5)
check("GUARDRAIL 6: the actual language is exactly {'ab'}", accepted_only == ("ab",))

even_ones_dfa = dm.ALL_REFERENCE_DFAS["case_a"]
rf2 = dec.check_finiteness(even_ones_dfa)
check("check_finiteness: even_ones (genuinely infinite) is correctly identified as infinite", not rf2.is_finite)
check("check_finiteness: a real cycle is reported as evidence", bool(rf2.cycle_witness_states))

req_self = dec.check_equivalence(A, A)
check("check_equivalence: a machine is equivalent to itself", req_self.equivalent)

case_c_dfa = dm.ALL_REFERENCE_DFAS["case_c"]
at_most_two_a_dfa = dm.ALL_REFERENCE_DFAS["at_most_two_a"]
req_diff = dec.check_equivalence(case_c_dfa, at_most_two_a_dfa)
check("check_equivalence: exactly-two-a's != at-most-two-a's", not req_diff.equivalent)
check("check_equivalence: witness independently re-verified to actually disagree",
      req_diff.witness_verified_independently
      and dm.accepts(case_c_dfa, req_diff.witness) != dm.accepts(at_most_two_a_dfa, req_diff.witness))

check("check_inclusion: a language includes itself", dec.check_inclusion(case_c_dfa, case_c_dfa).is_subset)
check("check_inclusion: exactly-two-a's is a subset of at-most-two-a's",
      dec.check_inclusion(case_c_dfa, at_most_two_a_dfa).is_subset)
ri_false = dec.check_inclusion(at_most_two_a_dfa, case_c_dfa)
check("check_inclusion: at-most-two-a's is NOT a subset of exactly-two-a's", not ri_false.is_subset)
check("check_inclusion: witness independently verified (accepted by A, rejected by B)",
      ri_false.witness_verified_independently
      and dm.accepts(at_most_two_a_dfa, ri_false.witness) is True
      and dm.accepts(case_c_dfa, ri_false.witness) is False)

check("check_membership: 'ab' ends in b", dec.check_membership(A, "ab") is True)
check("check_membership: 'ba' does not end in b", dec.check_membership(A, "ba") is False)

for pid, steps in dec.DECISION_PIPELINES.items():
    check(f"decision pipeline {pid}: canonical order validates", dec.validate_pipeline_order(pid, steps))
    scrambled = tuple(reversed(steps))
    if scrambled != steps:
        check(f"decision pipeline {pid}: scrambled order rejected", not dec.validate_pipeline_order(pid, scrambled))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
