"""Bit Playground: the single-value bit toggler and the fixed-width range
explorer, as two modes of the same engine (per the Arc 1 design spec's own
"reusable engines, not bespoke visuals" instruction - these two ideas share
one state model: a row of bits at a chosen width).

    Arc 1 experiences / Sandbox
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
    binary_fraction_to_decimal, terminates_in_binary, to_binary, unsigned_range,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "single_value")
    renderer = {
        "single_value": _render_single_value, "range": _render_range, "fraction": _render_fraction,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown bit_playground mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "bitplay")


def _render_switch_row(bits: str, key: str) -> str:
    """A row of toggle-style checkboxes, most-significant bit first,
    returning the resulting bit string. Every checkbox shares one
    on_change callback so any single toggle - not the row's mere
    presence - is what counts as genuine interaction (see
    components.interaction_tracking)."""
    cols = st.columns(len(bits))
    new_bits = []
    touch = interaction_tracking.make_touch_callback(f"{key}_row")
    for i, col in enumerate(cols):
        with col:
            on = st.checkbox(f"b{len(bits) - 1 - i}", value=bits[i] == "1", key=f"{key}_bit{i}", label_visibility="visible", on_change=touch)
            new_bits.append("1" if on else "0")
    return "".join(new_bits)


def _render_single_value(instance_id: str, config: dict[str, Any]) -> None:
    default_width = config.get("width", 4)
    st.markdown("#### 🔘 Bit Playground")
    key = f"bitplay_{instance_id}_single"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle the switches below and watch the value they represent update live.",
            why="A bit pattern's value is nothing more than the sum of which positions are switched on.",
        )
    st.session_state[key] = True

    allow_width_change = config.get("allow_width_change", False)
    if allow_width_change:
        width = st.select_slider(
            "Number of switches", options=[3, 4, 5, 6, 8], value=default_width, key=f"{key}_width",
            on_change=interaction_tracking.make_touch_callback(f"{key}_width"),
        )
    else:
        width = default_width

    initial = st.session_state.get(f"{key}_bits", to_binary(0, width))
    if len(initial) != width:
        initial = to_binary(0, width)
    bits = _render_switch_row(initial, key)
    st.session_state[f"{key}_bits"] = bits

    value = int(bits, 2)
    st.markdown(f"**Pattern:** `{bits}`  →  **Decimal value:** `{value}`")

    if config.get("show_pattern_counter", False):
        discovered = st.session_state.setdefault(f"{key}_discovered", set())
        discovered.add(bits)
        total = 2 ** width
        st.progress(len(discovered) / total, text=f"Distinct patterns found so far: {len(discovered)} / {total}")

    # Toggling any switch (or, when offered, moving the width slider) is
    # this stage's actual required interaction - the row rendering with
    # its starting all-zero pattern is not.
    interacted = interaction_tracking.was_touched(f"{key}_row") or (
        allow_width_change and interaction_tracking.was_touched(f"{key}_width")
    )
    if interacted:
        interaction_tracking.mark_interacted(instance_id, "bitplay")


def _render_range(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📏 Fixed-Width Range Explorer")
    key = f"bitplay_{instance_id}_range"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the width and watch exactly how far this field can count.",
            why="A machine's switches are fixed in number, once built - the width itself decides the range, nothing else does.",
        )
    st.session_state[key] = True

    width_options = config.get("width_options", [4, 8, 16, 32])
    width = st.select_slider(
        "Width (number of bits)", options=width_options, value=config.get("width", 4), key=f"{key}_width",
        on_change=interaction_tracking.make_touch_callback(f"{key}_width"),
    )
    low, high = unsigned_range(width)
    st.code(f"Range = 0 to 2^{width} - 1\n      = 0 to {high:,}", language=None)

    col1, col2 = st.columns(2)
    col1.metric("Minimum pattern", to_binary(low, min(width, 16)) + ("..." if width > 16 else ""))
    col2.metric("Maximum pattern", to_binary(high, min(width, 16)) + ("..." if width > 16 else ""))
    st.caption(f"Every one of the {high + 1:,} values from 0 to {high:,} is representable at width {width} - nothing more, nothing less.")

    # Moving the width slider away from its starting value is the actual
    # required interaction here - the slider simply existing, at its
    # initial width, proves nothing about whether the learner explored it.
    if interaction_tracking.was_touched(f"{key}_width"):
        interaction_tracking.mark_interacted(instance_id, "bitplay")


def _render_fraction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔢 Binary Place Value, Past the Point")
    key = f"bitplay_{instance_id}_frac"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle bits after the point and watch the fractional decimal value update live.",
            why="Positional notation doesn't stop at the ones place - each position past the point is worth half of the one before it.",
        )
    st.session_state[key] = True

    width = config.get("fraction_width", 6)
    default_bits = config.get("initial_bits", "0" * width)
    key_bits = f"{key}_bits"
    current = st.session_state.get(key_bits, default_bits)
    if len(current) != width:
        current = default_bits

    st.markdown("**0 .** &nbsp; (toggle each position below)")
    cols = st.columns(width)
    new_bits = []
    touch = interaction_tracking.make_touch_callback(f"{key}_row")
    for i, col in enumerate(cols):
        with col:
            on = st.checkbox(f"2⁻{i + 1}", value=current[i] == "1", key=f"{key}_b{i}", on_change=touch)
            new_bits.append("1" if on else "0")
    bits = "".join(new_bits)
    st.session_state[key_bits] = bits

    value = binary_fraction_to_decimal(bits)
    st.markdown(f"**0.{bits}₂ = {value}**")

    if config.get("show_termination_check", False):
        st.divider()
        st.markdown("**Predict without fully converting:** does a given decimal fraction terminate in binary?")
        num = st.number_input("Numerator", min_value=1, value=1, key=f"{key}_num")
        den = st.number_input("Denominator", min_value=1, value=10, key=f"{key}_den")
        if st.button("Check", key=f"{key}_check"):
            st.session_state[f"{key}_check_done"] = True
        if st.session_state.get(f"{key}_check_done"):
            result = terminates_in_binary(int(num), int(den))
            if result:
                st.success(f"{int(num)}/{int(den)} terminates in binary - its reduced denominator's only prime factor is 2.")
            else:
                st.error(f"{int(num)}/{int(den)} does NOT terminate in binary - its reduced denominator has a prime factor other than 2, so its binary expansion repeats forever.")

    # Toggling any fraction bit is the required interaction - an
    # untouched all-zero starting pattern is not.
    if interaction_tracking.was_touched(f"{key}_row"):
        interaction_tracking.mark_interacted(instance_id, "bitplay")
