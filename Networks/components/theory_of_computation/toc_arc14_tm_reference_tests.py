"""Independent-oracle tests for toc_tm_reference.py - every reference
machine's real execution is compared against a plain-Python predicate that
never calls this module's own machines (the flagship reuses Arc 8's own
`toc_pumping_model.zero_n_one_n_two_n`, continuing that investigation
rather than inventing a parallel one). Also covers the 5 deliberately
broken variants (spec S41) and validates that every reference/faulty
machine is structurally well-formed (or, for the faulty ones, still at
least runnable).

Run via:

    python -m components.theory_of_computation.toc_arc14_tm_reference_tests
"""

from __future__ import annotations

import io
import sys
import itertools

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def accepts(machine: tm.TM, w: str, max_steps: int = 2000) -> bool | None:
    """True/False for a halted run, None if the run was truncated
    (never conflated with rejection)."""
    result = tm.run_deterministic(machine, w, max_steps=max_steps)
    if result.status == tm.STATUS_TRUNCATED:
        return None
    return result.status == tm.STATUS_ACCEPTED


# --- Every reference machine is structurally valid -----------------------

for name, machine in ref.ALL_REFERENCE_MACHINES.items():
    issues = tm.validate(machine)
    check(f"reference machine '{name}' is structurally valid", issues == [], str(issues))
    check(f"reference machine '{name}' is deterministic", tm.is_deterministic(machine))


# --- Reference 1: odd number of 1s, vs. independent predicate ------------

_r1 = ref.ALL_REFERENCE_MACHINES["odd_number_of_ones"]
for w in ["", "0", "1", "11", "111", "0101", "111111", "10101"]:
    expected = ref.is_odd_number_of_ones(w)
    got = accepts(_r1, w)
    check(f"odd_number_of_ones({w!r}) matches independent predicate", got == expected, f"got {got}, expected {expected}")


# --- Reference 2: unary increment - compare the FINAL TAPE, not accept ---

_r2 = ref.ALL_REFERENCE_MACHINES["unary_increment"]
for n in range(0, 6):
    w = "1" * n
    result = tm.run_deterministic(_r2, w, max_steps=200)
    check(f"unary_increment halts (accepts) for n={n}", result.status == tm.STATUS_ACCEPTED)
    final_tape = result.configurations[-1].tape
    lo, hi = final_tape.bounds()
    actual_output = final_tape.to_string(0, max(hi, 0))
    expected_output = ref.expected_unary_increment(w)
    check(f"unary_increment({w!r}) produces the correct final tape",
          actual_output == expected_output, f"got {actual_output!r}, expected {expected_output!r}")


# --- Reference 3: 0^n1^n, vs. independent predicate, exhaustively small --

_r3 = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]
_alphabet_01 = ["0", "1"]
for length in range(0, 7):
    for combo in itertools.product(_alphabet_01, repeat=length):
        w = "".join(combo)
        expected = ref.is_zero_n_one_n(w)
        got = accepts(_r3, w, max_steps=500)
        check(f"zero_n_one_n({w!r}) matches independent predicate (exhaustive length {length})",
              got == expected, f"got {got}, expected {expected}")


# --- Reference 4 (flagship): 0^n1^n2^n, vs. Arc 8's own independent -------
# oracle, exhaustively over all strings up to a small length, plus larger
# well-formed positive cases.

_r4 = ref.ALL_REFERENCE_MACHINES["zero_n_one_n_two_n"]
_alphabet_012 = ["0", "1", "2"]
for length in range(0, 7):
    for combo in itertools.product(_alphabet_012, repeat=length):
        w = "".join(combo)
        expected = ref.is_zero_n_one_n_two_n(w)
        got = accepts(_r4, w, max_steps=2000)
        check(f"zero_n_one_n_two_n({w!r}) matches Arc 8's independent oracle (exhaustive length {length})",
              got == expected, f"got {got}, expected {expected}")

for n in [7, 8, 10]:
    w = "0" * n + "1" * n + "2" * n
    got = accepts(_r4, w, max_steps=20000)
    check(f"zero_n_one_n_two_n accepts a larger well-formed case n={n}", got is True, f"got {got}")

