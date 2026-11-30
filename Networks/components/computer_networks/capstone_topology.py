"""Capstone topology: VLAN design, STP/redundancy, and routing - genuinely
composing vlan_model, stp_model, and routing_fundamentals.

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
from components.computer_networks.capstone_model import resolve_route, validate_redundancy
from components.computer_networks.vlan_model import vlan_allowed_on_trunk


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "vlan_design")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown capstone_topology section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ctopo_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ctopo_instances", {})[instance_id] = True

_DEFAULT_VLANS = (
    {"id": 10, "name": "Administration"}, {"id": 20, "name": "Faculty"}, {"id": 30, "name": "Engineering"},
    {"id": 40, "name": "Student Labs"}, {"id": 50, "name": "Guest Wi-Fi"}, {"id": 60, "name": "Servers"},
    {"id": 70, "name": "Management"}, {"id": 80, "name": "VoIP"}, {"id": 90, "name": "CCTV"},
)


# --- Section 1: VLAN Design ------------------------------------------


def _render_vlan_design(instance_id: str) -> None:
    st.markdown("#### 🔀 VLAN Design")
    guidance_panel.render_task_intro(
        "Assign a VLAN ID to each department that needs Layer-2 segmentation.",
        why="This directly satisfies R4 (departments isolated by default) and R1 (Guest Wi-Fi separated from everything else).",
    )
    _mark_interacted(instance_id)

    st.table({"VLAN ID": [v["id"] for v in _DEFAULT_VLANS], "Department": [v["name"] for v in _DEFAULT_VLANS]})
    st.caption("VLAN IDs are a design choice, not a fixed requirement - these are one reasonable assignment, not the only correct one.")

    guidance_panel.render_next_step("Verify a trunk actually carries the VLANs it needs to.")


# --- Section 2: Trunk Validation (interactive, real vlan_model) ---------


def _render_trunk_validation(instance_id: str) -> None:
    st.markdown("#### 🔌 Trunk Validation")
    key = f"ctopo_{instance_id}_trunk"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A trunk link between the distribution and access switch is configured to allow only some VLANs. Check whether Engineering traffic can actually cross it.",
            why="A misconfigured trunk is a real, common failure this Capstone's Failure Lab will test directly.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    allowed = st.multiselect("VLANs allowed on this trunk", [v["id"] for v in _DEFAULT_VLANS], default=[10, 20, 40, 50, 60], key=f"{key}_allowed")
    check_vlan = st.selectbox("Check whether this VLAN can cross the trunk", [v["id"] for v in _DEFAULT_VLANS], index=2, key=f"{key}_check")

    result = vlan_allowed_on_trunk(check_vlan, allowed)
    if result:
        st.success(f"✅ VLAN {check_vlan} is allowed on this trunk.")
    else:
        st.error(f"❌ VLAN {check_vlan} is NOT in this trunk's allowed list - traffic for this VLAN cannot cross this link.")

    guidance_panel.render_next_step("Add redundant links between your core switches, and see what that actually requires.")


# --- Section 3: Redundancy / STP (interactive, real stp_model) -----------


def _render_redundancy(instance_id: str) -> None:
    st.markdown("#### 🌳 Redundancy and STP")
    key = f"ctopo_{instance_id}_redundancy"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Add a second link between your two core switches for redundancy, then check what that actually creates.",
            why="This satisfies R7 (a single link failure shouldn't take down a department) - but redundant Layer-2 links create a real problem you already know how to solve.",
            look_for="Whether adding the redundant link creates a loop, and which switch would actually win the root-bridge election.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    add_redundant_link = st.checkbox("Add a second (redundant) link between Core-1 and Core-2", value=True, key=f"{key}_redundant")
    nodes = ["Core-1", "Core-2", "Distribution-1"]
    edges = [("Core-1", "Distribution-1"), ("Core-2", "Distribution-1")]
    if add_redundant_link:
        edges.append(("Core-1", "Core-2"))

    switches = [{"name": "Core-1", "priority": 32768, "mac": "AA:AA:AA:AA:AA:01"}, {"name": "Core-2", "priority": 4096, "mac": "BB:BB:BB:BB:BB:02"}]
    result = validate_redundancy(nodes, edges, switches)

    st.code(f"Edges: {edges}", language=None)
    if result["has_redundant_loop"]:
        st.warning(f"⚠️ A Layer-2 loop exists in this topology. STP is required. Root bridge would be: **{result['root_bridge']['name']}** (lowest priority wins).")
    else:
        st.info("No loop present with this link set.")

    guidance_panel.render_next_step("With switching and redundancy designed, configure how traffic actually routes between subnets.")


# --- Section 4: Routing (interactive, real longest-prefix match) --------


def _render_routing(instance_id: str) -> None:
    st.markdown("#### 🧭 Routing Table Review")
    key = f"ctopo_{instance_id}_routing"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Given a real routing table, determine which route a router actually selects for a specific destination.",
            why="This is genuine longest-prefix-match logic - the same engine from Inside the Router - not a lookup you can guess without reasoning.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    routes = [("10.50.0.0", 16), ("10.50.22.0", 24), ("0.0.0.0", 0)]
    st.table({"Network": [f"{n}/{p}" for n, p in routes]})

    destination = st.text_input("Destination IP to resolve", value="10.50.22.10", key=f"{key}_dest")
    try:
        result = resolve_route(destination, routes)
        if result["matched"]:
            st.success(f"Selected route: **{result['route']}** (the most specific/longest matching prefix).")
        else:
            st.error("No route matches this destination at all - not even the default route.")
    except Exception:
        st.error("Enter a valid IPv4 address.")

    guidance_panel.render_next_step("With switching, redundancy, and routing designed, configure the services running on top of this network.")


_SECTION_RENDERERS = {
    "vlan_design": _render_vlan_design,
    "trunk_validation": _render_trunk_validation,
    "redundancy": _render_redundancy,
    "routing": _render_routing,
}