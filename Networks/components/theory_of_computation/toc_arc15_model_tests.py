"""Permanent model-layer test suite for Arc 15 ("Can Any Program Answer
This?"). Covers toc_decidability_model, toc_dovetailing, toc_diagonalization,
toc_reduction_model, toc_pcp_model, toc_pcp_reduction, toc_rice_model, and
toc_computability_boundary - every check against an INDEPENDENT oracle
(a hand-written predicate, a direct re-run of the real toc_tm_model engine,
or a hand-derived expected table), never an engine validated against
itself.

Run via:
    python -m components.theory_of_computation.toc_arc15_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref
from components.theory_of_computation import toc_decidability_model as dm
from components.theory_of_computation import toc_dovetailing as dv
from components.theory_of_computation import toc_diagonalization as diag
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_pcp_model as pcp
from components.theory_of_computation import toc_pcp_reduction as pr
from components.theory_of_computation import toc_rice_model as rice
from components.theory_of_computation import toc_computability_boundary as bnd

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# ============================================================================
# A. toc_decidability_model
# ============================================================================

_ODD = ref.ALL_REFERENCE_MACHINES["odd_number_of_ones"]
_LOOP = ref.ALL_REFERENCE_MACHINES["looping_machine"]
_L = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]
_LEAKY = ref.ALL_REFERENCE_MACHINES["leaky_recognizer_zero_n_one_n"]
_NOTL = ref.ALL_REFERENCE_MACHINES["complement_zero_n_one_n"]

for w in ["", "0", "1", "101", "1111"]:
    v = dm.recognize_halt(_ODD, w, 500)
    check(f"recognize_halt(decider, {w!r}) == ACCEPT (independent: decider always halts)", v.status == dm.STATUS_ACCEPT)

v = dm.recognize_halt(_LOOP, "0", 100)
check("recognize_halt(looping_machine, '0') == STILL_RUNNING", v.status == dm.STATUS_STILL_RUNNING)

for w in ["0011", "", "000111"]:
    v = dm.recognize_a_tm(_L, w, 300)
    check(f"recognize_a_tm(L, {w!r}) == ACCEPT matches independent ref.is_zero_n_one_n", v.status == dm.STATUS_ACCEPT and ref.is_zero_n_one_n(w))
for w in ["0101", "001", "10"]:
    v = dm.recognize_a_tm(_L, w, 300)
    check(f"recognize_a_tm(L, {w!r}) == REJECT matches independent ref.is_zero_n_one_n", v.status == dm.STATUS_REJECT and not ref.is_zero_n_one_n(w))

v = dm.recognize_a_tm(_LOOP, "0", 100)
check("recognize_a_tm(looping_machine, '0') == STILL_RUNNING", v.status == dm.STATUS_STILL_RUNNING)

classification = dm.classify_over_inputs(_ODD, ["0", "1", "11", "111"], 200)
check("classify_over_inputs(decider) reports all_halted=True", classification.all_halted)
classification2 = dm.classify_over_inputs(_LEAKY, ["0011", "0101"], 200)
check("classify_over_inputs(leaky recognizer, incl. a looping input) reports all_halted=False", not classification2.all_halted)

swapped = dm.naive_complement_swap(_L)
check("naive_complement_swap swaps accept/reject labels", swapped.accept_state == _L.reject_state and swapped.reject_state == _L.accept_state)
check("naive_complement_swap preserves transitions", swapped.transitions == _L.transitions)

trap = dm.demonstrate_complement_trap(_LEAKY, member_input="0011", looping_input="0101", max_steps=200)
check("complement trap demonstrated on a genuinely looping non-member", trap.trap_demonstrated)
check("complement trap: original accepts the member", trap.original_on_member == dm.STATUS_ACCEPT)
check("complement trap: swapped rejects the member (correct flip)", trap.swapped_on_member == dm.STATUS_REJECT)
check("complement trap: swapped STILL loops on the looping non-member (the actual trap)", trap.swapped_on_looping == dm.STATUS_STILL_RUNNING)

# adversarial: empty input on every recognizer
for fn in (dm.recognize_halt, dm.recognize_a_tm):
    v = fn(_L, "", 200)
    check(f"{fn.__name__}(L, '') does not raise and returns a real status", v.status in (dm.STATUS_ACCEPT, dm.STATUS_REJECT, dm.STATUS_STILL_RUNNING))


# ============================================================================
# B. toc_dovetailing - exhaustive small-length sweep, independent oracle
# ============================================================================

_dovetail_sweep_total = 0
for length in range(0, 7):
    from itertools import product
    for combo in product("01", repeat=length):
        w = "".join(combo)
        _dovetail_sweep_total += 1
        result = dv.dovetail(_L, _NOTL, w, 400)
        expected = ref.is_zero_n_one_n(w)
        check(f"dovetail({w!r}) membership matches independent ref.is_zero_n_one_n (exhaustive sweep)",
              result.membership == expected, f"got {result.membership}, expected {expected}")
check(f"dovetailing exhaustive sweep covered {_dovetail_sweep_total} strings (length 0-6 over {{0,1}})", _dovetail_sweep_total == sum(2 ** n for n in range(7)))


# ============================================================================
# C. toc_diagonalization
# ============================================================================

c1, c2 = diag.both_cases_contradict()
check("diagonalization: H says HALTS case contradicts", c1.contradicts_h)
check("diagonalization: H says DOES_NOT_HALT case contradicts", c2.contradicts_h)
check("construction_rule(HALTS) == DOES_NOT_HALT", diag.construction_rule(diag.HALTS) == diag.DOES_NOT_HALT)
check("construction_rule(DOES_NOT_HALT) == HALTS", diag.construction_rule(diag.DOES_NOT_HALT) == diag.HALTS)
try:
    diag.construction_rule("garbage")
    check("construction_rule raises ValueError on invalid input", False)
except ValueError:
    check("construction_rule raises ValueError on invalid input", True)

check("validate_proof_order true for exact order", diag.validate_proof_order(list(diag.PROOF_STEPS)))
shuffled = list(diag.PROOF_STEPS[1:]) + [diag.PROOF_STEPS[0]]
check("validate_proof_order false for shuffled order", not diag.validate_proof_order(shuffled))
check("validate_complement_halt_argument true for exact order", diag.validate_complement_halt_argument(list(diag.COMPLEMENT_HALT_ARGUMENT)))
check("validate_complement_halt_argument false for wrong order", not diag.validate_complement_halt_argument(list(reversed(diag.COMPLEMENT_HALT_ARGUMENT))))


# ============================================================================
# D. toc_reduction_model
# ============================================================================

good = red.check_reduction("A", "B", [("c1", True, True), ("c2", False, False)], source_known_undecidable=True)
check("check_reduction: valid case -> conclusion_valid", good.conclusion_valid)
bad_equiv = red.check_reduction("A", "B", [("c1", True, False)], source_known_undecidable=True)
check("check_reduction: broken equivalence -> conclusion_valid False", not bad_equiv.conclusion_valid)
bad_dir = red.check_reduction("A", "B", [("c1", True, True)], source_known_undecidable=False)
check("check_reduction: wrong direction -> conclusion_valid False", not bad_dir.conclusion_valid)
check("compose: all valid -> True", red.compose(True, True, True))
check("compose: any invalid -> False", not red.compose(True, True, False))

_reduction_machines = [ref.ALL_REFERENCE_MACHINES[k] for k in
                       ("odd_number_of_ones", "unary_increment", "looping_machine", "flip_first_bit")]
_reduction_checks = 0
for machine in _reduction_machines:
    for w in ["", "0", "1", "11"]:
        for x0 in ["0", "1", ""]:
            _reduction_checks += 1
            in_halt, in_atm, n_status = red.halt_to_atm_membership(machine, w, x0, 1500)
            check(f"HALT<=m A_TM: machine={machine.start} w={w!r} x0={x0!r} membership agrees (independent: direct M run vs constructed N run)",
                  in_halt == in_atm, f"in_halt={in_halt} in_atm={in_atm} n_status={n_status}")
check(f"reduction membership-equivalence checked across {_reduction_checks} (machine,w,x0) combinations", _reduction_checks == len(_reduction_machines) * 4 * 3)


# ============================================================================
# E. toc_pcp_model
# ============================================================================

solvable = pcp.small_solvable_instance()
res = pcp.bounded_search(solvable, max_depth=8, max_nodes=200000)
check("small_solvable_instance: SOLUTION_FOUND", res.status == pcp.STATUS_SOLUTION_FOUND)
check("small_solvable_instance: solution independently verified via build_sequence_strings",
      res.solution is not None and pcp.has_match(solvable, list(res.solution)))

unsolvable = pcp.small_unsolvable_within_bound_instance()
res2 = pcp.bounded_search(unsolvable, max_depth=10, max_nodes=200000)
check("small_unsolvable_within_bound_instance: NO_SOLUTION_FOUND_WITHIN_BOUND (every domino's top is longer than its bottom)",
      res2.status == pcp.STATUS_NO_SOLUTION_WITHIN_BOUND)

res3 = pcp.bounded_search(solvable, max_depth=8, max_nodes=5)
check("tiny node budget on a real solvable instance -> SEARCH_TRUNCATED (never silently 'no solution')",
      res3.status == pcp.STATUS_SEARCH_TRUNCATED)

check("has_match returns False for empty sequence", not pcp.has_match(solvable, []))


# ============================================================================
# F. toc_pcp_reduction - now GENERAL machines (RIGHT/STAY/LEFT), forward
# AND reverse direction, plus the MPCP-degeneracy regression that a real
# bug (a earlier "PCP" instance was trivially solvable by any single copy
# tile) was found and fixed for.
# ============================================================================

_pcp_test_machines = {
    "unary_increment": ["", "1", "11", "111", "1111"],
    "flip_first_bit": ["0", "1"],
    "odd_number_of_ones": ["1", "111"],
    "zero_n_one_n": ["01", "0011", "000111", ""],  # has real LEFT moves
    "zero_n_one_n_two_n": ["012", "001122", ""],  # has real LEFT moves
}

for mname, inputs in _pcp_test_machines.items():
    machine = ref.ALL_REFERENCE_MACHINES[mname]
    for w in inputs:
        result = pr.derive_accepting_solution(machine, w, 2000)
        check(f"PCP/MPCP history reduction for {mname}({w!r}): a real solution was derived", result is not None)
        if result is None:
            continue
        reduction, indices = result
        top, bottom = pcp.build_sequence_strings(reduction.instance, indices)
        check(f"PCP/MPCP history reduction for {mname}({w!r}): top==bottom (independent string check)",
              top == bottom, f"top={top!r} bottom={bottom!r}")
        check(f"PCP/MPCP history reduction for {mname}({w!r}): sequence begins with the required START domino "
              f"(MPCP semantics)", indices[0] == reduction.start_index)
        # REVERSE DIRECTION: genuinely re-decode the matched string and
        # validate every step against the machine's real transition table.
        verdict = pr.decode_and_validate(machine, w, reduction, indices)
        check(f"reverse-direction decode_and_validate({mname}, {w!r}) accepts its own forward-derived witness "
              f"as a real, legal computation", verdict.valid, verdict.reason)

res_loop = pr.derive_accepting_solution(_LOOP, "0", 100)
check("PCP history reduction on a non-accepting run returns None (never a fabricated solution)", res_loop is None)


# --- F1. The MPCP-degeneracy regression: unrestricted PCP search over a
# --- real reduction instance finds a spurious one-copy-tile "solution"
# --- that means nothing; MPCP-constrained search (requiring the sequence
# --- to start with the real START domino) must not. ------------------

_flip = ref.ALL_REFERENCE_MACHINES["flip_first_bit"]
_flip_reduction = pr.build_instance_for_input(_flip, "0")
_naive_search = pcp.bounded_search(_flip_reduction.instance, max_depth=5, max_nodes=50000)
check("REGRESSION: unrestricted PCP search over a real reduction instance finds the known spurious "
      "single-copy-tile degeneracy (documented in toc_pcp_reduction's own module docstring)",
      _naive_search.status == pcp.STATUS_SOLUTION_FOUND and len(_naive_search.solution) == 1)
if _naive_search.solution:
    spurious_verdict = pr.decode_and_validate(_flip, "0", _flip_reduction, list(_naive_search.solution))
    check("the spurious unrestricted-PCP 'solution' is correctly REJECTED by decode_and_validate "
          "(it does not begin with the START domino)", not spurious_verdict.valid)

_mpcp_search = pcp.mpcp_bounded_search(_flip_reduction.instance, _flip_reduction.start_index, max_depth=30, max_nodes=200000)
check("MPCP-constrained search (required first domino) finds a REAL solution", _mpcp_search.status == pcp.STATUS_SOLUTION_FOUND)
if _mpcp_search.solution:
    mpcp_verdict = pr.decode_and_validate(_flip, "0", _flip_reduction, list(_mpcp_search.solution))
    check("MPCP-constrained search's independently-found solution is validated as a real legal computation "
          "(never derived by this module's own forward derivation)", mpcp_verdict.valid, mpcp_verdict.reason)

_zon_reject_reduction = pr.build_instance_for_input(ref.ALL_REFERENCE_MACHINES["zero_n_one_n"], "0101")
_mpcp_reject_search = pcp.mpcp_bounded_search(_zon_reject_reduction.instance, _zon_reject_reduction.start_index,
                                               max_depth=25, max_nodes=200000)
check("MPCP-constrained search finds NO solution within bound for a genuinely rejecting input "
      "(the construction does not over-accept)", _mpcp_reject_search.status == pcp.STATUS_NO_SOLUTION_WITHIN_BOUND)


# --- F2. Adversarial reverse-direction tests (spec S6/S8D): malformed, ---
# --- spurious, and mismatched sequences must be rejected with a reason. --

_zon = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]
_zon_result = pr.derive_accepting_solution(_zon, "0011", 1000)
_zon_reduction, _zon_indices = _zon_result

check("adversarial: empty index sequence is rejected",
      not pr.decode_and_validate(_zon, "0011", _zon_reduction, []).valid)
check("adversarial: sequence not starting with the START domino is rejected",
      not pr.decode_and_validate(_zon, "0011", _zon_reduction, [0] + _zon_indices[1:]).valid)
check("adversarial: an out-of-range domino index is rejected",
      not pr.decode_and_validate(_zon, "0011", _zon_reduction, _zon_indices + [999999]).valid)
check("adversarial: a truncated sequence (premature closing / never reaches equality) is rejected",
      not pr.decode_and_validate(_zon, "0011", _zon_reduction, _zon_indices[:-1]).valid)
check("adversarial: a genuine witness checked against the WRONG claimed input is rejected "
      "(wrong initial tape contents)",
      not pr.decode_and_validate(_zon, "01", _zon_reduction, _zon_indices).valid)
_unary_result = pr.derive_accepting_solution(ref.ALL_REFERENCE_MACHINES["unary_increment"], "1", 100)
_unary_reduction, _unary_indices = _unary_result
check("adversarial: a witness for one machine's instance checked against a DIFFERENT machine is rejected "
      "(malformed configuration block - wrong alphabet/states entirely)",
      not pr.decode_and_validate(_zon, "0011", _unary_reduction, _unary_indices).valid)


# ============================================================================
# G. toc_rice_model - independent re-derivation of semantic/nontrivial status
# ============================================================================

_expected_semantic = {"L_empty": True, "L_everything": True, "L_contains_11": True, "L_finite": True,
                       "state_count": False, "start_state_name": False}
for key, expected in _expected_semantic.items():
    d = rice.demonstrate(key)
    check(f"rice.demonstrate({key!r}).template.is_semantic == {expected} (hand-derived expectation)",
          d.template.is_semantic == expected)
    if expected:
        check(f"rice.demonstrate({key!r}) is nontrivial (has real positive+negative examples)", d.nontrivial)
        check(f"rice.demonstrate({key!r}).rice_applies == True", d.rice_applies)
    else:
        check(f"rice.demonstrate({key!r}).rice_applies == False (syntactic)", not d.rice_applies)

# independent cross-check: positive/negative example statuses match a direct run
d = rice.demonstrate("L_empty", sample_input="11")
direct_pos = tm.run_deterministic(ref.ALL_REFERENCE_MACHINES["reject_everything"], "11", 200).status
check("rice L_empty positive example status matches an independently direct tm.run_deterministic call",
      d.positive_machine_status_sample == direct_pos)


# ============================================================================
# H. toc_computability_boundary
# ============================================================================

_expected_matrix = {
    ("REGULAR", "REGULAR"): True, ("REGULAR", "CONTEXT_FREE"): True, ("REGULAR", "DECIDABLE"): True, ("REGULAR", "RECOGNIZABLE"): True,
    ("CONTEXT_FREE", "REGULAR"): False, ("CONTEXT_FREE", "CONTEXT_FREE"): True, ("CONTEXT_FREE", "DECIDABLE"): True, ("CONTEXT_FREE", "RECOGNIZABLE"): True,
    ("DECIDABLE", "REGULAR"): False, ("DECIDABLE", "CONTEXT_FREE"): False, ("DECIDABLE", "DECIDABLE"): True, ("DECIDABLE", "RECOGNIZABLE"): True,
    ("RECOGNIZABLE", "REGULAR"): False, ("RECOGNIZABLE", "CONTEXT_FREE"): False, ("RECOGNIZABLE", "DECIDABLE"): False, ("RECOGNIZABLE", "RECOGNIZABLE"): True,
}
for (a, b), expected in _expected_matrix.items():
    check(f"is_nested_subset_of({a!r}, {b!r}) == {expected} (hand-derived containment matrix)",
          bnd.is_nested_subset_of(a, b) == expected)

check("is_nested_subset_of never accepts NOT_RECOGNIZABLE as an argument", not bnd.is_nested_subset_of("NOT_RECOGNIZABLE", "RECOGNIZABLE"))
check("classify_relationship handles NOT_RECOGNIZABLE as not comparable", "not comparable" in bnd.classify_relationship("RECOGNIZABLE", "NOT_RECOGNIZABLE"))
check("all 5 boundary examples exist", all(level in bnd.BOUNDARY_EXAMPLES for level in bnd.ALL_LEVELS))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
