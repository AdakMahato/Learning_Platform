"""Standalone, dependency-free correctness tests for toc_memory_model.py.

Run: python -m components.theory_of_computation.toc_memory_model_tests

The core claim these tests exist to check independently (spec S64-S67,
S90): each hand-designed semantic memory machine must decide membership
EXACTLY like the Arc 1 rule it is supposed to summarize, for every string
up to a reasonable bound - never assumed from having "looked right" in a
few examples.
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is not None and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_model as m
from components.theory_of_computation import toc_memory_model as mm

_failures: list[str] = []
_total = 0


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    print(("PASS" if condition else "FAIL"), name, detail)
    if not condition:
        _failures.append(name)


def run() -> None:
    # --- Independent equivalence: machine.accepts(w) == evaluate_rule(w, rule)
    for case_id, machine in mm.ALL_MACHINES.items():
        case = mm.ALL_MEMORY_CASES[case_id]
        levels = m.sigma_star_by_length(case.alphabet, 6)
        mismatches = []
        both_verdicts_seen = set()
        for n in sorted(levels):
            for w in levels[n]:
                expected = m.evaluate_rule(w, case.hidden_rule)
                actual = machine.accepts(w)
                both_verdicts_seen.add(expected)
                if expected != actual:
                    mismatches.append((w, expected, actual))
        _check(f"{case_id}: machine.accepts matches evaluate_rule for all strings up to length 6",
               not mismatches, str(mismatches[:5]))
        _check(f"{case_id}: both accept and reject actually occur in this range (sanity)",
               both_verdicts_seen == {True, False})

    # --- Case A specific fixtures (independently hand-counted) ------------
    _check("MACHINE_EVEN_ODD: start state is EVEN", mm.MACHINE_EVEN_ODD.start == "EVEN")
    _check("MACHINE_EVEN_ODD: '' -> EVEN (zero 1s, even)", mm.MACHINE_EVEN_ODD.state_after("") == "EVEN")
    _check("MACHINE_EVEN_ODD: '1' -> ODD", mm.MACHINE_EVEN_ODD.state_after("1") == "ODD")
    _check("MACHINE_EVEN_ODD: '11' -> EVEN", mm.MACHINE_EVEN_ODD.state_after("11") == "EVEN")
    _check("MACHINE_EVEN_ODD: '101101' has 4 ones -> EVEN", mm.MACHINE_EVEN_ODD.state_after("101101") == "EVEN")

    # --- Case B (div3) specific fixtures -----------------------------------
    _check("MACHINE_DIV3: '' -> REMAINDER_0", mm.MACHINE_DIV3.state_after("") == "REMAINDER_0")
    _check("MACHINE_DIV3: '111' (three 1s) -> REMAINDER_0", mm.MACHINE_DIV3.state_after("111") == "REMAINDER_0")
    _check("MACHINE_DIV3: '11' (two 1s) -> REMAINDER_2", mm.MACHINE_DIV3.state_after("11") == "REMAINDER_2")
    _check("MACHINE_DIV3: '1' (one 1) -> REMAINDER_1", mm.MACHINE_DIV3.state_after("1") == "REMAINDER_1")
    _check("MACHINE_DIV3: reading 0 never changes remainder",
           mm.MACHINE_DIV3.step("REMAINDER_1", "0") == "REMAINDER_1")

    # --- Case C (exactly two a's) specific fixtures ------------------------
    _check("MACHINE_EXACTLY_TWO: '' -> ZERO", mm.MACHINE_EXACTLY_TWO.state_after("") == "ZERO")
    _check("MACHINE_EXACTLY_TWO: 'a' -> ONE", mm.MACHINE_EXACTLY_TWO.state_after("a") == "ONE")
    _check("MACHINE_EXACTLY_TWO: 'aa' -> TWO", mm.MACHINE_EXACTLY_TWO.state_after("aa") == "TWO")
    _check("MACHINE_EXACTLY_TWO: 'aaa' -> MORE_THAN_TWO", mm.MACHINE_EXACTLY_TWO.state_after("aaa") == "MORE_THAN_TWO")
    _check("MACHINE_EXACTLY_TWO: 'aaaa' also -> MORE_THAN_TWO (compression)",
           mm.MACHINE_EXACTLY_TWO.state_after("aaaa") == "MORE_THAN_TWO")
    _check("MACHINE_EXACTLY_TWO: 'b' does not change state from ZERO",
           mm.MACHINE_EXACTLY_TWO.state_after("bbbb") == "ZERO")
    _check("MACHINE_EXACTLY_TWO: only TWO accepts", mm.MACHINE_EXACTLY_TWO.accept == frozenset({"TWO"}))

    # --- BROKEN machine genuinely conflates 'a' and 'aa' -------------------
    _check("BROKEN_MACHINE_ONE_PLUS: 'a' and 'aa' reach the SAME (wrong) state",
           mm.BROKEN_MACHINE_ONE_PLUS.state_after("a") == mm.BROKEN_MACHINE_ONE_PLUS.state_after("aa") == "ONE_PLUS")
    ce = mm.continuation_distinguishes("a", "aa", "", mm.ALL_MEMORY_CASES["case_c"].hidden_rule)
    _check("continuation '' distinguishes histories 'a' and 'aa' for exactly-two-a's", ce is True)

    # --- Case D (starts a, ends b) - epsilon handled correctly ------------
    _check("MACHINE_STARTS_A_ENDS_B: '' -> START (not accepting)",
           mm.MACHINE_STARTS_A_ENDS_B.state_after("") == "START"
           and "START" not in mm.MACHINE_STARTS_A_ENDS_B.accept)
    _check("MACHINE_STARTS_A_ENDS_B: 'ab' -> A_B (accepting)",
           mm.MACHINE_STARTS_A_ENDS_B.accepts("ab") is True)
    _check("MACHINE_STARTS_A_ENDS_B: 'a' alone -> A_A (not accepting - first==last==a)",
           mm.MACHINE_STARTS_A_ENDS_B.accepts("a") is False)
    _check("MACHINE_STARTS_A_ENDS_B: 'aab' -> accepting", mm.MACHINE_STARTS_A_ENDS_B.accepts("aab") is True)
    _check("MACHINE_STARTS_A_ENDS_B: 'ba' -> not accepting", mm.MACHINE_STARTS_A_ENDS_B.accepts("ba") is False)

    # --- Case ends01 (capstone) --------------------------------------------
    _check("MACHINE_ENDS01: '' -> EMPTY, not accepting", mm.MACHINE_ENDS01.accepts("") is False)
    _check("MACHINE_ENDS01: '0' -> not accepting (too short)", mm.MACHINE_ENDS01.accepts("0") is False)
    _check("MACHINE_ENDS01: '01' -> accepting", mm.MACHINE_ENDS01.accepts("01") is True)
    _check("MACHINE_ENDS01: '001' -> accepting", mm.MACHINE_ENDS01.accepts("001") is True)
    _check("MACHINE_ENDS01: '10' -> not accepting", mm.MACHINE_ENDS01.accepts("10") is False)
    _check("MACHINE_ENDS01: '0101' -> accepting", mm.MACHINE_ENDS01.accepts("0101") is True)

    # --- State-count invariance (spec S69/S93): grows input, fixed states -
    for case_id, machine in mm.ALL_MACHINES.items():
        case = mm.ALL_MEMORY_CASES[case_id]
        alphabet = case.alphabet
        long_inputs = ["".join(alphabet[i % len(alphabet)] for i in range(n)) for n in (10, 100, 1000, 5000)]
        visited_state_counts = []
        for w in long_inputs:
            trace = machine.run_trace(w)
            visited = {step["next_state"] for step in trace}
            visited_state_counts.append(len(visited))
        _check(f"{case_id}: number of distinct states visited never exceeds the fixed state count",
               all(c <= len(machine.states) for c in visited_state_counts), str(visited_state_counts))
        _check(f"{case_id}: trace length grows with input length (10,100,1000,5000)",
               [len(machine.run_trace(w)) - 1 for w in long_inputs] == [10, 100, 1000, 5000])

    # --- run_trace structure sanity ----------------------------------------
    trace = mm.MACHINE_EVEN_ODD.run_trace("101")
    _check("run_trace: has len(w)+1 entries", len(trace) == 4)
    _check("run_trace: step 0 has no symbol and starts at EVEN",
           trace[0]["symbol"] is None and trace[0]["next_state"] == "EVEN")
    _check("run_trace: final entry's next_state matches state_after",
           trace[-1]["next_state"] == mm.MACHINE_EVEN_ODD.state_after("101"))

    # --- invalid symbol raises a clear error, not a silent wrong answer ---
    try:
        mm.MACHINE_EVEN_ODD.step("EVEN", "x")
        _check("step() rejects an invalid symbol", False, "did not raise")
    except ValueError:
        _check("step() rejects an invalid symbol", True)

    print()
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print("FAILURES:", _failures)
        sys.exit(1)


if __name__ == "__main__":
    run()
