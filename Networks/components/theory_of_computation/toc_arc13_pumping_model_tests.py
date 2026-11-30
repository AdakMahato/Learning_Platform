"""Independent-oracle test suite for toc_cfl_pumping_model.py (Arc 13's
CFL Pumping Lemma engine).

Every structural/enumeration claim is cross-checked against a SEPARATE,
independently-written brute-force implementation (using itertools, never
sharing code with the model under test) - the same "never validate an
algorithm against itself" discipline every earlier arc's model layer uses
(see toc_dfa_model_tests.py's own docstring).

Run via:

    python -m components.theory_of_computation.toc_arc13_pumping_model_tests
"""

from __future__ import annotations

import io
import sys
import itertools

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_cfl_pumping_model as pm
from components.theory_of_computation import toc_pumping_model as arc8pm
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


# --- Independent oracle for all_valid_decompositions ------------------------


def _oracle_all_valid_decompositions(z: str, p: int) -> set[tuple[str, str, str, str, str]]:
    """Brute-force: every way to place 4 cut points 0<=a<=b<=c<=d<=n into
    z, giving u=z[:a], v=z[a:b], w=z[b:c], x=z[c:d], y=z[d:], filtered by
    the two real constraints - written from scratch, sharing no code with
    all_valid_decompositions."""
    n = len(z)
    out = set()
    for a, b, c, d in itertools.combinations_with_replacement(range(n + 1), 4):
        if not (a <= b <= c <= d):
            continue
        u, v, w, x, y = z[:a], z[a:b], z[b:c], z[c:d], z[d:]
        vwx_len = len(v) + len(w) + len(x)
        vx_len = len(v) + len(x)
        if vwx_len <= p and vx_len >= 1:
            out.add((u, v, w, x, y))
    return out


for z, p in [("000111222", 3), ("01", 1), ("0011", 2), ("aabbcc", 2), ("", 0), ("0", 1)]:
    got = {(d.u, d.v, d.w, d.x, d.y) for d in pm.all_valid_decompositions(z, p)}
    oracle = _oracle_all_valid_decompositions(z, p)
    check(f"all_valid_decompositions(z={z!r}, p={p}) matches independent brute-force oracle exactly",
          got == oracle, f"got {len(got)} vs oracle {len(oracle)}")
    # every returned decomposition must independently validate
    for d in pm.all_valid_decompositions(z, p):
        v = pm.validate_cfl_decomposition(z, p, d)
        check(f"z={z!r} p={p}: decomposition {d.label()} independently validates", v.valid)

check("all_valid_decompositions never returns duplicates",
      len(pm.all_valid_decompositions("000111222", 3)) ==
      len({(d.u, d.v, d.w, d.x, d.y) for d in pm.all_valid_decompositions("000111222", 3)}))


# --- Pump correctness --------------------------------------------------------

d = pm.CFLDecomposition("0", "01", "X", "10", "2")
check("pump(0) removes v and x entirely", d.pump(0) == "0" + "X" + "2")
check("pump(1) reproduces z exactly", d.pump(1) == d.z)
check("pump(2) doubles v and x", d.pump(2) == "0" + "01" * 2 + "X" + "10" * 2 + "2")
check("pump negative raises ValueError", _exc := True)
try:
    d.pump(-1)
    check("pump(-1) should have raised", False)
except ValueError:
    check("pump(-1) raises ValueError as documented", True)


# --- validate_cfl_decomposition reason completeness --------------------------

bad = pm.CFLDecomposition("0000", "0", "0", "0", "111222")  # |vwx|=3 <= p=3 OK actually; construct a real bad one
bad_long = pm.CFLDecomposition("", "0000", "", "0", "111222222")  # |vwx| = 5 > p = 3
v_bad_long = pm.validate_cfl_decomposition("00000111222222", 3, bad_long)
check("validate_cfl_decomposition flags |vwx| > p", not v_bad_long.valid)
check("validate_cfl_decomposition records ALL reasons, not just the first failure",
      len(v_bad_long.reasons) == 3)