# targeted malformed cases beyond the exhaustive small sweep
for w, expected in [
    ("0" * 5 + "1" * 5 + "2" * 4, False),   # missing one 2
    ("0" * 4 + "1" * 5 + "2" * 5, False),   # extra one 1
    ("0" * 5 + "1" * 4 + "2" * 5, False),   # missing one 1
    ("2" + "0" * 3 + "1" * 3 + "2" * 2, False),  # wrong order
    ("0" * 3 + "2" * 3 + "1" * 3, False),   # wrong order (2 before 1)
    ("0" * 6 + "1" * 6 + "2" * 6, True),    # larger positive control
]:
    got = accepts(_r4, w, max_steps=20000)
    check(f"zero_n_one_n_two_n({w!r}) targeted case matches expectation {expected}", got == expected, f"got {got}")


# --- Reference 5: the looping machine genuinely never halts --------------

_r5 = ref.ALL_REFERENCE_MACHINES["looping_machine"]
loop_result = tm.run_deterministic(_r5, "0101", max_steps=1000)
check("looping_machine is TRUNCATED (never falsely REJECTED or ACCEPTED)",
      loop_result.status == tm.STATUS_TRUNCATED)
check("looping_machine's trace has exactly max_steps+1 configurations", len(loop_result.configurations) == 1001)
# also confirm it never halts even with a much larger bound (genuinely non-halting, not just slow)
loop_result_2 = tm.run_deterministic(_r5, "0101", max_steps=5000)
check("looping_machine is still TRUNCATED at a much larger bound (genuinely non-halting)",
      loop_result_2.status == tm.STATUS_TRUNCATED)


# --- Reference 6: flip_first_bit -------------------------------------------

_r6 = ref.ALL_REFERENCE_MACHINES["flip_first_bit"]
for w, expected_tape in [("0", "1"), ("1", "0")]:
    result = tm.run_deterministic(_r6, w, max_steps=10)
    check(f"flip_first_bit({w!r}) accepts", result.status == tm.STATUS_ACCEPTED)
    check(f"flip_first_bit({w!r}) produces the correct flipped tape",
          result.configurations[-1].tape.read(0) == expected_tape)
empty_result = tm.run_deterministic(_r6, "", max_steps=10)
check("flip_first_bit('') rejects (nothing to flip)", empty_result.status == tm.STATUS_REJECTED)


# --- Broken variants (spec S41): each genuinely fails on real input -------

_good = ref.ALL_REFERENCE_MACHINES["zero_n_one_n_two_n"]
check("sanity: the real flagship machine still accepts 001122", accepts(_good, "001122") is True)
check("sanity: the real flagship machine still rejects 0011222", accepts(_good, "0011222") is False)

_bug1 = ref.ALL_FAULTY_VARIANTS["never_returns"]
b1_result = accepts(_bug1, "0011222", max_steps=500)  # extra 2 - the real machine rejects this
check("BUG1 (never_returns): falsely ACCEPTS a string the correct machine rejects - it drifts into "
      "far-right blank territory after the first cycle and never returns to check for leftovers",
      b1_result is True and ref.is_zero_n_one_n_two_n("0011222") is False, f"got {b1_result}")

_bug2 = ref.ALL_FAULTY_VARIANTS["reprocesses_marked_symbol"]
b2_single = tm.run_deterministic(_bug2, "012", max_steps=500)
check("BUG2 (reprocesses_marked_symbol): even the trivial n=1 case now fails - removing the "
      "'X already marked, skip it' transition leaves the machine stuck as soon as it revisits its own mark",
      b2_single.status != tm.STATUS_ACCEPTED, f"got {b2_single.status}")

_bug3 = ref.ALL_FAULTY_VARIANTS["wrong_region_after_match"]
b3_result = accepts(_bug3, "001122", max_steps=500)
check("BUG3 (wrong_region_after_match): never correctly accepts a real multi-block case",
      b3_result is not True, f"got {b3_result}")

_bug4 = ref.ALL_FAULTY_VARIANTS["accepts_with_leftovers"]
b4_result = accepts(_bug4, "0112", max_steps=500)  # extra 1 - should be rejected, bug wrongly accepts
check("BUG4 (accepts_with_leftovers): wrongly ACCEPTS a string with a genuine leftover unmatched symbol",
      b4_result is True, f"got {b4_result} (bug should manifest as a false accept here)")

_bug5 = ref.ALL_FAULTY_VARIANTS["loses_place_after_marking"]
b5_result = accepts(_bug5, "012", max_steps=500)
check("BUG5 (loses_place_after_marking): fails even on the simplest non-trivial case (n=1)",
      b5_result is not True, f"got {b5_result}")

for bug_name, bug_machine in ref.ALL_FAULTY_VARIANTS.items():
    result = tm.run_deterministic(bug_machine, "001122", max_steps=2000)
    check(f"faulty variant '{bug_name}' runs without raising (safe to explore in a debugger UI)", True)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
