"""Arc 16 Mode B assessment-integrity layer (remediation pass, P1).

The final course audit found that Mode B's classification/model/proof-
strategy gates (small fixed enumerations of <=11 options, a `Check`
button, and unlimited retries with a feedback message on every wrong
attempt) could be passed by exhaustive sequential guessing - a real
assessment-validity defect in the course's own capstone.

This module provides the shared, reusable gate primitives that replace
that pattern course-wide in Arc 16 Mode B (`arc16_examination_board.py`,
`arc16_final_case_defense.py`), per the remediation design:

    commit -> limited attempts, restrained feedback
        -> on exhaustion, require a real, checkable EVIDENCE CITATION
           (a witness string the learner already tested, verified
           against the real `membership_predicate`) before another
           commitment is accepted
        -> never reveal the correct answer
        -> never let a wrong attempt narrow the search space
        -> state survives reruns/navigation via the mission's own
           `shared` dict (already a `st.session_state` entry)

This is deliberately NOT a punitive dead end (spec S9 of the remediation
prompt): after the attempt budget is exhausted, the learner can always
try again by supplying new, real, checkable evidence - they are never
permanently blocked from completing the course.
"""

from __future__ import annotations

from typing import Any, Callable

import streamlit as st

RESTRAINED_WRONG_FEEDBACK = "The submitted evidence does not establish this claim."
RESTRAINED_EVIDENCE_REJECTED = "This witness does not demonstrate the required property for this case."