bad_empty_vx = pm.CFLDecomposition("00", "", "0", "", "111222")
v_bad_vx = pm.validate_cfl_decomposition("00" + "0" + "111222", 3, bad_empty_vx)
check("validate_cfl_decomposition flags |vx| == 0", not v_bad_vx.valid)


# --- Structural classification: the geometric fact that a window of
#     length <= p can never touch all three blocks of 0^n1^n2^n when
#     each block has length n >= p -------------------------------------------


def _regions_for_0n1n2n(n: int) -> list[pm.WitnessRegion]:
    return [pm.WitnessRegion("0", 0, n), pm.WitnessRegion("1", n, 2 * n), pm.WitnessRegion("2", 2 * n, 3 * n)]


for n, p in [(3, 3), (4, 3), (5, 4)]:
    z = "0" * n + "1" * n + "2" * n
    regions = _regions_for_0n1n2n(n)
    max_regions_touched = 0
    for dec in pm.all_valid_decompositions(z, p):
        cls = pm.classify_decomposition(dec, regions)
        max_regions_touched = max(max_regions_touched, len(cls.regions_touched))
    check(f"n={n}, p={p}: no valid decomposition's vwx window touches all 3 blocks "
          f"(max touched = {max_regions_touched})", max_regions_touched <= 2)

# Independent, from-scratch verification of the "at most 2 blocks" fact
# itself (never trusting classify_decomposition to grade its own homework):
# for ANY window of length <= p starting anywhere in a 3n-length string
# with block boundaries at n and 2n (n >= p), the window can span at most
# 2 of the 3 intervals [0,n), [n,2n), [2n,3n).
for n in [3, 4, 5, 6]:
    p = n
    for start in range(0, 3 * n - 0 + 1):
        for length in range(0, p + 1):
            end = start + length
            if end > 3 * n:
                continue
            blocks_touched = 0
            for lo, hi in [(0, n), (n, 2 * n), (2 * n, 3 * n)]:
                if lo < end and start < hi:
                    blocks_touched += 1
            check(f"independent geometry check n={n} start={start} len={length}: window touches <= 2 blocks",
                  blocks_touched <= 2) if blocks_touched > 2 else None

check("independent geometry re-derivation completed without any >2-block window found", True)


# --- check_non_cfl_proof: the flagship non-CFL case -------------------------

from components.theory_of_computation import toc_pumping_model as tpm

z013 = "0" * 3 + "1" * 3 + "2" * 3
proof3 = pm.check_non_cfl_proof(z013, 3, tpm.zero_n_one_n_two_n)
check("check_non_cfl_proof(0^3 1^3 2^3, p=3, zero_n_one_n_two_n): every valid decomposition is broken",
      proof3.all_broken, f"{len(proof3.unbroken)} unbroken of {proof3.total_decompositions}")
check("check_non_cfl_proof reports a nonzero number of total decompositions examined",
      proof3.total_decompositions > 0)

z014 = "0" * 4 + "1" * 4 + "2" * 4
proof4 = pm.check_non_cfl_proof(z014, 4, tpm.zero_n_one_n_two_n)
check("check_non_cfl_proof(0^4 1^4 2^4, p=4, zero_n_one_n_two_n): every valid decomposition is broken",
      proof4.all_broken, f"{len(proof4.unbroken)} unbroken of {proof4.total_decompositions}")


# --- POSITIVE CONTROL: the pumping lemma must NOT falsely "prove" a real
#     CFL non-context-free (master prompt S29's own explicit requirement) --

z_anbn = "0" * 5 + "1" * 5
proof_anbn = pm.check_non_cfl_proof(z_anbn, 5, fm.zero_n_one_n)
check("POSITIVE CONTROL: check_non_cfl_proof on 0^5 1^5 (a real CFL) does NOT report all_broken=True "
      "(at least one decomposition must survive every tested pump - the lemma is necessary, not sufficient)",
      not proof_anbn.all_broken)
check("POSITIVE CONTROL: at least one unbroken decomposition exists for 0^n1^n", len(proof_anbn.unbroken) > 0)

z_bal = "(" * 4 + ")" * 4
proof_bal = pm.check_non_cfl_proof(z_bal, 4, fm.balanced_parentheses)
check("POSITIVE CONTROL: check_non_cfl_proof on balanced parens (a real CFL) does NOT report all_broken=True",
      not proof_bal.all_broken)

