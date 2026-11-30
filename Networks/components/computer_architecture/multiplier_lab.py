"""Multiplier Lab: the Arc 8 engine for Experiences 8.1 ("The Machine Can
Add - So Why Can't It Multiply?") and 8.2 ("Build a Binary Multiplier").

    bit_explorer   - step through unsigned shift-and-add one multiplier
                     bit at a time; when `predict=true`, the learner must
                     commit a predicted add/skip BEFORE the real model
                     reveals it - the same predict-before-reveal pattern
                     every prior arc's capstones already use.
    product_width  - the deliberately small (default 4-bit) worked
                     example showing a full 2n-bit product does not
                     always fit in an n-bit destination register -
                     Arc 1's own overflow/truncation vocabulary, reused
                     verbatim, never redefined.
    debug          - a genuinely faulty shift-and-add trace (one of four
                     independent, real fault classes) the learner must
                     find the FIRST wrong state in, before being told
                     what's wrong.

Every number shown - correct or faulty - is derived from
computer_arithmetic_model.simulate_shift_add, never hardcoded or
re-derived independently here.

    Arc 8 experiences 8.1, 8.2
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
    simulate_shift_add, to_unsigned, to_signed, bits, mask,
)

_NAMESPACE = "multiplierlab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "bit_explorer")
    renderer = {
        "bit_explorer": _render_bit_explorer,
        "product_width": _render_product_width,
        "debug": _render_debug,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown multiplier_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- bit_explorer ----------------------------------------------------------


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault(f"{_NAMESPACE}_state", {})
    return all_instances.setdefault(instance_id, {"step": 0, "prediction": None, "revealed": False})


def _render_bit_explorer(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", 3)
    multiplier = config.get("multiplier", 5)
    width = config.get("width", 8)
    predict = config.get("predict", True)
    key = f"{_NAMESPACE}_{instance_id}"
    state = _state(instance_id)

    trace = simulate_shift_add(multiplicand, multiplier, width=width)
    n = width
    total_steps = len(trace["states"])
    step = min(state["step"], total_steps - 1)

    st.markdown(f"#### 🔢 {multiplicand} × {multiplier} (unsigned, {n}-bit operands)")
    guidance_panel.render_task_intro(
        f"Step through the multiplier's bits one at a time, low bit first. Iteration {step + 1} of {total_steps}.",
        why="A binary multiplier tells us which SHIFTED COPIES of the multiplicand must be added - nothing more mysterious than that.",
    )

    current = trace["states"][step]
    st.markdown(f"**Iteration {current['iteration']} of {total_steps}**")
    col1, col2 = st.columns(2)
    with col1:
        st.code(f"Multiplier bit inspected: {current['multiplier_bit']}", language=None)
        st.code(f"Shifted multiplicand:     {current['multiplicand_shifted_bits']}  ({current['multiplicand_shifted']})", language=None)
    with col2:
        st.code(f"Accumulator before:  {current['accumulator_before_bits']}  ({current['accumulator_before']})", language=None)

    predicted_this_step = f"{key}_predicted_{step}"
    if predict and not state.get(f"revealed_{step}"):
        st.markdown("**Predict:** does this step ADD the shifted multiplicand, or SKIP it?")
        guess = st.radio("Your prediction", ["ADD", "SKIP"], key=f"{key}_guess_{step}", index=None, label_visibility="collapsed")
        if st.button("Reveal", key=f"{key}_reveal_{step}", disabled=guess is None):
            state[f"revealed_{step}"] = True
            state[f"guess_{step}"] = guess
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return
    else:
        if predict:
            guess = state.get(f"guess_{step}")
            actual = "ADD" if current["added"] else "SKIP"
            if guess == actual:
                st.success(f"Correct - the multiplier bit was {current['multiplier_bit']}, so the machine does: **{actual}**.")
            else:
                st.warning(f"Not quite - the multiplier bit was {current['multiplier_bit']}, so the machine actually does: **{actual}**.")
        st.markdown(f"**{current['description']}**")
        st.code(f"Accumulator after:   {current['accumulator_after_bits']}  ({current['accumulator_after']})", language=None)

    nav1, nav2 = st.columns(2)
    with nav1:
        if step > 0 and st.button("← Previous bit", key=f"{key}_prev"):
            state["step"] = step - 1
            st.rerun()
    with nav2:
        if step < total_steps - 1:
            if st.button("Next bit →", key=f"{key}_next", type="primary"):
                state["step"] = step + 1
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
        else:
            st.success(
                f"Final product = {trace['result']['product_bits']} = **{trace['result']['product']}** "
                f"({'verified against ' + str(multiplicand) + ' x ' + str(multiplier) if trace['verified'] else 'MISMATCH'})"
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


# --- product_width -----------------------------------------------------


def _render_product_width(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 4)
    multiplicand = config.get("multiplicand", (1 << width) - 1)
    multiplier = config.get("multiplier", (1 << width) - 1)
    key = f"{_NAMESPACE}_{instance_id}"

    trace = simulate_shift_add(multiplicand, multiplier, width=width)
    full_product = trace["result"]["product"]
    full_bits = trace["result"]["product_bits"]
    truncated = to_unsigned(full_product, width)

    st.markdown(f"#### 📏 How Many Bits Does a Product Actually Need?")
    guidance_panel.render_task_intro(
        f"Two {width}-bit numbers, both all 1s: {bits(multiplicand, width)} × {bits(multiplier, width)}.",
        why="Arc 1 already taught fixed-width truncation for addition - the same idea applies to multiplication, at a much larger scale.",
    )

    answered_key = f"{key}_pw_answered"
    if not st.session_state.get(answered_key):
        st.markdown(f"**Predict:** can a {width}-bit destination register always hold the full result of multiplying two {width}-bit numbers?")
        guess = st.radio("Your prediction", [f"Yes, {width} bits is always enough", f"No, it can need more than {width} bits"], key=f"{key}_pw_guess", index=None, label_visibility="collapsed")
        if st.button("Check", key=f"{key}_pw_check", disabled=guess is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_pw_correct"] = guess is not None and guess.startswith("No")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_pw_correct"):
        st.success(f"Correct - the mathematical result needs up to {2 * width} bits.")
    else:
        st.warning(f"Not quite - the mathematical result needs up to {2 * width} bits, not just {width}.")

    st.markdown("**The full, mathematically exact result:**")
    st.code(f"{bits(multiplicand, width)} x {bits(multiplier, width)} = {full_bits}  ({full_product})   <- needs {2 * width} bits", language=None)
    st.markdown(f"**If the destination is only {width} bits wide (the low {width} bits are kept, the rest discarded):**")
    st.code(f"truncated result = {bits(truncated, width)}  ({truncated})", language=None)
    if truncated != full_product:
        st.error(
            f"The full-width answer ({full_product}) and the truncated {width}-bit answer ({truncated}) are DIFFERENT numbers - "
            "exactly the fixed-width truncation Arc 1 already taught for addition, now happening to a multiplication result."
        )
    guidance_panel.render_explanation(
        "The mathematical result, the full machine result, and a truncated fixed-width result are three genuinely "
        "different things - a real multiplier either provides a full 2n-bit destination (two registers) or accepts "
        "that a single n-bit destination can silently lose information, exactly like unsigned addition overflow."
    )


# --- debug ---------------------------------------------------------------


def _faulty_trace(multiplicand: int, multiplier: int, width: int, fault: str) -> list[dict[str, Any]]:
    """A deliberately broken shift-and-add trace - one of four independent
    fault classes. Kept entirely separate from simulate_shift_add (which
    always stays correct), exactly like Arc 7's _faulty_* functions."""
    n = width
    m_reg = to_unsigned(multiplicand, 2 * n)
    q_reg = multiplier
    acc = 0 if fault != "bad_init" else 1  # bad_init: accumulator doesn't start at zero
    states = []
    for i in range(n):
        current_bit = q_reg & 1
        if fault == "spurious_addition":
            added = True  # BUG: always adds, regardless of the bit
        elif fault == "skipped_addition":
            added = False  # BUG: never adds, regardless of the bit
        else:
            added = current_bit == 1
        acc_before = acc
        if added:
            acc = to_unsigned(acc + m_reg, 2 * n)
        states.append({
            "iteration": i + 1, "multiplier_bit": current_bit, "added": added,
            "accumulator_before": acc_before, "accumulator_after": acc,
            "accumulator_after_bits": bits(acc, 2 * n),
        })
        shift_amount = 2 if fault == "wrong_shift" else 1  # BUG: shifts by 2 instead of 1
        m_reg = to_unsigned(m_reg << shift_amount, 2 * n)
        q_reg = q_reg >> 1
    return states


