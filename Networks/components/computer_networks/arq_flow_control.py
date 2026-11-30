"""ARQ and flow control: Stop-and-Wait, duplicate frames, sliding windows, Go-Back-N,
Selective Repeat, and flow control.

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
from components.computer_networks.datalink_model import (
    bandwidth_delay_product_bits, go_back_n_window_size, selective_repeat_window_size, stop_and_wait_utilization,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "arq_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown arq_flow_control section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("arq_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("arq_instances", {})[instance_id] = True


# --- Section 1: ARQ Intro ------------------------------------------


def _render_arq_intro(instance_id: str) -> None:
    st.markdown("#### 🔁 ARQ — Automatic Repeat Request")
    guidance_panel.render_task_intro(
        "Read through an alternative to Hamming's local correction: just asking for the data again.",
        why="Not every situation calls for local error correction - sometimes retransmission is the simpler, more practical choice.",
    )
    _mark_interacted(instance_id)

    st.code("Receiver detects error\n  ↓\nAsks sender to retransmit", language=None)
    st.markdown("**Detection + Acknowledgement/retransmission = ARQ.**")
    st.markdown("Key pieces: **ACK** (acknowledge receipt), **NACK** (explicitly report an error), **timeout** (the sender's fallback when no ACK arrives at all), and **retransmission**.")

    guidance_panel.render_next_step("See the simplest possible ARQ scheme in action.")


# --- Section 2: Stop-and-Wait + Duplicate Frame Problem ------------------


def _render_stop_and_wait(instance_id: str) -> None:
    st.markdown("#### 🛑 Stop-and-Wait ARQ")
    key = f"arq_{instance_id}_saw"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Walk through a normal Stop-and-Wait exchange, then watch what happens when an ACK gets lost.",
            why="This scenario reveals a real problem that sequence numbers exist specifically to solve.",
            look_for="Why the receiver can't tell a retransmission apart from new data, without something extra.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.code("Sender → Frame 0 → Receiver\nReceiver → ACK → Sender\nSender → Frame 1 → Receiver\n...", language=None)
    st.markdown("**If a frame is lost:** timeout → retransmit.")

    st.error("**Now: the ACK for Frame 0 is lost, not the frame itself.**")
    st.code("Sender sends Frame 0\nReceiver receives it, sends ACK\nACK is lost in transit\nSender times out (never saw the ACK)\nSender retransmits Frame 0\nReceiver sees: Frame 0 AGAIN", language=None)
    st.markdown("**How does the receiver know this is a retransmission, rather than genuinely new data?**")
    answer = st.radio("Your answer", ["It can't tell the difference", "Something needs to distinguish old from new frames", "Not sure"], key=f"{key}_q", index=None)
    if answer and "distinguish" in answer:
        st.success("Exactly right - that's precisely what a sequence number does.")

    guidance_panel.render_explanation(
        "Without extra information, the receiver genuinely cannot tell whether Frame 0 arriving "
        "again is a retransmission or a second, brand-new Frame 0. **Sequence numbers** solve this "
        "directly - the receiver checks whether it has already seen this exact sequence number."
    )
    guidance_panel.render_next_step("Now put a real number on how efficient Stop-and-Wait actually is.")


# --- Section 3: Stop-and-Wait Efficiency ----------------------------------


def _render_stop_and_wait_efficiency(instance_id: str) -> None:
    st.markdown("#### 🧮 Stop-and-Wait Efficiency")
    key = f"arq_{instance_id}_efficiency"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different transmission/RTT/ACK-processing combinations and watch utilization calculated live.",
            why="This is a simplified but genuine model showing exactly why Stop-and-Wait becomes wasteful on long-delay or high-speed links.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    trans = st.slider("Transmission time (ms)", 1, 10, 1, key=f"{key}_trans")
    rtt = st.slider("Round-trip propagation (ms)", 1, 50, 20, key=f"{key}_rtt")
    ack = st.slider("ACK processing time (ms)", 0, 5, 1, key=f"{key}_ack")

    result = stop_and_wait_utilization(trans, rtt, ack)
    st.code(
        f"Cycle time = transmission + RTT + ACK processing\n"
        f"           = {trans} + {rtt} + {ack} = {result['cycle_ms']} ms\n\n"
        f"Sender actually transmits for: {trans} ms\n\n"
        f"Utilization = {trans} / {result['cycle_ms']} ≈ {result['utilization_percent']:.2f}%",
        language=None,
    )
    st.error(f"Only {result['utilization_percent']:.2f}% of the cycle is spent actually sending data - the rest is waiting.")

    guidance_panel.render_next_step("Connect this to a concept from the QoS Workshop that explains exactly why this gets worse on faster/longer links.")


# --- Section 4: BDP Connection --------------------------------------------


def _render_bdp_connection(instance_id: str) -> None:
    st.markdown("#### 📏 Bandwidth-Delay Product, Revisited")
    guidance_panel.render_task_intro(
        "Calculate how much data could theoretically be in flight on a 100 Mbps, 100ms-RTT link.",
        why="This number is exactly why Stop-and-Wait's one-frame-at-a-time approach wastes so much capacity on this kind of link.",
    )
    _mark_interacted(instance_id)

    result = bandwidth_delay_product_bits(100, 100)
    st.code(
        f"BDP = Bandwidth × RTT\n"
        f"    = 100 Mbps × 100 ms\n"
        f"    = 100,000,000 bits/s × 0.1 s\n"
        f"    = {int(result['bits']):,} bits\n"
        f"    = {int(result['bytes']):,} bytes ≈ {result['mb']:.2f} MB",
        language=None,
    )
    st.warning(f"To keep this pipe genuinely full, the sender may need roughly {result['mb']:.2f} MB of outstanding data in flight at once - not just one frame waiting for one ACK.")

    guidance_panel.render_next_step("Meet the mechanism that actually allows multiple outstanding frames: the sliding window.")


# --- Section 5: Sliding Window ---------------------------------------------


def _render_sliding_window(instance_id: str) -> None:
    st.markdown("#### 🪟 Sliding Window")
    key = f"arq_{instance_id}_window"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch a window of 4 frames move forward as ACKs arrive.",
            why="This directly solves the inefficiency you just calculated - multiple frames can be outstanding at once.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.code("Window size: 4\n\nOutstanding: [0] [1] [2] [3]\n\nACK for 0 arrives → window slides:\nOutstanding: [1] [2] [3] [4]", language=None)
    st.markdown("The sender can transmit multiple frames **before** waiting for individual ACKs - the window size caps how much unacknowledged data can be in flight at once.")

    guidance_panel.render_next_step("Learn what happens when a frame inside that window is actually lost.")


# --- Section 6: Go-Back-N vs. Selective Repeat -----------------------------


def _render_gbn_vs_sr(instance_id: str) -> None:
    st.markdown("#### ⚖️ Go-Back-N vs. Selective Repeat")
    guidance_panel.render_task_intro(
        "Compare how each scheme handles the exact same lost frame.",
        why="Same failure, genuinely different trade-offs in efficiency and receiver complexity.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Go-Back-N**")
        st.code("0 ✅\n1 ✅\n2 ❌ (lost)\n3 sent, but discarded\n  (out of order)\n\nSender retransmits: 2, 3, ...", language=None)
        st.caption("Simple receiver - but potentially more retransmission.")
    with col2:
        st.markdown("**Selective Repeat**")
        st.code("0 ✅\n1 ✅\n2 ❌ (lost)\n3 ✅ (buffered)\n\nSender retransmits: only 2", language=None)
        st.caption("Better efficiency on lossy links - more receiver/buffer complexity.")

    guidance_panel.render_next_step("Learn exactly how large these windows are actually allowed to be.")


# --- Section 7: Window-Size Calculation ------------------------------------


def _render_window_size_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 Window-Size Calculation")
    key = f"arq_{instance_id}_winsize"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different sequence-number bit counts and watch each scheme's maximum window size calculated live.",
            why="Sequence-number space directly constrains window size - not an arbitrary implementation choice.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    m = st.slider("Sequence-number bits (m)", 2, 5, 3, key=f"{key}_m")
    gbn = go_back_n_window_size(m)
    sr = selective_repeat_window_size(m)
    st.code(
        f"Go-Back-N max window = 2^m - 1 = 2^{m} - 1 = {gbn}\n"
        f"Selective Repeat max window = 2^(m-1) = 2^{m - 1} = {sr}",
        language=None,
    )
    st.caption("Selective Repeat's window is constrained to at most half the sequence-number space - otherwise old and new frames with the same sequence number could become ambiguous to the receiver. These are the standard simplified rules under typical ARQ assumptions, not universal across every implementation.")

    guidance_panel.render_next_step("With error control and windowing covered, learn a genuinely separate concern: can the receiver even keep up?")


# --- Section 8: Flow Control ---------------------------------------------


def _render_flow_control(instance_id: str) -> None:
    st.markdown("#### 🚰 Flow Control")
    guidance_panel.render_task_intro(
        "Think through what happens if a sender transmits faster than the receiver can process.",
        why="This is a genuinely different problem from error control - worth being explicit about the distinction.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Error control:** *\"Did the data arrive correctly?\"*")
    st.markdown("**Flow control:** *\"Can the receiver keep up?\"*")

    st.code("Sender: 100 Mbps\nReceiver processing: 50 Mbps\n\nIf sender continuously sends at 100 Mbps:\nReceiver buffer grows without bound", language=None)
    st.warning("**Flow control protects the receiver from being overwhelmed** - a completely separate problem from whether the data that does arrive is correct.")

    st.markdown("**Stop-and-Wait's natural flow control:** waiting for each ACK inherently limits sender rate - simple, but at the cost of the poor efficiency you calculated earlier.")
    st.markdown("**Sliding-window flow control:** window size directly controls how much unacknowledged data can be in flight - connecting directly to TCP's own windowing, covered later, though TCP's actual mechanisms are more sophisticated than this introductory model.")

    guidance_panel.render_next_step("With error control, ARQ, and flow control all covered, learn what happens when multiple devices share the same medium at once.")


_SECTION_RENDERERS = {
    "arq_intro": _render_arq_intro,
    "stop_and_wait": _render_stop_and_wait,
    "stop_and_wait_efficiency": _render_stop_and_wait_efficiency,
    "bdp_connection": _render_bdp_connection,
    "sliding_window": _render_sliding_window,
    "gbn_vs_sr": _render_gbn_vs_sr,
    "window_size_calculation": _render_window_size_calculation,
    "flow_control": _render_flow_control,
}