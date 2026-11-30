"""The reusable "How to Read a Network Path" tutorial.

Teaches the general skill of reading a network-path visualization -
source, destination, intermediate devices, links, direction, and what a
highlighted path means - exactly once per browser session, on a small
fixed example network (laptop -> switch -> router -> server). Every
mission that embeds components.computer_networks.network_graph for its own task-specific
purpose can call render(config, compact=True) afterward: a small
selector + highlighted path, with a "How to read this path?" control that
reopens the full walkthrough on demand, never forced.

This module owns no graph rendering or path logic itself - every step
below drives the real components.computer_networks.network_graph instance via its existing
public API (get_model, set_highlight), the same functions any other
component uses to interoperate with the graph. There is exactly one
network-graph renderer in this codebase; this file is a teaching layer on
top of it, not a second one.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import network_graph

_TUTORIAL_INSTANCE_ID = "path_tutorial_demo"

_STEPS: tuple[dict[str, Any], ...] = (
    {
        "title": "The Source Device",
        "source": "laptop", "destination": None,
        "text": "This is the **source** - the device that starts sending data. Here, the Laptop wants to reach the Server.",
    },
    {
        "title": "The Destination Device",
        "source": "laptop", "destination": "server",
        "text": "This is the **destination** - the device the data is ultimately headed toward. The Server is what the Laptop is trying to reach.",
    },
    {
        "title": "Intermediate Devices",
        "source": "laptop", "destination": "server",
        "text": "Between source and destination sit **intermediate devices** - here, a Switch and a Router. Data passes through each one on its way, without either being the actual source or destination.",
    },
    {
        "title": "Links",
        "source": "laptop", "destination": "server",
        "text": "Each line connecting two devices is a **link** - a physical or logical connection data can travel across. A path is really just a sequence of links, end to end.",
    },
    {
        "title": "Direction of Traffic",
        "source": "laptop", "destination": "server",
        "text": "Data flows **from source toward destination** - Laptop → Switch → Router → Server, in that order. A reply would travel the reverse direction.",
    },
    {
        "title": "The Highlighted Path",
        "source": "laptop", "destination": "server",
        "text": "The highlighted line **is** the actual path this data takes - every intermediate hop it passes through. This is exactly what you'll see highlighted whenever you pick a source and destination in later activities.",
    },
)


def render(config: dict[str, Any] | None = None) -> None:
    """Render the path-reading experience for one embedded network graph.

    config:
        instance_id: namespaces state (default "default"). This is the ID
            used for the embedded components.computer_networks.network_graph instance itself
            - pass the SAME instance_id a mission already uses for its own
            task-specific graph to teach path-reading on that exact graph,
            or a fresh one to keep the tutorial's example network separate.
        nodes / links: optional, forwarded to components.computer_networks.network_graph
            exactly as-is (same top-level shape network_graph.render()
            itself expects - NOT nested under a "network" key). Omit both
            to use network_graph's small default educational network
            (laptop -> switch -> router -> server), which is what the full
            first-time tutorial always uses regardless of what's passed
            here, since it teaches on its own fixed example.
        force_tutorial: if True, show the full walkthrough regardless of
            whether it's been seen before - this is what the "How to read
            this path?" replay control sets.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    force_tutorial = bool(config.get("force_tutorial", False))

    seen_before = st.session_state.get("path_tutorial_seen", False)

    if force_tutorial or not seen_before:
        _render_full_tutorial(instance_id)
    else:
        _render_compact(instance_id, config)


def is_complete(instance_id: str) -> bool:  # noqa: ARG001 - signature matches other components; tutorial completion is global, not per-instance
    """Whether the student has ever finished the full path-reading
    tutorial. Global (not per mission instance) - reading a network path
    is one general skill, not something to relearn per activity.
    """
    return bool(st.session_state.get("path_tutorial_seen", False))


# --- Full first-time tutorial --------------------------------------------


def _render_full_tutorial(instance_id: str) -> None:
    st.markdown("#### 🧭 How to Read a Network Path")
    step_index = st.session_state.get("path_tutorial_step", 0)
    step_index = min(step_index, len(_STEPS) - 1)
    step = _STEPS[step_index]

    if step_index == 0:
        guidance_panel.render_task_intro(
            "You'll see visualizations like this throughout the course, showing a path between two devices. Let's learn exactly how to read one.",
            why="Understanding this once means every later activity can get straight to its own question, instead of re-explaining the visualization itself.",
            look_for="Each step below highlights something new on the same small example network.",
        )

    st.caption(f"Step {step_index + 1} of {len(_STEPS)}: **{step['title']}**")
    st.info(step["text"])

    tut_iid = f"{_TUTORIAL_INSTANCE_ID}_{instance_id}"
    # Drive the actual shared graph via its real public API - the same
    # functions any other component uses - rather than a second renderer.
    network_graph.get_model(tut_iid)
    network_graph.set_highlight(tut_iid, source=step["source"], destination=step["destination"])
    network_graph.render({"instance_id": tut_iid, "guided": True})

    col1, col2, col3 = st.columns(3)
    if col1.button("← Back", key=f"path_tutorial_{instance_id}_back", disabled=step_index == 0):
        st.session_state["path_tutorial_step"] = step_index - 1
        st.rerun()
    if step_index < len(_STEPS) - 1:
        if col2.button("Next →", key=f"path_tutorial_{instance_id}_next"):
            st.session_state["path_tutorial_step"] = step_index + 1
            st.rerun()
    else:
        if col2.button("✅ Got it", key=f"path_tutorial_{instance_id}_done"):
            st.session_state["path_tutorial_seen"] = True
            st.session_state["path_tutorial_step"] = 0
            st.rerun()


# --- Compact mode (after the tutorial has been seen) ----------------------


def _render_compact(instance_id: str, config: dict[str, Any]) -> None:
    header_col, guide_col = st.columns([4, 1])
    with header_col:
        st.caption("Select a source and destination to see the path between them.")
    with guide_col:
        if st.button("❓ Path guide", key=f"path_tutorial_{instance_id}_replay"):
            st.session_state["path_tutorial_force_next"] = instance_id
            st.rerun()

    if st.session_state.get("path_tutorial_force_next") == instance_id:
        st.session_state.pop("path_tutorial_force_next")
        _render_full_tutorial(instance_id)
        return

    graph_config = dict(config)
    graph_config.setdefault("instance_id", instance_id)
    graph_config["guided"] = True
    network_graph.render(graph_config)