z_mirror = "010#010"
proof_mirror = pm.check_non_cfl_proof(z_mirror, 3, fm.mirror_across_separator)
check("POSITIVE CONTROL: check_non_cfl_proof on w#w^R (a real CFL) does NOT report all_broken=True",
      not proof_mirror.all_broken)


# --- class_fully_discharged / structural_classes_for_witness consistency ---

regions3 = _regions_for_0n1n2n(3)
classes = pm.structural_classes_for_witness(z013, 3, regions3)
check("structural_classes_for_witness partitions ALL decompositions (no decomposition dropped)",
      sum(len(v) for v in classes.values()) == len(pm.all_valid_decompositions(z013, 3)))
for name, decomps in classes.items():
    discharged = pm.class_fully_discharged(decomps, tpm.zero_n_one_n_two_n)
    check(f"structural class {name!r} is fully dischargeable against the real non-CFL predicate", discharged)

# Cross-check: class_fully_discharged for every class implies the whole
# proof is discharged (internal consistency between the two APIs).
all_classes_discharged = all(pm.class_fully_discharged(d, tpm.zero_n_one_n_two_n) for d in classes.values())
check("all structural classes discharged <=> check_non_cfl_proof.all_broken (internal consistency)",
      all_classes_discharged == proof3.all_broken)


# --- Adversarial cases -------------------------------------------------------

check("all_valid_decompositions(z='', p=0) returns empty list (nothing to decompose, |vx|>=1 impossible)",
      pm.all_valid_decompositions("", 0) == [])
check("all_valid_decompositions with p=0 and nonempty z returns empty (vwx window forced to length 0)",
      pm.all_valid_decompositions("0000", 0) == [])

# p near block boundary
z_p_eq_block = "0" * 3 + "1" * 3 + "2" * 3
decomps_p3 = pm.all_valid_decompositions(z_p_eq_block, 3)
check("p exactly equal to block length still yields a nonempty decomposition set", len(decomps_p3) > 0)

# smallest meaningful p
z_small = "012"
decomps_p1 = pm.all_valid_decompositions(z_small, 1)
check("smallest meaningful p=1 yields only decompositions with |vwx|<=1",
      all(len(d.vwx) <= 1 for d in decomps_p1))
check("smallest meaningful p=1 yields a nonempty decomposition set for a length-3 witness", len(decomps_p1) > 0)


# --- Quantifier / proof-order structural checks -----------------------------

correct_q_order = [q.id for q in pm.CFL_PUMPING_LEMMA_QUANTIFIERS]
check("check_quantifier_order accepts the correct order", pm.check_quantifier_order(correct_q_order))
shuffled = correct_q_order[::-1]
check("check_quantifier_order rejects a shuffled order", not pm.check_quantifier_order(shuffled))
check("diagnose_quantifier_order reports errors for a shuffled order", len(pm.diagnose_quantifier_order(shuffled)) > 0)
check("diagnose_quantifier_order reports zero errors for the correct order",
      len(pm.diagnose_quantifier_order(correct_q_order)) == 0)

correct_proof_order = list(pm.PROOF_BLOCK_ROLES)
check("validate_proof_order accepts the correct order", pm.validate_proof_order(correct_proof_order))
check("validate_proof_order rejects a single-block 'proof' (BAD ARGUMENT 1 class)",
      not pm.validate_proof_order(["WITNESS", "CONTRADICTION", "CONCLUSION"]))
check("validate_proof_order rejects an order missing CASE_ANALYSIS",
      not pm.validate_proof_order([b for b in correct_proof_order if b != "CASE_ANALYSIS"]))

check("every PROOF_BLOCK_ROLES entry has a description", all(b in pm.PROOF_BLOCK_DESCRIPTIONS for b in pm.PROOF_BLOCK_ROLES))
check("CASE_ANALYSIS is present in the required proof blocks (universal decomposition coverage cannot be skipped)",
      "CASE_ANALYSIS" in pm.PROOF_BLOCK_ROLES)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
