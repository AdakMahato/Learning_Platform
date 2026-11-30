"""Overflow Explorer: two signed operands, their real sum, a number line
showing where the true result would fall versus where the fixed-width
result actually landed, and the real sign-bit overflow test - deliberately
independent of carry-out (and, since carry-out is the misconception most
worth showing rather than just asserting, displayed live right alongside
the overflow verdict on every run).

    Arc 1 Experience 6 / Sandbox
          v
    components.computer_architecture.bits_model - pure arithmetic
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import (
    signed_overflow, signed_range, to_binary, truncate, twos_complement_of_positive,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "overflow")
    renderer = {"overflow": _render_overflow, "truncation": _render_truncation}.get(mode)
    if renderer is None:
        st.error(f"Unknown overflow_explorer mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "overflow")


def _bits_for(value: int, width: int) -> str:
    return to_binary(value, width) if value >= 0 else twos_complement_of_positive(-value, width)["result"]


def _render_overflow(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 💥 Overflow Explorer")
    key = f"overflow_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict the sign of the sum before running the addition - then compare.",
            why="Overflow means the true mathematical result didn't fit the field, not that the addition itself was performed wrong.",
        )
    st.session_state[key] = True

    width = config.get("width", 8)
    low, high = signed_range(width)
    a = st.slider("Operand A", low, high, config.get("a", 100), key=f"{key}_a")
    b = st.slider("Operand B", low, high, config.get("b", 50), key=f"{key}_b")

    prediction = st.radio("Before calculating: what sign will the sum have?", ["Positive", "Negative", "Zero"], key=f"{key}_pred", index=None)

    a_bits, b_bits = _bits_for(a, width), _bits_for(b, width)
    result = signed_overflow(a_bits, b_bits)

    if st.button("Run the addition", key=f"{key}_run"):
        if prediction is None:
            st.session_state[f"{key}_no_prediction"] = True
        else:
            st.session_state[f"{key}_no_prediction"] = False
            st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_no_prediction") and not st.session_state.get(f"{key}_ran"):
        st.info("Pick Positive, Negative, or Zero above first - the point is comparing your prediction against the real result.")

    if st.session_state.get(f"{key}_ran"):
        # Clicking "Run the addition" WITH a committed prediction is the
        # required interaction - a rendered slider at its starting values
        # is not, and neither is clicking Run without predicting first.
        interaction_tracking.mark_interacted(instance_id, "overflow")

        st.code(
            f"  {a_bits}   ({a})\n"
            f"+ {b_bits}   ({b})\n"
            f"-{'-' * (width + 2)}\n"
            f"  {result['result_bits']}   (as signed {width}-bit: {result['result_value']})\n\n"
            f"True mathematical result: {result['true_mathematical_result']}",
            language=None,
        )
        actual_sign = "Positive" if result["result_value"] > 0 else ("Negative" if result["result_value"] < 0 else "Zero")
        if prediction == actual_sign and not result["overflow"]:
            st.success(f"Correct — the sum fits the {width}-bit field and its sign matches your prediction.")
        elif result["overflow"]:
            st.error(
                f"The stored result's sign ({actual_sign}) doesn't reflect the true result "
                f"({result['true_mathematical_result']}) — this is **signed overflow**: both operands "
                f"share a sign, but the result's sign flipped, because {result['true_mathematical_result']} "
                f"doesn't fit in {low}..{high}."
            )
        else:
            st.warning(f"No overflow here, but the actual sign was {actual_sign}, not {prediction}.")

        # Carry-out, shown live and explicitly alongside overflow - not
        # just asserted in prose elsewhere - so the two signals visibly
        # agreeing or disagreeing is something the learner actually sees.
        st.divider()
        st.markdown("**Carry-out, shown separately from overflow**")
        c1, c2 = st.columns(2)
        c1.metric("Carry-out", result["carry_out"])
        c2.metric("Signed overflow?", "YES" if result["overflow"] else "no")
        if result["overflow"] and result["carry_out"] == 0:
            st.caption(
                "Notice: overflow occurred here, but carry-out is 0. If carry-out were the real test, "
                "this overflow would be missed entirely - which is exactly why it isn't the test."
            )
        elif not result["overflow"] and result["carry_out"] == 1:
            st.caption(
                "Notice: a carry-out of 1 occurred here with NO overflow - a carry off the top bit is "
                "routine in unsigned arithmetic and, by itself, says nothing about signed overflow."
            )
        else:
            st.caption(
                "These two happen to agree for this specific pair of operands - try other values "
                "(e.g. two large same-sign operands) to find a case where they disagree."
            )

        # Number line: min/current-position/max always labeled explicitly,
        # rather than a bare progress bar with no visible endpoints.
        st.markdown("**Where the true result falls versus the fixed-width field:**")
        true_result = result["true_mathematical_result"]
        in_range = low <= true_result <= high
        fraction = (true_result - low) / (high - low) if in_range else (1.0 if true_result > high else 0.0)
        nl_col1, nl_col2, nl_col3 = st.columns([1, 4, 1])
        nl_col1.metric("Min", low)
        with nl_col2:
            st.progress(min(1.0, max(0.0, fraction)), text=f"True result: {true_result}")
        nl_col3.metric("Max", high)
        if not in_range:
            st.caption(
                f"{true_result} falls completely outside the {width}-bit field's range ({low} to {high}) - "
                "the stored value didn't shrink toward the edge, it wrapped back in from the other side."
            )


def _render_truncation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✂️ Truncation (Not the Same as Overflow)")
    key = f"overflow_{instance_id}_trunc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch a wide value get narrowed into a smaller field - no arithmetic involved at all.",
            why="Overflow comes from an arithmetic result not fitting. Truncation comes from deliberately storing a value into a narrower field - a different cause entirely.",
        )
    st.session_state[key] = True

    wide_bits = config.get("wide_bits", "0000000100000000")
    narrow_width = config.get("narrow_width", 8)

    st.code(f"16-bit value: {wide_bits}  ({int(wide_bits, 2)})", language=None)

    if st.button(f"Narrow it to {narrow_width} bits", key=f"{key}_go"):
        st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking "Narrow it" is the required interaction - the wide
        # value rendering on its own is not.
        interaction_tracking.mark_interacted(instance_id, "overflow")

        narrowed = truncate(wide_bits, narrow_width)
        st.code(
            f"Narrowed to {narrow_width} bits: {narrowed}  ({int(narrowed, 2)})\n\n"
            f"The high bits were simply discarded - no addition happened, nothing 'overflowed'.",
            language=None,
        )
        guidance_panel.render_explanation(
            "Overflow and truncation can produce similarly 'wrong-looking' numbers, but the test for "
            "each is different: overflow is detected from an addition's operand/result signs; "
            "truncation is detected by asking whether a value was simply stored into a field too narrow "
            "for it, with no arithmetic operation involved at all."
        )
