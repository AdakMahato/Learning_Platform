"""Access ports, same/different-VLAN communication, VLAN vs subnet, broadcast domains, MAC learning.

    Lab / Sandbox
          v
    components.computer_networks.vlan_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.vlan_model import broadcast_recipients, frame_crosses_link, learn_mac, lookup_mac


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "access_ports")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown vlan_access_ports section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("vlan_access_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("vlan_access_instances", {})[instance_id] = True


# --- Section 1: Access Ports -----------------------------------------


def _render_access_ports(instance_id: str) -> None:
    st.markdown("#### 🔌 Access Ports")
    guidance_panel.render_task_intro(
        "Click the access port below to see its configuration.",
        why="Access ports are how ordinary end devices actually connect to a VLAN.",
    )
    _mark_interacted(instance_id)

    st.code("PC\n  ↓\nAccess port\n  ↓\nVLAN 10", language=None)
    st.info("**Access port:** typically configured to carry traffic for exactly one VLAN toward an end device.")

    with st.container(border=True):
        st.markdown("**Port 1**")
        st.markdown("Mode: Access")
        st.markdown("Assigned VLAN: 10")

    guidance_panel.render_explanation(
        "The end host connected to an access port typically sends and receives normal, untagged "
        "Ethernet frames - it doesn't need to know or care that VLANs exist. The switch itself "
        "handles associating that traffic with VLAN 10 based purely on which port it arrived on."
    )
    guidance_panel.render_next_step("Test this directly: see what happens when two devices try to communicate, same VLAN and different VLAN.")


# --- Section 2: Access Port Experiment ------------------------------------


def _render_access_experiment(instance_id: str) -> None:
    st.markdown("#### 🧪 Access Port Experiment")
    key = f"vlan_access_{instance_id}_experiment"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send traffic between PC A and PC B (same VLAN), then between PC A and PC C (different VLAN).",
            why="Seeing the actual pass/fail outcome - not just reading about it - makes the VLAN boundary concrete.",
            look_for="That PC A and PC C are physically connected to the exact same switch, yet still can't communicate directly.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Setup:** PC A → Port 1 (VLAN 10), PC B → Port 2 (VLAN 10), PC C → Port 3 (VLAN 20)")
    port_a = {"mode": "access", "vlan": 10}
    port_b = {"mode": "access", "vlan": 10}
    port_c = {"mode": "access", "vlan": 20}

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Send PC A → PC B", key=f"{key}_ab"):
            ok, reason = frame_crosses_link(10, port_a, port_b)
            st.session_state[f"{key}_result_ab"] = (ok, reason)
        result = st.session_state.get(f"{key}_result_ab")
        if result:
            st.success(f"Delivered: {result[1]}") if result[0] else st.error(result[1])
    with col2:
        if st.button("▶ Send PC A → PC C", key=f"{key}_ac"):
            ok, reason = frame_crosses_link(10, port_a, port_c)
            st.session_state[f"{key}_result_ac"] = (ok, reason)
        result = st.session_state.get(f"{key}_result_ac")
        if result:
            st.success(f"Delivered: {result[1]}") if result[0] else st.error(f"Not delivered: {result[1]}")

    if st.session_state.get(f"{key}_result_ab") and st.session_state.get(f"{key}_result_ac"):
        guidance_panel.render_explanation(
            "Both PC B and PC C are physically connected to the exact same switch as PC A - but only "
            "PC B is reachable directly. PC A and PC C belong to different VLANs, which means "
            "different Layer-2 broadcast domains, and a plain switch has no mechanism to bridge "
            "between them on its own."
        )
    guidance_panel.render_next_step("This distinction - VLAN vs. subnet - deserves to be made completely explicit.")


# --- Section 3: VLAN vs. Subnet -------------------------------------------


def _render_vlan_vs_subnet(instance_id: str) -> None:
    st.markdown("#### ⚖️ VLAN vs. Subnet")
    guidance_panel.render_task_intro(
        "Compare these two concepts directly - you already know subnets well from the previous Lab.",
        why="These are commonly conflated, but they operate at genuinely different layers.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**VLAN**")
        st.caption("Layer-2 logical segmentation.")
    with col2:
        st.markdown("**IP subnet**")
        st.caption("Layer-3 IP address space (from the Subnetting Lab).")

    st.code("VLAN 10  →  192.168.10.0/24\nVLAN 20  →  192.168.20.0/24", language=None)

    guidance_panel.render_explanation(
        "VLANs and subnets are **often mapped one-to-one** in enterprise networks, for administrative "
        "clarity - but they are not the same thing, and this mapping is a network-design choice, not "
        "a rule. VLANs and subnets \"often work together to create separate Layer-2 and Layer-3 "
        "networks\" - avoid the shortcut of thinking \"VLAN = subnet.\""
    )
    guidance_panel.render_next_step("See exactly how a VLAN limits the scope of Layer-2 broadcasts.")


# --- Section 4: Broadcast Domains -----------------------------------------

_BROADCAST_PORTS = [
    {"port_id": "Port 1 (PC A)", "mode": "access", "vlan": 10},
    {"port_id": "Port 2 (PC B)", "mode": "access", "vlan": 10},
    {"port_id": "Port 3 (PC C)", "mode": "access", "vlan": 10},
    {"port_id": "Port 4 (PC D)", "mode": "access", "vlan": 20},
    {"port_id": "Port 5 (PC E)", "mode": "access", "vlan": 30},
]


def _render_broadcast_domains(instance_id: str) -> None:
    st.markdown("#### 📢 Broadcast Domains")
    key = f"vlan_access_{instance_id}_broadcast"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send a broadcast from PC A (VLAN 10) and see exactly which ports actually receive it.",
            why="This directly connects VLANs to the Ethernet broadcast concepts you already learned.",
            look_for="That devices in VLAN 20 and VLAN 30 never see this broadcast at all, despite sharing the same switch.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    if st.button("📢 Broadcast from PC A (VLAN 10)", key=f"{key}_send"):
        recipients = broadcast_recipients(10, _BROADCAST_PORTS)
        st.session_state[f"{key}_recipients"] = recipients

    recipients = st.session_state.get(f"{key}_recipients")
    if recipients:
        for port in _BROADCAST_PORTS:
            received = port["port_id"] in recipients
            st.markdown(f"{'📨' if received else '🚫'} {port['port_id']} (VLAN {port['vlan']})")

    guidance_panel.render_explanation(
        "Each VLAN forms a completely separate Layer-2 broadcast domain - the broadcast from PC A "
        "reaches every other device in VLAN 10, and stops there. VLAN 20 and VLAN 30 devices never "
        "see it, even though every device is on the exact same physical switch."
    )
    guidance_panel.render_next_step("See how the switch's MAC learning itself is scoped to a VLAN.")


# --- Section 5: MAC Table + VLAN -----------------------------------------


def _render_mac_table_vlan(instance_id: str) -> None:
    st.markdown("#### 📋 MAC Table + VLAN")
    key = f"vlan_access_{instance_id}_mactable"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch the switch learn a device's MAC address, scoped to its VLAN.",
            why="MAC learning (from Mission 0) isn't a single flat table - it's associated with a VLAN context.",
            look_for="That the same MAC address, if it appeared in two different VLANs, would be tracked as two separate entries.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    table = st.session_state.setdefault(f"{key}_table", [])
    if st.button("Learn: AA:AA:AA:AA:AA:01 on Port 1, VLAN 10", key=f"{key}_learn"):
        st.session_state[f"{key}_table"] = learn_mac(table, "AA:AA:AA:AA:AA:01", "Port 1", 10)

    current_table = st.session_state.get(f"{key}_table", [])
    if current_table:
        st.table({"VLAN": [e["vlan"] for e in current_table], "MAC": [e["mac"] for e in current_table], "Port": [e["port"] for e in current_table]})
    else:
        st.caption("(no entries learned yet)")

    guidance_panel.render_explanation(
        "This isn't just a MAC-to-port table like a generic switch model might suggest - it's "
        "specifically a MAC-to-port table **within a VLAN context**. Real switch implementations "
        "vary in exactly how they expose this, but the underlying principle - VLAN-scoped MAC "
        "learning - holds generally."
    )
    guidance_panel.render_next_step("You've established what happens within one VLAN. Now confront what happens between two different VLANs.")


_SECTION_RENDERERS = {
    "access_ports": _render_access_ports,
    "access_experiment": _render_access_experiment,
    "vlan_vs_subnet": _render_vlan_vs_subnet,
    "broadcast_domains": _render_broadcast_domains,
    "mac_table_vlan": _render_mac_table_vlan,
}