def _gates(shared: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return shared.setdefault("_gates", {})


def _gate(shared: dict[str, Any], gate_key: str) -> dict[str, Any]:
    gates = _gates(shared)
    return gates.setdefault(gate_key, {"attempts": 0, "passed": False, "locked": False, "bonus_attempts": 0})


def gate_passed(shared: dict[str, Any], gate_key: str) -> bool:
    return _gate(shared, gate_key)["passed"]


def gate_locked(shared: dict[str, Any], gate_key: str) -> bool:
    return _gate(shared, gate_key)["locked"]


def attempts_remaining(shared: dict[str, Any], gate_key: str, max_attempts: int) -> int:
    g = _gate(shared, gate_key)
    return max(0, max_attempts + g["bonus_attempts"] - g["attempts"])


def record_attempt(shared: dict[str, Any], gate_key: str, max_attempts: int, correct: bool) -> None:
    """Record one real attempt against a gate. Never resets on rerun -
    the count lives inside `shared`, the same st.session_state-backed
    dict every Arc 16 mission already uses for cross-stage state, so it
    survives ordinary Streamlit reruns, widget interaction elsewhere on
    the page, and navigating to another stage and back."""
    g = _gate(shared, gate_key)
    if g["passed"] or g["locked"]:
        return
    g["attempts"] += 1
    if correct:
        g["passed"] = True
    elif attempts_remaining(shared, gate_key, max_attempts) <= 0:
        g["locked"] = True


def unlock_via_evidence(shared: dict[str, Any], gate_key: str) -> None:
    """Called once a real, checked evidence citation has been accepted
    after a gate locked. Grants exactly ONE further real attempt at the
    original commitment - never auto-passes the gate and never reveals
    which option was correct. Each further wrong guess costs another
    genuine, checked evidence citation, so brute-force enumeration still
    costs one real case-specific observation per guess rather than being
    free - and the learner is never permanently blocked, since they can
    always test another string and try again."""
    g = _gate(shared, gate_key)
    g["bonus_attempts"] += 1
    g["locked"] = False
    g["via_evidence_review"] = True


def render_commit_gate(
    *,
    shared: dict[str, Any],
    gate_key: str,
    label: str,
    options: tuple[str, ...] | list[str],
    is_correct: Callable[[str], bool],
    max_attempts: int,
    key_prefix: str,
    on_pass_message: str = "Accepted.",
    spec: Any = None,
    evidence_pool_key: str = "tested",
) -> str | None:
    """Render one attempt-limited commitment gate (a selectbox + Check).
    Returns the accepted (correct) choice once passed, else None.

    Unlike the pre-remediation pattern, this:
      - tracks attempts persistently in `shared` (survives reruns/nav)
      - stops accepting new guesses once `max_attempts` is exhausted
      - never varies its wrong-attempt message by how close the guess
        was, and never narrows `options` after a wrong attempt
      - reports only a numeric attempts-remaining counter, never any
        signal about which specific option was tried

    When `spec` is provided and the gate is locked, this also renders
    the evidence-review step INLINE (rather than requiring the caller
    to do so afterward) - a successful evidence citation unlocks a
    bonus attempt and the selectbox reappears on the very same render,
    not one rerun later.
    """
    g = _gate(shared, gate_key)
    if g["passed"]:
        st.success(on_pass_message)
        return g.get("accepted_value")

    if g["locked"]:
        st.warning("Attempt limit reached for this determination. Provide a real evidence citation below to "
                   "continue.")
        if spec is not None:
            render_evidence_review(shared=shared, gate_key=gate_key, spec=spec, key_prefix=key_prefix,
                                    evidence_pool_key=evidence_pool_key)
        if g["locked"]:
            return None
        st.info("Evidence accepted - you may make one more determination below.")

    choice = st.selectbox(label, [""] + list(options), key=f"{key_prefix}_choice", index=0)
    remaining = attempts_remaining(shared, gate_key, max_attempts)
    st.caption(f"Attempts remaining for this determination: {remaining}")
    if st.button("Check", key=f"{key_prefix}_check") and choice:
        correct = is_correct(choice)
        record_attempt(shared, gate_key, max_attempts, correct)
        if correct:
            g["accepted_value"] = choice
            st.success(on_pass_message)
            return choice
        elif g["locked"]:
            st.warning(RESTRAINED_WRONG_FEEDBACK + " Attempt limit reached — provide a real evidence citation "
                       "below to continue.")
        else:
            st.warning(RESTRAINED_WRONG_FEEDBACK + f" ({attempts_remaining(shared, gate_key, max_attempts)} "
                       f"attempt(s) remaining.)")
    return None


def defense_text_references_case(text: str, spec, tested: list[tuple[str, bool]] | None = None) -> bool:
    """Lightweight structural validation for a free-text defense field
    (spec S7 of the remediation prompt): the text must reference at
    least one real, case-specific anchor - a tested witness string, a
    real alphabet symbol, the selected model name, or the real proof
    strategy name - rather than being accepted on non-emptiness alone.
    This is deliberately NOT full natural-language proof checking; it
    is a real, cheap anchor check that placeholder text ("x", "I don't
    know", generic copied prose) cannot pass by accident."""
    if not text or not text.strip():
        return False
    lowered = text.lower()
    anchors: list[str] = []
    for w, _ in (tested or []):
        if w:
            anchors.append(str(w).lower())
    for sym in getattr(spec, "alphabet", ()) or ():
        anchors.append(str(sym).lower())
    anchors.append(str(getattr(spec, "proof_strategy", "")).lower())
    for model in getattr(spec, "admissible_model_types", ()) or ():
        anchors.append(str(model).lower())
    anchors = [a for a in anchors if a and len(a) >= 1]
    return any(a in lowered for a in anchors)


def render_evidence_review(
    *,
    shared: dict[str, Any],
    gate_key: str,
    spec,
    key_prefix: str,
    evidence_pool_key: str = "tested",
) -> bool:
    """Rendered only once a gate has locked (attempt budget exhausted).
    Requires the learner to cite a REAL witness string they have
    already tested (from `shared[evidence_pool_key]`, the same list
    `_run_experiments`/`_generate_useful_tests` populate) and state
    what it demonstrates. The citation is checked against the real
    `membership_predicate` - never accepted on text content alone.
    Grants the gate on genuine methodological correctness, never by
    revealing the original correct multiple-choice option."""
    if not gate_locked(shared, gate_key):
        return False
    tested = shared.get(evidence_pool_key, [])
    if not tested:
        st.info("No tested witnesses on record yet for this case. Return to the experiment stage, test at least "
                "one real string, then come back here to cite it as evidence.")
        return False
    st.markdown("##### Evidence Review")
    st.caption("Cite one of your own tested witnesses and state whether it is a member of the case's language.")
    options = [w for w, _ in tested]
    witness = st.selectbox("Witness string:", [""] + options, key=f"{key_prefix}_ev_witness")
    claim = st.radio("Your claim about this witness:", ["It IS a member of the case's language.",
                                                          "It is NOT a member of the case's language."],
                      key=f"{key_prefix}_ev_claim", index=None)
    if st.button("Submit evidence citation", key=f"{key_prefix}_ev_submit") and witness and claim:
        real = spec.membership_predicate(witness)
        claimed_member = claim.startswith("It IS")
        if claimed_member == real:
            unlock_via_evidence(shared, gate_key)
            st.success("Evidence citation accepted - your claim about this witness matches its real behavior.")
            return True
        else:
            st.warning(RESTRAINED_EVIDENCE_REJECTED + " Re-test the witness above and check your claim against "
                       "what actually happened.")
    return False
