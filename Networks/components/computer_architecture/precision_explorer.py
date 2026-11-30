"""Floating-Point Precision Explorer: an intended decimal value beside its
actual encoded/decoded value, with the real (never fabricated) numerical
error shown.

    Arc 1 Experience 10 / Sandbox
          v
    components.computer_architecture.bits_model - real IEEE 754 round-trip
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import ieee754_decode, ieee754_encode, ieee754_hex_to_bits


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    key = f"precision_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Enter a decimal value, encode it, then decode it right back - and see whether you get exactly what you started with.",
            why="Some values round-trip perfectly. Others don't - and the difference is never fabricated, it's the real consequence of a finite 23-bit fraction field.",
        )
    st.session_state[key] = True

    st.markdown("#### 🎯 Floating-Point Precision Explorer")
    default_value = float(config.get("value", 0.1))
    value = st.number_input(
        "Intended decimal value", value=default_value, format="%.10f", key=f"{key}_val",
        on_change=interaction_tracking.make_touch_callback(f"{key}_val"),
    )

    enc = ieee754_encode(value)
    bits = enc["full_bits"]
    dec = ieee754_decode(bits)
    stored = dec["value"]
    error = stored - value

    # Both columns use the same fixed decimal precision (12 places) so
    # the two numbers align visually and are easy to compare digit by
    # digit - 12 places is enough to reveal single-precision's rounding
    # (roughly 7 decimal digits of real precision) without the unwieldy
    # 17-digit strings a full round-trip repr would produce.
    col1, col2, col3 = st.columns(3)
    col1.metric("Intended", f"{value:.12f}")
    col2.metric("Stored (decoded)", f"{stored:.12f}")
    col3.metric("Error", f"{error:.2e}")

    if abs(error) < 1e-12:
        st.success("This value happens to encode exactly - its binary expansion terminates within 23 fraction bits.")
    else:
        st.warning(
            f"The stored value is only an approximation of {value} - its binary expansion doesn't "
            "terminate within 23 fraction bits, so it was rounded, and that rounding is the entire "
            "source of this error."
        )

    if config.get("show_equality_demo", False):
        st.divider()
        st.markdown("**A real, common consequence:**")
        st.code("0.1 + 0.2 != 0.3   # True — both sides are stored approximately, and the tiny errors don't cancel", language="python")
        a_enc = ieee754_encode(0.1 + 0.2)
        b_enc = ieee754_encode(0.3)
        st.caption(f"0.1 + 0.2 encodes to {a_enc['hex']}; 0.3 encodes to {b_enc['hex']} — genuinely different bit patterns, not a display quirk.")

    # Changing the intended value away from its starting default is the
    # required interaction - the tool computing and displaying a result
    # for the pre-filled default value is not, by itself, evidence the
    # learner tried anything.
    if interaction_tracking.was_touched(f"{key}_val"):
        interaction_tracking.mark_interacted(instance_id, "precision")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "precision")
