"""Ports, sockets, and the TCP byte-stream model.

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


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "why_ports")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tcp_ports_sockets section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("tps_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("tps_instances", {})[instance_id] = True


# --- Section 1: Why Ports Exist -----------------------------------------


def _render_why_ports(instance_id: str) -> None:
    st.markdown("#### 🔌 Applications Need Ports")
    guidance_panel.render_task_intro(
        "A computer is running a browser, a video call, a DNS client, a game, and an SSH client - all at once, all using the same IP address.",
        why="If an incoming segment only carries a destination IP, the operating system has no way to know which of these five applications should actually receive it.",
        look_for="What extra piece of information could distinguish them.",
    )
    _mark_interacted(instance_id)

    st.markdown("**If they all share one IP address, how does the OS know which application should receive an incoming segment?**")
    answer = st.radio("Your thinking", ["It can't - the OS just guesses", "Something beyond the IP address is needed", "Not sure"], key=f"tps_{instance_id}_q1", index=None)
    if answer and "beyond" in answer:
        st.success("Exactly right - that's a port.")

    st.info("**IP** identifies the host/network endpoint at Layer 3. **Ports** identify transport-layer endpoints on top of that.")
    st.table({"Service": ["DNS", "HTTPS", "SSH"], "Port": [53, 443, 22]})
    st.caption("Ports identify transport endpoints/services according to protocol and system behavior - not a perfect guarantee of which specific application is involved in every situation.")

    guidance_panel.render_next_step("See how source and destination ports actually appear on a real segment.")


# --- Section 2: Source and Destination Ports ------------------------------


def _render_source_dest_ports(instance_id: str) -> None:
    st.markdown("#### ↔️ Source and Destination Ports")
    guidance_panel.render_task_intro(
        "Look at a real segment's addressing, then its reply.",
        why="Every TCP segment carries both a source and destination port - not just one.",
    )
    _mark_interacted(instance_id)

    st.code("192.168.1.20:51544\n  → →  93.184.216.34:443", language=None)
    st.markdown("The **source port** (51544) is often an *ephemeral port* chosen by the client for this connection. The **destination port** (443) identifies the service endpoint.")

    st.markdown("**On the reply:**")
    st.code("93.184.216.34:443\n  → →  192.168.1.20:51544", language=None)
    st.caption("Source and destination swap - the reply's source port is the original destination port, and vice versa.")

    guidance_panel.render_next_step("Learn the concept that actually names this four-value combination.")


# --- Section 3: Socket Concept --------------------------------------------


def _render_socket_concept(instance_id: str) -> None:
    st.markdown("#### 🧩 The Socket Concept")
    guidance_panel.render_task_intro(
        "Read through what a socket actually represents.",
        why="This is the concept that lets an OS distinguish thousands of simultaneous connections from each other.",
    )
    _mark_interacted(instance_id)

    st.info("A **socket** is an endpoint for communication, commonly associated with: **IP address + port + transport protocol**.")
    st.code("TCP  192.168.1.20:51544\nTCP  93.184.216.34:443", language=None)
    st.caption("A connection is identified using the relevant endpoint information on both sides - though \"socket = exactly four values\" is a simplification, not a universal API-level definition across every system.")

    guidance_panel.render_next_step("Now compare TCP directly against its sibling transport protocol.")


# --- Section 4: TCP vs UDP (brief intro before the deep experiment) ------


def _render_tcp_vs_udp_intro(instance_id: str) -> None:
    st.markdown("#### ⚖️ TCP vs. UDP")
    guidance_panel.render_task_intro(
        "Compare the two transport protocols side by side before the deeper hands-on comparison ahead.",
        why="Every mechanism in the rest of this Workshop - sequence numbers, ACKs, retransmission, windows - exists specifically because TCP chooses reliability. UDP deliberately doesn't.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**TCP**")
        st.markdown("- Connection-oriented")
        st.markdown("- Reliable byte stream")
        st.markdown("- Ordered delivery")
        st.markdown("- Retransmission")
        st.markdown("- Flow + congestion control")
    with col2:
        st.markdown("**UDP**")
        st.markdown("- Connectionless/datagram-based")
        st.markdown("- No built-in reliability guarantee")
        st.markdown("- No built-in ordering guarantee")
        st.markdown("- Low protocol overhead")

    st.warning("Neither is simply \"better\" - voice, gaming, DNS, file transfer, streaming, and web applications each make genuinely different trade-offs. A later section lets you experiment with this directly.")

    guidance_panel.render_next_step("Learn the single most important idea behind everything TCP does: it delivers a byte stream, not messages.")


# --- Section 5: TCP Is a Byte Stream ---------------------------------------


def _render_byte_stream(instance_id: str) -> None:
    st.markdown("#### 🌊 TCP Is a Byte Stream")
    guidance_panel.render_task_intro(
        "Watch what happens to two separate application writes once TCP is involved.",
        why="This single idea explains why TCP segmentation is a networking concern, not a promise that one write equals one segment.",
    )
    _mark_interacted(instance_id)

    st.code('Application writes: "HELLO"\nApplication writes: "WORLD"\n\nTCP stream (no message boundaries preserved):\n"HELLOWORLD"', language=None)
    st.error("**TCP does NOT preserve application message boundaries as separate messages.** The receiver sees an ordered stream of bytes - not a sequence of the original writes.")

    st.code("Application writes bytes\n  ↓\nTCP stream\n  ↓\nsegments\n  ↓\nnetwork\n  ↓\nreceiver TCP\n  ↓\napplication reads bytes", language=None)

    guidance_panel.render_next_step("Learn the mechanism that makes reassembling this byte stream possible at all: sequence numbers.")


_SECTION_RENDERERS = {
    "why_ports": _render_why_ports,
    "source_dest_ports": _render_source_dest_ports,
    "socket_concept": _render_socket_concept,
    "tcp_vs_udp_intro": _render_tcp_vs_udp_intro,
    "byte_stream": _render_byte_stream,
}