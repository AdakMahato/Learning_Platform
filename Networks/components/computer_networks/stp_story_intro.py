"""Story opening: the single link, adding redundancy, and discovering the loop.

    Story / Sandbox
          v
    components.computer_networks.stp_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.stp_model import has_loop


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "single_link")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown stp_story_intro section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("stp_intro_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("stp_intro_instances", {})[instance_id] = True


# --- Section 1: Single Link -------------------------------------------


def _render_single_link(instance_id: str) -> None:
    st.markdown("#### 🏫 University Network")
    guidance_panel.render_task_intro(
        "You're a junior network engineer for the university. Look at the current design connecting the two buildings.",
        why="You'll spend the rest of this story returning to this exact scenario.",
        look_for="Whether anything about this design looks risky, even though it's currently working fine.",
    )
    _mark_interacted(instance_id)

    st.code("Building A          Building B\n\nSwitch A ─────1 Gbps───── Switch B", language=None)
    st.success("Link: UP ✅  •  Users: ONLINE ✅")

    st.markdown("**What is the problem with this design, if anything?**")
    answer = st.radio("Your answer", ["Nothing - it's working fine", "There's a real risk, even though it's working now", "Not sure"],
                       key=f"stp_intro_{instance_id}_single", index=None)
    if answer:
        st.caption("Keep this in mind for the next screen.")

    guidance_panel.render_next_step("See exactly what happens if this one link ever fails.")


# --- Section 2: Single Point of Failure -----------------------------


def _render_single_point_of_failure(instance_id: str) -> None:
    st.markdown("#### ⚠️ Single Point of Failure")
    guidance_panel.render_task_intro(
        "Simulate the current link failing.",
        why="Seeing the actual consequence, not just being told 'this is risky,' is what makes the administrator's next request make sense.",
    )
    _mark_interacted(instance_id)

    if st.button("💥 Simulate link failure", key=f"stp_intro_{instance_id}_fail"):
        st.session_state[f"stp_intro_{instance_id}_failed"] = True

    if st.session_state.get(f"stp_intro_{instance_id}_failed"):
        st.code("Switch A    ✗    Switch B", language=None)
        st.error("Building A and Building B are now completely disconnected. There is only one physical path, and it just failed.")

    st.info("**Single point of failure:** a single component whose failure disrupts the entire system, with nothing else to take over.")
    guidance_panel.render_next_step("The network administrator has exactly this concern - see what they ask you to do.")


# --- Section 3: Add Redundant Link -----------------------------------


def _render_add_redundancy(instance_id: str) -> None:
    st.markdown("#### 📨 A Message From the Network Administrator")
    key = f"stp_intro_{instance_id}_redundancy"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Read the administrator's request, then add the second link.",
            why="This is the obvious, textbook-correct engineering move - which makes what happens next genuinely surprising.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.info("**\"We've identified a single point of failure. Add a second link between the switches so the network still works if one cable fails.\"**")

    if st.button("➕ Add redundant link", key=f"{key}_add"):
        st.session_state[f"{key}_added"] = True

    if st.session_state.get(f"{key}_added"):
        st.code("Switch A ══════════ Switch B\n         ╲          ╱\n          ╲        ╱\n           (Link 1 + Link 2)", language=None)
        st.success("Link 1: UP  •  Link 2: UP")
        st.markdown("**Does this look better?**")
        answer = st.radio("Your answer", ["Yes, clearly more reliable", "No", "Not sure"], key=f"{key}_opinion", index=None)
        if answer == "Yes, clearly more reliable":
            st.caption("Reasonable instinct - redundancy sounds good. But something unexpected is about to happen.")

    guidance_panel.render_next_step("Test the new design with something as simple as a single broadcast.")


# --- Section 4: First Broadcast Experiment ----------------------------


def _render_first_broadcast(instance_id: str) -> None:
    st.markdown("#### 📡 First Broadcast Experiment")
    key = f"stp_intro_{instance_id}_broadcast"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send one broadcast from a PC connected to Switch A, and watch where it actually goes.",
            why="A single, simple broadcast is enough to reveal the problem redundancy just introduced.",
            look_for="Whether the broadcast ever comes back to where it started.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    if st.button("📡 Send broadcast from PC", key=f"{key}_send"):
        loop = has_loop(["A", "B"], [("A", "B"), ("A", "B")])
        st.session_state[f"{key}_loop"] = loop

    if f"{key}_loop" in st.session_state:
        st.code("PC → Switch A\n  ↓ (Link 1)          ↓ (Link 2)\nSwitch B ←──────────── Switch B\n\nThe frame arrives at Switch B twice - once via each link.", language=None)
        st.warning("The frame that arrived via Link 1 can be forwarded back toward Switch A via Link 2 - and vice versa.")
        st.markdown("**What do you think happens if the frame keeps finding another path?**")
        answer = st.radio("Your prediction", ["It eventually stops on its own", "It could keep circulating", "Switches automatically prevent this"],
                           key=f"{key}_predict", index=None)
        if answer == "It could keep circulating":
            st.success("That's exactly right - see the next section.")

    guidance_panel.render_next_step("Watch this circulation happen directly, frame by frame.")


_SECTION_RENDERERS = {
    "single_link": _render_single_link,
    "single_point_of_failure": _render_single_point_of_failure,
    "add_redundancy": _render_add_redundancy,
    "first_broadcast": _render_first_broadcast,
}