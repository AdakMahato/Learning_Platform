"""Booth Multiplier Lab: the Arc 8 engine for Experience 8.3 ("Negative
Numbers Change the Rules").

    naive_signed_failure - feed a genuine two's-complement negative
                            operand's bit pattern into the UNSIGNED
                            shift-and-add algorithm from 8.2, and show
                            the wrong answer it produces - the concrete
                            failure that motivates Booth, not an
                            abstract warning.
    shift_demo            - logical vs. arithmetic right shift on the
                             SAME bit pattern, with the sign bit
                             highlighted; the learner predicts the
                             arithmetic-shift result BEFORE either shift
                             is revealed.
    transition_marking     - the learner marks, on a real concrete bit
                             pattern, WHERE a run of 1-bits begins and
                             ends (scanning LSB to MSB, the same
                             direction the algorithm iterates) - before
                             the formal Q0/Q-1 rule is ever shown. This
                             is a construction step, not a recognition
                             one: the run boundaries are computed from
                             the actual pattern, never hardcoded.
    bit_explorer           - step through Booth's algorithm one
                             iteration at a time; when `predict=true`
                             the learner commits a predicted action
                             (add/subtract/none) from Q0/Q-1 BEFORE the
                             real model reveals it.
    debug                  - a genuinely faulty Booth trace (one of four
                             independent fault classes), diagnosed from
                             evidence before the fault is named.

Every number shown is derived from computer_arithmetic_model - the
naive-failure demo reuses simulate_shift_add unmodified (fed a bit
pattern, exactly as an unsigned circuit would read it), and bit_explorer/
debug derive from simulate_booth.

    Arc 8 experience 8.3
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
    simulate_shift_add, simulate_booth, to_unsigned, to_signed, bits,
)

_NAMESPACE = "boothlab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "bit_explorer")
    renderer = {
        "naive_signed_failure": _render_naive_failure,
        "shift_demo": _render_shift_demo,
        "transition_marking": _render_transition_marking,
        "bit_explorer": _render_bit_explorer,
        "debug": _render_debug,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown booth_multiplier_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- naive_signed_failure --------------------------------------------------


def _render_naive_failure(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    signed_multiplicand = config.get("multiplicand", -6)
    multiplier = config.get("multiplier", 5)
    key = f"{_NAMESPACE}_{instance_id}_naive"

    correct_answer = signed_multiplicand * multiplier
    unsigned_pattern = to_unsigned(signed_multiplicand, width)

    st.markdown(f"#### ⚠️ Can the Unsigned Algorithm Just... Run?")
    guidance_panel.render_task_intro(
        f"{signed_multiplicand} × {multiplier}, using two's complement for the negative operand: "
        f"{bits(unsigned_pattern, width)} represents {signed_multiplicand}.",
        why="8.2's shift-and-add algorithm never looks at sign - it just reads bits. What happens if we hand it this exact bit pattern?",
    )

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        guess = st.radio(
            f"Predict: if we feed {bits(unsigned_pattern, width)} straight into the unsigned shift-and-add algorithm from 8.2, "
            "unmodified, will it produce the correct answer?",
            ["Yes, the algorithm doesn't care about sign", "No, it will misinterpret the bit pattern"],
            key=f"{key}_guess", index=None,
        )
        if st.button("Run it and find out", key=f"{key}_run", disabled=guess is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = guess is not None and guess.startswith("No")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    naive_trace = simulate_shift_add(unsigned_pattern, multiplier, width=width)
    naive_result_unsigned = naive_trace["result"]["product"]

    if st.session_state.get(f"{key}_correct"):
        st.success("Correct - the unsigned algorithm has no idea this bit pattern was meant to be negative.")
    else:
        st.warning("Not quite - watch what actually happens below.")

    st.markdown("**Feeding the bit pattern straight into unsigned shift-and-add:**")
    st.code(f"unsigned reading of {bits(unsigned_pattern, width)} = {unsigned_pattern} (not {signed_multiplicand})", language=None)
    st.code(f"unsigned algorithm's result = {naive_result_unsigned}", language=None)
    st.code(f"mathematically correct {signed_multiplicand} x {multiplier} = {correct_answer}", language=None)
    st.error(f"{naive_result_unsigned} ≠ {correct_answer} - the unsigned algorithm silently produced a wrong, unrelated number.")
    guidance_panel.render_explanation(
        "The bits themselves never carry a 'this is negative' flag - only the INTERPRETATION does. An algorithm built "
        "assuming unsigned interpretation will confidently compute a wrong answer for a signed operand, with no error "
        "of any kind. Multiplication hardware needs to know, and account for, which interpretation is intended."
    )


# --- shift_demo --------------------------------------------------------


def _render_shift_demo(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    value = config.get("value", -20)
    key = f"{_NAMESPACE}_{instance_id}_shift"

    pattern = to_unsigned(value, width)
    logical = pattern >> 1
    arithmetic_signed = to_signed(pattern, width) >> 1
    arithmetic = to_unsigned(arithmetic_signed, width)

    st.markdown("#### ↔️ Logical Shift vs. Arithmetic Shift")
    guidance_panel.render_task_intro(
        f"Take the two's-complement pattern for {value}: {bits(pattern, width)}. Shift it right by one bit - two different ways.",
        why="Booth's algorithm shifts a signed accumulator every single iteration - which kind of shift it uses is not a minor detail.",
    )

    predicted_key = f"{key}_predicted"
    if not st.session_state.get(predicted_key):
        st.markdown(
            f"**Predict:** shift `{bits(pattern, width)}` right by one bit using ARITHMETIC (sign-preserving) shift. "
            "As a decimal value, what comes out?"
        )
        # Real, plausible distractors: the correct arithmetic result, the logical-shift
        # result misread as the answer, a sign-flip error, and an off-by-one error -
        # never a decorative "will they differ?" question.
        distractor_logical = to_signed(logical, width) if to_signed(logical, width) != arithmetic_signed else logical
        distractor_sign_flip = -arithmetic_signed if -arithmetic_signed != arithmetic_signed else arithmetic_signed + 2
        distractor_off_by_one = arithmetic_signed + 1 if arithmetic_signed + 1 not in (distractor_logical, distractor_sign_flip) else arithmetic_signed - 1
        option_values = sorted({arithmetic_signed, distractor_logical, distractor_sign_flip, distractor_off_by_one})
        options = [str(v) for v in option_values]
        guess = st.radio("Your prediction", options, key=f"{key}_predict_guess", index=None)
        if st.button("Reveal both shifts", key=f"{key}_show", disabled=guess is None):
            st.session_state[predicted_key] = True
            st.session_state[f"{key}_predict_correct"] = guess is not None and int(guess) == arithmetic_signed
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_predict_correct"):
        st.success(f"Correct - arithmetic shift gives {arithmetic_signed}.")
    else:
        st.warning(f"Not quite - arithmetic shift actually gives {arithmetic_signed}.")

    sign_bit = bits(pattern, width)[0]
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Logical right shift**")
        st.code(f"{bits(pattern, width)}\n -> {bits(logical, width)}  (= {logical})", language=None)
        st.caption("A 0 is always shifted into the leftmost position - correct for UNSIGNED values, but it destroys the sign bit here.")
    with col2:
        st.markdown("**Arithmetic right shift**")
        st.code(f"{bits(pattern, width)}\n -> {bits(arithmetic, width)}  (= {to_signed(arithmetic, width)})", language=None)
        st.caption(f"The original sign bit ({sign_bit}) is copied into the leftmost position, preserving the sign.")

    st.info(
        f"Halving {value} should give {value // 2} (rounding toward negative infinity, as arithmetic shift does). "
        f"Logical shift instead gives an unrelated positive number ({logical}) because it discarded the sign. "
        "Arithmetic shift is the one that keeps two's-complement values meaningful under repeated shifting - "
        "exactly what Booth's algorithm needs every iteration."
    )


# --- transition_marking --------------------------------------------------


def _run_boundaries(bit_string: str) -> dict[str, int]:
    """Given a bit string written MSB-first (index 0 = leftmost = MSB),
    scan LSB to MSB (the same direction the algorithm iterates) and find
    the boundary where a run of 1-bits STARTS (a 0 immediately followed,
    in scan order, by a 1) and where it ENDS (a 1 immediately followed,
    in scan order, by a 0). Returns bit-index pairs, never hardcoded -
    computed from whatever pattern is actually passed in.
    """
    n = len(bit_string)
    # bit_values[i] = the bit at index i, where index 0 is the LSB (rightmost character)
    bit_values = [int(c) for c in reversed(bit_string)]
    start = end = None
    for i in range(n - 1):
        prev_bit, next_bit = bit_values[i], bit_values[i + 1]
        if prev_bit == 0 and next_bit == 1 and start is None:
            start = i  # boundary between bit i and bit i+1
        if prev_bit == 1 and next_bit == 0:
            end = i
    return {"start": start, "end": end}


def _render_transition_marking(instance_id: str, config: dict[str, Any]) -> None:
    pattern_str = config.get("pattern", "01111110")
    key = f"{_NAMESPACE}_{instance_id}_transitions"
    n = len(pattern_str)
    boundaries = _run_boundaries(pattern_str)

    st.markdown("#### 🔍 Mark the Run Boundaries")
    guidance_panel.render_task_intro(
        f"Here is the pattern from the inefficiency example: `{pattern_str}`. The algorithm examines bits from the "
        "LSB (rightmost) toward the MSB (leftmost), one at a time - bit 0, then bit 1, then bit 2, and so on.",
        why="Before the formal Q0/Q-1 rule means anything, you should be able to find these same two boundaries yourself, on this exact pattern.",
    )
    labeled = "  ".join(f"bit{n - 1 - i}={c}" for i, c in enumerate(pattern_str))
    st.code(labeled, language=None)

    boundary_options = [f"between bit {i} and bit {i + 1}" for i in range(n - 1)]

    start_key = f"{key}_start_answered"
    if not st.session_state.get(start_key):
        st.markdown("**Scanning from bit 0 upward: at which boundary does the run of 1-bits BEGIN** (a 0 immediately followed by a 1)?")
        guess = st.radio("Run starts...", boundary_options, key=f"{key}_start_guess", index=None, label_visibility="collapsed")
        if st.button("Check run start", key=f"{key}_start_check", disabled=guess is None):
            st.session_state[start_key] = True
            st.session_state[f"{key}_start_correct"] = guess == f"between bit {boundaries['start']} and bit {boundaries['start'] + 1}"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_start_correct"):
        st.success(f"Correct - the run starts between bit {boundaries['start']} and bit {boundaries['start'] + 1} (0 then 1).")
    else:
        st.warning(f"Not quite - the run actually starts between bit {boundaries['start']} and bit {boundaries['start'] + 1} (0 then 1).")

    end_key = f"{key}_end_answered"
    if not st.session_state.get(end_key):
        st.markdown("**At which boundary does that same run of 1-bits END** (a 1 immediately followed by a 0)?")
        guess = st.radio("Run ends...", boundary_options, key=f"{key}_end_guess", index=None, label_visibility="collapsed")
        if st.button("Check run end", key=f"{key}_end_check", disabled=guess is None):
            st.session_state[end_key] = True
            st.session_state[f"{key}_end_correct"] = guess == f"between bit {boundaries['end']} and bit {boundaries['end'] + 1}"
            st.rerun()
        return

    if st.session_state.get(f"{key}_end_correct"):
        st.success(f"Correct - the run ends between bit {boundaries['end']} and bit {boundaries['end'] + 1} (1 then 0).")
    else:
        st.warning(f"Not quite - the run actually ends between bit {boundaries['end']} and bit {boundaries['end'] + 1} (1 then 0).")

    guidance_panel.render_explanation(
        f"You just found it yourself: a run of 1s STARTS where a 0 is immediately followed by a 1 (bit {boundaries['start']}"
        f"->bit {boundaries['start'] + 1} here), and ENDS where a 1 is immediately followed by a 0 (bit {boundaries['end']}"
        f"->bit {boundaries['end'] + 1} here). In Q0/Q-1 terms (Q0 = the bit being examined now, Q-1 = the one examined "
        "just before it), a run STARTING is exactly the pair (Q0=1, Q-1=0) = \"10\", and a run ENDING is exactly "
        "(Q0=0, Q-1=1) = \"01\" - the same two boundaries you just marked, now written as the formal rule."
    )


# --- bit_explorer --------------------------------------------------------


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault(f"{_NAMESPACE}_state", {})
    return all_instances.setdefault(instance_id, {"step": 0})


_ACTION_LABELS = {"add M": "ADD M", "subtract M": "SUBTRACT M", "no operation": "NO OPERATION"}


def _render_bit_explorer(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", -6)
    multiplier = config.get("multiplier", 5)
    width = config.get("width", 8)
    predict = config.get("predict", True)
    key = f"{_NAMESPACE}_{instance_id}"
    state = _state(instance_id)

    trace = simulate_booth(multiplicand, multiplier, width=width)
    total_steps = len(trace["states"])
    step = min(state["step"], total_steps - 1)
    current = trace["states"][step]

    st.markdown(f"#### 🔁 Booth: {multiplicand} × {multiplier} (signed, {width}-bit operands)")
    guidance_panel.render_task_intro(
        f"Iteration {step + 1} of {total_steps}. Q0Q-1 = {current['q0']}{current['q_minus_1']}.",
        why="Long runs of the same multiplier bit cause many repeated, similar additions - Booth recoding looks at TRANSITIONS between bits instead.",
    )
    st.code(f"Q0 = {current['q0']}   Q-1 = {current['q_minus_1']}", language=None)

    if predict and not state.get(f"revealed_{step}"):
        st.markdown("**Predict:** given Q0Q-1 above, which action occurs?")
        guess = st.radio("Your prediction", ["ADD M", "SUBTRACT M", "NO OPERATION"], key=f"{key}_guess_{step}", index=None, label_visibility="collapsed")
        if st.button("Reveal", key=f"{key}_reveal_{step}", disabled=guess is None):
            state[f"revealed_{step}"] = True
            state[f"guess_{step}"] = guess
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return
    else:
        if predict:
            actual = _ACTION_LABELS[current["action"]]
            if state.get(f"guess_{step}") == actual:
                st.success(f"Correct - Q0Q-1={current['q0']}{current['q_minus_1']} -> {actual}.")
            else:
                st.warning(f"Not quite - Q0Q-1={current['q0']}{current['q_minus_1']} actually means: {actual}.")
        st.markdown(f"**{current['description']}**")
        col1, col2 = st.columns(2)
        with col1:
            st.code(f"A before shift:  {current['a_before_bits']}", language=None)
        with col2:
            st.code(f"A after shift:   {current['a_after_shift_bits']}\nQ after shift:   {current['q_after_shift_bits']}\nnext Q-1:        {current['next_q_minus_1']}", language=None)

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
            st.success(
                f"Final product bits = {trace['result']['product_bits']} = **{trace['result']['product']}** "
                f"({'verified' if trace['verified'] else 'MISMATCH'} against {multiplicand} x {multiplier} = {trace['reference_result']})"
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


# --- debug ---------------------------------------------------------------


def _faulty_booth_trace(multiplicand: int, multiplier: int, width: int, fault: str) -> list[dict[str, Any]]:
    """Deliberately broken Booth traces - four independent fault classes,
    kept entirely separate from simulate_booth (which always stays
    correct)."""
    n = width
    m = to_unsigned(multiplicand, n)
    a = 0
    q = to_unsigned(multiplier, n)
    q_minus_1 = 1 if fault == "bad_q_minus_1_init" else 0  # BUG: should always start at 0
    iterations = n + 1 if fault == "wrong_iteration_count" else n  # BUG: one extra iteration
    states = []
    for i in range(iterations):
        q0 = q & 1
        pair = (q0, q_minus_1)
        if fault == "reversed_actions":
            # BUG: add/subtract swapped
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
        if fault == "logical_shift":
            new_q = to_unsigned((q >> 1) | ((a & 1) << (n - 1)), n)
            new_a = a >> 1  # BUG: logical shift, no sign extension
        else:
            new_q = to_unsigned((q >> 1) | ((a & 1) << (n - 1)), n)
            new_a = to_unsigned(to_signed(a, n) >> 1, n)
        states.append({"iteration": i + 1, "a_after": new_a, "a_after_bits": bits(new_a, n), "q_after_bits": bits(new_q, n)})
        a, q, q_minus_1 = new_a, new_q, new_q_minus_1
    return states


_FAULT_LABELS = {
    "bad_q_minus_1_init": "Q-1 was initialized to 1 instead of 0",
    "logical_shift": "The accumulator is shifted logically instead of arithmetically, losing the sign",
    "reversed_actions": "The add-M and subtract-M actions are swapped for Q0Q-1 = 01 and 10",
    "wrong_iteration_count": "The algorithm ran one iteration too many",
}


def _render_debug(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", -6)
    multiplier = config.get("multiplier", 5)
    width = config.get("width", 8)
    fault = config.get("fault", "logical_shift")
    key = f"{_NAMESPACE}_{instance_id}_debug"

    correct = simulate_booth(multiplicand, multiplier, width=width)["states"]
    faulty = _faulty_booth_trace(multiplicand, multiplier, width, fault)

    st.markdown("#### 🩺 Diagnose a Broken Booth Multiplier")
    guidance_panel.render_task_intro(
        f"A colleague's Booth multiplier computed {multiplicand} x {multiplier}. Compare its trace against what Booth's "
        "algorithm should do, and find the first iteration that diverges.",
        why="The same evidence-first diagnostic skill from Arc 6's pipeline debugging and Arc 7's cache debugging, applied here.",
    )
    st.markdown("**The colleague's trace (A, Q after each iteration):**")
    for s in faulty:
        st.code(f"Iteration {s['iteration']}: A={s['a_after_bits']} ({s.get('a_after')})  Q={s['q_after_bits']}", language=None)

    min_len = min(len(correct), len(faulty))
    first_divergence = next((i for i in range(min_len) if correct[i]["a_after_shift_bits"] != faulty[i]["a_after_bits"] or correct[i]["q_after_shift_bits"] != faulty[i]["q_after_bits"]), min_len - 1 if len(correct) != len(faulty) else None)
    if first_divergence is None and len(correct) != len(faulty):
        first_divergence = min_len

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        options = [f"Iteration {i + 1}" for i in range(len(faulty))] + (["It never diverges - the trace is correct"] if first_divergence is None else [])
        choice = st.radio("Which iteration is the FIRST one where this trace diverges from a correct Booth trace?", options, key=f"{key}_choice", index=None)
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            chosen_ok = (choice.startswith(f"Iteration {(first_divergence or 0) + 1}"))
            st.session_state[f"{key}_correct"] = chosen_ok
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_correct"):
        st.success("Correct diagnosis.")
    else:
        st.warning("Not quite.")
    st.info(f"**The actual fault:** {_FAULT_LABELS.get(fault, fault)}.")
    correct_product = simulate_booth(multiplicand, multiplier, width=width)
    st.markdown(f"**After repair, the verified correct product:** {correct_product['result']['product_bits']} = {correct_product['result']['product']}")
