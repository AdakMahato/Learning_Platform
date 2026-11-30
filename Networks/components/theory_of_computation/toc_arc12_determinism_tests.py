"""Independent tests for Arc 12's DPDA/NPDA classification layer
(toc_pda_choice_points.py, built on Arc 9's own frozen
find_nondeterminism/is_deterministic). Categories A-F per the Arc 12
master prompt S99, plus local-vs-global choice-point distinction tests
(S34).
"""

from __future__ import annotations

import sys

from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pda_choice_points as cp

_passed = 0
_failed: list[str] = []


def check(label: str, condition: bool) -> None:
    global _passed
    if condition:
        _passed += 1
    else:
        _failed.append(label)
        print(f"FAIL: {label}")


# =====================================================================
# A. Clearly deterministic
# =====================================================================

det_pda = pm.build_zero_n_one_n_empty_stack()
is_det, issues = cp.global_determinism_report(det_pda)
check("A: zero_n_one_n_empty_stack is classified deterministic", is_det)
check("A: zero_n_one_n_empty_stack has zero flagged conflicts", len(issues) == 0)

# =====================================================================
# B. Two transitions with different input symbols (same state/top) - this
# is STILL deterministic (no genuine conflict: at runtime only one input
# symbol is ever actually next)
# =====================================================================

b_pda = pm.PDA(
    states=["q"], input_alphabet=["a", "b"], stack_alphabet=["Z0"], bottom_marker="Z0",
    start="q", accept={"q"},
    transitions=[
        pm.PDATransition("q", "a", "Z0", "q", ("Z0",)),
        pm.PDATransition("q", "b", "Z0", "q", ("Z0",)),
    ],
)
is_det_b, issues_b = cp.global_determinism_report(b_pda)
check("B: different input symbols at the same (state,top) is still deterministic", is_det_b)

# =====================================================================
# C. Same input symbol but different stack-top - still deterministic
# (the two transitions never actually compete: only one can match at a
# time, since only one stack-top is ever real)
# =====================================================================

c_pda = pm.PDA(
    states=["q"], input_alphabet=["a"], stack_alphabet=["X", "Y"], bottom_marker="X",
    start="q", accept={"q"},
    transitions=[
        pm.PDATransition("q", "a", "X", "q", ("X",)),
        pm.PDATransition("q", "a", "Y", "q", ("Y",)),
    ],
)
is_det_c, issues_c = cp.global_determinism_report(c_pda)
check("C: same input symbol but different required stack-top is still deterministic", is_det_c)

# =====================================================================
# D. Epsilon conflict - an epsilon transition competing with ANYTHING
# else at the same (state,top) is a genuine conflict
# =====================================================================

d_pda = pm.PDA(
    states=["q", "r"], input_alphabet=["a"], stack_alphabet=["Z0"], bottom_marker="Z0",
    start="q", accept={"q", "r"},
    transitions=[
        pm.PDATransition("q", "a", "Z0", "q", ("Z0",)),
        pm.PDATransition("q", None, "Z0", "r", ("Z0",)),
    ],
)
is_det_d, issues_d = cp.global_determinism_report(d_pda)
check("D: an epsilon transition competing with a real-symbol transition IS nondeterministic", not is_det_d)
check("D: at least one conflict is reported", len(issues_d) > 0)

# =====================================================================
# E. Input-consuming conflict - two DIFFERENT transitions both defined
# for the SAME (state, top, input symbol)
# =====================================================================

e_pda = pm.PDA(
    states=["q", "r", "s"], input_alphabet=["a"], stack_alphabet=["Z0"], bottom_marker="Z0",
    start="q", accept={"r", "s"},
    transitions=[
        pm.PDATransition("q", "a", "Z0", "r", ("Z0",)),
        pm.PDATransition("q", "a", "Z0", "s", ("Z0",)),
    ],
)
is_det_e, issues_e = cp.global_determinism_report(e_pda)
check("E: two transitions on the same (state,top,input symbol) IS nondeterministic", not is_det_e)

# =====================================================================
# F. Same configuration, multiple transitions (combining several of the
# above at once) - the real palindrome_wwr NPDA, genuinely
# nondeterministic by design
# =====================================================================

f_pda = pm.ALL_REFERENCE_PDAS["palindrome_wwr"]
is_det_f, issues_f = cp.global_determinism_report(f_pda)
check("F: palindrome_wwr (genuine midpoint-guessing NPDA) is classified nondeterministic", not is_det_f)
check("F: abc_capstone (no guessing needed) is classified deterministic", cp.global_determinism_report(pm.ALL_REFERENCE_PDAS["abc_capstone"])[0])

# =====================================================================
# Local vs global choice-point distinction (S34)
# =====================================================================

# At the VERY FIRST configuration of palindrome_wwr on "0", the local
# choice point already branches (push-0 vs guess-midpoint both apply),
# so local and global classifications agree here...
config0 = pm.start_configuration(f_pda, "0")
local0 = cp.local_choice_point(f_pda, config0)
check("LOCAL/GLOBAL: palindrome_wwr's very first configuration already has a local branch",
      local0.is_locally_branching)

# ...but for a DETERMINISTIC machine, EVERY local choice point is unique,
# which is consistent with (but not proof BY ITSELF equivalent to) global
# determinism - demonstrated by checking every reachable configuration in
# a bounded run of the deterministic zero_n_one_n_empty_stack machine.
run = pm.run_deterministic(det_pda, "0011", pm.ACCEPT_EMPTY_STACK, max_steps=20)
all_locally_unique = True
for config in run.configurations[:-1]:
    lc = cp.local_choice_point(det_pda, config)
    if not lc.is_locally_unique:
        all_locally_unique = False
check("LOCAL/GLOBAL: every configuration along a deterministic machine's real run is locally unique", all_locally_unique)

# The critical contrast (S34): e_pda's conflict only shows up in a LOCAL
# choice point when input 'a' is actually the next symbol at (q, Z0) - a
# run that never encounters input 'a' at that exact configuration would
# see every one of ITS local choice points as unique, yet the machine is
# still GLOBALLY nondeterministic. Demonstrate this concretely: e_pda's
# start configuration on empty input has zero applicable transitions at
# all (locally "trivially unique"), while the GLOBAL check still
# correctly flags the real conflict regardless.
config_e_empty = pm.start_configuration(e_pda, "")
local_e_empty = cp.local_choice_point(e_pda, config_e_empty)
check("LOCAL/GLOBAL: a run that never hits the conflicting input still has only locally-trivial choice points",
      local_e_empty.is_locally_unique)
check("LOCAL/GLOBAL: yet the GLOBAL classification still correctly reports e_pda as nondeterministic",
      not is_det_e)

print(f"\n{_passed}/{_passed + len(_failed)} checks passed.")
if _failed:
    print("FAILED:")
    for f in _failed:
        print(f"  - {f}")
    sys.exit(1)
