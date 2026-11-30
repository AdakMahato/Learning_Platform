"""Illustrative "what is actually being sent" layered data demo.

Builds one small sample Packet (Application -> Transport -> IP -> Ethernet)
and hands it to the existing Packet Inspector to render - this module does
not implement its own field display; it only assembles a beginner-friendly
example and delegates rendering entirely to components.packet_inspector,
exactly as the ARP/ICMP/DNS simulators already do.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import packet_inspector

LAYER_ORDER: tuple[str, ...] = ("Application", "Transport", "IP", "Ethernet")

LAYER_BLURBS: dict[str, str] = {
    "Application": "The actual message a program wants to send - e.g. part of a web page request.",
    "Transport": "Wraps the message in a segment/datagram, adding port numbers so the right program on the destination receives it.",
    "IP": "Wraps that in a packet, adding source and destination IP addresses so it can be routed between networks.",
    "Ethernet": "Wraps that in a frame, adding source and destination MAC addresses so it can be delivered on the local link.",
}


def render(config: dict[str, Any] | None = None) -> None:
    """Render the layered data-units demo.

    config:
        instance_id: namespaces widget state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 📦 What is actually being sent?")
    st.caption(
        "Data gets wrapped in layers on its way out, and unwrapped in the "
        "same order on the way in. Pick a layer to see what it adds."
    )

    selected_layer = st.radio(
        "Layer", LAYER_ORDER, horizontal=True, key=f"dataunits_{instance_id}_layer"
    )
    st.info(LAYER_BLURBS[selected_layer])

    st.divider()
    packet = _build_sample_packet(up_to=selected_layer)
    packet_inspector.render(packet, key_prefix=f"dataunits_{instance_id}")

    with st.expander("Terminology: is it a packet, a frame, or something else?"):
        st.markdown(
            "- A **bit** is a single 0 or 1; a **byte** is 8 bits.\n"
            "- **Message** is a generic term for data at the application "
            "level, before any of this wrapping happens.\n"
            "- **Segment** (TCP) or **datagram** (UDP) is the transport-"
            "layer unit - the exact term depends on which transport "
            "protocol is in use.\n"
            "- **Packet** specifically refers to the IP-layer unit.\n"
            "- **Frame** specifically refers to the Ethernet-layer unit.\n\n"
            "People often say \"packet\" loosely to mean \"a piece of data "
            "traveling across a network\" - that's fine in casual "
            "conversation, but the precise terms above matter once you're "
            "reading protocol documentation or a packet capture."
        )


def _build_sample_packet(up_to: str) -> packet_inspector.Packet:
    """Build a packet with layers populated from Application down to `up_to`."""
    packet = packet_inspector.Packet(label="Sample outgoing data")

    packet.set_field("Application", "content", "GET /index.html", source="Browser")

    if up_to == "Application":
        return packet

    packet.set_field("Transport", "protocol", "TCP", source="Operating system")
    packet.set_field("Transport", "source_port", "51342", source="Operating system")
    packet.set_field("Transport", "destination_port", "443", source="Operating system",
                      explanation="Port 443 is the conventional port for HTTPS.")
    if up_to == "Transport":
        return packet

    packet.set_field("IP", "source_ip", "192.168.1.42", source="Laptop")
    packet.set_field("IP", "destination_ip", "93.184.216.34", source="Laptop")
    packet.set_field("IP", "protocol", "TCP", source="IP header")
    if up_to == "IP":
        return packet

    packet.set_field("Ethernet", "source_mac", "AA:BB:CC:11:22:33", source="Laptop's network interface")
    packet.set_field("Ethernet", "destination_mac", "AA:BB:CC:00:00:FF", source="Local router's network interface",
                      explanation="The frame's destination MAC is the next hop on the local link - "
                                  "not necessarily the final destination's MAC.")
    packet.set_field("Ethernet", "ethertype", "0x0800", source="IPv4 EtherType")
    return packet