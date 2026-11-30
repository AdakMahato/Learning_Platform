"""VLAN fundamentals: the one-switch problem, VLAN IDs, and port membership.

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
from components.computer_networks.vlan_model import broadcast_recipients, can_communicate_l2

_DEPARTMENTS = ["Students", "Faculty", "Administration", "Guests"]
_DEFAULT_VLANS: list[dict[str, Any]] = [
    {"id": 10, "name": "Students"}, {"id": 20, "name": "Faculty"},
    {"id": 30, "name": "Administration"}, {"id": 40, "name": "Guests"},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_problem")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown vlan_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("vlan_fund_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("vlan_fund_instances", {})[instance_id] = True


# --- Section 1: The One-Switch Problem ------------------------------------


def _render_opening_problem(instance_id: str) -> None:
    st.markdown("#### 🏫 One Switch, Many Groups")
    guidance_panel.render_task_intro(
        "Look at this campus network - one physical switch, several groups of devices with real separation requirements.",
        why="This exact tension - one switch, multiple logically distinct groups - is what this entire Lab exists to solve.",
        look_for="Whether a separate physical switch for every group sounds like a realistic solution.",
    )
    _mark_interacted(instance_id)

    st.code("                SWITCH\n\nStudent PCs   Faculty PCs   Admin PCs   Server   Guest devices", language=None)
    st.markdown("**Requirements:**")
    st.markdown("- Students must **not** share the same logical network as Administration.")
    st.markdown("- Faculty should be separated from Students.")
    st.markdown("- Guests should have restricted access to internal systems.")

    st.markdown("**Do we need a separate physical switch for every group?**")
    answer = st.radio("Your answer", ["Yes, one switch per group", "No, there's a better way", "Not sure yet"],
                       key=f"vlan_fund_{instance_id}_opening", index=None)
    if answer:
        st.caption("Keep this in mind - the next section introduces exactly the mechanism that solves this.")

    guidance_panel.render_next_step("Meet the mechanism that makes one physical switch behave like several logical ones.")


# --- Section 2: What Problem Does a VLAN Solve --------------------------


def _render_what_problem(instance_id: str) -> None:
    st.markdown("#### 🔀 What Problem Does a VLAN Solve?")
    guidance_panel.render_task_intro(
        "Compare the same physical switch with and without VLANs.",
        why="This is the central mental model for this entire Lab - worth being completely clear on before anything else.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Without VLANs**")
        st.code("One switch\n  ↓\nOne broadcast domain\n\nStudents, Faculty,\nAdmin, Guests -\nall together", language=None)
    with col2:
        st.markdown("**With VLANs**")
        st.code("VLAN 10: Students\nVLAN 20: Faculty\nVLAN 30: Administration\nVLAN 40: Guests", language=None)

    st.info("**A VLAN (Virtual Local Area Network)** is a logical Layer-2 segmentation mechanism that lets devices on the same physical switching infrastructure be placed into separate logical broadcast domains.")

    guidance_panel.render_explanation(
        "One physical switch, multiple logical networks - that's the whole idea. The physical "
        "infrastructure (cables, switch hardware) stays exactly the same; what changes is which "
        "logical network each port's traffic belongs to."
    )
    guidance_panel.render_next_step("Build this yourself: create the VLANs this campus actually needs.")


# --- Section 3: VLAN Explorer (create VLANs) --------------------------


def _render_vlan_explorer(instance_id: str) -> None:
    st.markdown("#### 🛠️ VLAN Explorer")
    key = f"vlan_fund_{instance_id}_explorer"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Create the four VLANs this campus needs, then select one to see its details.",
            why="Building the VLAN list yourself - not just reading about it - makes the concept concrete.",
            look_for="That each VLAN is a completely independent logical network, distinguished only by its ID and configuration.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    vlans = st.session_state.setdefault(f"{key}_vlans", list(_DEFAULT_VLANS))
    selected = st.selectbox("Select a VLAN to inspect", [f"VLAN {v['id']} - {v['name']}" for v in vlans], key=f"{key}_select")
    selected_vlan = vlans[[f"VLAN {v['id']} - {v['name']}" for v in vlans].index(selected)]

    with st.container(border=True):
        st.markdown(f"**VLAN {selected_vlan['id']}**")
        st.markdown(f"Name: {selected_vlan['name']}")
        st.caption("Its broadcast domain includes only ports configured for this exact VLAN ID.")

    guidance_panel.render_explanation(
        "Each VLAN here is nothing more than a logical identifier plus a name - the actual "
        "segmentation happens when switch ports are assigned to it, which is exactly what comes next."
    )
    guidance_panel.render_next_step("Learn what these numeric VLAN IDs actually mean, and don't mean.")


# --- Section 4: VLAN IDs --------------------------------------------------


def _render_vlan_ids(instance_id: str) -> None:
    st.markdown("#### 🔢 VLAN IDs")
    key = f"vlan_fund_{instance_id}_ids"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try renaming a VLAN and changing its ID, then think about what these numbers actually represent.",
            why="It's tempting to assume VLAN IDs carry some universal meaning - they don't, and this matters for reading real network documentation correctly.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.table({"VLAN ID": [v["id"] for v in _DEFAULT_VLANS], "Name": [v["name"] for v in _DEFAULT_VLANS]})
    new_id = st.number_input("Try a different ID for the Students VLAN", min_value=2, max_value=4094, value=10, key=f"{key}_newid")
    st.caption(f"VLAN {new_id} - Students would work exactly the same way. The number itself carries no special meaning beyond identifying this VLAN within the switching context.")

    guidance_panel.render_explanation(
        "A **VLAN ID** identifies a VLAN within the switching context - it's an administrative "
        "identifier chosen by whoever designs the network, not a value with any inherent universal "
        "significance. VLAN 10 doesn't mean anything more special than \"the VLAN someone decided to "
        "number 10.\""
    )
    guidance_panel.render_next_step("See how a switch actually decides which VLAN a specific port belongs to.")


# --- Section 5: VLAN Membership -------------------------------------------

_MEMBERSHIP_PORTS: list[dict[str, Any]] = [
    {"port_id": "Port 1", "device": "Student PC", "vlan": 10},
    {"port_id": "Port 2", "device": "Student PC", "vlan": 10},
    {"port_id": "Port 3", "device": "Faculty PC", "vlan": 20},
    {"port_id": "Port 4", "device": "Admin PC", "vlan": 30},
]


def _render_vlan_membership(instance_id: str) -> None:
    st.markdown("#### 🔌 VLAN Membership")
    guidance_panel.render_task_intro(
        "Look at how each physical port is assigned to a VLAN.",
        why="A switch port's VLAN assignment is what actually determines which logical network a connected device belongs to.",
        look_for="That ports on completely different parts of the switch can share the same VLAN, while adjacent ports can be in different VLANs entirely.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Port": [p["port_id"] for p in _MEMBERSHIP_PORTS], "Device": [p["device"] for p in _MEMBERSHIP_PORTS],
        "VLAN": [p["vlan"] for p in _MEMBERSHIP_PORTS],
    })

    st.markdown("**Grouped by VLAN:**")
    for vlan_id in sorted({p["vlan"] for p in _MEMBERSHIP_PORTS}):
        members = [p["port_id"] for p in _MEMBERSHIP_PORTS if p["vlan"] == vlan_id]
        st.markdown(f"**VLAN {vlan_id}:** {', '.join(members)}")

    same_vlan = can_communicate_l2(_MEMBERSHIP_PORTS[0]["vlan"], _MEMBERSHIP_PORTS[1]["vlan"])
    st.caption(f"Port 1 and Port 2 share VLAN {_MEMBERSHIP_PORTS[0]['vlan']}, so they can communicate directly at Layer 2: {same_vlan}.")

    guidance_panel.render_explanation(
        "A switch port can be associated with a VLAN depending on its configuration - this "
        "association is exactly what determines a device's logical network membership, completely "
        "independent of where the port physically sits on the switch."
    )
    guidance_panel.render_next_step("Learn the specific port configuration mode used to connect an ordinary end device.")


_SECTION_RENDERERS = {
    "opening_problem": _render_opening_problem,
    "what_problem": _render_what_problem,
    "vlan_explorer": _render_vlan_explorer,
    "vlan_ids": _render_vlan_ids,
    "vlan_membership": _render_vlan_membership,
}