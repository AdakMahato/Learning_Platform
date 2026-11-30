"""MSS and segmentation.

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
from components.computer_networks.transport_model import calculate_mss, segments_needed


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "data_after_handshake")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tcp_mss_segmentation section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("mss_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("mss_instances", {})[instance_id] = True


# --- Section 1: Data Transfer After the Handshake -------------------------


def _render_data_after_handshake(instance_id: str) -> None:
    st.markdown("#### 📦 Data Transfer After the Handshake")
    guidance_panel.render_task_intro(
        "The connection is ESTABLISHED. The application writes 2,000 bytes. See how TCP actually splits this into segments.",
        why="TCP is a byte stream - the application's single write doesn't become a single segment.",
    )
    _mark_interacted(instance_id)

    result = segments_needed(2000, 500)
    st.code(f"Application writes: 2,000 bytes\nMSS: 500 bytes\n\nSegments: {' + '.join(str(s) for s in result['sizes'])}", language=None)
    st.caption(f"That's {result['count']} segments to carry 2,000 bytes of application data.")

    guidance_panel.render_next_step("Learn exactly what determines that 500-byte (or any) segment size limit.")


# --- Section 2: MSS ------------------------------------------------------


def _render_mss(instance_id: str) -> None:
    st.markdown("#### 📏 MSS — Maximum Segment Size")
    key = f"mss_{instance_id}_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different MTU values and watch MSS calculated live.",
            why="MSS determines the largest chunk of application data one TCP segment can carry - directly shaping how many segments a transfer needs.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    mtu = st.select_slider("MTU (bytes)", options=[1500, 1492, 9000], value=1500, key=f"{key}_mtu")
    mss = calculate_mss(mtu)
    st.code(f"MSS = MTU - IP header - TCP header\n    = {mtu} - 20 - 20\n    = {mss} bytes", language=None)
    st.caption("This is the simplified common case (no IP options, no TCP options). IPv6, header options, and tunnels can all change the effective value - MSS is negotiated per-connection, not a fixed global constant.")

    guidance_panel.render_next_step("Practice the full segment-count calculation yourself.")


# --- Section 3: MSS / Segmentation Calculation Practice ---------------------


def _render_segmentation_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 Segmentation Calculation")
    key = f"mss_{instance_id}_segcalc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different data sizes against a standard 1460-byte MSS and watch the exact segment breakdown computed live.",
            why="This is the real ceiling/rounding step - the last segment is very often smaller than MSS, and that's expected, not an error.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    data_bytes = st.slider("Data to send (bytes)", 1000, 10000, 5000, step=100, key=f"{key}_data")
    mss = 1460
    result = segments_needed(data_bytes, mss)
    st.code(
        f"Data: {data_bytes} bytes\nMSS: {mss} bytes\n\n"
        f"{data_bytes} / {mss} = {data_bytes / mss:.3f}...\n\n"
        f"Segments needed: {result['count']} (rounding up)\n"
        f"Breakdown: {' + '.join(str(s) for s in result['sizes'])}",
        language=None,
    )
    if result["sizes"][-1] != mss:
        st.info(f"The last segment ({result['sizes'][-1]} bytes) is smaller than MSS - that's normal, not an error. It simply carries whatever data remains.")

    guidance_panel.render_next_step("With segmentation covered, learn what happens if the receiver can't process data as fast as it arrives.")


_SECTION_RENDERERS = {
    "data_after_handshake": _render_data_after_handshake,
    "mss": _render_mss,
    "segmentation_calc": _render_segmentation_calc,
}