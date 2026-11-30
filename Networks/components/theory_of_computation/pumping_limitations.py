"""Arc 8, Mission 8.4 ("Necessary, Not Sufficient") - dispatched by
config["mode"].

The Pumping Lemma's limitation, made concrete: "surviving" a pumping
attempt NEVER proves regularity (it is a necessary condition for
regularity, not a sufficient one) - and a language can be genuinely
NON-regular while a poorly chosen witness makes it LOOK like it survives.

The teaching example is the classic L = {0^i 1^j : i > j}, genuinely
non-regular, with two contrasting witnesses at the same pumping length p:

    - w = 0^(p+1)          (all zeros, j = 0) - THIS SURVIVES EVERY
      pumping attempt (removing zeros keeps i >= 1 > 0 = j forever), even
      though the language is not regular. A misleading witness, not a
      proof of regularity.
    - w = 0^(p+1) 1^p      (i = p+1 > p = j) - every valid decomposition's
      y sits inside the 0-block (|xy| <= p keeps it inside the (p+1)-long
      0-block), so pumping DOWN (i=0) always breaks i > j. This witness
      genuinely proves non-regularity.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_finite_memory_model as fm
from components.theory_of_computation import toc_pumping_model as pm

_NAMESPACE = "pumping_limitations"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_CASE = fm.CASE_ZERO_N_ONE_N  # reused as the Case File anchor for this mission's diagnoses
_REGULAR_LANG = pm.ARC8_LANGUAGES["ends_in_b"]

_P = 3


def _i_gt_j(w: str) -> bool:
    """L = {0^i 1^j : i > j} - a fresh, independent predicate (never
    calling this module's own decomposition/proof-checking code)."""
    if w == "":
        return False
    if any(c not in "01" for c in w):
        return False
    if "1" not in w:
        return len(w) > 0  # all zeros: i = len(w), j = 0, i > 0 always true for non-empty
    idx = w.index("1")
    if "0" in w[idx:]:
        return False  # not a clean 0-block-then-1-block shape
    i, j = idx, len(w) - idx
    return i > j


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "regular_language_challenge")
    dispatch = {
        "regular_language_challenge": _render_regular_language_challenge,
        "misconception_passing_proves_regular": _render_misconception_passing_proves_regular,
        "misleading_witness": _render_misleading_witness,
        "fix_the_witness": _render_fix_the_witness,
        "verify_better_witness_breaks": _render_verify_better_witness_breaks,
        "necessary_not_sufficient_synthesis": _render_necessary_not_sufficient_synthesis,
        "insufficient_information_case": _render_insufficient_information_case,
        "case_file_diagnosis": _render_case_file_diagnosis,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown pumping_limitations mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 8")
    renderer(config)


# --- 8.4.1: try to pump a REGULAR language ------------------------------------


def _render_regular_language_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "regularchallenge")
    st.markdown("#### 🧪 Try to 'Break' a Regular Language")
    st.markdown(f"**Language:** {_REGULAR_LANG.description} (this one really IS regular).")
    w = "aaab"
    res = pm.check_non_regularity_proof(w, 2, _REGULAR_LANG.predicate, max_i=4)
    st.markdown(f"Attempted non-regularity proof with w=`{w}`, p=2: "
                f"{len(res.unbroken)} of {res.total_decompositions} decompositions SURVIVE every tested pumping amount.")
    choice = st.radio("What does this tell you?",
                       ["The attempted proof correctly fails, because the language really is regular - "
                        "some decomposition survives pumping no matter what we try.",
                        "The language must not be regular after all."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The attempted proof correctly fails"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - a regular language can never be proven non-regular, because a real DFA exists for it.")
        else:
            st.warning("Reconsider - the language is genuinely regular; the proof SHOULD fail here.")

    if is_complete(instance_id):
        st.caption("✓ Observed a non-regularity proof correctly fail on a regular language.")


# --- 8.4.2: misconception - does surviving prove regularity? -----------------


def _render_misconception_passing_proves_regular(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "misconceptionpass")
    st.markdown("#### ⚠️ Misconception Check")
    choice = st.radio(
        "If a language 'survives' your pumping attempt (some decomposition never breaks), does that PROVE the language is regular?",
        ["Yes - surviving pumping proves regularity.",
         "No - surviving pumping is NECESSARY for regularity but not SUFFICIENT; a genuinely non-regular language "
         "can also survive a poorly chosen witness."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the Pumping Lemma is a one-way tool: only FAILURE (breaking every decomposition) is conclusive.")
        else:
            st.warning("Reconsider - you're about to see a genuinely non-regular language that can survive a bad witness.")

    if is_complete(instance_id):
        st.caption("✓ Rejected 'surviving pumping proves regularity'.")


# --- 8.4.3: the misleading witness --------------------------------------------


def _render_misleading_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "misleading")
    st.markdown("#### 🎭 A Misleading Witness")
    st.markdown("**Language:** {0^i 1^j : i > j} (genuinely NOT regular).")
    w_bad = "0" * (_P + 1)
    res_bad = pm.check_non_regularity_proof(w_bad, _P, _i_gt_j, max_i=4)
    st.markdown(f"Witness w = `{w_bad}` (p={_P}): {len(res_bad.unbroken)} of {res_bad.total_decompositions} "
                "decompositions SURVIVE every tested pumping amount.")
    choice = st.radio("Given this result alone, what should you conclude?",
                       ["This language is regular.",
                        "This particular witness failed to prove non-regularity - that says nothing definitive "
                        "about the language itself, since a different witness might still work."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("This particular witness failed"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - {0^i 1^j : i>j} is genuinely non-regular, but this witness (all zeros) can never expose it.")
        else:
            st.warning("Reconsider - a failed proof ATTEMPT is not the same as a proof of regularity.")

    if is_complete(instance_id):
        st.caption("✓ Recognized that a surviving witness doesn't settle the question.")


# --- 8.4.4: fix the witness ----------------------------------------------------


def _render_fix_the_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "fixwitness")
    st.markdown("#### 🔧 Fix the Witness")
    choice = st.radio(
        f"Which witness (at p={_P}) should actually expose the non-regularity of {{0^i 1^j : i > j}}?",
        [f"w = 0^{_P + 1} (all zeros)", f"w = 0^{_P + 1}1^{_P} (both blocks present, i > j)", "w = 1^{p+1} (all ones)"],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith(f"w = 0^{_P + 1}1^{_P}"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - keeping a nonzero j means pumping down the 0-block can actually violate i > j.")
        else:
            st.warning("Reconsider - the all-zeros witness has j=0, which pumping down can never make negative.")

    if is_complete(instance_id):
        st.caption("✓ Chose a witness capable of exposing the non-regularity.")


# --- 8.4.5: verify the better witness actually breaks ------------------------


def _render_verify_better_witness_breaks(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verifybetter")
    st.markdown("#### ✅ Verify the Better Witness")
    w_good = "0" * (_P + 1) + "1" * _P
    res_good = pm.check_non_regularity_proof(w_good, _P, _i_gt_j, max_i=4)
    st.markdown(f"Witness w = `{w_good}` (p={_P}): {res_good.total_decompositions} valid decompositions, "
                f"all_broken = **{res_good.all_broken}**.")
    if st.button("Confirm this proves non-regularity", key=f"{instance_id}_confirm"):
        if res_good.all_broken:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc8_claim(_CASE.id, "{0^i 1^j : i>j} is not regular (better witness, all decompositions break).")
            st.success("Confirmed - every valid decomposition breaks under pumping, so this is a real non-regularity proof.")
        else:
            st.error("Unexpected: not every decomposition broke - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Verified the better witness produces a genuine non-regularity proof.")


# --- 8.4.6: necessary-not-sufficient synthesis -------------------------------


def _render_necessary_not_sufficient_synthesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "synthesis")
    st.markdown("#### 🧭 Necessary, Not Sufficient")
    choice = st.radio(
        "Which statement correctly summarizes the Pumping Lemma's role?",
        ["Passing the pumping property is required for a language to be regular (every regular language has it), "
         "but having it does not guarantee regularity - the lemma can only be used to DISPROVE, never to prove, regularity.",
         "The Pumping Lemma can be used both to prove and disprove regularity.",
         "If a language fails to pump for one witness, it is definitely regular."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Passing the pumping property is required"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - the Pumping Lemma is strictly a one-directional (necessary-condition) tool.")

    if is_complete(instance_id):
        st.caption("✓ Synthesized the necessary-not-sufficient relationship correctly.")


# --- 8.4.7: insufficient information verdict ---------------------------------


def _render_insufficient_information_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "insufficient")
    st.markdown("#### ❓ What Can You Conclude?")
    st.markdown("You tried ONE witness on an unfamiliar language. It survived every pumping attempt you tried. "
                "You have not built a DFA, and you have not tried any other witness.")
    choice = st.radio(
        "What is the correct verdict right now?",
        ["The language is regular.",
         "The language is not regular.",
         "Insufficient information - a surviving witness proves nothing on its own; "
         "either construct a real machine/closure argument, or try other witnesses/decompositions."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Insufficient information"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is exactly the discipline that separates evidence from proof.")
        else:
            st.warning("Reconsider - one surviving witness settles nothing by itself.")

    if is_complete(instance_id):
        st.caption("✓ Correctly identified an insufficient-information situation.")


# --- 8.4.8: Case File diagnosis -----------------------------------------------


def _render_case_file_diagnosis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "diagnosis")
    st.markdown("#### 🗂️ Case File: Record the Diagnosis")
    if st.button("Record diagnosis", key=f"{instance_id}_record"):
        case_file.record_arc8_invalid_proof_diagnosis(
            _CASE.id, "Misleading witness w=0^(p+1) for {0^i1^j:i>j} survives pumping without proving regularity.")
        case_file.set_arc8_evidence_vs_proof(
            _CASE.id,
            observed="One witness survived every pumping attempt tried.",
            inferred="Nothing conclusive - the witness may simply have been a bad choice.",
            still_needed="Either a genuine DFA/closure construction, or a better witness that breaks every decomposition.",
        )
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")

    if is_complete(instance_id):
        st.caption("✓ Case File updated with the necessary-not-sufficient diagnosis.")
    case_file.render_summary(_CASE.id)
