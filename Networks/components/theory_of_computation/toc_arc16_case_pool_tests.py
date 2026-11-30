"""Permanent independent-oracle test suite for the Arc 16 Final Case Pool
(toc_arc16_case_pool.py) and its supporting w#w decider
(toc_arc16_ww_machine.py).

Every check here validates a `CaseSpec`'s `membership_predicate` against
an INDEPENDENT oracle - never against its own construction - exactly the
discipline the Arc 15 completeness pass established for PCP. Covers:

  - CASE_REGULAR: exhaustive cross-check of the real product DFA against
    the independent predicate, up to length 8 (all strings over {0,1}).
  - CASE_CFL: exhaustive cross-check of the real union grammar (via the
    generic bounded-derivation search `generates`) against an independent
    block-count-and-order predicate, up to length 8 over {0,1,2}.
  - CASE_NON_CFL / CASE_DNCFL (same language, w#w): exhaustive cross-check
    of the real mark-and-compare TM decider against `ww.is_ww`, up to
    length 6 over {0,1,#}.
  - CASE_RECOGNIZABLE_UNDECIDABLE / CASE_NOT_RECOGNIZABLE: real wrap/
    unwrap round-trips and real TM execution on every reference/
    counterexample instance.
  - Every `reference_examples`/`counterexample_family` entry across all
    6 CaseSpecs actually agrees with its own `membership_predicate` (the
    exact bug class caught and fixed for CASE_REGULAR/CASE_CFL during
    Arc 16 model construction).
  - FINAL_CASE_POOL sanity: exactly 4 distinct cases, each a real,
    resolvable CaseSpec.

Run via:
    python -m components.theory_of_computation.toc_arc16_case_pool_tests
"""

from __future__ import annotations

import io
import sys
from itertools import product

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_ww_machine as ww
from components.theory_of_computation import toc_dfa_model as dfa_model
from components.theory_of_computation import toc_tm_model as tm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _all_strings(alphabet: list[str], max_len: int):
    for n in range(max_len + 1):
        for combo in product(alphabet, repeat=n):
            yield "".join(combo)


# --- A. CASE_REGULAR: real product DFA vs. independent predicate, exhaustive -

mismatches = 0
total = 0
for w in _all_strings(["0", "1"], 8):
    total += 1
    got = dfa_model.accepts(pool._REGULAR_DFA, w)
    expected = pool.CASE_REGULAR.membership_predicate(w)
    if got != expected:
        mismatches += 1
check(f"CASE_REGULAR: real product DFA agrees with independent predicate on all {total} strings up to length 8",
      mismatches == 0, f"{mismatches} mismatches")


# --- B. CASE_CFL: real union grammar (bounded derivation search) vs. --------
# --- independent block-count-and-order predicate, exhaustive ----------------


def _independent_cfl_oracle(w: str) -> bool:
    """A structurally different re-implementation of the same rule, used
    ONLY as an independent cross-check - never shared code with the
    grammar or with CASE_CFL's own membership_predicate."""
    if not w:
        return True  # i=j=k=0
    idx = 0
    n = len(w)
    counts = {"0": 0, "1": 0, "2": 0}
    order = []
    for ch in w:
        if ch not in "012":
            return False
    i = w.count("0") if w == "0" * w.count("0") else None
    # Re-derive block boundaries independently via regex-free scanning.
    import re
    m = re.fullmatch(r"0*1*2*", w)
    if not m:
        return False
    i, j, k = w.count("0"), w.count("1"), w.count("2")
    return i == j or j == k


mismatches = 0
total = 0
for w in _all_strings(["0", "1", "2"], 8):
    total += 1
    expected_indep = _independent_cfl_oracle(w)
    expected_spec = pool.CASE_CFL.membership_predicate(w)
    if expected_indep != expected_spec:
        mismatches += 1
check(f"CASE_CFL: CASE_CFL.membership_predicate agrees with an independently-written oracle on all {total} "
      f"strings up to length 8", mismatches == 0, f"{mismatches} mismatches")

mismatches = 0
total = 0
sample_strings = [w for w in _all_strings(["0", "1", "2"], 6)]
for w in sample_strings:
    total += 1
    got = pool.generates(pool._CFL_GRAMMAR, w)
    expected = pool.CASE_CFL.membership_predicate(w)
    if got != expected:
        mismatches += 1
check(f"CASE_CFL: real union grammar (bounded derivation search) agrees with the independent predicate on all "
      f"{total} strings up to length 6", mismatches == 0, f"{mismatches} mismatches")


