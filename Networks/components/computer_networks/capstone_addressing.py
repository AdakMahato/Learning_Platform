"""Capstone address planning: real VLSM allocation with visible
calculations, IPv6 /64 planning, and validation.

    Workshop / Sandbox
          v
    components.computer_networks.capstone_model (composes subnet_calculator + ipv6_model)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.capstone_model import PROJECT_BRIEF, build_ipv4_address_plan, validate_address_plan, validate_ipv6_plan
from components.computer_networks.subnet_calculator import minimum_prefix_for


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "ipv4_calculation")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown capstone_addressing section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("caddr_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("caddr_instances", {})[instance_id] = True


# --- Section 1: IPv4 Prefix Calculation (worked, then interactive) --------


def _render_ipv4_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 How Many Host Bits Does Engineering Need?")
    key = f"caddr_{instance_id}_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Engineering needs 600 hosts. Work out the required prefix length yourself before checking.",
            why="This exact derivation - not just picking a prefix from a dropdown - is the real engineering skill.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    hosts_needed = st.number_input("Hosts required", min_value=1, value=600, key=f"{key}_hosts")
    st.markdown("**Try host-bit values yourself:**")
    for h in range(8, 12):
        capacity = 2 ** h - 2
        marker = "✅" if capacity >= hosts_needed else "❌"
        st.code(f"H = {h}: 2^{h} - 2 = {capacity}  {marker} {'enough' if capacity >= hosts_needed else 'not enough'}", language=None)

    required_prefix = minimum_prefix_for(hosts_needed)
    st.success(f"Minimum prefix needed for {hosts_needed} hosts: **/{required_prefix}** (via subnet_calculator.minimum_prefix_for - the same engine from the Subnetting Lab).")

    guidance_panel.render_next_step("Apply this exact calculation to every department at once, and see the real VLSM allocation.")


# --- Section 2: Full VLSM Allocation (real, via capstone_model) -----------


def _render_vlsm_allocation(instance_id: str) -> None:
    st.markdown("#### 📋 The Full Address Plan")
    key = f"caddr_{instance_id}_vlsm"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Every department's subnet, allocated in one pass against the real base network - using the exact same VLSM algorithm from the Subnetting Lab.",
            why="This is a genuine largest-first VLSM allocation, not a lookup table - change the department sizes and this would genuinely recompute.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    plan = build_ipv4_address_plan()
    st.table({
        "Department": [p["name"] for p in plan],
        "Network": [f"{p.get('network', 'ERROR')}/{p.get('prefix', '')}" for p in plan],
        "Usable Range": [f"{p.get('first_usable', '-')} - {p.get('last_usable', '-')}" for p in plan],
        "Capacity": [str(p.get("capacity", "-")) for p in plan],
        "Required": [str(p["hosts"]) for p in plan],
    })

    result = validate_address_plan(plan)
    if result["valid"]:
        st.success("✅ Address plan validated: no overlaps, every department has sufficient capacity.")
    else:
        st.error("❌ Issues found:")
        for issue in result["issues"]:
            st.markdown(f"- {issue}")

    guidance_panel.render_next_step("Design the IPv6 side of this same address plan.")


# --- Section 3: IPv6 Planning (interactive) -------------------------------


def _render_ipv6_planning(instance_id: str) -> None:
    st.markdown("#### 🌍 IPv6 /64 Planning")
    key = f"caddr_{instance_id}_ipv6"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"From {PROJECT_BRIEF['ipv6_allocation']}, assign a /64 to each department that needs one.",
            why="A /64 per LAN is the standard IPv6 allocation size - large enough that host-count math (unlike IPv4) essentially never matters again.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    default_assignments = {"Administration": "2001:db8:5000:10::/64", "Faculty": "2001:db8:5000:20::/64", "Engineering": "2001:db8:5000:30::/64", "Servers": "2001:db8:5000:60::/64"}
    st.markdown("**Proposed assignments:**")
    assignments = {}
    for name, default in default_assignments.items():
        assignments[name] = st.text_input(name, value=default, key=f"{key}_{name}")

    result = validate_ipv6_plan(assignments)
    if result["valid"]:
        st.success("✅ IPv6 plan validated: every prefix is unique and correctly formed.")
    else:
        st.error("❌ Issues found:")
        for issue in result["issues"]:
            st.markdown(f"- {issue}")

    guidance_panel.render_next_step("With addressing designed, move on to building the actual switching/routing topology.")


_SECTION_RENDERERS = {
    "ipv4_calculation": _render_ipv4_calculation,
    "vlsm_allocation": _render_vlsm_allocation,
    "ipv6_planning": _render_ipv6_planning,
}