_FAULT_LABELS = {
    "skipped_addition": "The machine never adds, even when the multiplier bit is 1",
    "spurious_addition": "The machine always adds, even when the multiplier bit is 0",
    "wrong_shift": "The multiplicand is being shifted by 2 bits per iteration instead of 1",
    "bad_init": "The accumulator did not start at zero",
}


def _render_debug(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", 3)
    multiplier = config.get("multiplier", 5)
    width = config.get("width", 8)
    fault = config.get("fault", "skipped_addition")
    key = f"{_NAMESPACE}_{instance_id}_debug"

    correct = simulate_shift_add(multiplicand, multiplier, width=width)["states"]
    faulty = _faulty_trace(multiplicand, multiplier, width, fault)
    first_divergence = next((i for i in range(len(correct)) if correct[i]["accumulator_after"] != faulty[i]["accumulator_after"]), None)

    st.markdown("#### 🩺 Diagnose a Broken Multiplier")
    guidance_panel.render_task_intro(
        f"A colleague's multiplier computed {multiplicand} x {multiplier}. Here is its full trace - compare it against what you know "
        "shift-and-add should do, and find the FIRST iteration where it goes wrong.",
        why="Every mechanism this experience just built (bit inspection, conditional add, shift) can be implemented incorrectly - "
        "spotting the symptom is the transferable skill, the same one Arc 6 and Arc 7 already built.",
    )

    st.markdown("**The colleague's trace:**")
    for s in faulty:
        st.code(f"Iteration {s['iteration']}: bit={s['multiplier_bit']}, "
                f"{'ADD' if s['added'] else 'skip'} -> accumulator = {s['accumulator_after_bits']} ({s['accumulator_after']})", language=None)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        options = [f"Iteration {i + 1}" for i in range(len(correct))]
        choice = st.radio("Which iteration is the FIRST one where this trace diverges from a correct shift-and-add trace?", options, key=f"{key}_choice", index=None)
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            chosen_iter = int(choice.split()[1])
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = (chosen_iter - 1) == first_divergence
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    if st.session_state.get(f"{key}_correct"):
        st.success(f"Correct - iteration {first_divergence + 1} is the first real divergence.")
    else:
        st.warning(f"Not quite - iteration {first_divergence + 1} is actually the first real divergence.")
    st.info(f"**The actual fault:** {_FAULT_LABELS.get(fault, fault)}.")
    st.markdown("**Verification - the correct trace from here on:**")
    for s in correct:
        st.code(f"Iteration {s['iteration']}: bit={s['multiplier_bit']}, "
                f"{'ADD' if s['added'] else 'skip'} -> accumulator = {s['accumulator_after_bits']} ({s['accumulator_after']})", language=None)
