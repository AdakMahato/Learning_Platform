"""TCP flow control: receive window, zero window, and flow vs. congestion control.

    Workshop / Sandbox
          v
    components.computer_networks.transport_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.transport_model import remaining_window


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "flow_control_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tcp_flow_control section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("tfc_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("tfc_instances", {})[instance_id] = True


# --- Section 1: Flow Control Intro --------------------------------------


def _render_flow_control_intro(instance_id: str) -> None:
    st.markdown("#### 🚰 TCP Flow Control")
    guidance_panel.render_task_intro(
        "Connect this directly to the Data-Link Lab's flow control concept.",
        why="The network can be working perfectly, and data can still need to slow down - because of the receiver, not the path.",
    )
    _mark_interacted(instance_id)

    st.markdown("**What if the network is fine, but the receiver can't consume data quickly enough?**")
    st.info("TCP's answer: the **receive window (rwnd)** - the receiver tells the sender how much unacknowledged data it's currently willing to accept.")
    st.code("Receiver advertises: rwnd = 4000 bytes", language=None)
    st.caption("The sender should not have more than this amount of unacknowledged data in flight, under the simplified model this Workshop teaches. Flow control protects the receiver.")

    guidance_panel.render_next_step("See this window shrink and grow with real numbers.")


# --- Section 2: Flow Control Calculation (interactive) --------------------


def _render_flow_control_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 Flow Control Calculation")
    key = f"tfc_{instance_id}_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different rwnd and outstanding-bytes combinations and watch the remaining window calculated live.",
            why="This is exactly the check a real TCP sender performs before sending more data.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    rwnd = st.slider("Advertised rwnd (bytes)", 1000, 8000, 4000, step=500, key=f"{key}_rwnd")
    outstanding = st.slider("Outstanding (unacknowledged) bytes", 0, 8000, 2500, step=500, key=f"{key}_out")
    remaining = remaining_window(rwnd, outstanding)
    st.code(f"Remaining window = rwnd - outstanding\n                 = {rwnd} - {outstanding}\n                 = {remaining} bytes", language=None)

    if outstanding > 0:
        st.caption(f"If an ACK now arrives covering all {outstanding} outstanding bytes, outstanding drops to 0 and the full {rwnd}-byte window reopens.")

    guidance_panel.render_next_step("See the extreme case: what happens when the window reaches exactly zero.")


# --- Section 3: Zero Window -------------------------------------------


def _render_zero_window(instance_id: str) -> None:
    st.markdown("#### 🛑 Zero Window")
    guidance_panel.render_task_intro(
        "Read through what happens when the receiver's buffer completely fills up.",
        why="This is flow control taken to its logical extreme - a real, named TCP condition.",
    )
    _mark_interacted(instance_id)

    result = remaining_window(0, 0)
    st.code(f"Receiver buffer fills.\nAdvertised window: 0\n\nRemaining window: {result} bytes", language=None)
    st.error("The sender should pause normal data sending according to TCP window behavior - this is the **zero-window condition**.")
    st.info("TCP includes mechanisms like **window updates** and **zero-window probing** so the sender can learn when the window reopens, without needing to guess or poll aggressively.")

    guidance_panel.render_next_step("With flow control fully covered, make sure you can clearly separate it from a genuinely different problem.")


# --- Section 4: Flow Control vs. Congestion Control (major checkpoint) -----


def _render_flow_vs_congestion(instance_id: str) -> None:
    st.markdown("#### ⚠️ Flow Control vs. Congestion Control")
    guidance_panel.render_task_intro(
        "This is a major checkpoint - read through all three scenarios carefully.",
        why="Confusing these two is one of the most common TCP misunderstandings - they are genuinely separate problems with separate mechanisms.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Flow control:** the receiver cannot keep up.")
    st.markdown("**Congestion control:** the network path cannot safely handle more traffic.")

    st.table({
        "Scenario": ["A: Receiver slow, network empty", "B: Receiver fast, network congested", "C: Both"],
        "Problem": ["Flow control", "Congestion control", "Both mechanisms matter"],
    })

    guidance_panel.render_next_step("Meet the mechanism that actually protects the network side: the congestion window.")


_SECTION_RENDERERS = {
    "flow_control_intro": _render_flow_control_intro,
    "flow_control_calc": _render_flow_control_calc,
    "zero_window": _render_zero_window,
    "flow_vs_congestion": _render_flow_vs_congestion,
}