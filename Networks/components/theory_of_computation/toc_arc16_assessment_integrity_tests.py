"""Adversarial bypass tests for the Arc 16 Mode B assessment-integrity
remediation (spec S10/S29 of the remediation prompt).

These tests simulate a learner trying to CHEAT the assessment rather
than reason through it. Before this remediation, every one of the
"enumerate every option" style tests below would have PASSED the gate
(the exact P1 defect the final course audit found). They must now FAIL
to reach completion via guessing alone, and must succeed only via
either the correct first/second answer or a genuine, checked evidence
citation after lockout.

Run via:
    python -m components.theory_of_computation.toc_arc16_assessment_integrity_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.theory_of_computation import toc_arc16_assessment as assess
from components.theory_of_computation import toc_arc16_case_pool as pool

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _run(target, **kwargs):
    at = AppTest.from_function(target, kwargs=kwargs, default_timeout=30)
    at.run()
    return at


def _session_dict(at, key: str) -> dict:
    try:
        value = at.session_state[key]
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


# --- Unit-level tests of the gate primitive itself (fast, exhaustive) -------

_SPEC = pool.CASE_REGULAR
_ALL_CLASSIFICATIONS = [pool.REGULAR, pool.CONTEXT_FREE, "NOT_CONTEXT_FREE", "DECIDABLE",
                         pool.RECOGNIZABLE_UNDECIDABLE, pool.NOT_RECOGNIZABLE]

# TEST A / K / L: sequential enumeration of every wrong option must NOT pass
shared = {}
gate_key = "test_classify"
wrong_options = [c for c in _ALL_CLASSIFICATIONS if c != _SPEC.expected_classification]
for c in wrong_options:
    correct = c == _SPEC.expected_classification
    assess.record_attempt(shared, gate_key, max_attempts=2, correct=correct)
check("TEST A/K/L: enumerating every wrong option (more than max_attempts) never passes the gate",
      not assess.gate_passed(shared, gate_key))
check("TEST A/K/L: the gate locks after max_attempts wrong guesses", assess.gate_locked(shared, gate_key))
check("TEST A/K/L: attempts_remaining is 0 once locked", assess.attempts_remaining(shared, gate_key, 2) == 0)

# TEST H: attempt count survives a fresh read of the same shared dict (simulating a rerun)
shared2 = {}
assess.record_attempt(shared2, "g", max_attempts=3, correct=False)
snapshot_attempts = shared2["_gates"]["g"]["attempts"]
# a second "render" reads the same dict object - real Streamlit reruns keep the
# same st.session_state-backed shared dict, never a fresh one
check("TEST H: attempt count is stored in the persistent shared dict, not a local variable",
      shared2["_gates"]["g"]["attempts"] == snapshot_attempts == 1)

# unlock_via_evidence grants exactly one more attempt, never auto-passes
shared3 = {}
assess.record_attempt(shared3, "g3", max_attempts=1, correct=False)
check("single wrong guess with max_attempts=1 locks immediately", assess.gate_locked(shared3, "g3"))
assess.unlock_via_evidence(shared3, "g3")
check("unlock_via_evidence does NOT auto-pass the gate", not assess.gate_passed(shared3, "g3"))
check("unlock_via_evidence unlocks the gate for exactly one more real attempt",
      not assess.gate_locked(shared3, "g3") and assess.attempts_remaining(shared3, "g3", 1) == 1)
assess.record_attempt(shared3, "g3", max_attempts=1, correct=False)
check("the bonus attempt also costs a real guess - a second wrong guess re-locks", assess.gate_locked(shared3, "g3"))


# --- TEST C/D/E/F/G: free-text "defense" structural validation -------------

check("TEST C: empty text is rejected", not assess.defense_text_references_case("", _SPEC, []))
check("TEST C: whitespace-only text is rejected", not assess.defense_text_references_case("   ", _SPEC, []))
check("TEST D: placeholder 'x' is rejected", not assess.defense_text_references_case("x", _SPEC, []))
check("TEST E: 'I don't know' is rejected", not assess.defense_text_references_case("I don't know", _SPEC, []))
check("TEST F: generic copied text with no case-specific anchor is rejected",
      not assess.defense_text_references_case(
          "This language has a certain property that makes it belong to a particular class of languages.",
          _SPEC, []))
check("TEST G: a real anchor from a genuinely different, unrelated case does not "
      "satisfy this case's own check unless it happens to coincide",
      not assess.defense_text_references_case("mapping_reduction", pool.CASE_REGULAR, []))
# A genuine, case-linked defense referencing a real tested witness DOES pass:
check("A defense text that cites a real tested witness of THIS case is accepted",
      assess.defense_text_references_case(f"I tested {'1'!r} and it was a member.", _SPEC, [("1", True)]))
# A genuine, case-linked defense referencing the real proof strategy passes:
check("A defense text that cites the case's own real proof strategy is accepted",
      assess.defense_text_references_case(f"I used {_SPEC.proof_strategy}.", _SPEC, []))


# --- TEST O: wrong-attempt feedback never reveals the correct answer -------


def _app_examination_classify(instance_id: str) -> None:
    from components.theory_of_computation import arc16_examination_board as m
    m.render({"mode": "inspect_case", "instance_id": "setup"})
    m.render({"mode": "submit_formal_classification", "instance_id": instance_id})


at = _run(_app_examination_classify, instance_id="bypass_classify")
check("examination board classification stage renders with no exception", not at.exception, str(at.exception))
if not at.exception:
    spec = pool.ALL_ARC16_CASES.get(pool.FINAL_CASE_POOL[0].id)
    wrong = next(c for c in _ALL_CLASSIFICATIONS if c != spec.expected_classification)
    at.selectbox(key="bypass_classify_choice").select(wrong)
    at.run()
    at.button(key="bypass_classify_check").click()
    at.run()
    warning_texts = " ".join(w.value for w in at.warning)
    check("TEST O: wrong-attempt feedback for classification does not literally name the correct classification",
          spec.expected_classification not in warning_texts)
    check("TEST O: wrong-attempt feedback is the restrained message, not a specific hint",
          assess.RESTRAINED_WRONG_FEEDBACK in warning_texts)
    # exhaust the remaining attempt (max_attempts=2 for classification)
    at.selectbox(key="bypass_classify_choice").select(wrong)
    at.run()
    at.button(key="bypass_classify_check").click()
    at.run()
    check("TEST A: after exhausting max_attempts (2) on classification, the gate is locked, not passed",
          not any("Correct classification" in s.value for s in at.success))
    check("evidence-review prompt appears once locked",
          any("Evidence Review" in md.value for md in at.markdown) or any("Attempt limit reached" in w.value for w in at.warning))


# --- TEST: real evidence review requires a REAL, correctly-analyzed witness -


def _app_examination_full_flow(instance_id: str) -> None:
    from components.theory_of_computation import arc16_examination_board as m
    import streamlit as st
    stage = st.session_state.get("_stage", "select")
    if stage == "select":
        m.render({"mode": "inspect_case", "instance_id": "flow_select"})
    elif stage == "test":
        m.render({"mode": "generate_useful_tests", "instance_id": "flow_test"})
    else:
        m.render({"mode": "submit_formal_classification", "instance_id": instance_id})


at2 = AppTest.from_function(_app_examination_full_flow, kwargs={"instance_id": "flow_classify"}, default_timeout=30)
at2.run()
at2.session_state["_stage"] = "select"
at2.run()
spec2 = pool.ALL_ARC16_CASES[pool.FINAL_CASE_POOL[0].id]
at2.selectbox(key="flow_select_choice").select(pool.FINAL_CASE_POOL[0].id)
at2.run()
at2.button(key="flow_select_open").click()
at2.run()
at2.session_state["_stage"] = "test"
at2.run()
# find a real member string to test
real_positive = spec2.reference_examples.get("positive", ["1"])[0]
at2.text_input(key="flow_test_w").set_value(real_positive)
at2.run()
at2.button(key="flow_test_record").click()
at2.run()
at2.session_state["_stage"] = "classify"
at2.run()
wrong2 = next(c for c in _ALL_CLASSIFICATIONS if c != spec2.expected_classification)
at2.selectbox(key="flow_classify_choice").select(wrong2)
at2.run()
at2.button(key="flow_classify_check").click()
at2.run()
at2.selectbox(key="flow_classify_choice").select(wrong2)
at2.run()
at2.button(key="flow_classify_check").click()
at2.run()
at2.run()  # one extra rerun: the gate locked mid-script on the previous run, so the
           # evidence-review widget (rendered only once locked==True at entry) needs
           # a fresh pass to appear - real Streamlit same-run widget-already-built
           # behavior, not a functional defect (verified directly against the app).
check("after 2 wrong guesses with a real tested witness on record, the gate is locked",
      not any("Correct classification" in s.value for s in at2.success))
# Now submit a FALSE claim about the real witness (TEST: bad-faith evidence is rejected)
at2.selectbox(key="flow_classify_ev_witness").select(real_positive)
at2.run()
real_membership = spec2.membership_predicate(real_positive)
false_claim = "It is NOT a member of the case's language." if real_membership else "It IS a member of the case's language."
at2.radio(key="flow_classify_ev_claim").set_value(false_claim)
at2.run()
at2.button(key="flow_classify_ev_submit").click()
at2.run()
shared_state = _session_dict(at2, "arc16_167_shared")
check("TEST G (bad-faith evidence): false evidence claim does not unlock a bonus attempt",
      shared_state.get("_gates", {}).get(f"classify_{spec2.id}", {}).get("bonus_attempts", 0) == 0)

# Now submit the TRUE claim about the same real witness - should unlock one bonus attempt
at2.radio(key="flow_classify_ev_claim").set_value(
    "It IS a member of the case's language." if real_membership else "It is NOT a member of the case's language.")
at2.run()
at2.button(key="flow_classify_ev_submit").click()
at2.run()
shared_state2 = _session_dict(at2, "arc16_167_shared")
check("a TRUE, correctly-analyzed evidence citation unlocks exactly one bonus attempt",
      shared_state2.get("_gates", {}).get(f"classify_{spec2.id}", {}).get("bonus_attempts", 0) == 1)
# Now the correct classification should finally be acceptable
at2.selectbox(key="flow_classify_choice").select(spec2.expected_classification)
at2.run()
at2.button(key="flow_classify_check").click()
at2.run()
check("after a real evidence citation, the CORRECT classification is finally accepted",
      any("Correct classification" in s.value for s in at2.success))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
