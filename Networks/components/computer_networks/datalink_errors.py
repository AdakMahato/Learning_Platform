"""Data-link errors: the opening bit-flip scenario, BER, and redundancy.

    Lab / Sandbox
          v
    components.computer_networks.datalink_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.datalink_model import bit_error_rate


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_scenario")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown datalink_errors section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dl_err_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("dl_err_instances", {})[instance_id] = True


# --- Section 1: Opening Scenario ---------------------------------------


def _render_opening_scenario(instance_id: str) -> None:
    st.markdown("#### 🔌 What If a Bit Gets Flipped?")
    guidance_panel.render_task_intro(
        "A file is sent across a network. Compare what was sent to what actually arrived.",
        why="This exact question - how does the receiver even know something went wrong? - is what this entire Lab exists to answer.",
        look_for="The single bit that's different between the two.",
    )
    _mark_interacted(instance_id)

    st.code("Sender transmits:   1 0 1 1 0 1 1 0\nReceiver gets:      1 0 1 0 0 1 1 0\n                          ↑\n                    bit changed", language=None)

    st.markdown("**How can the receiver know that something went wrong?**")
    answer = st.radio("Your thinking", ["It can't - the receiver just trusts what arrives", "Something extra needs to be sent alongside the data", "Not sure"],
                       key=f"dl_err_{instance_id}_q1", index=None)
    if answer and "extra" in answer:
        st.caption("Exactly right - see where this leads.")

    st.markdown("**And if the receiver knows something is wrong, but not which bit - can it fix the error without asking for the data again?**")
    st.caption("Keep this question in mind - this Lab answers it directly, later on.")

    guidance_panel.render_next_step("Learn how to measure error frequency numerically before diving into detection mechanisms.")


# --- Section 2: Single-bit vs. Burst Errors -----------------------------


def _render_error_types(instance_id: str) -> None:
    st.markdown("#### 💥 Single-Bit vs. Burst Errors")
    guidance_panel.render_task_intro(
        "Compare two different corruption patterns.",
        why="Not every error looks the same - this distinction matters for which detection method actually works.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Single-bit error**")
        st.code("10110110\n10100110\n     ↑", language=None)
    with col2:
        st.markdown("**Burst error**")
        st.code("10110110\n10100001\n    ↑↑↑↑", language=None)

    st.info("A **single-bit error** changes exactly one bit. A **burst error** corrupts a contiguous run of bits - commonly caused by a longer-duration disturbance affecting the signal.")

    guidance_panel.render_next_step("Learn how to put a number on how often errors like this actually happen.")


# --- Section 3: Bit Error Rate ------------------------------------------


def _render_ber(instance_id: str) -> None:
    st.markdown("#### 🧮 Bit Error Rate (BER)")
    key = f"dl_err_{instance_id}_ber"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different total-bits and error-count combinations and watch BER calculated live.",
            why="This is the standard way link quality is actually measured and compared.",
            look_for="How small the BER value looks even when errors feel 'frequent' in absolute terms.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    total_bits = st.select_slider("Total transmitted bits", options=[1000, 10000, 100000], value=10000, key=f"{key}_total")
    errors = st.slider("Erroneous bits", 0, 100, 10, key=f"{key}_errors")
    result = bit_error_rate(errors, total_bits)
    st.code(f"BER = errors / total bits\n    = {errors} / {total_bits}\n    = {result['ber']}\n\nAs a percentage: {result['ber']} × 100 = {result['percent']}%", language=None)

    st.caption("BER measures individual bit errors - it's a genuinely different metric from frame/packet error rate, which counts entire frames as failed even if only one bit inside them is wrong.")

    guidance_panel.render_next_step("Learn the actual mechanism that lets a receiver detect an error at all: redundancy.")


# --- Section 4: Redundancy -----------------------------------------------


def _render_redundancy(instance_id: str) -> None:
    st.markdown("#### ➕ Why Redundancy?")
    guidance_panel.render_task_intro(
        "Think through what would need to be added to plain data for a receiver to detect corruption.",
        why="Every mechanism in this Lab - parity, checksum, CRC, Hamming - is a different way of answering this same question.",
    )
    _mark_interacted(instance_id)

    st.code("DATA\n  +\nREDUNDANCY\n  =\nCODEWORD (protected data)", language=None)
    st.warning("This redundancy isn't simply a duplicate copy of the data - it's **structured information**, calculated from the data in a specific way, that gives the receiver the ability to detect (and sometimes correct) errors.")

    guidance_panel.render_next_step("Learn the simplest possible form of this idea: a single parity bit.")


_SECTION_RENDERERS = {
    "opening_scenario": _render_opening_scenario,
    "error_types": _render_error_types,
    "ber": _render_ber,
    "redundancy": _render_redundancy,
}