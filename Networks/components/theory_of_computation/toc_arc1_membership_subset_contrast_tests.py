"""AppTest interaction suite for Arc 1's stabilization-pass addition: the
"membership_vs_subset" mode in language_and_membership.py (TOC-1.4's new
"Element Question or Set Question?" stage - see CLAUDE.md's ARC 1
MEMBERSHIP/SUBSET stabilization work).

Uses a real streamlit.testing.v1.AppTest session (the same technique
case_file_persistence_tests.py uses for its own durable-backend test) so
this exercises actual widget interaction - radio selection, button
clicks, session-state-driven completion tracking - never just a
render-without-exception smoke check.

Run via:

    python -m components.theory_of_computation.toc_arc1_membership_subset_contrast_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _app_correct_path() -> None:
    """Answers both parts correctly: 10 ∈ L (Yes), then correctly spots
    the trap and answers S ⊆ L (No, because 01 breaks it)."""
    from components.theory_of_computation import language_and_membership as lm

    lm.render({"mode": "membership_vs_subset", "instance_id": "mvs_a"})


def _app_trap_path() -> None:
    """Answers the element question correctly, then falls for the trap on
    the set question (answers Yes to S ⊆ L, which is wrong)."""
    from components.theory_of_computation import language_and_membership as lm
    lm.render({"mode": "membership_vs_subset", "instance_id": "mvs_b"})


def _run(target) -> "AppTest":
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(target, default_timeout=30)
    at.run()
    return at


def _is_marked(at, instance_id: str) -> bool:
    """Reads interaction_tracking's own state shape (`f"{namespace}_instances"`
    -> {instance_id: True}) directly out of the AppTest session, since
    session_state there is only valid to inspect from within a running
    AppTest session, never from this outer test-runner process."""
    if "toc_language_instances" not in at.session_state:
        return False
    return bool(at.session_state["toc_language_instances"].get(instance_id, False))


# --- Initial render: no exception, both questions present, not yet complete

at = _run(_app_correct_path)
check("initial render raises no exception", not at.exception, str(at.exception))
if not at.exception:
    check("not complete before any interaction", not _is_marked(at, "mvs_a"))
    check("element-question radio is present", len(at.radio(key="mvs_a_elem_pick").options) == 2)
    check("set-question radio is present", len(at.radio(key="mvs_a_set_pick").options) == 2)

# --- Correct path: w=10 -> Yes (correct), S={10,01} -> No (correct, spots the trap)

if not at.exception:
    at.radio(key="mvs_a_elem_pick").set_value("Yes")
    at.run()
    at.button(key="mvs_a_elem_check").click()
    at.run()
    check("part 1 correct answer produces a success message",
          any("Correct" in b.value for b in at.success), "no success block after correct elem answer")

    at.radio(key="mvs_a_set_pick").set_value("No")
    at.run()
    at.button(key="mvs_a_set_check").click()
    at.run()
    check("part 2 correct answer (spotting the trap) produces a success message",
          any("Correct" in b.value for b in at.success))

    check("interaction is marked complete only after BOTH parts are answered", _is_marked(at, "mvs_a"))
    check("the final distinguishing takeaway callout appears once complete",
          any("compares an element to a set" in b.value for b in at.success))


# --- Trap path: learner falls for the near-confusion and answers Yes to S ⊆ L

at2 = _run(_app_trap_path)
check("trap-path render raises no exception", not at2.exception, str(at2.exception))
if not at2.exception:
    at2.radio(key="mvs_b_elem_pick").set_value("Yes")
    at2.run()
    at2.button(key="mvs_b_elem_check").click()
    at2.run()

    at2.radio(key="mvs_b_set_pick").set_value("Yes")  # the trap: wrong answer
    at2.run()
    at2.button(key="mvs_b_set_check").click()
    at2.run()

    check("falling for the trap (answering Yes to S subset L) produces a warning, not a success",
          any("Actually" in b.value for b in at2.warning))
    check("the explicit counterexample string (01) is surfaced when the trap is missed",
          any("01" in b.value for b in at2.error))
    check("interaction still marked complete even when the learner answered incorrectly "
          "(genuine interaction, not correctness, gates completion)",
          _is_marked(at2, "mvs_b"))


# --- Underlying rule engine sanity: the trap depends on 10 in L and 01 not in L

from components.theory_of_computation import toc_model as m
check("sanity: '10' is in the teaching language (starts with 1)", m.evaluate_rule("10", m.TEACHING_RULE))
check("sanity: '01' is NOT in the teaching language (does not start with 1) - this is what makes "
      "S = {10, 01} a genuine near-confusion trap, not a vacuous one",
      not m.evaluate_rule("01", m.TEACHING_RULE))
check("sanity: '11' IS in the teaching language, so {10, 11} is a genuine positive (non-trap) subset case",
      m.evaluate_rule("11", m.TEACHING_RULE))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
