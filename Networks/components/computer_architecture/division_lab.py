"""Division Lab: the Arc 8 engine for Experiences 8.4 ("Division Is
Multiplication's Mirror"), 8.5 ("Restore the Remainder"), and 8.6 ("Can
We Stop Restoring?").

    predict_quotient_bit - one restoring-division step shown as
                            evidence; the learner predicts the next
                            quotient bit before the trial subtraction's
                            validity is revealed.
    restoring             - step through restoring division one
                             iteration at a time (trial subtract, test,
                             keep-or-restore, quotient bit).
    restoring_debug        - a genuinely faulty restoring-division
                              trace, diagnosed from evidence.
    non_restoring           - step through non-restoring division one
                              iteration at a time (sign-based add/
                              subtract, quotient bit, final correction).
    compare                 - the SAME dividend/divisor run through both
                               algorithms side by side, so the learner
                               can see exactly what work disappeared.
    non_restoring_debug      - a genuinely faulty non-restoring trace,
                               diagnosed from evidence.
    divide_by_zero           - the explicit, control-level divide-by-
                               zero case (never a silent wraparound).

Every number shown is derived from computer_arithmetic_model's
simulate_restoring_division / simulate_non_restoring_division - never
hardcoded or re-derived independently here.

    Arc 8 experiences 8.4, 8.5, 8.6
          v
    components.computer_architecture.computer_arithmetic_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.computer_arithmetic_model import (
    simulate_restoring_division, simulate_non_restoring_division, to_unsigned, bits,
)

_NAMESPACE = "divisionlab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "restoring")
    renderer = {
        "predict_quotient_bit": _render_predict_bit,
        "restoring": _render_restoring,
        "restoring_debug": _render_restoring_debug,
        "non_restoring": _render_non_restoring,
        "compare": _render_compare,
        "non_restoring_debug": _render_non_restoring_debug,
        "divide_by_zero": _render_divide_by_zero,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown division_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- predict_quotient_bit -------------------------------------------------


def _render_predict_bit(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    divisor = config.get("divisor", 3)
    width = config.get("width", 8)
    iteration = config.get("iteration", 0)
    key = f"{_NAMESPACE}_{instance_id}_predict"

    trace = simulate_restoring_division(dividend, divisor, width=width)
    step = trace["states"][iteration]
    remainder_before = step["partial_remainder_before_trial"]

    st.markdown(f"#### 🔮 Does the Divisor Fit at This Scale?")
    guidance_panel.render_task_intro(
        f"Dividing {dividend} by {divisor}. Recall the repeated-subtraction intuition: a quotient digit answers "
        f"'does one more copy of the divisor fit?' Binary division asks the exact same question, one bit-position "
        f"at a time - at iteration {iteration + 1}, the running partial remainder (everything brought down so far, "
        f"at THIS scale) is {remainder_before}, and the divisor is {divisor}.",
        why="Every quotient bit is a fit decision, not an arbitrary 0 or 1 - seeing that connection is the actual point of this step, not just getting the bit right.",
    )
    st.code(f"partial remainder (at this scale) = {remainder_before}   divisor = {divisor}", language=None)

    fit_key = f"{key}_fit_answered"
    if not st.session_state.get(fit_key):
        fit_guess = st.radio(
            f"Predict: does one copy of the divisor ({divisor}) fit into the current partial remainder ({remainder_before})?",
            ["Yes, it fits", "No, it doesn't fit"], key=f"{key}_fit_guess", index=None,
        )
        if st.button("Check my fit prediction", key=f"{key}_fit_check", disabled=fit_guess is None):
            st.session_state[fit_key] = True
            st.session_state[f"{key}_fit_correct"] = (fit_guess == "Yes, it fits") == (step["valid"])
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    fits = step["valid"]
    if st.session_state.get(f"{key}_fit_correct"):
        st.success(f"Correct - the divisor {'fits' if fits else 'does not fit'} at this scale.")
    else:
        st.warning(f"Not quite - the divisor {'fits' if fits else 'does not fit'} at this scale.")
    st.markdown(
        f"**Why:** the trial subtraction {remainder_before} - {divisor} = {step['trial_result']} is the machine's way of actually "
        f"testing that fit - a non-negative result means the divisor genuinely fit (so it's real, keep it); a negative "
        f"result means it didn't fit (so the trial must be undone - restored - and this position contributes nothing)."
    )

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        guess = st.radio(
            "Given that the divisor " + ("fits" if fits else "does NOT fit") + " here, what should the quotient bit be?",
            ["0", "1"], key=f"{key}_guess", index=None,
        )
        if st.button("Reveal quotient bit", key=f"{key}_reveal", disabled=guess is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = int(guess) == step["quotient_bit"]
            st.rerun()
        return

    if st.session_state.get(f"{key}_correct"):
        st.success(f"Correct - quotient bit = {step['quotient_bit']}.")
    else:
        st.warning(f"Not quite - quotient bit = {step['quotient_bit']}.")
    st.markdown(
        f"**The quotient bit IS the fit decision, recorded**: {step['quotient_bit']} means "
        + (f"'yes, one more {divisor} genuinely fit here.'" if step["quotient_bit"] else f"'no, {divisor} didn't fit here - nothing to record, and the trial was undone.'")
    )


# --- restoring -------------------------------------------------------------


def _state(instance_id: str, suffix: str = "") -> dict[str, Any]:
    all_instances = st.session_state.setdefault(f"{_NAMESPACE}_state{suffix}", {})
    return all_instances.setdefault(instance_id, {"step": 0})


def _render_restoring(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    divisor = config.get("divisor", 3)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_restoring"
    state = _state(instance_id, "_restoring")

    trace = simulate_restoring_division(dividend, divisor, width=width)
    if trace["error"] == "divide_by_zero":
        st.error("Divisor is zero - see the dedicated divide-by-zero activity.")
        return
    total_steps = len(trace["states"])
    step = min(state["step"], total_steps - 1)
    current = trace["states"][step]

    st.markdown(f"#### ➗ Restoring Division: {dividend} ÷ {divisor}")
    guidance_panel.render_task_intro(
        f"Iteration {step + 1} of {total_steps}. Every trial subtraction below asks the same question repeated "
        f"subtraction always asked: does one more copy of the divisor fit, at this scale?",
        why="The trial is genuinely performed every time - nothing is skipped, even when it turns out the divisor doesn't fit.",
    )

    st.code(f"Partial remainder   {current['partial_remainder_before_trial_bits']}  ({current['partial_remainder_before_trial']})", language=None)
    st.code(f"Divisor             {current['divisor_bits']}  ({divisor})", language=None)
    st.code(f"Trial subtraction   {current['trial_result']}", language=None)
    if current["valid"]:
        st.success(f"Fits (trial >= 0) -> the divisor genuinely fit here -> quotient bit = {current['quotient_bit']}")
    else:
        st.error(f"Doesn't fit (trial negative) -> nothing to record here, so RESTORE (undo the trial) -> quotient bit = {current['quotient_bit']}")
        st.code(f"Restored remainder  {current['remainder_after']}", language=None)

    nav1, nav2 = st.columns(2)
    with nav1:
        if step > 0 and st.button("← Previous", key=f"{key}_prev"):
            state["step"] = step - 1
            st.rerun()
    with nav2:
        if step < total_steps - 1:
            if st.button("Next →", key=f"{key}_next", type="primary"):
                state["step"] = step + 1
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
        else:
            q, r = trace["result"]["quotient"], trace["result"]["remainder"]
            st.success(f"Final: quotient = {q}, remainder = {r}")
            st.code(f"Verification: {divisor} x {q} + {r} = {divisor * q + r}  (dividend = {dividend})", language=None)
            st.caption(f"Remainder condition: 0 <= {r} < {divisor}  ->  {0 <= r < divisor}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


# --- restoring_debug ---------------------------------------------------


def _faulty_restoring_trace(dividend: int, divisor: int, width: int, fault: str) -> dict[str, Any]:
    n = width
    remainder = 0
    quotient_bits: list[int] = []
    states = []
    for i in range(n if fault != "wrong_iteration_count" else n + 1):
        idx = n - 1 - i if i < n else 0
        next_bit = (dividend >> idx) & 1 if i < n else 0
        remainder_before_trial = remainder * 2 + next_bit
        trial = remainder_before_trial - divisor
        valid = trial >= 0
        if fault == "missing_restore" and not valid:
            remainder = trial  # BUG: keeps the negative trial instead of restoring
            qbit = 0
        elif fault == "wrong_shift" :
            remainder = (remainder_before_trial * 2) - divisor if valid else remainder_before_trial * 2  # BUG: extra shift
            qbit = 1 if valid else 0
        elif valid:
            remainder = trial
            qbit = 1
        else:
            remainder = remainder_before_trial
            qbit = 0
        quotient_bits.append(qbit)
        states.append({"iteration": i + 1, "remainder_after": remainder, "quotient_bit": qbit})
    quotient = int("".join(str(b) for b in quotient_bits), 2)
    return {"states": states, "quotient": quotient, "remainder": remainder}


_RESTORING_FAULT_LABELS = {
    "missing_restore": "A negative trial result is being kept instead of restored",
    "wrong_shift": "An extra shift is applied when the trial is valid",
    "wrong_iteration_count": "The algorithm ran one iteration too many",
}


def _render_restoring_debug(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    divisor = config.get("divisor", 3)
    width = config.get("width", 8)
    fault = config.get("fault", "missing_restore")
    key = f"{_NAMESPACE}_{instance_id}_rdebug"

    correct = simulate_restoring_division(dividend, divisor, width=width)
    faulty = _faulty_restoring_trace(dividend, divisor, width, fault)

    st.markdown("#### 🩺 Diagnose a Broken Restoring Divider")
    guidance_panel.render_task_intro(
        f"A colleague's restoring divider computed {dividend} ÷ {divisor}. Compare its trace against correct restoring "
        "division and find the first divergence.",
        why="The same evidence-first diagnostic skill this whole course keeps returning to.",
    )
    for s in faulty["states"]:
        st.code(f"Iteration {s['iteration']}: quotient bit = {s['quotient_bit']}, remainder = {s['remainder_after']}", language=None)
    st.markdown(f"**Colleague's final answer:** quotient = {faulty['quotient']}, remainder = {faulty['remainder']}")

    first_divergence = next((i for i in range(min(len(correct["states"]), len(faulty["states"]))) if correct["states"][i]["remainder_after"] != faulty["states"][i]["remainder_after"]), len(correct["states"]) - 1)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        options = [f"Iteration {i + 1}" for i in range(len(faulty["states"]))]
        choice = st.radio("Which iteration is the FIRST one where this trace diverges from correct restoring division?", options, key=f"{key}_choice", index=None)
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = choice == f"Iteration {first_divergence + 1}"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct diagnosis.") if st.session_state.get(f"{key}_correct") else st.warning("Not quite.")
    st.info(f"**The actual fault:** {_RESTORING_FAULT_LABELS.get(fault, fault)}.")
    q, r = correct["result"]["quotient"], correct["result"]["remainder"]
    st.markdown(f"**After repair, the verified correct answer:** quotient = {q}, remainder = {r}")
    st.code(f"Verification: {divisor} x {q} + {r} = {divisor * q + r} = {dividend}", language=None)


# --- non_restoring -------------------------------------------------------


def _render_non_restoring(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    divisor = config.get("divisor", 3)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_nonrestoring"
    state = _state(instance_id, "_nonrestoring")

    trace = simulate_non_restoring_division(dividend, divisor, width=width)
    if trace["error"] == "divide_by_zero":
        st.error("Divisor is zero - see the dedicated divide-by-zero activity.")
        return
    total_steps = len(trace["states"])
    step = min(state["step"], total_steps - 1)
    current = trace["states"][step]

    st.markdown(f"#### ➗ Non-Restoring Division: {dividend} ÷ {divisor}")
    guidance_panel.render_task_intro(
        f"Iteration {step + 1} of {total_steps}.",
        why="No restore step this time - the sign of the running remainder decides add-or-subtract, and a possible single correction happens only once, at the very end.",
    )
    st.markdown(f"**{current['description']}**")
    st.code(f"Operation: {current['operation']}   Remainder after: {current['remainder_after']}   Quotient bit: {current['quotient_bit']}", language=None)

    nav1, nav2 = st.columns(2)
    with nav1:
        if step > 0 and st.button("← Previous", key=f"{key}_prev"):
            state["step"] = step - 1
            st.rerun()
    with nav2:
        if step < total_steps - 1:
            if st.button("Next →", key=f"{key}_next", type="primary"):
                state["step"] = step + 1
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
        else:
            q, r = trace["result"]["quotient"], trace["result"]["remainder"]
            if trace["final_correction_applied"]:
                st.warning(f"Final remainder was negative -> one final correction (add divisor back) -> remainder = {r}")
            else:
                st.info("Final remainder was already non-negative - no correction needed.")
            st.success(f"Final: quotient = {q}, remainder = {r}")
            st.code(f"Verification: {divisor} x {q} + {r} = {divisor * q + r}  (dividend = {dividend})", language=None)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


# --- compare ---------------------------------------------------------------


def _render_compare(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    divisor = config.get("divisor", 3)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_compare"

    restoring = simulate_restoring_division(dividend, divisor, width=width)
    non_restoring = simulate_non_restoring_division(dividend, divisor, width=width)
    restores = sum(1 for s in restoring["states"] if s["restored"])
    corrections = 1 if non_restoring["final_correction_applied"] else 0

    st.markdown(f"#### ⚖️ Same Division, Two Algorithms: {dividend} ÷ {divisor}")
    guidance_panel.render_task_intro(
        "Both algorithms compute the exact same quotient and remainder for the same input - the question is what work each one does to get there.",
        why="It's easy to assume 'fewer steps shown' automatically means 'faster hardware' - this comparison is here to make you check that assumption, not assume it.",
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Restoring**")
        for s in restoring["states"]:
            marker = "🔁 RESTORE" if s["restored"] else "✅ keep"
            st.code(f"Iter {s['iteration']}: trial={s['trial_result']} {marker} -> q={s['quotient_bit']}", language=None)
        st.caption(f"{restores} restore step(s) performed.")
    with col2:
        st.markdown("**Non-Restoring**")
        for s in non_restoring["states"]:
            st.code(f"Iter {s['iteration']}: {s['operation']} -> remainder={s['remainder_after']} -> q={s['quotient_bit']}", language=None)
        st.caption(f"{corrections} final correction(s) performed (0 or 1, always at most one, and only at the very end).")

    if not st.session_state.get(f"{_NAMESPACE}_{instance_id}_compare_answered"):
        guess = st.radio(
            "What work did non-restoring division avoid, compared to restoring division?",
            [
                "It skipped the explicit per-iteration restore step - it never undoes a subtraction mid-algorithm",
                "It performs fewer total iterations",
                "It never needs to add the divisor at all",
            ],
            key=f"{key}_guess", index=None,
        )
        if st.button("Check", key=f"{key}_check", disabled=guess is None):
            st.session_state[f"{_NAMESPACE}_{instance_id}_compare_answered"] = True
            st.session_state[f"{key}_correct"] = guess is not None and guess.startswith("It skipped")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_correct"):
        st.success("Correct.")
    else:
        st.warning("Not quite.")
    guidance_panel.render_explanation(
        "Non-restoring division avoids the explicit restoration step in the iterative algorithm - it never undoes a "
        "subtraction it already committed, deciding add-or-subtract from the remainder's current sign instead. "
        "Whether that translates into faster real hardware depends on the complete implementation (how add/subtract "
        "and shift are actually built), not on step count alone."
    )


# --- non_restoring_debug -------------------------------------------------


def _faulty_non_restoring_trace(dividend: int, divisor: int, width: int, fault: str) -> dict[str, Any]:
    n = width
    remainder = 0
    quotient_bits: list[int] = []
    states = []
    for i in range(n):
        next_bit = (dividend >> (n - 1 - i)) & 1
        remainder = remainder * 2 + next_bit
        if fault == "wrong_sign_test":
            # BUG: sign test inverted
            if remainder < 0:
                remainder = remainder - divisor
            else:
                remainder = remainder + divisor
        elif fault == "wrong_operation_choice":
            # BUG: always subtracts regardless of sign
            remainder = remainder - divisor
        else:
            if remainder >= 0:
                remainder = remainder - divisor
            else:
                remainder = remainder + divisor
        qbit = 1 if remainder >= 0 else 0
        quotient_bits.append(qbit)
        states.append({"iteration": i + 1, "remainder_after": remainder, "quotient_bit": qbit})
    if fault != "missing_final_correction" and remainder < 0:
        remainder += divisor
        corrected = True
    else:
        corrected = False
    quotient = int("".join(str(b) for b in quotient_bits), 2)
    return {"states": states, "quotient": quotient, "remainder": remainder, "corrected": corrected}


_NON_RESTORING_FAULT_LABELS = {
    "wrong_sign_test": "The add/subtract decision is based on the wrong sign test",
    "wrong_operation_choice": "The algorithm always subtracts, ignoring the remainder's sign",
    "missing_final_correction": "The required final correction (adding the divisor back to a negative remainder) was skipped",
}


def _render_non_restoring_debug(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    divisor = config.get("divisor", 3)
    width = config.get("width", 8)
    fault = config.get("fault", "wrong_operation_choice")
    key = f"{_NAMESPACE}_{instance_id}_nrdebug"

    correct = simulate_non_restoring_division(dividend, divisor, width=width)
    faulty = _faulty_non_restoring_trace(dividend, divisor, width, fault)

    st.markdown("#### 🩺 Diagnose a Broken Non-Restoring Divider")
    guidance_panel.render_task_intro(
        f"A colleague's non-restoring divider computed {dividend} ÷ {divisor}. Compare against correct non-restoring "
        "division and find the first divergence.",
        why="Same evidence-first diagnostic skill, one more time.",
    )
    for s in faulty["states"]:
        st.code(f"Iteration {s['iteration']}: remainder = {s['remainder_after']}, quotient bit = {s['quotient_bit']}", language=None)
    st.markdown(f"**Colleague's final answer:** quotient = {faulty['quotient']}, remainder = {faulty['remainder']}")

    first_divergence = next((i for i in range(min(len(correct["states"]), len(faulty["states"]))) if correct["states"][i]["remainder_after"] != faulty["states"][i]["remainder_after"]), len(correct["states"]) - 1)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        options = [f"Iteration {i + 1}" for i in range(len(faulty['states']))]
        choice = st.radio("Which iteration is the FIRST one where this trace diverges from correct non-restoring division?", options, key=f"{key}_choice", index=None)
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = choice == f"Iteration {first_divergence + 1}"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct diagnosis.") if st.session_state.get(f"{key}_correct") else st.warning("Not quite.")
    st.info(f"**The actual fault:** {_NON_RESTORING_FAULT_LABELS.get(fault, fault)}.")
    q, r = correct["result"]["quotient"], correct["result"]["remainder"]
    st.markdown(f"**After repair, the verified correct answer:** quotient = {q}, remainder = {r}")
    st.code(f"Verification: {divisor} x {q} + {r} = {divisor * q + r} = {dividend}", language=None)


# --- divide_by_zero --------------------------------------------------------


def _render_divide_by_zero(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 13)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_divzero"

    st.markdown(f"#### 🚫 What Happens When the Divisor Is Zero?")
    guidance_panel.render_task_intro(
        f"Try dividing {dividend} by 0 with the exact same restoring-division hardware from 8.5.",
        why="Real control logic must check for this BEFORE starting the normal algorithm - it cannot be allowed to just run and hope.",
    )

    if not st.session_state.get(f"{key}_ran"):
        if st.button("Attempt the division", key=f"{key}_run"):
            st.session_state[f"{key}_ran"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    trace = simulate_restoring_division(dividend, 0, width=width)
    st.error(
        f"Divisor = 0 detected. The control unit does NOT attempt the shift/subtract/restore loop at all - "
        f"'divide by zero' is a genuine exceptional condition the control logic must check for explicitly, "
        f"the same way earlier arcs required explicit checks (e.g. a stack pointer's underflow/exhaustion guard) "
        f"rather than letting invalid hardware behavior run unchecked."
    )
    st.code(f"model status: error = {trace['error']!r}", language=None)
    guidance_panel.render_explanation(
        "This teaching machine's arithmetic control simply refuses to start the division and reports the condition - "
        "real processors typically signal this to software as an exception/trap so a program can respond, but that "
        "software-visible layer belongs to a later topic, not this arc's arithmetic hardware itself."
    )
