"""The flagship full packet journey: phone to server and back, through NAT.

Ties every earlier concept (private/public addressing, translation
table, PAT, return traffic) into one concrete, step-by-step walkthrough
of a real packet - mirroring components.computer_networks.packet_forwarding_simulator's
12-step router decision, adapted for the NAT investigation.

    Investigation
          v
    Pure step data (this module)
          v
    Streamlit rendering - an 11-step clickable walkthrough, plus a
    MAC/IP/NAT reinforcement section
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

JOURNEY_STEPS: list[dict[str, str]] = [
    {"title": "1. Packet leaves the phone", "detail": "Source 192.168.1.20:51542, destination 93.184.216.34:443 - addressed, at the link layer, to the home router's MAC address."},
    {"title": "2. Phone sends to its default gateway", "detail": "The phone doesn't know how to reach 93.184.216.34 directly - it sends everything destined off its own local network to the gateway, exactly as covered in the routing story."},
    {"title": "3. Router receives the frame", "detail": "The router decapsulates the Ethernet frame down to the IP packet."},
    {"title": "4. Router processes the destination IP", "detail": "93.184.216.34 is not on the local network - this needs to be routed and, since the source is private, translated."},
    {"title": "5. NAT/PAT mapping is created", "detail": "The router allocates a translation entry: 192.168.1.20:51542 → 203.0.113.10:40001 → 93.184.216.34:443."},
    {"title": "6. Source IP and port are translated", "detail": "The packet's source is rewritten from the private address/port to the public, translated address/port."},
    {"title": "7. Packet exits toward the ISP", "detail": "Now carrying a public source address, the packet is forwarded out the router's WAN interface."},
    {"title": "8. Server replies", "detail": "The web server sends its response to 203.0.113.10:40001 - the only address it ever saw."},
    {"title": "9. Router matches translation state", "detail": "The reply's destination (203.0.113.10:40001) is looked up in the NAT table, exactly as in the return-traffic section."},
    {"title": "10. Destination IP and port are translated back", "detail": "The router rewrites the packet's destination from the public address/port to the original private address/port."},
    {"title": "11. Router forwards the packet to the phone", "detail": "The reply reaches 192.168.1.20:51542 - the phone never has to know translation happened at all."},
]

_MAC_IP_NAT_HOPS = [
    {"hop": "Phone → Router (LAN)", "src_mac": "Phone", "dst_mac": "Router LAN interface", "src_ip": "192.168.1.20", "dst_ip": "93.184.216.34", "nat": "not yet applied"},
    {"hop": "Router → ISP (WAN)", "src_mac": "Router WAN interface", "dst_mac": "Next-hop device", "src_ip": "203.0.113.10", "dst_ip": "93.184.216.34", "nat": "source translated"},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "full_journey")
    renderer = {"full_journey": _render_full_journey, "mac_ip_nat": _render_mac_ip_nat}.get(section)
    if renderer is None:
        st.error(f"Unknown nat_packet_journey section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("nat_journey_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("nat_journey_instances", {})[instance_id] = True


def _render_full_journey(instance_id: str) -> None:
    st.markdown("#### 🧭 The Complete Packet Journey")
    key = f"nat_journey_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click through all 11 steps of one real packet's round trip, from the phone to the server and back.",
            why="Every piece you've learned in this investigation - private addressing, translation, PAT, return traffic - is one part of this exact sequence.",
            look_for="Exactly which step is where translation actually happens, both going out and coming back.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.caption("📱 Phone (192.168.1.20) → 🏠 Router (LAN 192.168.1.1, public 203.0.113.10) → 🌍 ISP → 🌐 Server (93.184.216.34)")

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next step", key=f"{key}_next", disabled=step_index >= len(JOURNEY_STEPS) - 1):
            st.session_state[f"{key}_step"] = step_index + 1
            st.rerun()
    with col2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    for step in JOURNEY_STEPS[:step_index + 1]:
        with st.container(border=True):
            st.markdown(f"**{step['title']}**")
            st.caption(step["detail"])

    if step_index >= len(JOURNEY_STEPS) - 1:
        guidance_panel.render_explanation(
            "Notice steps 5-6 (translation outbound) and steps 9-10 (translation inbound) are the "
            "mirror image of each other - the same table entry, read in opposite directions. Nothing "
            "here is a new mechanism on its own; this is every earlier piece working together in the "
            "order a real router actually applies them."
        )
    guidance_panel.render_next_step("Look closely at one detail from steps 1-2 and 6-7: what changes about the packet's MAC and IP addressing at each hop.")


def _render_mac_ip_nat(instance_id: str) -> None:
    st.markdown("#### 🔑 MAC vs. IP vs. NAT")
    guidance_panel.render_task_intro(
        "Compare the source/destination MAC and IP addresses at each hop below.",
        why="You saw MAC-vs-IP behavior in the routing story - NAT adds one more layer worth being precise about.",
        look_for="Which addresses change at every hop regardless of NAT, and which one changes specifically because of NAT.",
    )
    _mark_interacted(instance_id)

    for hop in _MAC_IP_NAT_HOPS:
        with st.container(border=True):
            st.markdown(f"**{hop['hop']}**")
            col1, col2, col3 = st.columns(3)
            col1.markdown(f"Source MAC: `{hop['src_mac']}`  \nDest MAC: `{hop['dst_mac']}`")
            col2.markdown(f"Source IP: `{hop['src_ip']}`  \nDest IP: `{hop['dst_ip']}`")
            col3.markdown(f"NAT: `{hop['nat']}`")

    guidance_panel.render_explanation(
        "**MAC addresses** change at every hop regardless of NAT - that's ordinary link-layer "
        "forwarding, exactly as covered in the routing story. **Source IP** also changes here, but "
        "specifically *because of NAT*, not because of routing itself - ordinary routing (without NAT) "
        "never touches the IP addresses at all, only the MAC addresses. **Destination IP** never "
        "changes in this basic outbound scenario - only the source side is translated."
    )
    with st.expander("⚠️ Don't confuse NAT with ordinary router forwarding"):
        st.markdown(
            "A router *without* NAT enabled forwards packets by changing only MAC addresses hop by "
            "hop, exactly as the routing story taught - the IP source and destination stay constant "
            "end-to-end. NAT is a distinct, additional function some routers perform *on top of* "
            "ordinary forwarding - it's not something every router does automatically."
        )
    guidance_panel.render_next_step("With the complete mechanism understood, it's time to troubleshoot when something goes wrong.")