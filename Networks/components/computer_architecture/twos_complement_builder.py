"""Two's-Complement Builder: negate / reverse / sign-extension modes, every
intermediate state shown - never a single collapsed answer.

    Arc 1 Experiences 4-5 / Sandbox
          v
    components.computer_architecture.bits_model - pure conversion
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import (
    sign_extend, sign_magnitude_encode, sign_magnitude_naive_add, to_binary,
    twos_complement_add, twos_complement_of_positive, twos_complement_to_signed_int,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "negate")
    renderer = {
        "sign_magnitude_failure": _render_sign_magnitude_failure,
        "negate": _render_negate,
        "reverse": _render_reverse,
        "addition": _render_addition,
        "sign_extension": _render_sign_extension,
        "asymmetry": _render_asymmetry,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown twos_complement_builder mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "tcbuild")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "tcbuild")


def _render_sign_magnitude_failure(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚠️ Building Negative Numbers, First Attempt")
    key = f"tcbuild_{instance_id}_sm"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Build +5 and -5 using one bit reserved for sign and the rest for magnitude - then add them using ordinary addition and see what happens.",
            why="The most obvious idea for negative numbers has a real, hardware-breaking flaw - it's worth hitting personally before seeing the fix.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    magnitude = config.get("magnitude", 5)
    pos_bits = sign_magnitude_encode(magnitude, width)
    neg_bits = sign_magnitude_encode(-magnitude, width)

    st.markdown(f"**Sign-magnitude, {width}-bit (1 sign bit + {width - 1} magnitude bits):**")
    col1, col2 = st.columns(2)
    col1.metric(f"+{magnitude}", pos_bits)
    col2.metric(f"-{magnitude}", neg_bits)
    st.caption("The leading bit is 0 for positive, 1 for negative - everything else is the plain magnitude.")

    if st.button(f"Add +{magnitude} and -{magnitude} using ordinary binary addition", key=f"{key}_add"):
        st.session_state[f"{key}_added"] = True

    if st.session_state.get(f"{key}_added"):
        # Clicking the button above IS the required interaction for this
        # stage - only mark once that real action has actually happened.
        _mark(instance_id)

        result = sign_magnitude_naive_add(pos_bits, neg_bits)
        st.code(
            f"  {pos_bits}   (+{magnitude})\n"
            f"+ {neg_bits}   (-{magnitude})\n"
            f"-{'-' * (width + 2)}\n"
            f"  {result}   <- ordinary addition, no special case",
            language=None,
        )
        if result == "0" * width:
            st.success("That happened to work out.")
        else:
            st.error(
                f"That should be zero. Instead, ordinary addition on these two patterns gives "
                f"`{result}` = {int(result, 2)} read as a plain unsigned number - not zero at all. "
                f"Sign-magnitude's sign bit isn't just another bit to ordinary addition hardware; it has "
                f"to be specially checked and handled, which is exactly the problem."
            )
        st.markdown("**A second problem, with no addition required:**")
        zero_pos = sign_magnitude_encode(0, width)
        zero_neg = "1" + "0" * (width - 1)  # sign bit forced to 1 - Python's -0 == 0, so this must be built explicitly
        st.code(f"+0: {zero_pos}\n-0: {zero_neg}", language=None)
        st.warning(
            "Two different bit patterns both claim to mean \"zero.\" A representation with two zeros "
            "is already a structural problem, before arithmetic even enters the picture."
        )


def _render_asymmetry(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧨 The Range Isn't Symmetric")
    key = f"tcbuild_{instance_id}_asym"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try to negate the smallest representable value using the exact same invert-and-add-one process.",
            why="Every value so far had a well-behaved positive/negative pair - this one exposes a genuine edge case in the scheme.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    most_negative = "1" + "0" * (width - 1)
    inverted = "0" + "1" * (width - 1)
    incremented = to_binary((int(inverted, 2) + 1) & ((1 << width) - 1), width)

    st.markdown(f"**Start: the smallest {width}-bit value, {twos_complement_to_signed_int(most_negative)}:**")
    st.code(most_negative, language=None)

    if st.button("Try to negate it", key=f"{key}_go"):
        st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking "Try to negate it" is the required interaction.
        _mark(instance_id)

        st.code(f"Invert: {inverted}\nAdd 1: {incremented}", language=None)
        if incremented == most_negative:
            st.error(
                f"The result is `{incremented}` - the exact same pattern we started with. "
                f"{twos_complement_to_signed_int(most_negative)} has no positive counterpart in "
                f"{width}-bit two's complement; attempting to negate it silently produces itself again."
            )
        guidance_panel.render_explanation(
            f"This is why the range is asymmetric: -2^{width-1} to 2^{width-1}-1 has one more negative "
            "value than positive values. There is exactly one value in every two's-complement width "
            "that this happens to."
        )


def _render_negate(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 Two's-Complement Builder — Negate")
    key = f"tcbuild_{instance_id}_neg"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through turning a positive value into its two's-complement negative, one operation at a time.",
            why="Every step must be visible - this is a real, reproducible process, not a rule to memorize.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    value = st.number_input("Positive value to negate", min_value=0, max_value=(1 << (width - 1)) - 1, value=config.get("value", 5), key=f"{key}_val")
    result = twos_complement_of_positive(int(value), width)

    # If the learner changes the value mid-walkthrough, restart the
    # step-by-step reveal for the new value rather than silently showing
    # a stale step count against different numbers.
    if st.session_state.get(f"{key}_step_for") != value:
        st.session_state[f"{key}_step"] = 0
        st.session_state[f"{key}_step_for"] = value

    step = st.session_state.get(f"{key}_step", 0)

    # Advancing past step 0 only ever happens via a real "Next step"
    # click below - that is this stage's required interaction, not the
    # component simply having rendered with step=0.
    if step > 0:
        _mark(instance_id)

    labels = ["Original", "Invert every bit", "Add 1"]
    bits_at_step = [result["original"], result["inverted"], result["result"]]
    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next step", key=f"{key}_next", disabled=step >= 2):
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with col2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    for i in range(step + 1):
        st.code(f"{labels[i]}: {bits_at_step[i]}", language=None)

    if step >= 2:
        st.success(f"**Result: {result['result']} = {twos_complement_to_signed_int(result['result'])}**")
        guidance_panel.render_next_step("Run this exact process again, starting from the negative result, and see what you get back.")


def _render_reverse(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 Two's-Complement Builder — Reverse")
    key = f"tcbuild_{instance_id}_rev"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Apply invert-then-add-one to a negative pattern and confirm you get the original positive value back.",
            why="If the process isn't reversible, it isn't a trustworthy representation - this confirms it is.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    start_value = config.get("value", 5)
    negative_bits = twos_complement_of_positive(start_value, width)["result"]
    st.markdown(f"**Start: {negative_bits}** (this is −{start_value} in {width}-bit two's complement)")

    inverted = "".join("1" if b == "0" else "0" for b in negative_bits)
    incremented = to_binary((int(inverted, 2) + 1) & ((1 << width) - 1), width)

    step = st.session_state.get(f"{key}_step", 0)

    # Same rule as the "negate" mode: advancing past step 0 via a real
    # click is the required interaction.
    if step > 0:
        _mark(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next step", key=f"{key}_next", disabled=step >= 2):
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with col2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    if step >= 1:
        st.code(f"Invert: {inverted}", language=None)
    if step >= 2:
        st.code(f"Add 1: {incremented}", language=None)
        st.success(f"**Result: {incremented} = {int(incremented, 2)} — exactly +{start_value} again, confirming the process is reversible.**")


def _render_addition(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ➕ Two's-Complement Addition")
    key = f"tcbuild_{instance_id}_add"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Run these two two's-complement patterns through ordinary binary addition - no special case for the negative one.",
            why="This is the entire payoff of two's complement: the same addition hardware works for every sign combination.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    a_val = config.get("a", 5)
    b_val = config.get("b", -3)
    a_bits = to_binary(a_val, width) if a_val >= 0 else twos_complement_of_positive(-a_val, width)["result"]
    b_bits = to_binary(b_val, width) if b_val >= 0 else twos_complement_of_positive(-b_val, width)["result"]

    st.markdown(f"**{a_val} + ({b_val})**")
    st.code(f"  {a_bits}   ({a_val})\n+ {b_bits}   ({b_val})", language=None)

    if st.button("Run the addition", key=f"{key}_run"):
        st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking "Run the addition" is the required interaction - the
        # two starting patterns rendering on their own is not.
        _mark(instance_id)

        add = twos_complement_add(a_bits, b_bits)
        st.code(
            f"-{'-' * (width + 2)}\n"
            f"  {add['raw_sum_bits']}   (carry-out kept separate, not the overflow test)\n\n"
            f"Discard the carry bit -> {add['result_bits']} = {add['result_value']}",
            language=None,
        )
        st.success(f"Ordinary addition, no special case, correctly gives {a_val} + ({b_val}) = {add['result_value']}.")


def _render_sign_extension(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ↔️ Sign Extension")
    key = f"tcbuild_{instance_id}_ext"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Widen this value into a 16-bit field two ways - once correctly (sign-extended), once incorrectly (zero-filled) - and compare.",
            why="A register or field is often wider than the value you're placing into it - widening it has to preserve both the magnitude and the sign.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    new_width = config.get("new_width", 16)
    value = config.get("value", -5)
    bits = to_binary(value, width) if value >= 0 else twos_complement_of_positive(-value, width)["result"]

    st.markdown(f"**Starting pattern ({width}-bit):** `{bits}` = {twos_complement_to_signed_int(bits)}")

    if st.button(f"Widen it to {new_width} bits, both ways", key=f"{key}_go"):
        st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking the widen button is the required interaction here.
        _mark(instance_id)

        correct = sign_extend(bits, new_width)
        zero_filled = "0" * (new_width - len(bits)) + bits

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Sign-extended (correct):**")
            st.code(correct, language=None)
            st.success(f"= {twos_complement_to_signed_int(correct)} — value preserved")
        with col2:
            st.markdown("**Zero-filled (incorrect):**")
            st.code(zero_filled, language=None)
            st.error(f"= {twos_complement_to_signed_int(zero_filled)} — sign flipped, value corrupted")
        guidance_panel.render_explanation(
            "Filling with zeros makes the new leading bit 0, which two's complement always reads as "
            "non-negative — a negative value silently becomes positive. Replicating the existing sign "
            "bit instead keeps every new position consistent with the value's actual sign."
        )