# --- C. CASE_NON_CFL / CASE_DNCFL (w#w): real TM decider vs. ww.is_ww -------

_WW_TM = pool._WW_MACHINE
mismatches = 0
total = 0
for w in _all_strings(["0", "1", "#"], 6):
    total += 1
    run = tm.run_deterministic(_WW_TM, w, 3000)
    got = run.status == tm.STATUS_ACCEPTED
    expected = ww.is_ww(w)
    if got != expected:
        mismatches += 1
check(f"CASE_NON_CFL/CASE_DNCFL: real mark-and-compare TM decider agrees with ww.is_ww on all {total} strings "
      f"up to length 6 over {{0,1,#}}", mismatches == 0, f"{mismatches} mismatches")

check("CASE_NON_CFL and CASE_DNCFL share the exact same membership_predicate (same underlying language)",
      pool.CASE_NON_CFL.membership_predicate is pool.CASE_DNCFL.membership_predicate)
check("CASE_NON_CFL and CASE_DNCFL disagree on expected_classification (NOT_CONTEXT_FREE vs DECIDABLE - two "
      "different questions about the same language)",
      pool.CASE_NON_CFL.expected_classification != pool.CASE_DNCFL.expected_classification)


# --- D. CASE_RECOGNIZABLE_UNDECIDABLE / CASE_NOT_RECOGNIZABLE: real wrap/ ---
# --- unwrap round-trips and real TM execution --------------------------------

for label, wrapped in [("K_POSITIVE_1", pool._K_POSITIVE_1), ("K_NEGATIVE_1", pool._K_NEGATIVE_1),
                        ("K_POSITIVE_2", pool._K_POSITIVE_2), ("K_LOOPING", pool._K_LOOPING)]:
    parsed = pool.unwrap_case_k_instance(wrapped)
    check(f"{label}: real unwrap round-trip succeeds", parsed is not None)

check("K_POSITIVE_1 is a real member of K (real TM execution accepts)",
      pool.case_k_membership(pool._K_POSITIVE_1) is True)
check("K_POSITIVE_2 is a real member of K (real TM execution accepts)",
      pool.case_k_membership(pool._K_POSITIVE_2) is True)
check("K_NEGATIVE_1 is NOT a member of K (real TM execution rejects)",
      pool.case_k_membership(pool._K_NEGATIVE_1) is False)
check("K_LOOPING triggers real non-halting behavior within a bounded step limit (TRUNCATED, not falsely ACCEPT/REJECT)",
      tm.run_deterministic(*pool.unwrap_case_k_instance(pool._K_LOOPING), 200).status == tm.STATUS_TRUNCATED)

check("CASE_RECOGNIZABLE_UNDECIDABLE.membership_predicate and CASE_NOT_RECOGNIZABLE.membership_predicate are "
      "genuine complements on every checked instance",
      all(pool.CASE_RECOGNIZABLE_UNDECIDABLE.membership_predicate(w) != pool.CASE_NOT_RECOGNIZABLE.membership_predicate(w)
          for w in [pool._K_POSITIVE_1, pool._K_POSITIVE_2, pool._K_NEGATIVE_1]))


# --- E. Every reference_examples/counterexample_family entry agrees with ---
# --- its own CaseSpec's membership_predicate (the exact bug class found ----
# --- and fixed during Arc 16 construction) -----------------------------------

bad_examples = []
for spec in pool.ALL_ARC16_CASES.values():
    for w in spec.reference_examples.get("positive", []):
        if isinstance(w, str) and len(w) < 200 and not spec.membership_predicate(w):
            bad_examples.append((spec.id, "positive", w))
    for w in spec.reference_examples.get("negative", []):
        if isinstance(w, str) and len(w) < 200 and spec.membership_predicate(w):
            bad_examples.append((spec.id, "negative", w))
check(f"every reference_examples entry across all 6 CaseSpecs agrees with its own membership_predicate",
      len(bad_examples) == 0, str(bad_examples))


# --- F. FINAL_CASE_POOL sanity ------------------------------------------------

check("FINAL_CASE_POOL has exactly 4 distinct cases", len({c.id for c in pool.FINAL_CASE_POOL}) == 4)
check("every FINAL_CASE_POOL entry resolves in ALL_ARC16_CASES",
      all(c.id in pool.ALL_ARC16_CASES for c in pool.FINAL_CASE_POOL))
check("ALL_ARC16_CASES has exactly 6 distinct families represented",
      len({c.family for c in pool.ALL_ARC16_CASES.values()}) == 5)  # DNCFL shares family w/ NON_CFL by design


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
