"""Capstone services: DHCP scope validation, internal DNS design, and NAT
- genuinely composing subnet_calculator.validate_dhcp_scope, dns_model,
and nat_table.

    Workshop / Sandbox
          v
    components.computer_networks.capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.capstone_model import simulate_nat_mapping
from components.computer_networks.dns_model import parse_fqdn
from components.computer_networks.subnet_calculator import validate_dhcp_scope


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "dhcp_design")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown capstone_services section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("csvc_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("csvc_instances", {})[instance_id] = True


# --- Section 1: DHCP Scope Design (interactive, real validation) --------


def _render_dhcp_design(instance_id: str) -> None:
    st.markdown("#### 📡 DHCP Scope Design")
    key = f"csvc_{instance_id}_dhcp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Design a DHCP scope for the Engineering subnet (10.50.12.0/22) - a start and end address hosts can be assigned.",
            why="This satisfies R5 (hosts configure automatically) - but a scope has to actually fit inside its subnet correctly.",
            look_for="What happens if you accidentally include the network or broadcast address in your scope.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        start = st.text_input("Scope start", value="10.50.12.10", key=f"{key}_start")
    with col2:
        end = st.text_input("Scope end", value="10.50.15.254", key=f"{key}_end")

    try:
        result = validate_dhcp_scope(start, end, "10.50.12.0", 22)
        if result["valid"]:
            st.success("✅ DHCP scope validated - correctly contained within the subnet, avoiding the network/broadcast addresses.")
        else:
            st.error("❌ Issues found:")
            for issue in result["issues"]:
                st.markdown(f"- {issue}")
    except Exception:
        st.error("Enter valid IPv4 addresses for both scope boundaries.")

    guidance_panel.render_next_step("Design the internal DNS names users will actually type.")


# --- Section 2: DNS Design (interactive, real parse_fqdn) ---------------


def _render_dns_design(instance_id: str) -> None:
    st.markdown("#### 🌐 Internal DNS Design")
    key = f"csvc_{instance_id}_dns"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Design the internal hostnames for the university's services.",
            why="This satisfies R6 (users reach services by name, not raw IP) - directly reusing the DNS Workshop's own name-parsing logic.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    default_names = ["portal.northstar.edu", "mail.northstar.edu", "files.northstar.edu", "monitor.northstar.edu"]
    for name in default_names:
        parsed = parse_fqdn(name)
        st.code(f"{name}\n  hostname: {parsed['hostname']}\n  domain: {parsed['domain']}", language=None)

    st.markdown("**Record types needed:** A (IPv4), AAAA (IPv6), MX (mail), PTR (reverse lookups) where appropriate.")

    guidance_panel.render_next_step("Design how internal, private clients actually reach the Internet.")


# --- Section 3: NAT Design (interactive, real allocate_mapping) ---------


def _render_nat_design(instance_id: str) -> None:
    st.markdown("#### 🔁 Internet Access via NAT")
    key = f"csvc_{instance_id}_nat"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A client on the Engineering VLAN opens a connection to an external web server. Watch the real NAT mapping get allocated.",
            why="Private IPv4 addresses can't be routed on the public Internet - this is the actual mechanism that makes outbound access possible.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    inside_ip = st.text_input("Internal client IP", value="10.50.12.20", key=f"{key}_inside_ip")
    dest_ip = st.text_input("Destination (external) IP", value="93.184.216.34", key=f"{key}_dest_ip")

    mapping = simulate_nat_mapping(inside_ip, "51544", dest_ip, "443")
    st.code(f"Inside: {mapping['inside_ip']}:{mapping['inside_port']}\n  ↓ NAT ↓\nPublic: {mapping['public_ip']}:{mapping['public_port']}\n  → {mapping['destination_ip']}:{mapping['destination_port']}", language=None)

    st.info("**IPv6 clients don't need this** - with globally routable IPv6 addresses, IPv6 traffic reaches the Internet directly, filtered only by the firewall, not translated by NAT.")

    guidance_panel.render_next_step("With addressing, switching, routing, and core services designed, configure firewall policy and QoS.")


_SECTION_RENDERERS = {
    "dhcp_design": _render_dhcp_design,
    "dns_design": _render_dns_design,
    "nat_design": _render_nat_design,
}