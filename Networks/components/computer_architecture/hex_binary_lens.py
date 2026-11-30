"""Hex <-> Binary Lens: a byte's bits, grouped visually in fours, with a
live two-way link to its hex digits and decimal value.

    Arc 1 Experience 2 / Sandbox
          v
    components.computer_architecture.bits_model - pure conversion
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import nibble_groups, to_binary, to_hex


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    key = f"hexlens_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the bits in groups of four, or type a hex digit directly - watch the other representation follow.",
            why="Hexadecimal isn't a different alphabet from binary - it's binary, read four bits at a time.",
        )
    st.session_state[key] = True

    st.markdown("#### 🔍 Hex ↔ Binary Lens")

    current = st.session_state.get(f"{key}_bits", "10101101")

    st.markdown("**Bits, grouped in fours - each group of 4 becomes exactly one hex digit:**")
    groups = nibble_groups(current)
    total_bit_width = len(current)
    outer_cols = st.columns(len(groups), gap="medium")
    new_groups = []
    touch = interaction_tracking.make_touch_callback(f"{key}_bits")
    for gi, (outer_col, group) in enumerate(zip(outer_cols, groups)):
        with outer_col:
            bit_cols = st.columns(4)
            bits = []
            for bi, (bit_col, b) in enumerate(zip(bit_cols, group)):
                overall_index = gi * 4 + bi
                with bit_col:
                    on = st.checkbox(f"b{total_bit_width - 1 - overall_index}", value=b == "1", key=f"{key}_g{gi}_b{bi}", on_change=touch)
                    bits.append("1" if on else "0")
            group_str = "".join(bits)
            new_groups.append(group_str)
            st.markdown(f"<div style='text-align:center; font-size:1.1em;'><code>{group_str}</code> → <b>{to_hex(group_str)}</b></div>", unsafe_allow_html=True)

    bits = "".join(new_groups)
    st.session_state[f"{key}_bits"] = bits
    hex_value = to_hex(bits)

    st.markdown("**Or type the hex digits directly:**")
    # Keying the widget on the current bit pattern forces a fresh widget
    # (and therefore a fresh displayed value) whenever the checkboxes
    # above change the bits - otherwise Streamlit would keep showing
    # whatever this field last displayed, even after the bits moved on.
    typed = st.text_input("Hex value", value=hex_value, max_chars=len(groups), key=f"{key}_hextype_{bits}")
    if typed.strip() and typed.strip().upper() != hex_value:
        try:
            n = int(typed.strip(), 16)
            if 0 <= n < 2 ** len(bits):
                bits = to_binary(n, len(bits))
                st.session_state[f"{key}_bits"] = bits
                hex_value = to_hex(bits)
                st.session_state[f"{key}_bits__touched"] = True
                st.rerun()
        except ValueError:
            st.warning("Not a valid hex digit for this width.")

    st.divider()
    col1, col2, col3 = st.columns(3)
    col1.metric("Binary", bits)
    col2.metric("Hexadecimal", f"{hex_value}₁₆")
    col3.metric("Decimal", int(bits, 2))

    st.caption(f"Each group of 4 bits (16 possibilities, 0000–1111) maps to exactly one hex digit (0–9, A–F) - grouped from the right, exactly like this byte's four groups above.")

    # Toggling a bit checkbox or successfully typing a hex digit that
    # actually changes the pattern is the required interaction here -
    # the starting 10101101 pattern rendering is not.
    if interaction_tracking.was_touched(f"{key}_bits"):
        interaction_tracking.mark_interacted(instance_id, "hexlens")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "hexlens")
