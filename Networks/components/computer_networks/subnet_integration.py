"""Subnetting's connections to DHCP scopes, routing, summarization, and private addressing.

    Lab / Sandbox
          v
    components.computer_networks.subnet_calculator - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.routing_fundamentals import can_summarize, longest_prefix_match
from components.computer_networks.subnet_calculator import (
    broadcast_address, network_address, usable_hosts, usable_range, validate_dhcp_scope,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "dhcp_scope_planning")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown subnet_integration section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("subnet_integration_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("subnet_integration_instances", {})[instance_id] = True


# --- Section 1: DHCP Scope Planning ---------------------------------------


def _render_dhcp_scope_planning(instance_id: str) -> None:
    st.markdown("#### 📡 DHCP Scope Planning")
    key = f"subnet_integ_{instance_id}_dhcp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Propose a DHCP scope (start and end address) for subnet 192.168.10.64/26, then validate it.",
            why="Connects directly back to the DHCP Puzzle - a scope has to fit entirely inside its subnet's usable range.",
            look_for="Whether your proposed range avoids the network and broadcast addresses.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    network, prefix = "192.168.10.64", 26
    first, last = usable_range(network, prefix)
    st.markdown(f"**Subnet:** `{network}/{prefix}`  •  **Usable range:** `{first}` - `{last}`")

    col1, col2 = st.columns(2)
    with col1:
        start = st.text_input("Scope start", value="192.168.10.65", key=f"{key}_start")
    with col2:
        end = st.text_input("Scope end", value="192.168.10.100", key=f"{key}_end")

    if st.button("Validate scope", key=f"{key}_check"):
        result = validate_dhcp_scope(start, end, network, prefix)
        if result["valid"]:
            st.success(f"Valid DHCP scope - {end} minus {start} plus 1 addresses available for lease.")
        else:
            for issue in result["issues"]:
                st.error(issue)

    guidance_panel.render_explanation(
        "A DHCP scope is just a *subset* of a subnet's usable range - it can be smaller (reserving "
        "some addresses for static assignment) but it can never legitimately include the network or "
        "broadcast address, or extend beyond the subnet's own boundaries."
    )
    guidance_panel.render_next_step("See how subnetting connects to routing, which you learned in an earlier story.")


# --- Section 2: Routing Connection ----------------------------------------


def _render_routing_connection(instance_id: str) -> None:
    st.markdown("#### 🧭 Subnetting and Routing")
    guidance_panel.render_task_intro(
        "See how a router's routing table entries are really just subnets you now know how to calculate.",
        why="Every route you saw in the routing story was a network/prefix pair - exactly what this Lab teaches you to derive.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Destination": ["192.168.10.0/26", "192.168.10.64/27", "192.168.10.96/28"],
        "Next hop": ["connected", "10.0.0.2", "10.0.0.2"],
    })
    st.caption("Every one of these entries is a subnet - the same network/prefix pairs this Lab has been calculating throughout.")

    guidance_panel.render_explanation(
        "A routing table isn't a separate, unrelated skill from subnetting - it's subnetting applied "
        "to real infrastructure. Every entry names a subnet by exactly the same network address and "
        "prefix length you've been calculating this entire Lab."
    )
    guidance_panel.render_next_step("See a real longest-prefix-match decision, using subnets exactly like the ones you've calculated.")


# --- Section 3: Longest-Prefix Match Connection -----------------------


def _render_lpm_connection(instance_id: str) -> None:
    st.markdown("#### 🔍 Longest-Prefix Match, Revisited")
    guidance_panel.render_task_intro(
        "Look up 192.168.10.130 against this routing table and determine which route wins.",
        why="This is the exact mechanism from the routing story - now applied to subnets you understand at a deeper, calculation level.",
    )
    _mark_interacted(instance_id)

    routes = [("192.168.10.0", 24), ("192.168.10.128", 26)]
    destination = "192.168.10.130"
    best = longest_prefix_match(destination, routes)

    for net, plen in routes:
        st.code(f"{net}/{plen}", language=None)
    st.markdown(f"**Looking up `{destination}`:** matches **{best[0]}/{best[1]}** (the more specific route).")

    guidance_panel.render_explanation(
        "You calculated exactly this kind of subnet boundary earlier in this Lab - 192.168.10.128/26 "
        "covers 128-191, which includes .130, and it's more specific than the broad /24 route, so it "
        "wins under longest-prefix matching."
    )
    guidance_panel.render_next_step("Learn one more way calculated subnets connect back to routing: combining several into one summary route.")


# --- Section 4: Summarization Connection ------------------------------


def _render_summarization_connection(instance_id: str) -> None:
    st.markdown("#### 📦 Subnetting and Summarization")
    guidance_panel.render_task_intro(
        "Check whether four of your calculated /26 subnets can be combined back into one summary route.",
        why="Summarization is subnetting's own inverse - and it only works when the subnets are contiguous and properly aligned, exactly like the boundaries you calculated earlier.",
    )
    _mark_interacted(instance_id)

    subnets = [("192.168.10.0", 26), ("192.168.10.64", 26), ("192.168.10.128", 26), ("192.168.10.192", 26)]
    for net, plen in subnets:
        st.code(f"{net}/{plen}", language=None)
    valid, explanation = can_summarize(subnets, 24)
    st.success(explanation) if valid else st.error(explanation)

    guidance_panel.render_explanation(
        "These four /26 subnets are exactly the four equal pieces a /24 divides into - which is why "
        "they can be losslessly recombined into a single /24 summary route. Subnetting divides; "
        "summarization (when the pieces are contiguous and properly aligned) reunites."
    )
    guidance_panel.render_next_step("With subnetting connected to DHCP, routing, and summarization, look at address planning in the broader context of private addressing.")


# --- Section 5: Private Addressing -----------------------------------------


def _render_private_addressing(instance_id: str) -> None:
    st.markdown("#### 🏠 Private Addressing, Revisited")
    guidance_panel.render_task_intro(
        "Consider why the university's address plan throughout this Lab has used 192.168.10.0/24 specifically.",
        why="Connects directly back to the NAT Investigation - private address ranges are exactly what internal address plans like this one are built from.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Private IPv4 ranges (from the NAT Investigation):**")
    st.code("10.0.0.0/8\n172.16.0.0/12\n192.168.0.0/16", language=None)
    st.caption("192.168.10.0/24 falls within 192.168.0.0/16 - a private range, reused internally without needing globally-unique public addresses for every device.")

    guidance_panel.render_explanation(
        "Every subnetting exercise throughout this Lab has used private address space specifically - "
        "exactly why an organization can freely design and redesign its internal address plan (as "
        "you've been doing) without needing to coordinate with anyone outside its own network, "
        "connecting directly back to why NAT exists in the first place."
    )
    guidance_panel.render_next_step("See the complete resulting address plan visualized as one picture.")


# --- Section 6: Address Space Visualizer -----------------------------------


def _render_address_space_visualizer(instance_id: str) -> None:
    st.markdown("#### 🗺️ The Complete Address Plan")
    guidance_panel.render_task_intro(
        "Look at the university's full VLSM plan as one complete picture.",
        why="Seeing the whole design at once - not one subnet at a time - is what a real network engineer actually has to reason about.",
    )
    _mark_interacted(instance_id)

    from components.computer_networks.subnet_calculator import allocate_vlsm
    requirements = [
        {"name": "Computer Lab", "hosts": 60}, {"name": "Guest Wi-Fi", "hosts": 40},
        {"name": "Administration", "hosts": 25}, {"name": "Faculty", "hosts": 25},
        {"name": "CCTV", "hosts": 20}, {"name": "Servers", "hosts": 10},
    ]
    results = allocate_vlsm("192.168.10.0", 24, requirements)
    st.table({
        "Department": [r["name"] for r in results], "Subnet": [f"{r['network']}/{r['prefix']}" for r in results],
        "Capacity": [r["capacity"] for r in results], "Actually needed": [r["hosts"] for r in results],
    })

    guidance_panel.render_explanation(
        "Every value in this table was derived, calculation by calculation, throughout this Lab - "
        "nothing here is a separately-invented example. This is the actual deliverable of a real "
        "address-planning exercise: a complete, non-overlapping, appropriately-sized subnet plan."
    )
    guidance_panel.render_next_step("Time to practice everything without any calculator assistance, then take on two independent design challenges.")


_SECTION_RENDERERS = {
    "dhcp_scope_planning": _render_dhcp_scope_planning,
    "routing_connection": _render_routing_connection,
    "lpm_connection": _render_lpm_connection,
    "summarization_connection": _render_summarization_connection,
    "private_addressing": _render_private_addressing,
    "address_space_visualizer": _render_address_space_visualizer,
}