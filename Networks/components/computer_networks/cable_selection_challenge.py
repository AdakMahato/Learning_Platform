"""Cable category selection activity.

A guided, scenario-based activity - not a memorization table - where the
student picks an appropriate cable category for several different real
university locations, each with different requirements. Reuses
components.computer_networks.copper_explorer's own CABLE_CATEGORY_TERMS data (Cat5 through
Cat8) rather than maintaining a second copy of those specs.

    Story / Sandbox
          v
    Scenario bank (this module) - which category actually fits each
    location, and why
          v
    components.computer_networks.copper_explorer.CABLE_CATEGORY_TERMS - the underlying
    cable specs, reused rather than duplicated
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.copper_explorer import CABLE_CATEGORY_TERMS

_TERMS_BY_ID = {term["id"]: term for term in CABLE_CATEGORY_TERMS}

SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "dormitories",
        "location": "Student Dormitories",
        "requirement": "Everyday internet use - browsing, streaming, video calls - for individual rooms, on a tight budget across hundreds of rooms.",
        "acceptable": ["cat5e", "cat6"],
        "best": "cat5e",
        "reasoning": (
            "Dormitory traffic is everyday consumer usage, not sustained high-throughput work - "
            "Cat5e's 1 Gbps easily covers it, and its lower cost matters a lot when cabling hundreds "
            "of rooms. Cat6 would also work and adds some future headroom, but isn't required here."
        ),
    },
    {
        "id": "computer_labs",
        "location": "Computer Laboratories",
        "requirement": "Shared lab workstations doing normal coursework, with some headroom expected as software and file sizes grow over the years.",
        "acceptable": ["cat6", "cat6a"],
        "best": "cat6",
        "reasoning": (
            "A computer lab benefits from a bit more headroom than a dorm room, but doesn't need "
            "guaranteed full-distance 10 Gbps - Cat6 is a sensible middle ground, cheaper than Cat6a "
            "while still outperforming Cat5e."
        ),
    },
    {
        "id": "research_labs",
        "location": "Research Laboratories",
        "requirement": "Research workstations regularly transferring large datasets, sometimes to shared storage down the hall.",
        "acceptable": ["cat6a", "cat7"],
        "best": "cat6a",
        "reasoning": (
            "Large, regular data transfers benefit from reliable full-speed 10 Gbps at the full 100 m "
            "run - exactly what Cat6a is built for, at a much more practical cost and connector "
            "compatibility than Cat7."
        ),
    },
    {
        "id": "data_center",
        "location": "Data Center",
        "requirement": "Short switch-to-switch and switch-to-server runs needing the highest available speed, where every run is well under 30 m.",
        "acceptable": ["cat8"],
        "best": "cat8",
        "reasoning": (
            "This is exactly Cat8's intended use case: very short, high-speed equipment "
            "interconnects. Its 30 m practical limit, which would rule it out almost everywhere else "
            "in this scenario, doesn't matter at all inside a single data center room."
        ),
    },
]


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("cable_selection_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"answers": {}, "submitted": False}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    """Render the cable selection challenge.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)

    st.markdown("#### 🎯 Choose the Right Cable")
    guidance_panel.render_task_intro(
        "The university needs to connect four very different locations. Pick a cable category for "
        "each one, based on what that location actually needs.",
        why="\"Higher category is always better\" would make this trivial - but budget, distance, "
            "and actual requirements make some choices clearly better than others for each location.",
        look_for="What each location's *specific* requirement actually calls for, not just which "
            "cable has the highest numbers on paper.",
    )

    options = [term["name"] for term in CABLE_CATEGORY_TERMS]
    for scenario in SCENARIOS:
        with st.container(border=True):
            st.markdown(f"**{scenario['location']}**")
            st.caption(scenario["requirement"])
            key = f"cable_sel_{instance_id}_{scenario['id']}"
            choice = st.selectbox(
                "Cable category", options, key=key, index=None, placeholder="Choose one...",
            )
            if choice:
                state["answers"][scenario["id"]] = _id_from_name(choice)

    all_answered = len(state["answers"]) == len(SCENARIOS)
    if st.button("Submit Choices", key=f"cable_sel_{instance_id}_submit", disabled=not all_answered):
        state["submitted"] = True
    if not all_answered:
        st.caption("Choose a cable for every location before submitting.")

    if state["submitted"]:
        _render_feedback(state)


def _id_from_name(name: str) -> str:
    return next(term["id"] for term in CABLE_CATEGORY_TERMS if term["name"] == name)


def _render_feedback(state: dict[str, Any]) -> None:
    st.divider()
    st.markdown("###### 📋 Review")
    for scenario in SCENARIOS:
        chosen_id = state["answers"][scenario["id"]]
        chosen_term = _TERMS_BY_ID[chosen_id]
        if chosen_id == scenario["best"]:
            verdict, icon = "Great fit", "✅"
        elif chosen_id in scenario["acceptable"]:
            verdict, icon = "Workable, but not the best balance", "🟡"
        else:
            verdict, icon = "Not a great fit here", "⚠️"

        with st.container(border=True):
            st.markdown(f"**{scenario['location']}** - you chose {chosen_term['name']} {icon} {verdict}")
            st.markdown(scenario["reasoning"])
            if chosen_id not in scenario["acceptable"]:
                best_term = _TERMS_BY_ID[scenario["best"]]
                st.caption(f"Consider {best_term['name']} instead for this location.")

    with st.expander("📖 Learn more: this is a judgment call, not one fixed answer"):
        st.markdown(
            "More than one cable category is genuinely reasonable for most of these locations - "
            "\"acceptable\" answers above aren't wrong, just not the best available balance of cost "
            "and capability for that specific requirement. Real network design always involves this "
            "kind of trade-off, not a single lookup-table answer."
        )
    guidance_panel.render_next_step("Keep this same trade-off mindset in mind as you continue investigating the campus network design.")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("cable_selection_instances", {}).get(instance_id)
    return bool(state and state["submitted"])