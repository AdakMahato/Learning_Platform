"""TCP connection termination, throughput, the Data-Link/QoS comparison, and QUIC.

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
from components.computer_networks.transport_model import estimate_throughput


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "four_way_close")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tcp_termination section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("tterm_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("tterm_instances", {})[instance_id] = True


# --- Section 1: Four-Way Close --------------------------------------------


def _render_four_way_close(instance_id: str) -> None:
    st.markdown("#### 👋 The Four-Way Close")
    guidance_panel.render_task_intro(
        "Read through the typical sequence for closing a TCP connection.",
        why="Closing usually takes more than one packet, for a real reason - each side needs to close its own direction independently.",
    )
    _mark_interacted(instance_id)

    st.code("Client → FIN → Server\nServer → ACK → Client\nServer → FIN → Client\nClient → ACK → Server", language=None)
    st.caption("This is the typical conceptual sequence - the exact packet sequence isn't identical in every possible simultaneous-close situation.")

    guidance_panel.render_next_step("See the full state progression this sequence actually drives.")


# --- Section 2: Termination States -----------------------------------------


def _render_termination_states(instance_id: str) -> None:
    st.markdown("#### 📋 Termination States")
    guidance_panel.render_task_intro(
        "Trace through the states each side passes through during close.",
        why="These states exist to track exactly how far each side has gotten in independently closing its own direction.",
    )
    _mark_interacted(instance_id)

    st.code(
        "ESTABLISHED\n"
        "  ↓ (send FIN)\n"
        "FIN-WAIT-1  →  (ACK received) →  FIN-WAIT-2\n"
        "                                    ↓ (receive FIN)\n"
        "                                  TIME-WAIT\n"
        "                                    ↓ (timeout)\n"
        "                                  CLOSED\n\n"
        "CLOSE-WAIT (received FIN)\n"
        "  ↓ (send FIN)\n"
        "LAST-ACK\n"
        "  ↓ (ACK received)\n"
        "CLOSED",
        language=None,
    )
    st.caption("Memorizing every transition isn't the point here - understanding that closing is a genuine, trackable multi-step process is.")

    guidance_panel.render_next_step("Focus on one specific state that surprises a lot of students: TIME-WAIT.")


# --- Section 3: TIME-WAIT ----------------------------------------------


def _render_time_wait(instance_id: str) -> None:
    st.markdown("#### ⏳ TIME-WAIT")
    guidance_panel.render_task_intro(
        "Think through why the closing endpoint doesn't just disappear immediately after its final ACK.",
        why="TIME-WAIT is genuinely purposeful, not incidental bureaucracy.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Why does the closing endpoint remain in TIME-WAIT?**")
    st.markdown("- Ensuring old duplicate segments from this connection can fully expire on the network")
    st.markdown("- Allowing reliable final-ACK retransmission behavior if that last ACK itself gets lost")
    st.error("**TIME-WAIT does NOT simply exist \"so the server can close.\"** It serves these specific protocol correctness purposes.")

    guidance_panel.render_next_step("Learn about a completely different way a connection can end: abruptly.")


# --- Section 4: RST -----------------------------------------------------


def _render_rst(instance_id: str) -> None:
    st.markdown("#### 💥 RST — Reset")
    guidance_panel.render_task_intro(
        "Compare RST against the graceful FIN-based close you just learned.",
        why="Not every connection ends gracefully - RST is a genuinely different, abrupt termination.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Common RST scenarios:**")
    st.markdown("- Connection attempt to a closed/unexpected port")
    st.markdown("- Invalid protocol state")
    st.markdown("- Abortive termination (one side abandoning the connection outright)")
    st.warning("RST is fundamentally different from the normal graceful FIN-based close - no negotiation, no TIME-WAIT, just an immediate abort.")

    guidance_panel.render_next_step("Cover two optional but useful TCP options before the final comparison.")


# --- Section 5: SACK + Window Scaling (brief optional deep dive) -----------


def _render_sack_window_scaling(instance_id: str) -> None:
    st.markdown("#### 🔵 SACK and Window Scaling (Deep Dive)")
    guidance_panel.render_task_intro(
        "Read through two TCP options that address real limitations in the basic model you've learned.",
        why="Both directly improve on a specific weakness you've already seen in this Workshop.",
    )
    _mark_interacted(instance_id)

    st.markdown("**SACK (Selective Acknowledgement):** basic cumulative ACKs can be ambiguous about which out-of-order blocks arrived - remember the gap-blocking behavior you saw earlier? SACK lets the receiver report received ranges explicitly, not just the cumulative point.")
    st.code("Received: 1000–1499, 2000–2499\nMissing:  1500–1999\n\nSACK can indicate the received ranges directly, not just \"next expected byte.\"", language=None)

    st.markdown("**Window Scaling:** the traditional TCP window field size is limited - scaling allows a larger *effective* receive window than the raw header field alone could represent, distinct from simply adding another field.")

    guidance_panel.render_next_step("Put a real number on TCP throughput using everything you've learned.")


# --- Section 6: TCP Throughput ------------------------------------------


def _render_throughput(instance_id: str) -> None:
    st.markdown("#### 📊 TCP Throughput")
    key = f"tterm_{instance_id}_throughput"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different effective windows and RTTs and watch throughput estimated live.",
            why="This connects window size and RTT directly to actual achievable throughput - the payoff of everything covered so far.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    window = st.select_slider("Effective window (bytes)", options=[100_000, 312_500, 625_000, 1_250_000], value=625_000, key=f"{key}_window")
    rtt = st.slider("RTT (ms)", 10, 200, 50, key=f"{key}_rtt")
    result = estimate_throughput(window, rtt)
    st.code(
        f"Throughput ≈ window / RTT\n"
        f"           = {window:,} bytes / {rtt/1000} s\n"
        f"           = {result['bytes_per_sec']:,.0f} bytes/s\n"
        f"           × 8 = {result['bits_per_sec']:,.0f} bits/s\n"
        f"           ≈ {result['mbps']:.1f} Mbps",
        language=None,
    )
    st.error("This is a simplified window/RTT relationship under stated assumptions. Real throughput also depends on losses, ACK behavior, protocol overhead, and receiver/application constraints.")

    guidance_panel.render_next_step("Bring every transport-layer idea together with one final comparison across the whole course.")


# --- Section 7: Data-Link vs. TCP vs. QoS Master Comparison ----------------


def _render_layer_comparison(instance_id: str) -> None:
    st.markdown("#### 🗂️ Data-Link vs. TCP vs. QoS")
    guidance_panel.render_task_intro(
        "Compare all three reliability/management layers you've now learned across this entire course.",
        why="This is one of the most important organizing ideas in networking - each layer solves a genuinely different problem, at a genuinely different scope.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Scope", "Unit", "Reliability", "Retransmission", "Flow/congestion"],
        "Data Link": ["Local link", "Frame", "If implemented (ARQ)", "Local, link-by-link", "Link-local flow control"],
        "TCP": ["End-to-end", "Byte stream / segments", "Ordered, reliable delivery", "End-to-end", "rwnd (flow) + cwnd (congestion)"],
        "QoS": ["Network-wide traffic treatment", "Classified traffic", "N/A - not a reliability mechanism", "N/A", "Resource management via scheduling/shaping"],
    })

    guidance_panel.render_next_step("With the classic model fully covered, see where modern transport protocols are heading.")


# --- Section 8: QUIC + Head-of-Line Blocking (modern/deep dive) ------------


def _render_quic_intro(instance_id: str) -> None:
    st.markdown("#### 🔵 QUIC (Modern / Deep Dive)")
    guidance_panel.render_task_intro(
        "Read through one real limitation of TCP's ordered byte stream, then meet a modern protocol designed around it.",
        why="Understanding TCP deeply is exactly what makes QUIC's design choices make sense.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Head-of-line blocking:** if one TCP segment is lost, later bytes in the ordered stream may be withheld until the missing data arrives - even bytes belonging to a logically independent stream multiplexed over the same connection.")
    st.code("TCP connection\n  Stream 1 ─┐\n  Stream 2 ─┴─ one ordered byte stream\n\nLoss in Stream 1 → Stream 2's later data can be held back too", language=None)

    st.info(
        "**QUIC**, at a conceptual level: runs over UDP, provides its own reliable-transport features, integrates TLS 1.3, "
        "and supports multiple independent streams over one connection - so loss in one stream need not block delivery in "
        "another the same way it can under plain TCP. QUIC is what modern **HTTP/3** is built on."
    )
    st.caption("This is a conceptual introduction, not a QUIC protocol implementation - and its behavior shouldn't be overstated beyond what's described here.")

    guidance_panel.render_next_step("Apply everything from this Workshop to a hands-on troubleshooting challenge.")


_SECTION_RENDERERS = {
    "four_way_close": _render_four_way_close,
    "termination_states": _render_termination_states,
    "time_wait": _render_time_wait,
    "rst": _render_rst,
    "sack_window_scaling": _render_sack_window_scaling,
    "throughput": _render_throughput,
    "layer_comparison": _render_layer_comparison,
    "quic_intro": _render_quic_intro,
}