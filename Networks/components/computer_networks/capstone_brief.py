"""The Capstone project brief, constraints, and requirement -> technical
objective translation - Phase A's guided entry point.

    Workshop / Sandbox
          v
    components.computer_networks.capstone_model (the real project brief + requirements)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.capstone_model import PROJECT_BRIEF


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "project_brief")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown capstone_brief section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("cbrief_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("cbrief_instances", {})[instance_id] = True


# --- Section 1: Project Brief -----------------------------------------


def _render_project_brief(instance_id: str) -> None:
    st.markdown(f"#### 🏛️ {PROJECT_BRIEF['organization']}")
    guidance_panel.render_task_intro(
        "You are the network engineer. Northstar University has commissioned a new campus network. Read the brief carefully before designing anything.",
        why="Every design decision from here forward should trace back to something in this brief - not to what feels technically impressive.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Departments and expected device counts:**")
    st.table({
        "Group": [d["name"] for d in PROJECT_BRIEF["departments"]],
        "Devices/Users": [d["hosts"] for d in PROJECT_BRIEF["departments"]],
    })

    guidance_panel.render_next_step("Review the real engineering constraints you'll be designing under.")


# --- Section 2: Project Constraints --------------------------------------


def _render_constraints(instance_id: str) -> None:
    st.markdown("#### 💰 Project Constraints")
    guidance_panel.render_task_intro(
        "Review the real limits on this project.",
        why="A good design satisfies requirements, capacity, resilience, security, manageability, scalability, and cost - all at once. No design is perfect; trade-offs matter.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Constraint": ["Budget", "Max core switches", "IPv4 allocation", "IPv6 allocation", "WAN capacity"],
        "Value": [f"₹{PROJECT_BRIEF['budget']:,}", str(PROJECT_BRIEF["max_core_switches"]),
                  f"{PROJECT_BRIEF['ipv4_allocation']['network']}/{PROJECT_BRIEF['ipv4_allocation']['prefix']}",
                  PROJECT_BRIEF["ipv6_allocation"], f"{PROJECT_BRIEF['wan_capacity_mbps']} Mbps"],
    })
    st.error("**You cannot simply make everything unlimited.** Every design decision from here forward has to work within these real constraints.")

    guidance_panel.render_next_step("Translate the client's plain-language requirements into technical objectives.")


# --- Section 3: Requirements -> Objectives (interactive) -----------------


def _render_requirements_translation(instance_id: str) -> None:
    st.markdown("#### 📐 Requirements → Technical Objectives")
    key = f"cbrief_{instance_id}_translation"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "For each client requirement, identify the general technical objective needed to satisfy it - before checking the real answer.",
            why="This translation step is the actual engineering skill - clients describe problems in plain language, not protocol names.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for req in PROJECT_BRIEF["requirements"]:
        st.markdown(f"**{req['id']}: \"{req['text']}\"**")
        with st.expander("What technical objective does this map to?"):
            st.success(req["objective"])
        st.divider()

    guidance_panel.render_next_step("With the brief, constraints, and requirements clear, begin real address planning.")


_SECTION_RENDERERS = {
    "project_brief": _render_project_brief,
    "constraints": _render_constraints,
    "requirements_translation": _render_requirements_translation,
}