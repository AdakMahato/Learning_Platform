"""Educational media decision tool.

Lets a student specify requirements (distance, capacity, mobility,
environment, installation constraints, reliability, budget) and see how
each candidate transmission technology stacks up - without ever declaring
a single "correct" answer. Built entirely on plain Streamlit widgets and
components.guidance_panel; the "scoring" below is a small, explicitly
illustrative rule-of-thumb table, not a real engineering decision engine.

This is meant to be genuinely reusable inside the later "Connect the
Campus" story - the requirement inputs and technology roster are both
plain, config-free data owned by this module, not hard-coded to any one
scenario.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

# Each technology's rough fit (1-5, illustrative only) against each
# requirement dimension - a simplified rule-of-thumb table, not a
# real engineering scoring system.
_TECHNOLOGIES: dict[str, dict[str, Any]] = {
    "Copper (twisted-pair)": {
        "icon": "🔌",
        "distance_fit": {"Short (<100 m)": 5, "Medium (100 m - 1 km)": 2, "Long (>1 km)": 1},
        "capacity": 3, "mobility": 1, "interference_resistance": 2,
        "install_ease": 5, "reliability": 4, "relative_cost": 5,
        "strengths": "Inexpensive, easy to install, familiar equipment, good for short in-building runs.",
        "limitations": "Limited to roughly 100 m per run; more susceptible to electromagnetic interference than fiber.",
    },
    "Fiber optic": {
        "icon": "💡",
        "distance_fit": {"Short (<100 m)": 4, "Medium (100 m - 1 km)": 5, "Long (>1 km)": 5},
        "capacity": 5, "mobility": 1, "interference_resistance": 5,
        "install_ease": 2, "reliability": 5, "relative_cost": 2,
        "strengths": "Very high capacity, long distance, immune to electromagnetic interference.",
        "limitations": "Higher material/installation cost and skill required; not mobile.",
    },
    "Wi-Fi": {
        "icon": "📶",
        "distance_fit": {"Short (<100 m)": 5, "Medium (100 m - 1 km)": 2, "Long (>1 km)": 1},
        "capacity": 3, "mobility": 5, "interference_resistance": 2,
        "install_ease": 4, "reliability": 3, "relative_cost": 4,
        "strengths": "No cable needed for end devices, supports mobility, quick to deploy.",
        "limitations": "Shared medium, sensitive to interference/obstacles, limited range.",
    },
    "Point-to-point microwave": {
        "icon": "🗼",
        "distance_fit": {"Short (<100 m)": 2, "Medium (100 m - 1 km)": 5, "Long (>1 km)": 4},
        "capacity": 4, "mobility": 1, "interference_resistance": 3,
        "install_ease": 2, "reliability": 3, "relative_cost": 3,
        "strengths": "Fast to deploy over distances too far for cable, no trenching/cabling required.",
        "limitations": "Requires clear line of sight and precise alignment; weather-sensitive at some frequencies.",
    },
    "Cellular": {
        "icon": "📱",
        "distance_fit": {"Short (<100 m)": 2, "Medium (100 m - 1 km)": 4, "Long (>1 km)": 4},
        "capacity": 3, "mobility": 5, "interference_resistance": 3,
        "install_ease": 5, "reliability": 3, "relative_cost": 3,
        "strengths": "Wide-area mobility, no infrastructure to install if coverage already exists.",
        "limitations": "Shared, carrier-dependent capacity; ongoing service cost; coverage-dependent.",
    },
    "Satellite": {
        "icon": "🛰️",
        "distance_fit": {"Short (<100 m)": 1, "Medium (100 m - 1 km)": 2, "Long (>1 km)": 5},
        "capacity": 2, "mobility": 3, "interference_resistance": 2,
        "install_ease": 3, "reliability": 3, "relative_cost": 2,
        "strengths": "Works essentially anywhere, including locations with no other infrastructure at all.",
        "limitations": "Higher latency (especially GEO), typically lower capacity and higher cost than ground options.",
    },
}


def render(config: dict[str, Any] | None = None) -> None:
    """Render the media decision tool.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧭 Media Decision Tool")
    guidance_panel.render_task_intro(
        "Describe a real connectivity need, then compare how each candidate technology actually "
        "fits it - side by side, with trade-offs, not a single \"correct\" answer.",
        why="Real network design is a series of trade-offs, not a lookup table with one right "
            "answer - this tool won't pick for you.",
        look_for="Where a technology that looks great on one dimension falls short on another.",
    )

    col1, col2 = st.columns(2)
    with col1:
        distance = st.selectbox("Distance", ["Short (<100 m)", "Medium (100 m - 1 km)", "Long (>1 km)"], key=f"mdt_{instance_id}_distance")
        capacity_need = st.select_slider("Desired capacity", ["Low", "Medium", "High"], value="Medium", key=f"mdt_{instance_id}_capacity")
        mobility_need = st.select_slider("Mobility need", ["Fixed", "Some", "Highly mobile"], value="Fixed", key=f"mdt_{instance_id}_mobility")
    with col2:
        interference_env = st.select_slider("Interference / environment", ["Low", "Medium", "High"], value="Medium", key=f"mdt_{instance_id}_interference")
        install_constraint = st.select_slider("Installation constraints", ["Flexible", "Some limits", "Very constrained"], value="Some limits", key=f"mdt_{instance_id}_install")
        reliability_need = st.select_slider("Reliability requirement", ["Best-effort", "Standard", "Mission-critical"], value="Standard", key=f"mdt_{instance_id}_reliability")

    _mark_interacted(instance_id)

    st.divider()
    st.markdown("###### How each technology fits your requirements")
    for name, tech in _TECHNOLOGIES.items():
        with st.container(border=True):
            st.markdown(f"**{tech['icon']} {name}**")
            distance_score = tech["distance_fit"][distance]
            cols = st.columns(4)
            cols[0].metric("Distance fit", f"{distance_score}/5")
            cols[1].metric("Capacity", f"{tech['capacity']}/5")
            cols[2].metric("Mobility", f"{tech['mobility']}/5")
            cols[3].metric("Interference resistance", f"{tech['interference_resistance']}/5")
            st.markdown(f"✅ **Strengths:** {tech['strengths']}")
            st.markdown(f"⚠️ **Limitations:** {tech['limitations']}")

    guidance_panel.render_observation(
        "No technology scores highest on every dimension at once - the requirements you set above "
        "make some trade-offs matter more than others."
    )
    guidance_panel.render_explanation(
        "This is exactly why real network design involves judgment, not a lookup table: a fiber link "
        "might be the objectively best-performing option and still be the wrong choice if the budget "
        "or installation constraints rule it out."
    )
    with st.expander("📖 Learn more: this is an illustrative rule-of-thumb comparison"):
        st.markdown(
            "The 1-5 scores above are simplified, illustrative ratings meant to highlight relative "
            "trade-offs - not a precise engineering scoring model. A real decision would also weigh "
            "specific vendor equipment, exact site conditions, and organizational priorities this tool "
            "doesn't have access to."
        )
    st.markdown("###### Your decision")
    st.text_area(
        "Based on the comparison above, which technology would you choose, and why?",
        key=f"mdt_{instance_id}_decision", height=100,
    )
    guidance_panel.render_next_step("There's no single right answer here - the goal is a reasoned choice you can defend.")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("media_decision_tool_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("media_decision_tool_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True