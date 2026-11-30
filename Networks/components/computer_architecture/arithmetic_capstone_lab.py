"""Arithmetic Capstone Lab: the Arc 8 engine for Experience 8.8 ("Break
the Arithmetic Unit") - the arc-closing capstone, working on the exact
same arithmetic subsystem the learner just built across 8.1-8.7.

    signed_mult_failure - a wrong signed-multiplication result; diagnose
                          whether the fault is in sign interpretation,
                          arithmetic shift, a Booth transition, iteration
                          count, or output width.
    booth_trace_failure - a mostly-correct Booth trace with one wrong
                          state; find the first divergence, infer the
                          expected operation, and verify the repaired
                          product.
    division_failure    - a faulty restoring OR non-restoring division
                          trace; diagnose which failure class it is.
    control_datapath_fault - register/control/ALU evidence for one
                          operation; decide whether the fault is control,
                          datapath, state, shift logic, or the counter.
    integrated          - the final integrated task: a short register-
                          level instruction sequence (R3 <- R1 x R2;
                          R4 <- R3 / R5) with one injected defect, walked
                          through interpret -> predict -> trace ->
                          diagnose -> repair -> verify -> explain.

Every number and every fault is derived from
computer_arithmetic_model.py's correct reference functions, compared
against a deliberately separate faulty variant defined in THIS file -
never a hardcoded "gotcha" string.

    Arc 8 experience 8.8 (capstone)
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
    simulate_shift_add, simulate_booth, simulate_restoring_division, simulate_non_restoring_division,
    to_unsigned, to_signed, bits,
)

_NAMESPACE = "arithcapstonelab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "signed_mult_failure")
    renderer = {
        "signed_mult_failure": _render_signed_mult_failure,
        "booth_trace_failure": _render_booth_trace_failure,
        "division_failure": _render_division_failure,
        "control_datapath_fault": _render_control_datapath_fault,
        "integrated": _render_integrated,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown arithmetic_capstone_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Mode A: signed_mult_failure -----------------------------------------


def _render_signed_mult_failure(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", -9)
    multiplier = config.get("multiplier", 12)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_a"

    correct = simulate_booth(multiplicand, multiplier, width=width)
    # Injected fault: arithmetic shift replaced by logical shift mid-algorithm.
    n = width
    m = to_unsigned(multiplicand, n)
    a = 0
    q = to_unsigned(multiplier, n)
    q_minus_1 = 0
    for _ in range(n):
        q0 = q & 1
        pair = (q0, q_minus_1)
        if pair == (0, 1):
            a = to_unsigned(a + m, n)
        elif pair == (1, 0):
            a = to_unsigned(a - m, n)
        new_q_minus_1 = q & 1
        new_q = to_unsigned((q >> 1) | ((a & 1) << (n - 1)), n)
        new_a = a >> 1  # BUG: logical shift
        a, q, q_minus_1 = new_a, new_q, new_q_minus_1
    faulty_bits = to_unsigned((a << n) | q, 2 * n)
    faulty_product = to_signed(faulty_bits, 2 * n)

    st.markdown(f"#### 🩺 Capstone A: Signed Multiplication Gives the Wrong Answer")
    guidance_panel.render_task_intro(
        f"The machine computed {multiplicand} x {multiplier} and got {faulty_product}.",
        why="Every mechanism from 8.3 (sign interpretation, arithmetic shift, Booth transitions) can independently break - this evidence must point to exactly one.",
    )
    st.code(f"Operands (two's complement, {width}-bit): {bits(to_unsigned(multiplicand, width), width)} x {bits(to_unsigned(multiplier, width), width)}\n"
            f"Observed product: {faulty_product}\nExpected product: {correct['result']['product']}", language=None)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        choice = st.radio(
            "Where is the fault most likely to be?",
            ["Sign interpretation of the operands", "The arithmetic shift step", "A Booth action (add/subtract) transition", "The iteration count", "The output width"],
            key=f"{key}_choice", index=None,
        )
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = choice == "The arithmetic shift step"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct.") if st.session_state.get(f"{key}_correct") else st.warning("Not quite - it's the arithmetic shift step.")
    guidance_panel.render_explanation(
        "The accumulator was shifted LOGICALLY instead of ARITHMETICALLY on at least one iteration - the sign bit was "
        "not preserved, corrupting every subsequent step. Sign interpretation, the Booth transitions themselves, the "
        "iteration count, and the output width were all genuinely correct here."
    )
    st.markdown(f"**Verified repaired result:** {correct['result']['product']} (matches {multiplicand} x {multiplier})")


# --- Mode B: booth_trace_failure -----------------------------------------


def _render_booth_trace_failure(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", -5)
    multiplier = config.get("multiplier", -7)
    width = config.get("width", 8)
    fault_iteration = config.get("fault_iteration", 2)  # 0-indexed
    key = f"{_NAMESPACE}_{instance_id}_b"

    correct = simulate_booth(multiplicand, multiplier, width=width)
    n = width
    m = to_unsigned(multiplicand, n)
    a = 0
    q = to_unsigned(multiplier, n)
    q_minus_1 = 0
    faulty_states = []
    for i in range(n):
        q0 = q & 1
        pair = (q0, q_minus_1)
        if i == fault_iteration:
            # BUG: action reversed on this one iteration only
            if pair == (0, 1):
                a = to_unsigned(a - m, n)
            elif pair == (1, 0):
                a = to_unsigned(a + m, n)
        else:
            if pair == (0, 1):
                a = to_unsigned(a + m, n)
            elif pair == (1, 0):
                a = to_unsigned(a - m, n)
        new_q_minus_1 = q & 1
        new_q = to_unsigned((q >> 1) | ((a & 1) << (n - 1)), n)
        new_a = to_unsigned(to_signed(a, n) >> 1, n)
        faulty_states.append({"iteration": i + 1, "a": new_a, "a_bits": bits(new_a, n), "q_bits": bits(new_q, n)})
        a, q, q_minus_1 = new_a, new_q, new_q_minus_1
    faulty_bits = to_unsigned((a << n) | q, 2 * n)
    faulty_product = to_signed(faulty_bits, 2 * n)

    st.markdown(f"#### 🩺 Capstone B: A Mostly-Correct Booth Trace")
    guidance_panel.render_task_intro(
        f"Computing {multiplicand} x {multiplier}. Here is the full trace - one iteration is wrong.",
        why="Finding the FIRST divergence, not just noticing the final answer is wrong, is the actual diagnostic skill.",
    )
    for s in faulty_states:
        st.code(f"Iteration {s['iteration']}: A={s['a_bits']} ({s['a']})  Q={s['q_bits']}", language=None)
    st.markdown(f"**Final (wrong) product:** {faulty_product}   **Expected:** {correct['result']['product']}")

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        options = [f"Iteration {i + 1}" for i in range(n)]
        choice = st.radio("Which iteration is the FIRST one that diverges from a correct Booth trace?", options, key=f"{key}_choice", index=None)
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = choice == f"Iteration {fault_iteration + 1}"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct.") if st.session_state.get(f"{key}_correct") else st.warning(f"Not quite - iteration {fault_iteration + 1} is the first divergence.")
    st.markdown("**Verification - the correct trace:**")
    for s in correct["states"]:
        st.code(f"Iteration {s['iteration']}: A={s['a_after_shift_bits']} ({s['a_after_shift']})  Q={s['q_after_shift_bits']}", language=None)
    st.success(f"Verified repaired product: {correct['result']['product']}")


# --- Mode C: division_failure ---------------------------------------------


def _render_division_failure(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 43)
    divisor = config.get("divisor", 6)
    width = config.get("width", 8)
    algorithm = config.get("algorithm", "restoring")
    key = f"{_NAMESPACE}_{instance_id}_c"

    if algorithm == "restoring":
        correct = simulate_restoring_division(dividend, divisor, width=width)
        n = width
        remainder = 0
        quotient_bits = []
        for i in range(n):
            next_bit = (dividend >> (n - 1 - i)) & 1
            remainder_before_trial = remainder * 2 + next_bit
            trial = remainder_before_trial - divisor
            if trial >= 0:
                remainder = trial
                qbit = 1
            else:
                remainder = trial  # BUG: missing restore - keeps the negative value
                qbit = 0
            quotient_bits.append(qbit)
        quotient = int("".join(str(b) for b in quotient_bits), 2)
        fault_label = "a missing restore step"
    else:
        correct = simulate_non_restoring_division(dividend, divisor, width=width)
        n = width
        remainder = 0
        quotient_bits = []
        for i in range(n):
            next_bit = (dividend >> (n - 1 - i)) & 1
            remainder = remainder * 2 + next_bit
            remainder = remainder - divisor  # BUG: always subtracts, ignoring sign
            qbit = 1 if remainder >= 0 else 0
            quotient_bits.append(qbit)
        quotient = int("".join(str(b) for b in quotient_bits), 2)
        fault_label = "always subtracting instead of choosing based on the remainder's sign"

    st.markdown(f"#### 🩺 Capstone C: A Faulty {'Restoring' if algorithm == 'restoring' else 'Non-Restoring'} Division")
    guidance_panel.render_task_intro(
        f"{dividend} ÷ {divisor} produced quotient = {quotient}, remainder = {remainder}.",
        why="Diagnosis here means checking the verification relationship itself, not just eyeballing the numbers.",
    )
    st.code(f"Claimed: quotient={quotient}, remainder={remainder}\nCheck:   {divisor} x {quotient} + {remainder} = {divisor * quotient + remainder}  (dividend = {dividend})", language=None)
    st.code(f"Remainder condition: 0 <= {remainder} < {divisor}  ->  {0 <= remainder < divisor}", language=None)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        options = ["Missing restore step", "Bad quotient bit selection", "Wrong shift amount", "Missing final correction"] if algorithm == "restoring" else \
                  ["Wrong sign interpretation", "Bad quotient bit selection", "Wrong shift amount", "Missing final correction"]
        choice = st.radio("Which fault class does this evidence indicate?", options, key=f"{key}_choice", index=None)
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            expected = "Missing restore step" if algorithm == "restoring" else "Wrong sign interpretation"
            st.session_state[f"{key}_correct"] = choice == expected
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct.") if st.session_state.get(f"{key}_correct") else st.warning(f"Not quite - the actual fault is {fault_label}.")
    q, r = correct["result"]["quotient"], correct["result"]["remainder"]
    st.success(f"Verified repaired answer: quotient = {q}, remainder = {r} (check: {divisor} x {q} + {r} = {dividend})")


# --- Mode D: control_datapath_fault ---------------------------------------


def _render_control_datapath_fault(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", 9)
    multiplier = config.get("multiplier", 13)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_d"

    correct = simulate_shift_add(multiplicand, multiplier, width=width)
    # Fault: counter never decrements (control bug) - the loop runs one extra iteration.
    n = width
    m_reg = to_unsigned(multiplicand, 2 * n)
    q_reg = multiplier
    acc = 0
    for _ in range(n + 1):  # BUG: counter fault, one extra iteration
        if q_reg & 1:
            acc = to_unsigned(acc + m_reg, 2 * n)
        m_reg = to_unsigned(m_reg << 1, 2 * n)
        q_reg = q_reg >> 1
    faulty_product = acc

    st.markdown("#### 🩺 Capstone D: Control, Datapath, or Counter?")
    guidance_panel.render_task_intro(
        f"{multiplicand} x {multiplier} produced {faulty_product} instead of {correct['result']['product']}. "
        "The ALU add operation, the shift circuits, and the initial register values have all been independently verified correct.",
        why="This is the same control-vs-datapath distinction from 8.7, now applied without being told which one it is in advance.",
    )
    st.code(f"Observed: {faulty_product}\nExpected: {correct['result']['product']}\nDifference: {faulty_product - correct['result']['product']}", language=None)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        choice = st.radio(
            "Given that the ALU, shifters, and initial state are all independently verified correct, what is the fault?",
            ["Control datapath (ALU) fault", "Control signal sequencing fault", "Register state initialization fault", "Shift logic fault", "Counter fault - the loop ran an extra iteration"],
            key=f"{key}_choice", index=None,
        )
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = choice is not None and choice.startswith("Counter fault")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct.") if st.session_state.get(f"{key}_correct") else st.warning("Not quite - it's a counter fault (one extra iteration ran).")
    guidance_panel.render_explanation(
        "The datapath and control SIGNALS were correct on every cycle that ran - the fault was in when the loop "
        "stopped, not what happened during any individual cycle. A counter/termination fault is a genuinely "
        "different failure class from a wrong datapath value or a wrong control signal choice."
    )
    st.success(f"Verified repaired result: {correct['result']['product']}")


# --- Mode E: integrated final task -----------------------------------------


def _faulty_division_missing_restore(dividend: int, divisor: int, width: int) -> dict[str, Any]:
    """The same 'missing restore' fault class used in Capstone C's restoring-
    division mode, reused here for the division STEP of the integrated task -
    a negative trial is kept instead of undone."""
    n = width
    remainder = 0
    quotient_bits = []
    for i in range(n):
        next_bit = (dividend >> (n - 1 - i)) & 1
        remainder_before_trial = remainder * 2 + next_bit
        trial = remainder_before_trial - divisor
        if trial >= 0:
            remainder = trial
            qbit = 1
        else:
            remainder = trial  # BUG: missing restore - keeps the negative trial
            qbit = 0
        quotient_bits.append(qbit)
    quotient = int("".join(str(b) for b in quotient_bits), 2)
    return {"quotient": quotient, "remainder": remainder}


def _render_integrated(instance_id: str, config: dict[str, Any]) -> None:
    r1 = config.get("r1", -7)
    r2 = config.get("r2", 9)
    r5 = config.get("r5", 6)
    width = config.get("width", 8)
    fault = config.get("fault", "missing_restore_divide")
    key = f"{_NAMESPACE}_{instance_id}_e"

    correct_mult = simulate_booth(r1, r2, width=width)
    r3 = correct_mult["result"]["product"]
    # R3 is now a 2*width-bit value; for the division step, use the low `width` bits as an unsigned value
    # (this teaching machine's division hardware is unsigned-only, per the model's documented convention).
    r3_for_division = to_unsigned(r3, 2 * width) & ((1 << width) - 1)
    correct_div = simulate_restoring_division(r3_for_division, r5, width=width)
    r4_quotient, r4_remainder = correct_div["result"]["quotient"], correct_div["result"]["remainder"]

    if fault == "logical_shift_multiply":
        # Legacy fault class (same shape as Capstone A) - kept only for any caller that
        # explicitly asks for it; no longer the default, since it duplicates Mode A's
        # exact fault and lets the integrated task be solved by pattern-matching Mode A
        # instead of fresh diagnosis.
        n = width
        m = to_unsigned(r1, n)
        a = 0
        q = to_unsigned(r2, n)
        q_minus_1 = 0
        for _ in range(n):
            q0 = q & 1
            pair = (q0, q_minus_1)
            if pair == (0, 1):
                a = to_unsigned(a + m, n)
            elif pair == (1, 0):
                a = to_unsigned(a - m, n)
            new_q_minus_1 = q & 1
            new_q = to_unsigned((q >> 1) | ((a & 1) << (n - 1)), n)
            new_a = a >> 1  # BUG: logical shift
            a, q, q_minus_1 = new_a, new_q, new_q_minus_1
        faulty_r3_bits = to_unsigned((a << n) | q, 2 * n)
        faulty_r3 = to_signed(faulty_r3_bits, 2 * n)
        faulty_r3_for_division = to_unsigned(faulty_r3, 2 * n) & ((1 << width) - 1)
        faulty_div = simulate_restoring_division(faulty_r3_for_division, r5, width=width)
        fault_step = "multiplication"
    else:
        # Default: the multiplication step is genuinely correct; the division step has a
        # missing-restore defect - a different fault CLASS and a different STEP than
        # Capstone Mode A, so this can't be solved by recognizing Mode A's symptom again.
        faulty_r3 = r3
        faulty_div = _faulty_division_missing_restore(r3_for_division, r5, width=width)
        fault_step = "division"

    st.markdown("#### 🏁 Final Integrated Task: Trace, Diagnose, Repair, Verify")
    st.code(f"R1 = {r1}\nR2 = {r2}\nR3 = R1 x R2\nR4 = R3 / R5   (R5 = {r5})", language=None)
    guidance_panel.render_task_intro(
        "Interpret the operands, predict the mathematical result, then inspect what the machine actually produced.",
        why="This is every skill this arc built, in sequence, on one connected task - exactly like Arc 4's and Arc 7's own integrated capstones.",
    )

    predicted_key = f"{key}_predicted"
    if not st.session_state.get(predicted_key):
        st.markdown(f"**Predict R3 = {r1} x {r2}:**")
        guess = st.number_input("Your prediction for R3", value=0, key=f"{key}_r3_guess")
        if st.button("Reveal machine state", key=f"{key}_reveal"):
            st.session_state[predicted_key] = True
            st.session_state[f"{key}_r3_correct"] = guess == r1 * r2
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_r3_correct"):
        st.success(f"Your prediction matches the mathematical result: R3 should be {r1 * r2}.")
    else:
        st.info(f"The mathematical result is R3 = {r1 * r2}.")

    st.markdown("**What the machine actually produced:**")
    st.code(
        f"R3 (machine) = {faulty_r3}   [expected {r3}]\n"
        f"R4 quotient (machine) = {faulty_div['quotient']}, remainder = {faulty_div['remainder']}   "
        f"[expected quotient {r4_quotient}, remainder {r4_remainder}]",
        language=None,
    )

    diagnosed_key = f"{key}_diagnosed"
    if not st.session_state.get(diagnosed_key):
        choice = st.radio(
            "Where does this defect actually originate?",
            ["The multiplication step (R3 = R1 x R2)", "The division step (R4 = R3 / R5)", "Both steps independently"],
            key=f"{key}_diag_choice", index=None,
        )
        if st.button("Submit diagnosis", key=f"{key}_diag_submit", disabled=choice is None):
            st.session_state[diagnosed_key] = True
            expected = "The multiplication step" if fault_step == "multiplication" else "The division step"
            st.session_state[f"{key}_diag_correct"] = choice is not None and choice.startswith(expected)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    step_label = "multiplication" if fault_step == "multiplication" else "division"
    if st.session_state.get(f"{key}_diag_correct"):
        st.success(f"Correct - the {step_label} step is where the defect actually is.")
    else:
        st.warning(f"Not quite - the {step_label} step is where the defect actually is.")

    if fault_step == "multiplication":
        guidance_panel.render_explanation(
            "R3's multiplication used a logical shift instead of an arithmetic shift and produced a wrong R3. R4's "
            "division hardware then correctly divided that WRONG R3 by R5 - the division step itself has no defect "
            "at all; it faithfully computed a wrong answer from a wrong input. Repairing the multiplication step "
            "alone fixes both R3 and R4."
        )
    else:
        guidance_panel.render_explanation(
            f"R3 was computed correctly ({faulty_r3} matches the expected {r3}) - the multiplication step has no "
            "defect at all. The division step is where a negative trial subtraction was kept instead of restored, "
            "the same fault class Capstone C diagnosed on its own, now found by checking R3 first (it's fine) and "
            "only then examining R4's own trace. Notice this is a genuinely different defect from Capstone A's - "
            "recognizing 'a wrong final number' was not enough by itself; the evidence had to actually be checked "
            "step by step to find where it started."
        )
    st.success(f"**Verified, fully repaired result:** R3 = {r3}, R4 quotient = {r4_quotient}, remainder = {r4_remainder}.")
    st.code(f"Verification: R5 x quotient + remainder = {r5} x {r4_quotient} + {r4_remainder} = {r5 * r4_quotient + r4_remainder} = R3 ({r3_for_division}, unsigned low {width} bits of R3)", language=None)
    guidance_panel.render_explanation(
        "This is the same discipline every arc capstone has built: interpret the task, predict before looking, "
        "inspect real machine state, diagnose from evidence rather than a guess, repair the actual cause (not just "
        "the symptom), and verify the repaired result against the real relationship the hardware promises to keep."
    )
