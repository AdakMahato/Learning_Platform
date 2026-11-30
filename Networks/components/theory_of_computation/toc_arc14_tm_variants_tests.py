"""Tests for toc_tm_variants.py: stay-put simulation (behavioral
equivalence), nondeterministic execution (existential acceptance, bounded
search honesty), and multi-tape execution (a real 2-tape copy machine) +
the multi-tape snapshot encoding.

Run via:

    python -m components.theory_of_computation.toc_arc14_tm_variants_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_variants as var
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


# --- 1. Stay-put simulation: behavioral equivalence ------------------------

for name in ["flip_first_bit", "zero_n_one_n_two_n"]:
    original = ref.ALL_REFERENCE_MACHINES[name]
    simulated = var.simulate_stay_with_lr(original)
    check(f"'{name}': the LR-simulated machine is still structurally valid", tm.is_valid(simulated))
    test_inputs = ["0", "1", "01", "001122", "0011222", ""]
    for w in test_inputs:
        r_orig = tm.run_deterministic(original, w, max_steps=3000)
        r_sim = tm.run_deterministic(simulated, w, max_steps=6000)  # the simulation takes more steps
        check(f"'{name}' STAY-simulation matches original status on {w!r}",
              r_orig.status == r_sim.status, f"orig={r_orig.status}, sim={r_sim.status}")
        if r_orig.status in (tm.STATUS_ACCEPTED, tm.STATUS_REJECTED):
            orig_tape = r_orig.configurations[-1].tape
            sim_tape = r_sim.configurations[-1].tape
            lo1, hi1 = orig_tape.bounds()
            lo2, hi2 = sim_tape.bounds()
            lo, hi = min(lo1, lo2), max(hi1, hi2)
            check(f"'{name}' STAY-simulation produces the same final tape content on {w!r}",
                  orig_tape.to_string(lo, hi) == sim_tape.to_string(lo, hi))


# --- 2. Nondeterministic execution: existential acceptance ------------------

_nd_branch = tm.TM(
    states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
    start="q0", accept_state="qa", reject_state="qr",
    transitions=[
        tm.TMTransition("q0", "0", "0", tm.RIGHT, "qa"),  # branch A: accepts
        tm.TMTransition("q0", "0", "0", tm.RIGHT, "qr"),  # branch B: rejects
    ],
)
result = var.check_acceptance_bounded(_nd_branch, "0")
check("existential acceptance: a machine with one accepting and one rejecting branch is accepted overall",
      result.found_accepting_path is True)
check("existential acceptance: the witness path actually ends in the accept state",
      result.witness_path[-1].state == "qa")

_nd_all_reject = tm.TM(
    states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
    start="q0", accept_state="qa", reject_state="qr",
    transitions=[
        tm.TMTransition("q0", "0", "0", tm.RIGHT, "qr"),
        tm.TMTransition("q0", "0", "0", tm.LEFT, "qr"),
    ],
)
result2 = var.check_acceptance_bounded(_nd_all_reject, "0")
check("existential acceptance: a machine where every branch rejects is correctly not accepted",
      result2.found_accepting_path is False)
check("existential acceptance: a fully-explored non-accepting search is NOT falsely marked truncated",
      result2.truncated is False)

_nd_all_loop = tm.TM(
    states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
    start="q0", accept_state="qa", reject_state="qr",
    transitions=[
        tm.TMTransition("q0", "0", "0", tm.RIGHT, "q0"),
        tm.TMTransition("q0", "_", "_", tm.RIGHT, "q0"),  # keeps moving right forever past the input too
    ],
)
result3 = var.check_acceptance_bounded(_nd_all_loop, "0", max_nodes=50, max_depth=50)
check("bounded search honesty: a genuinely non-halting branch structure with no accepting branch "
      "reports found_accepting_path=False AND truncated=True (never a false proof of non-acceptance)",
      result3.found_accepting_path is False and result3.truncated is True)

tree = var.build_computation_tree(_nd_branch, "0")
verdicts = var.tree_leaf_verdicts(_nd_branch, tree.root)
check("tree_leaf_verdicts reports exactly one accept and one reject leaf for the two-branch machine",
      sorted(v.verdict for v in verdicts) == ["accept", "reject"])


# --- 3. Multi-tape execution: a real 2-tape copy machine --------------------

def build_two_tape_copy() -> var.MultiTapeTM:
    q_copy, qa = "q_copy", "qa"
    transitions = [
        var.MultiTapeTransition(q_copy, ("0", "_"), ("0", "0"), (tm.RIGHT, tm.RIGHT), q_copy),
        var.MultiTapeTransition(q_copy, ("1", "_"), ("1", "1"), (tm.RIGHT, tm.RIGHT), q_copy),
        var.MultiTapeTransition(q_copy, ("_", "_"), ("_", "_"), (tm.STAY, tm.STAY), qa),
    ]
    return var.MultiTapeTM(
        num_tapes=2, states=[q_copy, qa, "qr"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"],
        blank="_", start=q_copy, accept_state=qa, reject_state="qr", transitions=transitions,
    )


_copy_machine = build_two_tape_copy()
for w in ["", "0", "1", "0101", "001122"[:4]]:
    result = var.run_multi_tape(_copy_machine, w, max_steps=100)
    check(f"two-tape copy machine halts (accepts) on {w!r}", result.status == tm.STATUS_ACCEPTED)
    final = result.configurations[-1]
    lo, hi = final.tapes[1].bounds()
    copied = final.tapes[1].to_string(0, max(hi, -1)) if final.tapes[1].cells else ""
    check(f"two-tape copy machine actually copied {w!r} onto tape 1", copied == w, f"got {copied!r}")
    # tape 0 (the input tape) must be UNCHANGED by the copy
    lo0, hi0 = final.tapes[0].bounds()
    tape0_content = final.tapes[0].to_string(0, max(hi0, -1)) if final.tapes[0].cells else ""
    check(f"two-tape copy machine leaves tape 0 unchanged for {w!r}", tape0_content == w, f"got {tape0_content!r}")

snap_result = var.run_multi_tape(_copy_machine, "01", max_steps=100)
mid_config = snap_result.configurations[len(snap_result.configurations) // 2]
snapshot = var.encode_multitape_snapshot(mid_config)
check("encode_multitape_snapshot produces real, non-empty, two-line output derived from actual execution",
      isinstance(snapshot, str) and "\n" in snapshot and len(snapshot) > 0)
check("encode_multitape_snapshot's per-position cells use the track separator", "|" in snapshot)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
